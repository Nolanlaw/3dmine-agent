"""Monotonic observation and single-use input revisions for an owned desktop."""

from dataclasses import asdict, dataclass, replace
import hashlib
import json
from math import isclose, isfinite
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


@dataclass(frozen=True)
class EntitySnapshot:
    identity: str
    kind: str
    volume_m3: float | None = None
    grade: float | None = None
    grade_unit: str | None = None
    bbox_m: tuple[float, ...] | None = None

    def __post_init__(self):
        if not self.identity or not self.kind:
            raise ValueError("entity identity and type required")
        if self.volume_m3 is not None and (not isfinite(self.volume_m3) or self.volume_m3 < 0):
            raise ValueError("invalid entity volume")
        if (self.grade is None) != (self.grade_unit is None) or self.grade is not None and not isfinite(self.grade):
            raise ValueError("grade and its unit must be recorded together")
        if self.bbox_m is not None:
            box = tuple(self.bbox_m)
            if len(box) != 6 or not all(map(isfinite, box)) or any(a > b for a, b in zip(box[:3], box[3:])):
                raise ValueError("invalid entity bounding box")
            object.__setattr__(self, "bbox_m", box)


@dataclass(frozen=True)
class SessionSnapshot:
    generation: int
    ui: UiState
    entities: tuple[EntitySnapshot, ...]

    def __post_init__(self):
        entities = tuple(self.entities)
        if type(self.generation) is not int or self.generation < 0:
            raise ValueError("invalid workspace generation")
        if len(entities) != len({entity.identity for entity in entities}):
            raise ValueError("duplicate semantic entity identity")
        object.__setattr__(self, "entities", entities)


def semantic_diff(before: SessionSnapshot, after: SessionSnapshot, *, tolerance=1e-9):
    """Compare stable entities and modal state across revisions and sessions."""
    if not isfinite(tolerance) or tolerance < 0:
        raise ValueError("invalid semantic tolerance")
    left = {entity.identity: entity for entity in before.entities}
    right = {entity.identity: entity for entity in after.entities}
    changed = []

    def equivalent(a, b):
        if isinstance(a, tuple) and isinstance(b, tuple):
            return all(equivalent(x, y) for x, y in zip(a, b, strict=True))
        if type(a) in (int, float) and type(b) in (int, float):
            return isclose(a, b, rel_tol=0, abs_tol=tolerance)
        return a == b

    for identity in sorted(left.keys() & right.keys()):
        fields = {}
        for field in ("kind", "volume_m3", "grade", "grade_unit", "bbox_m"):
            a, b = getattr(left[identity], field), getattr(right[identity], field)
            if not equivalent(a, b):
                fields[field] = {"before": a, "after": b}
        if fields:
            changed.append({"identity": identity, "fields": fields})

    before_ui, after_ui = before.ui, after.ui
    ui = {field: {"before": getattr(before_ui, field), "after": getattr(after_ui, field)}
          for field in ("modal_title", "document_window_title")
          if getattr(before_ui, field) != getattr(after_ui, field)}
    added = [asdict(right[key]) for key in sorted(right.keys() - left.keys())]
    removed = [asdict(left[key]) for key in sorted(left.keys() - right.keys())]
    return {"from_generation": before.generation, "to_generation": after.generation,
            "from_revision": before_ui.ui_tree_revision, "to_revision": after_ui.ui_tree_revision,
            "session_changed": before_ui.session_id != after_ui.session_id, "ui": ui, "added": added,
            "removed": removed, "changed": changed, "equal": not (added or removed or changed or ui)}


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

    def update(self, session_id, reply, *, rows=None, force_revision=False):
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
            if candidate != previous or force_revision:
                candidate = replace(candidate, ui_tree_revision=self._advance())
            self._state = candidate
            return asdict(candidate)

    def consume(self, revision, *, modal_window=None, require_tree=False):
        with self._lock:
            state = self._state
            if state is not None and ((state.modal_title is not None) != (modal_window is not None) or
                                      modal_window is not None and modal_window != state.window):
                raise UiConflict("MODAL_INTERCEPTED", asdict(state))
            if (state is None or type(revision) is not int or revision != state.ui_tree_revision or
                    require_tree and state.tree_digest is None):
                raise UiConflict("STALE_UI_REVISION", asdict(state) if state is not None else None)
            self._state = replace(state, ui_tree_revision=self._advance(), tree_digest=None)
            return state.native_revision

    def snapshot(self, generation, entities=()):
        with self._lock:
            if self._state is None:
                raise ValueError("a live observation is required before snapshotting")
            return SessionSnapshot(generation, self._state, tuple(entities))
