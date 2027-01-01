"""Local file security regressions; only disposable synthetic files and ACLs."""
import hashlib
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import unittest

from adapter import verified_bytes
from dfir_adapter import read_bounded
from file_security import private_directory, private_mkdir, regular_file
from gateway import check_state_files, read_secret, state_lock
from store import Store


class FileSecurityTests(unittest.TestCase):
    def setUp(self):
        parent = Path(os.environ.get("SOC_EVENTS_TEST_ROOT", tempfile.gettempdir())).resolve()
        self.root = parent / ("soc-file-test-" + secrets.token_hex(12))
        private_mkdir(self.root)
        self.addCleanup(shutil.rmtree, self.root)
        self.state = self.root / "state"
        private_mkdir(self.state)
        self.secret = self.root / "key"
        self.data = b"synthetic-test-key-not-a-secret!"  # 32 bytes
        self.assertEqual(len(self.data), 32)
        self.write(self.secret, self.data)

    @staticmethod
    def write(path, data):
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
        with os.fdopen(os.open(path, flags, 0o600), "wb") as stream:
            stream.write(data)

    def grant_read(self, path):
        if os.name == "nt":
            subprocess.run(["icacls", str(path), "/grant", "*S-1-1-0:(R)"],
                           check=True, capture_output=True)
        else:
            path.chmod(0o644 if path.is_file() else 0o755)

    def grant_modify(self, path):
        if os.name == "nt":
            subprocess.run(["icacls", str(path), "/grant", "*S-1-1-0:(M)"],
                           check=True, capture_output=True)
        else:
            path.chmod(0o777)

    def test_normal_private_key_lock_and_database(self):
        self.assertEqual(read_secret(self.secret), self.data)
        self.assertEqual(self.secret.stat().st_size, 32)
        if os.name != "nt":
            self.assertEqual(self.secret.stat().st_mode & 0o777, 0o600)
        with private_directory(self.state):
            with state_lock(self.state):
                self.assertTrue((self.state / "gateway.lock").exists())
                with self.assertRaises((OSError, ValueError)):
                    with state_lock(self.state):
                        pass
            with state_lock(self.state):
                pass
            self.write(self.state / "events.sqlite3", b"synthetic")
            check_state_files(self.state)

    def test_actual_sqlite_write_and_reopen_under_private_handles(self):
        old_umask = os.umask(0o077) if os.name != "nt" else None
        try:
            dbpath = self.state / "events.sqlite3"
            with private_directory(self.state), state_lock(self.state):
                check_state_files(self.state)
                store = Store(dbpath)
                result = store.accept("a"*32, "b"*64, "event", "fixture", "revision")
                self.assertEqual(result, ("accepted", "pending"))
                check_state_files(self.state)
            with private_directory(self.state), state_lock(self.state):
                check_state_files(self.state)
                store = Store(dbpath)
                self.assertEqual(store.status("a"*32)["state"], "pending")
            if os.name != "nt":
                self.assertEqual(dbpath.stat().st_mode & 0o077, 0)
        finally:
            if old_umask is not None:
                os.umask(old_umask)

    def test_insecure_key_acl_and_state_acl(self):
        self.grant_read(self.secret)
        with self.assertRaises((OSError, ValueError)):
            read_secret(self.secret)
        self.grant_read(self.state)
        with self.assertRaises((OSError, ValueError)):
            with private_directory(self.state):
                pass

    def test_insecure_ancestor_even_with_private_leaf(self):
        self.grant_modify(self.root)
        with self.assertRaises((OSError, ValueError)):
            read_secret(self.secret)
        with self.assertRaises((OSError, ValueError)):
            with private_directory(self.state):
                pass

    def test_insecure_existing_lock_and_sidecar(self):
        lock = self.state / "gateway.lock"
        self.write(lock, b"\0")
        self.grant_read(lock)
        with self.assertRaises((OSError, ValueError)):
            with state_lock(self.state):
                pass
        sidecar = self.state / "events.sqlite3-wal"
        self.write(sidecar, b"synthetic")
        self.grant_read(sidecar)
        with self.assertRaises((OSError, ValueError)):
            check_state_files(self.state)

    def test_private_hardlinks_and_invalid_key_size(self):
        alias = self.root / "alias"
        os.link(self.secret, alias)
        with self.assertRaises((OSError, ValueError)):
            read_secret(alias)
        long_key = self.root / "long"
        self.write(long_key, b"x" * 33)
        with self.assertRaises(ValueError):
            read_secret(long_key)

    def test_same_handle_identity_when_path_replaced(self):
        other = self.root / "replacement"
        self.write(other, b"x" * 32)
        with regular_file(self.secret, private=True) as stream:
            if os.name == "nt":
                with self.assertRaises(OSError):
                    os.replace(other, self.secret)
            else:
                os.replace(other, self.secret)
            self.assertEqual(stream.read(), self.data)

    def test_redirected_ancestor_rejected(self):
        link = self.root / "redirect"
        if os.name == "nt":
            # Junction creation does not require administrator/symlink privileges.
            subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(self.state)],
                           check=True, capture_output=True)
        else:
            link.symlink_to(self.state, target_is_directory=True)
        self.write(self.state / "fixture", b"fixture")
        try:
            with self.assertRaises((OSError, ValueError)):
                read_bounded(link / "fixture", 100)
            with self.assertRaises((OSError, ValueError)):
                with private_directory(link):
                    pass
        finally:
            if os.name == "nt":
                link.rmdir()
            else:
                link.unlink()

    def test_bounded_public_files_and_digest_control(self):
        f = self.root / "fixture"
        data = b"public synthetic case"
        self.write(f, data)
        self.assertEqual(read_bounded(f, len(data)), data)
        self.assertEqual(verified_bytes(self.root, f.name, hashlib.sha256(data).hexdigest()), data)
        with self.assertRaises(ValueError):
            read_bounded(f, len(data)-1)
        with self.assertRaises(ValueError):
            verified_bytes(self.root, f.name, "0" * 64)
        with self.assertRaises((ValueError, OSError)):
            read_bounded(self.state, 100)

    @unittest.skipUnless(os.name == "nt", "Windows ACL inheritance")
    def test_inheritable_owner_acl_required(self):
        from file_security import _user_sid
        user = "*" + _user_sid()
        subprocess.run(["icacls", str(self.state), "/remove:g", user],
                       check=True, capture_output=True)
        subprocess.run(["icacls", str(self.state), "/grant", user + ":(F)"],
                       check=True, capture_output=True)
        with self.assertRaises((ValueError, OSError)):
            with private_directory(self.state):
                pass

    @unittest.skipUnless(os.name == "nt", "Windows local path aliases")
    def test_windows_stream_and_device_paths_rejected(self):
        for path in (str(self.secret) + ":stream", self.root / "NUL", self.root / "key."):
            with self.subTest(path=path):
                with self.assertRaises((ValueError, OSError)):
                    read_bounded(path, 100)

    @unittest.skipIf(os.name == "nt", "POSIX special-file regression")
    def test_fifo_does_not_block(self):
        fifo = self.root / "fifo"
        os.mkfifo(fifo, 0o600)
        with self.assertRaises((ValueError, OSError)):
            read_bounded(fifo, 100)

    @unittest.skipIf(os.name == "nt", "POSIX symlink regression")
    def test_final_symlink_rejected(self):
        link = self.root / "key-link"
        link.symlink_to(self.secret)
        with self.assertRaises((ValueError, OSError)):
            read_secret(link)


if __name__ == "__main__":
    unittest.main()
