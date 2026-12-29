"""Atomic, persistent delivery queue. Metadata-only audit; synthetic results only."""

from contextlib import contextmanager
import json
import sqlite3
import time

ATTEMPTS = 2
MAX_RESULT = 256 * 1024


class Store:
    def __init__(self, path, capacity=32, total_limit=1024):
        if not 1 <= capacity <= total_limit <= 4096:
            raise ValueError("Invalid queue limits")
        self.path = str(path)
        self.capacity = capacity
        self.total_limit = total_limit
        with self.tx() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS deliveries (
                id TEXT PRIMARY KEY, digest TEXT NOT NULL, event TEXT NOT NULL, fixture TEXT NOT NULL,
                revision TEXT NOT NULL, state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                created INTEGER NOT NULL, updated INTEGER NOT NULL, result TEXT)""")
            c.execute("""CREATE TABLE IF NOT EXISTS audit (
                id TEXT NOT NULL, at INTEGER NOT NULL, transition TEXT NOT NULL, attempt INTEGER NOT NULL)""")
            # Caller must acquire the process-exclusive state lock before recovery.
            for ident, attempts in c.execute(
                "SELECT id, attempts FROM deliveries WHERE state='running'"
            ).fetchall():
                state = "failed" if attempts >= ATTEMPTS else "pending"
                c.execute(
                    "UPDATE deliveries SET state=?,updated=? WHERE id=?", (state, int(time.time()), ident)
                )
                self.audit(c, ident, "recovered-" + state, attempts)

    @contextmanager
    def tx(self):
        c = sqlite3.connect(self.path, timeout=3, isolation_level=None)
        try:
            c.execute("PRAGMA synchronous=FULL")
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    @staticmethod
    def audit(c, ident, transition, attempt):
        c.execute("INSERT INTO audit VALUES (?,?,?,?)", (ident, int(time.time()), transition, attempt))

    def accept(self, ident, digest, event, fixture, revision):
        with self.tx() as c:
            old = c.execute("SELECT digest,state FROM deliveries WHERE id=?", (ident,)).fetchone()
            if old:
                return ("duplicate", old[1]) if old[0] == digest else ("conflict", None)
            queued = c.execute(
                "SELECT count(*) FROM deliveries WHERE state IN ('pending','running')"
            ).fetchone()[0]
            total = c.execute("SELECT count(*) FROM deliveries").fetchone()[0]
            if queued >= self.capacity or total >= self.total_limit:
                return "full", None
            stamp = int(time.time())
            c.execute(
                "INSERT INTO deliveries(id,digest,event,fixture,revision,state,created,updated) VALUES (?,?,?,?,?,'pending',?,?)",
                (ident, digest, event, fixture, revision, stamp, stamp),
            )
            self.audit(c, ident, "accepted", 0)
            return "accepted", "pending"

    def claim(self):
        with self.tx() as c:
            row = c.execute(
                "SELECT id,event,fixture,revision,attempts FROM deliveries WHERE state='pending' ORDER BY rowid LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            ident, event, fixture, revision, attempts = row
            c.execute(
                "UPDATE deliveries SET state='running',attempts=?,updated=? WHERE id=?",
                (attempts + 1, int(time.time()), ident),
            )
            self.audit(c, ident, "running", attempts + 1)
            return ident, event, fixture, revision, attempts + 1

    def finish(self, ident, attempts, result):
        if result is None:
            state = "failed" if attempts >= ATTEMPTS else "pending"
            value = None
        else:
            value = json.dumps(result, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
            if len(value.encode()) > MAX_RESULT:
                raise ValueError("Result exceeds bound")
            state = "completed"
        with self.tx() as c:
            n = c.execute(
                "UPDATE deliveries SET state=?,updated=?,result=? WHERE id=? AND state='running' AND attempts=?",
                (state, int(time.time()), value, ident, attempts),
            ).rowcount
            if n != 1:
                raise RuntimeError("Invalid worker state")
            self.audit(c, ident, state, attempts)

    def status(self, ident):
        with self.tx() as c:
            row = c.execute(
                "SELECT event,fixture,revision,state,attempts,created,updated,result FROM deliveries WHERE id=?",
                (ident,),
            ).fetchone()
        if row is None:
            return None
        event, fixture, revision, state, attempts, created, updated, result = row
        return {
            "delivery_id": ident,
            "event": event,
            "fixture": fixture,
            "revision": revision,
            "state": state,
            "attempts": attempts,
            "created": created,
            "updated": updated,
            "result": json.loads(result) if result else None,
            "synthetic_only": True,
            "operational_approval": False,
        }
