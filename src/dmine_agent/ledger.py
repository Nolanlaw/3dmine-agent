"""Durable dispatch, single writer and reconciliation from an atomic pointer."""

from contextlib import contextmanager
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import sqlite3

from .cas import ContentStore, atomic_write


class WriteConflict(RuntimeError):
    pass


@contextmanager
def file_lock(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream, fcntl.LOCK_UN)


@dataclass(frozen=True)
class Generation:
    generation: int = 0
    operation_id: str | None = None
    digest: str | None = None


class WorkspaceGenerationPublisher:
    def __init__(self, root: Path):
        self.path = root / "generation.json"
        self.lock = root / "generation.lock"

    def current(self) -> Generation:
        try:
            return Generation(**json.loads(self.path.read_bytes()))
        except FileNotFoundError:
            return Generation()

    def publish(self, expected: int, operation_id: str, digest: str) -> Generation:
        with file_lock(self.lock):
            current = self.current()
            if current.generation != expected:
                raise WriteConflict("generation CAS rejected a stale writer")
            updated = Generation(expected + 1, operation_id, digest)
            atomic_write(self.path, json.dumps(asdict(updated)).encode())
            return updated


class OperationLedger:
    def __init__(self, root: Path):
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / "ledger.sqlite"
        self.publisher = WorkspaceGenerationPublisher(root)
        self.store = ContentStore(root / "cas")
        with self._transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS operations (
                operation_id TEXT PRIMARY KEY, expected INTEGER NOT NULL,
                digest TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN
                ('DISPATCHING','OUTCOME_UNKNOWN','COMMITTED','ABORTED'))
            )""")
            db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS single_writer
                ON operations ((1)) WHERE state IN ('DISPATCHING','OUTCOME_UNKNOWN')""")
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                sequence INTEGER PRIMARY KEY, operation_id TEXT NOT NULL,
                state TEXT NOT NULL)""")

    @contextmanager
    def _transaction(self):
        db = sqlite3.connect(self.path, timeout=20, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _row(db, operation_id):
        row = db.execute("SELECT * FROM operations WHERE operation_id = ?", (operation_id,)).fetchone()
        if row is None:
            raise KeyError(operation_id)
        return dict(row)

    @staticmethod
    def _change(db, operation_id, state):
        db.execute("UPDATE operations SET state = ? WHERE operation_id = ?", (state, operation_id))
        db.execute("INSERT INTO events (operation_id,state) VALUES (?,?)", (operation_id, state))

    def begin(self, operation_id: str, expected: int, data: bytes) -> dict:
        if not operation_id or type(expected) is not int or expected < 0:
            raise ValueError("operation ID and nonnegative expected generation required")
        digest = self.store.put(data)
        with self._transaction() as db:
            try:
                existing = self._row(db, operation_id)
            except KeyError:
                if self.publisher.current().generation != expected:
                    raise WriteConflict("stale generation")
                try:
                    db.execute("INSERT INTO operations VALUES (?,?,?,'DISPATCHING')",
                               (operation_id, expected, digest))
                except sqlite3.IntegrityError as exc:
                    raise WriteConflict("another operation requires completion or reconciliation") from exc
                db.execute("INSERT INTO events (operation_id,state) VALUES (?,'DISPATCHING')",
                           (operation_id,))
                return self._row(db, operation_id)
            if (expected, digest) != (existing["expected"], existing["digest"]):
                raise WriteConflict("operation ID already has different immutable inputs")
            return existing

    def status(self, operation_id: str) -> dict:
        with self._transaction() as db:
            return self._row(db, operation_id)

    def apply(self, operation_id: str) -> Generation:
        with self._transaction() as db:
            row = self._row(db, operation_id)
            if row["state"] != "DISPATCHING":
                raise WriteConflict("operation cannot dispatch; inspect or reconcile the original ID")
            self.store.get(row["digest"])
            generation = self.publisher.publish(row["expected"], operation_id, row["digest"])
            self._change(db, operation_id, "COMMITTED")
            return generation

    def mark_unknown(self, operation_id: str) -> None:
        with self._transaction() as db:
            if self._row(db, operation_id)["state"] == "DISPATCHING":
                self._change(db, operation_id, "OUTCOME_UNKNOWN")

    def reconcile(self, operation_id: str) -> dict:
        """The L0 publisher is fenced by this SQLite transaction and its file lock."""
        with self._transaction() as db, file_lock(self.publisher.lock):
            row = self._row(db, operation_id)
            if row["state"] in {"DISPATCHING", "OUTCOME_UNKNOWN"}:
                pointer = self.publisher.current()
                if pointer == Generation(row["expected"] + 1, operation_id, row["digest"]):
                    self.store.get(row["digest"])
                    self._change(db, operation_id, "COMMITTED")
                elif pointer.generation == row["expected"] and pointer.operation_id != operation_id:
                    self._change(db, operation_id, "ABORTED")
                else:
                    raise WriteConflict("pointer does not prove the original outcome")
            return self._row(db, operation_id)

