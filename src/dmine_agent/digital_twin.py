"""Monotonic observation and single-use input revisions for an owned desktop."""

from dataclasses import asdict, dataclass, replace
import hashlib
import json
from pathlib import Path
from threading import RLock

from .cas import atomic_write


class UiConflict(RuntimeError):
    def __init__(self, code, state):
        super().__init__(code)
        self.code = code
        self.state = state


@dataclass(frozen=True)
class UiState:
    ui_tree_revision: int
    session_id: str
    native_revision: int
    window: int
    ui_thread: int
    document_window_title: str
    modal_title: str | None = None
    tree_digest: str | None = None


class DigitalTwin:
    def __init__(self, revision_path: Path):
        self.path = Path(revision_path)
        self._state = None
        self._lock = RLock()

    def _advance(self):
        try:
            revision = int(self.path.read_bytes())
        except FileNotFoundError:
            revision = 0
        atomic_write(self.path, str(revision + 1).encode("ascii"))
        return revision + 1

    def update(self, session_id, reply, *, rows=None):
        """Keep the last document title while a modal owns the active window."""
        with self._lock:
            previous = self._state
            same_session = previous is not None and previous.session_id == session_id
            if same_session and reply.revision < previous.native_revision:
                raise ValueError("native revision moved backwards")
            tree_digest = previous.tree_digest if same_session else None
            if rows is not None:
                encoded = json.dumps(rows, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
                tree_digest = hashlib.sha256(encoded).hexdigest()
            document_title = reply.title
            if reply.modal:
                document_title = previous.document_window_title if same_session else ""
            candidate = UiState(previous.ui_tree_revision if same_session else 0, session_id,
                                reply.revision, reply.window, reply.ui_thread, document_title,
                                reply.title if reply.modal else None, tree_digest)
            if candidate != previous:
                candidate = replace(candidate, ui_tree_revision=self._advance())
            self._state = candidate
            return asdict(candidate)

    def consume(self, revision):
        with self._lock:
            state = self._state
            if state is not None and state.modal_title is not None:
                raise UiConflict("MODAL_INTERCEPTED", asdict(state))
            if state is None or type(revision) is not int or revision != state.ui_tree_revision:
                raise UiConflict("STALE_UI_REVISION", asdict(state) if state is not None else None)
            self._state = replace(state, ui_tree_revision=self._advance())
            return state.native_revision
