"""Local file boundaries. No security decision is made on a different file handle."""
from contextlib import ExitStack, contextmanager
import os
from pathlib import Path
import re
import stat

_WINDOWS = os.name == "nt"


def local_path(path):
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts or str(path).startswith(("//", "\\\\")):
        raise ValueError("Absolute non-redirected local path required")
    if _WINDOWS:
        if not re.fullmatch(r"[A-Za-z]:\\", path.anchor):
            raise ValueError("Local drive path required")
        for part in path.parts[1:]:
            if (part.endswith((".", " ")) or ":" in part
                    or re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?", part)):
                raise ValueError("Windows device, stream or alias path forbidden")
    return path


def _posix_private(info, directory):
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Private path must be owned by the current user")
    if not directory and info.st_nlink != 1:
        raise ValueError("Hardlinked private file forbidden")


def _posix_ancestor(info):
    if info.st_uid not in (0, os.getuid()):
        raise ValueError("Untrusted ancestor owner")
    # A trusted sticky directory such as /tmp permits unrelated creations, but
    # not replacement of the next existing component owned by root/our uid.
    if info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX:
        raise ValueError("Untrusted writable ancestor")


@contextmanager
def _posix_parents(path, private):
    flags = getattr(os, "O_PATH", os.O_RDONLY) | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as stack:
        fd = os.open(path.anchor, flags)
        stack.callback(os.close, fd)
        if private:
            _posix_ancestor(os.fstat(fd))
        for name in path.parts[1:-1]:
            fd = os.open(name, flags, dir_fd=fd)
            stack.callback(os.close, fd)
            if private:
                _posix_ancestor(os.fstat(fd))
        yield fd


if _WINDOWS:
    import ctypes as c
    from ctypes import wintypes as w
    import msvcrt

    _kernel = c.WinDLL("kernel32", use_last_error=True)
    _advapi = c.WinDLL("advapi32", use_last_error=True)

    def _api(dll, name, args, result):
        f = getattr(dll, name)
        f.argtypes = args
        f.restype = result
        return f

    _create = _api(_kernel, "CreateFileW",
                   [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE],
                   w.HANDLE)
    _close = _api(_kernel, "CloseHandle", [w.HANDLE], w.BOOL)
    _file_type = _api(_kernel, "GetFileType", [w.HANDLE], w.DWORD)
    _drive_type = _api(_kernel, "GetDriveTypeW", [w.LPCWSTR], w.UINT)
    _final_path = _api(_kernel, "GetFinalPathNameByHandleW",
                       [w.HANDLE, w.LPWSTR, w.DWORD, w.DWORD], w.DWORD)
    _process = _api(_kernel, "GetCurrentProcess", [], w.HANDLE)
    _local_free = _api(_kernel, "LocalFree", [w.HLOCAL], w.HLOCAL)
    _invalid = c.c_void_p(-1).value

    class _FileInfo(c.Structure):
        _fields_ = [("attributes", w.DWORD), ("created", w.FILETIME),
                    ("accessed", w.FILETIME), ("written", w.FILETIME),
                    ("volume", w.DWORD), ("size_high", w.DWORD),
                    ("size_low", w.DWORD), ("links", w.DWORD),
                    ("index_high", w.DWORD), ("index_low", w.DWORD)]

    _file_info = _api(_kernel, "GetFileInformationByHandle",
                      [w.HANDLE, c.POINTER(_FileInfo)], w.BOOL)
    _open_token = _api(_advapi, "OpenProcessToken",
                       [w.HANDLE, w.DWORD, c.POINTER(w.HANDLE)], w.BOOL)
    _token_info = _api(_advapi, "GetTokenInformation",
                       [w.HANDLE, c.c_int, w.LPVOID, w.DWORD, c.POINTER(w.DWORD)], w.BOOL)
    _sid_string = _api(_advapi, "ConvertSidToStringSidW",
                       [w.LPVOID, c.POINTER(w.LPWSTR)], w.BOOL)
    _valid_sid = _api(_advapi, "IsValidSid", [w.LPVOID], w.BOOL)
    _security = _api(_advapi, "GetSecurityInfo",
                     [w.HANDLE, c.c_int, w.DWORD, c.POINTER(w.LPVOID),
                      c.POINTER(w.LPVOID), c.POINTER(w.LPVOID), c.POINTER(w.LPVOID),
                      c.POINTER(w.LPVOID)], w.DWORD)
    _valid_acl = _api(_advapi, "IsValidAcl", [w.LPVOID], w.BOOL)
    _get_ace = _api(_advapi, "GetAce", [w.LPVOID, w.DWORD, c.POINTER(w.LPVOID)], w.BOOL)
    _descriptor = _api(_advapi, "ConvertStringSecurityDescriptorToSecurityDescriptorW",
                       [w.LPCWSTR, w.DWORD, c.POINTER(w.LPVOID), c.POINTER(w.DWORD)], w.BOOL)

    class _AclHeader(c.Structure):
        _fields_ = [("revision", w.BYTE), ("reserved", w.BYTE),
                    ("size", w.WORD), ("count", w.WORD), ("reserved2", w.WORD)]

    class _AceHeader(c.Structure):
        _fields_ = [("type", w.BYTE), ("flags", w.BYTE), ("size", w.WORD)]

    class _SecurityAttributes(c.Structure):
        _fields_ = [("length", w.DWORD), ("descriptor", w.LPVOID), ("inherit", w.BOOL)]

    _create_directory = _api(_kernel, "CreateDirectoryW",
                              [w.LPCWSTR, c.POINTER(_SecurityAttributes)], w.BOOL)

    def _win_error():
        return c.WinError(c.get_last_error())

    def _sid(pointer):
        if not pointer or not _valid_sid(pointer):
            raise ValueError("Invalid security identifier")
        result = w.LPWSTR()
        if not _sid_string(pointer, c.byref(result)):
            raise _win_error()
        try:
            return result.value
        finally:
            _local_free(c.cast(result, w.HLOCAL))

    def _user_sid():
        token = w.HANDLE()
        if not _open_token(_process(), 8, c.byref(token)):  # TOKEN_QUERY
            raise _win_error()
        try:
            required = w.DWORD()
            _token_info(token, 1, None, 0, c.byref(required))  # TokenUser
            if not required.value:
                raise _win_error()
            data = c.create_string_buffer(required.value)
            if not _token_info(token, 1, data, required, c.byref(required)):
                raise _win_error()
            return _sid(c.cast(data, c.POINTER(w.LPVOID))[0])
        finally:
            _close(token)

    # Local system and local administrators are within the documented trust boundary.
    _ADMINISTRATORS = "S-1-5-32-544"
    _SYSTEM = "S-1-5-18"
    _TRUSTED_INSTALLER = "S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464"
    # Ancestors may allow reading/traversing and creation of unrelated siblings.
    # Reject grants that can rename/remove an existing path or change its DACL,
    # owner, reparse attributes or extended attributes. Allow ordinary deny ACEs
    # but do not use them to excuse an unsafe allow grant (fail closed).
    _ANCESTOR_UNSAFE = (
        0x00000010 | 0x00000040 | 0x00000100 | 0x00010000
        | 0x00040000 | 0x00080000 | 0x02000000 | 0x10000000 | 0x40000000
    )

    def _windows_acl(handle, *, ancestor=False, directory=False):
        user = _user_sid()
        trusted = {user, _SYSTEM, _ADMINISTRATORS}
        owner = w.LPVOID()
        dacl = w.LPVOID()
        sd = w.LPVOID()
        # SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION
        error = _security(handle, 1, 5, c.byref(owner), None, c.byref(dacl), None, c.byref(sd))
        if error:
            if sd:
                _local_free(sd)
            raise c.WinError(error)
        try:
            owner_sid = _sid(owner)
            # Elevated Windows processes can create ordinary files with the
            # local Administrators group as their default token owner. SYSTEM
            # and Administrators are already within the trusted boundary.
            # Keep state directory ownership strict and still check every DACL.
            allowed_owners = (trusted | {_TRUSTED_INSTALLER} if ancestor
                              else {user} if directory else trusted)
            if owner_sid not in allowed_owners:
                raise ValueError("Untrusted private path owner")
            if not dacl or not _valid_acl(dacl):
                raise ValueError("Missing or invalid discretionary ACL")
            header = c.cast(dacl, c.POINTER(_AclHeader)).contents
            allowed = trusted | ({_TRUSTED_INSTALLER} if ancestor else set())
            inherited_owner = False
            for index in range(header.count):
                ace = w.LPVOID()
                if not _get_ace(dacl, index, c.byref(ace)):
                    raise _win_error()
                info = c.cast(ace, c.POINTER(_AceHeader)).contents
                # Standard ACCESS_ALLOWED_ACE and ACCESS_DENIED_ACE. Other ACE
                # formats are deliberately rejected rather than misinterpreted.
                if info.type not in (0, 1) or info.size < 16:
                    raise ValueError("Unsupported discretionary ACL entry")
                if info.type == 1:
                    continue
                # INHERIT_ONLY_ACE applies to descendants, not this ancestor.
                # For the state directory, also check descendants' inherited grants.
                if info.flags & 8 and (ancestor or not directory):
                    continue
                mask = c.c_uint32.from_address(ace.value + 4).value
                sid = _sid(ace.value + 8)
                if sid not in allowed and (mask & _ANCESTOR_UNSAFE if ancestor else mask):
                    raise ValueError("Untrusted discretionary ACL grant")
                if (directory and sid == user and info.flags & 7 == 3
                        and (mask & 0x10000000 or mask & 0x001f01ff == 0x001f01ff)):
                    inherited_owner = True
            if directory and not inherited_owner:
                raise ValueError("State directory requires inheritable owner full control")
        finally:
            _local_free(sd)

    @contextmanager
    def _windows_handle(path, directory=False, writable=False, create=False):
        # READ_CONTROL is required for GetSecurityInfo. Use the actual opened
        # object, never a path-based GetNamedSecurityInfo. Deny share-delete
        # and share-write to keep directory names and reparse points stable.
        access = 0x00020000 | 0x80 | (0x80000000 if not directory else 0)
        if writable:
            access |= 0x40000000
        handle = _create(str(path), access, 1, None, 4 if create else 3,
                         0x00200000 | (0x02000000 if directory else 0), None)
        if handle == _invalid:
            raise _win_error()
        try:
            info = _FileInfo()
            if not _file_info(handle, c.byref(info)):
                raise _win_error()
            if (_file_type(handle) != 1 or info.attributes & 0x400
                    or bool(info.attributes & 0x10) != directory):
                raise ValueError("Redirected or nonregular local object")
            # Reject drive substitutions, 8.3 aliases and any unexpected name
            # redirection rather than trusting lexical components that were not
            # actually opened. VOLUME_NAME_DOS and FILE_NAME_NORMALIZED are 0.
            needed = _final_path(handle, None, 0, 0)
            if not needed or needed > 32768:
                raise ValueError("Cannot verify local object path")
            resolved = c.create_unicode_buffer(needed + 1)
            length = _final_path(handle, resolved, len(resolved), 0)
            expected = "\\\\?\\" + str(path)
            if not length or length >= len(resolved) or resolved.value.casefold() != expected.casefold():
                raise ValueError("Redirected or aliased object path")
            yield handle, info
        finally:
            if handle is not None:
                _close(handle)

    @contextmanager
    def _windows_parents(path, private):
        # A mapped network drive is not a local path even with a drive letter.
        if _drive_type(path.anchor) not in (2, 3):
            raise ValueError("Local filesystem required")
        with ExitStack() as stack:
            for parent in reversed(path.parents):
                handle, _ = stack.enter_context(_windows_handle(parent, directory=True))
                if private:
                    _windows_acl(handle, ancestor=True)
            yield

    # Duplicate the handle before handing it to the C runtime. Both handles
    # refer to the same opened file object; no second path-based open occurs.
    _duplicate = _api(_kernel, "DuplicateHandle",
                      [w.HANDLE, w.HANDLE, w.HANDLE, c.POINTER(w.HANDLE),
                       w.DWORD, w.BOOL, w.DWORD], w.BOOL)

    def _windows_fd(handle, writable):
        duplicate = w.HANDLE()
        proc = _process()
        if not _duplicate(proc, handle, proc, c.byref(duplicate), 0, False, 2):
            raise _win_error()
        try:
            return msvcrt.open_osfhandle(duplicate.value,
                                        os.O_BINARY | (os.O_RDWR if writable else os.O_RDONLY))
        except BaseException:
            _close(duplicate)
            raise


@contextmanager
def regular_file(path, *, private=False, writable=False, create=False):
    """Open once, validate the open regular object, and expose its stream."""
    path = local_path(path)
    if path == Path(path.anchor):
        raise ValueError("Regular file required")
    if _WINDOWS:
        with _windows_parents(path, private):
            with _windows_handle(path, writable=writable, create=create) as (handle, info):
                if private:
                    _windows_acl(handle)
                    if info.links != 1:
                        raise ValueError("Hardlinked private file forbidden")
                fd = _windows_fd(handle, writable)
                with os.fdopen(fd, "r+b" if writable else "rb") as stream:
                    yield stream
    else:
        with _posix_parents(path, private) as directory:
            flags = ((os.O_RDWR if writable else os.O_RDONLY) | os.O_NOFOLLOW | os.O_NONBLOCK
                     | (os.O_CREAT if create else 0))
            fd = os.open(path.name, flags, 0o600, dir_fd=directory)
            with os.fdopen(fd, "r+b" if writable else "rb") as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError("Regular local file required")
                if private:
                    _posix_private(info, False)
                yield stream


@contextmanager
def private_directory(path):
    """Validate the state directory and retain directory handles while in use."""
    path = local_path(path)
    if path == Path(path.anchor):
        raise ValueError("Dedicated private state directory required")
    if _WINDOWS:
        with _windows_parents(path, True):
            with _windows_handle(path, directory=True) as (handle, _):
                _windows_acl(handle, directory=True)
                yield path
    else:
        with _posix_parents(path, True) as parent:
            fd = os.open(path.name, getattr(os, "O_PATH", os.O_RDONLY) | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            try:
                _posix_private(os.fstat(fd), True)
                yield path
            finally:
                os.close(fd)


def private_mkdir(path):
    """Create a new owner-private directory; never change existing ACLs."""
    path = local_path(path)
    if _WINDOWS:
        with _windows_parents(path, True):
            sd = w.LPVOID()
            user = _user_sid()
            acl = f"O:{user}D:P(A;OICI;FA;;;{user})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)"
            if not _descriptor(acl, 1, c.byref(sd), None):
                raise _win_error()
            try:
                attributes = _SecurityAttributes(c.sizeof(_SecurityAttributes), sd, False)
                if not _create_directory(str(path), c.byref(attributes)):
                    raise _win_error()
            finally:
                _local_free(sd)
    else:
        with _posix_parents(path, True) as parent:
            os.mkdir(path.name, 0o700, dir_fd=parent)
    with private_directory(path):
        pass
