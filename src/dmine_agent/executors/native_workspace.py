"""Isolated VisualMine sessions, native dispatch receipts and UIA observation."""

from contextlib import ExitStack
import hashlib
import json
from math import isfinite
from pathlib import Path
import re
import shutil
from struct import unpack_from
from tempfile import NamedTemporaryFile
from threading import RLock
from time import monotonic, sleep
from uuid import uuid4

from ..baseline import PROJECT, is_link, sha256
from ..digital_twin import DigitalTwin, UiConflict
from ..ledger import OperationLedger, WriteConflict, file_lock
from .native_pipe_client import Action, NativePipeClient, Status
from .ports import Dispatch, Route
from .private_desktop import PrivateDesktop, runtime_environment

_NATIVE_ACTIONS = {
    "bridge.open@1": Action.OPEN, "bridge.zoom_back@1": Action.ZOOM_BACK,
    "bridge.fit_world@1": Action.FIT_WORLD, "bridge.capture@1": Action.CAPTURE,
    "bridge.solid_geometry@1": Action.SOLID_GEOMETRY,
}
_ARTIFACT_SUFFIX = {Action.CAPTURE: ".bmp", Action.SOLID_GEOMETRY: ".json"}
_WORKSPACE_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,95}")
_OPEN_SUFFIXES = {".3dm", ".3ds", ".dxf"}


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()


def _capture_receipt(path):
    if not path.is_file() or is_link(path):
        return None
    content = path.read_bytes()
    if len(content) < 54 or content[:2] != b"BM":
        raise ValueError("native viewport output is not a BMP")
    length, offset, width, height = unpack_from("<I4xI4xii", content, 2)
    planes, depth, compression = unpack_from("<HHI", content, 26)
    if (length != len(content) or offset != 54 or not 16 <= width <= 4096 or not 16 <= -height <= 4096 or
            (planes, depth, compression) != (1, 32, 0) or offset + width * -height * 4 != length):
        raise ValueError("native viewport BMP has inconsistent dimensions or pixel storage")
    return {"path": str(path), "format": "bmp", "width": width, "height": -height,
            "sha256": hashlib.sha256(content).hexdigest()}


def _geometry_receipt(path):
    if not path.is_file() or is_link(path):
        return None
    content = path.read_bytes()
    report = json.loads(content)
    solids = report.get("solids")
    if report.get("schema") != "dmine-solid-geometry/v1" or not isinstance(solids, list) or not solids:
        raise ValueError("invalid native solid geometry report")
    volumes = [solid["native_volume_m3"] for solid in solids]
    if any(not isfinite(volume) or volume <= 0 for volume in volumes):
        raise ValueError("native geometry report has invalid volumes")
    return {"path": str(path), "format": "dmine-solid-geometry/v1", "volumes_m3": volumes,
            "sha256": hashlib.sha256(content).hexdigest()}


_READ_ARTIFACT = {Action.CAPTURE: _capture_receipt, Action.SOLID_GEOMETRY: _geometry_receipt}


class _WorkspaceSlot:
    def __init__(self, shadow, lifetime):
        self.shadow = shadow
        self.binary = shadow / "bin/nt_x64"
        self.work = shadow / "work"
        self.state = self.work / ".agent"
        if self.state.exists() and is_link(self.state):
            raise ValueError("native control files must be physically inside the workspace shadow")
        lifetime.enter_context(file_lock(self.state / "runtime.lock"))
        self.ledger = OperationLedger(self.state)
        self.twin = DigitalTwin(self.state / "ui_revision")
        self.session_id = self.desktop = self.pipe = None
        self.pid = None

    def start(self):
        if self.desktop is not None and self.desktop.poll(self.pid) is None:
            return
        self.stop()
        with ExitStack() as cleanup:
            desktop = cleanup.enter_context(PrivateDesktop())
            pid = desktop.launch(self.binary / "VisualMine.exe", cwd=self.binary,
                                 env=runtime_environment(self.shadow, self.shadow.parent / "py27"))
            pipe = NativePipeClient(pid)
            try:
                reply = pipe.call(Action.INSPECT)
            except OSError as exc:
                windows = [w["title"] for w in desktop.windows(pid) if w["visible"] and w["title"]]
                raise OSError(f"bridge startup failed (process exit {desktop.poll(pid)}, windows {windows})") from exc
            if reply.status != Status.OK:
                raise OSError(f"bridge startup returned {reply.status.name}")
            self.desktop, self.pipe, self.pid = desktop, pipe, pid
            self.session_id = uuid4().hex
            cleanup.pop_all()

    def stop(self):
        if self.desktop is not None:
            self.desktop.close()
            self.desktop = self.pipe = self.pid = self.session_id = None

    def observe(self):
        pending = self.ledger.pending()
        if pending is not None and (self.desktop is None or self.desktop.poll(self.pid) is not None):
            raise WriteConflict("retired native session requires outcome reconciliation")
        self.start()
        return self.twin.update(self.session_id, self.pipe.call(Action.INSPECT))


class NativeProcessPool:
    def __init__(self, shadows, *, probe=None):
        self._roots = {}
        cache = PROJECT / ".shadow-runtime"
        for name, given in shadows.items():
            path = Path(given)
            root = path.resolve(strict=True)
            if (not _WORKSPACE_ID.fullmatch(name) or root.parent != cache or "-runtime-" not in root.name or
                    is_link(path) or root in self._roots.values()):
                raise ValueError("each workspace requires a different physical prepared shadow")
            required = ("bin", "bin/nt_x64", "common", "common/config", "work", "bin/nt_x64/VisualMine.exe",
                        "bin/nt_x64/Module_99_AgentBridge.dll")
            if any(is_link(root / path) for path in required):
                raise ValueError("shadow runtime includes a reparse point")
            self._roots[name] = root
        self.probe = None if probe is None else Path(probe).resolve(strict=True)
        if self.probe is not None and (not self.probe.is_relative_to(PROJECT) or
                                       self.probe.name != "DmineUiaProbe.exe" or is_link(Path(probe))):
            raise ValueError("expected the workspace UIA probe executable")
        self.lock = RLock()
        self._leases = ExitStack()
        self._slots = {}
        self._closed = False

    def _slot(self, workspace):
        if self._closed:
            raise RuntimeError("native process pool is closed")
        if workspace not in self._slots:
            with ExitStack() as lease:
                slot = _WorkspaceSlot(self._roots[workspace], lease)
                self._leases.enter_context(lease.pop_all())
                self._leases.callback(slot.stop)
            self._slots[workspace] = slot
        return self._slots[workspace]

    def executor(self, workspace):
        if workspace not in self._roots:
            raise KeyError(workspace)
        return NativePipeExecutor(self, workspace)

    def close(self):
        with self.lock:
            self._closed = True
            self._leases.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class NativePipeExecutor:
    route = Route.L1

    def __init__(self, pool, workspace):
        self.pool = pool
        self.workspace = workspace

    @staticmethod
    def _result(slot, row):
        state = row["state"]
        result = {"operation_id": row["operation_id"], "state": state}
        if state == "COMMITTED":
            return result | json.loads(slot.ledger.native_receipt(row["operation_id"]))
        return result | {"blocked": True, "code": "RECONCILE_REQUIRED" if state != "ABORTED" else "ABORTED"}

    def _run(self, slot, request, action):
        operation_id = f"{request.operation_id}/{request.node_id}"
        prefix = hashlib.sha256(operation_id.encode()).hexdigest()[:40]
        file = None
        leaf = ""
        identity = None
        expected_inputs = {"ui_tree_revision"}
        if action == Action.OPEN:
            expected_inputs.add("file_ref")
        if set(request.inputs) != expected_inputs:
            raise ValueError("incorrect native action inputs")
        if action == Action.OPEN:
            file = request.inputs["file_ref"]
            if not isinstance(file, Path) or file.suffix.lower() not in _OPEN_SUFFIXES or is_link(file):
                raise ValueError("OpenFile requires a physical 3DM, 3DS or DXF asset")
            leaf = prefix + file.suffix.lower()
            identity = sha256(file)
        elif action in _ARTIFACT_SUFFIX:
            leaf = prefix + _ARTIFACT_SUFFIX[action]
        payload = _json({"action": int(action), "file": leaf, "input_sha256": identity,
                         "asset_generation": request.expected_generation,
                         "ui_tree_revision": request.inputs["ui_tree_revision"]})
        try:
            old = slot.ledger.status(operation_id)
        except KeyError:
            pass
        else:
            row, _ = slot.ledger.reserve(operation_id, old["expected"], payload)
            return self._result(slot, row)

        pending = slot.ledger.pending()
        if pending is not None:
            return self._result(slot, pending)
        state = slot.observe()
        try:
            native_revision = slot.twin.consume(request.inputs["ui_tree_revision"])
        except UiConflict as exc:
            return {"blocked": True, "code": exc.code, "ui_state": exc.state}
        row, inserted = slot.ledger.reserve(operation_id, slot.ledger.publisher.current().generation, payload)
        if not inserted:
            return self._result(slot, row)
        try:
            if file is not None:
                target = slot.work / leaf
                with NamedTemporaryFile(dir=slot.work, delete=False) as stream:
                    temporary = Path(stream.name)
                    try:
                        with file.open("rb") as source:
                            shutil.copyfileobj(source, stream)
                        stream.close()
                        if sha256(temporary) != identity:
                            raise WriteConflict("input file changed while staging")
                        temporary.rename(target)
                    finally:
                        temporary.unlink(missing_ok=True)
            reply = slot.pipe.call(action, native_revision, leaf)
            state = slot.twin.update(slot.session_id, reply)
            if reply.status != Status.OK:
                if reply.status in {Status.MODAL_INTERCEPTED, Status.OUTCOME_UNKNOWN, Status.FAILED}:
                    slot.ledger.mark_unknown(operation_id)
                else:
                    slot.ledger.reconcile(operation_id)
                return {"blocked": True, "code": reply.status.name, "ui_state": state,
                        "operation_id": operation_id, "state": slot.ledger.status(operation_id)["state"]}
            result = {"ui_state": state}
            if action in _READ_ARTIFACT:
                result["artifact"] = _READ_ARTIFACT[action](slot.work / leaf)
                if result["artifact"] is None:
                    raise OSError("bridge acknowledged a missing artifact")
            slot.ledger.record_native_receipt(operation_id, _json(result))
            slot.ledger.publish_native(operation_id)
            return self._result(slot, slot.ledger.status(operation_id))
        except (OSError, ValueError, WriteConflict):
            slot.ledger.mark_unknown(operation_id)
            slot.stop()
            return {"blocked": True, "code": "OUTCOME_UNKNOWN", "operation_id": operation_id,
                    "state": "OUTCOME_UNKNOWN", "ui_state": state}

    def execute(self, request: Dispatch):
        if request.route != self.route:
            raise PermissionError("native executor received a different route")
        with self.pool.lock:
            slot = self.pool._slot(self.workspace)
            if request.operation == "bridge.inspect@1" and not request.inputs:
                try:
                    return {"ui_state": slot.observe()}
                except WriteConflict:
                    return self._result(slot, slot.ledger.pending())
            if request.operation == "bridge.observe_outcome@1" and set(request.inputs) == {"dispatch_id"}:
                return self.observe_outcome(request.inputs["dispatch_id"])
            try:
                action = _NATIVE_ACTIONS[request.operation]
            except KeyError as exc:
                raise ValueError("unregistered native operation") from exc
            return self._run(slot, request, action)

    def observe_outcome(self, operation_id):
        with self.pool.lock:
            slot = self.pool._slot(self.workspace)
            row = slot.ledger.status(operation_id)
            if row["state"] in {"DISPATCHING", "OUTCOME_UNKNOWN"}:
                slot.ledger.mark_unknown(operation_id)
                slot.stop()
                evidence = slot.ledger.native_receipt(operation_id)
                if evidence is None:
                    payload = json.loads(slot.ledger.store.get(row["digest"]))
                    if payload["action"] in _READ_ARTIFACT:
                        artifact = _READ_ARTIFACT[payload["action"]](slot.work / payload["file"])
                        if artifact is not None:
                            evidence = _json({"artifact": artifact})
                            slot.ledger.record_native_receipt(operation_id, evidence)
                if evidence is None:
                    slot.ledger.reconcile(operation_id)
                else:
                    slot.ledger.publish_native(operation_id)
                row = slot.ledger.status(operation_id)
            return self._result(slot, row)

    def fence_session(self, session_id):
        with self.pool.lock:
            slot = self.pool._slot(self.workspace)
            if not session_id or session_id != slot.session_id:
                raise ValueError("session does not belong to this native executor")
            slot.stop()

    def invalidate_connection(self):
        with self.pool.lock:
            self.pool._slot(self.workspace).stop()

    def compensate_session(self, session_id):
        """Fence an owned desktop without rewriting its durable operation history."""
        with self.pool.lock:
            slot = self.pool._slot(self.workspace)
            if slot.session_id != session_id:
                return "SESSION_ALREADY_RETIRED"
            slot.stop()
            return "SESSION_RETIRED"


class UiaExecutor:
    route = Route.L3

    def __init__(self, native):
        self.native = native
        self.workspace = native.workspace
        if native.pool.probe is None:
            raise ValueError("UIA executor requires the workspace probe")

    def invalidate_connection(self):
        self.native.invalidate_connection()

    def execute(self, request: Dispatch):
        if request.route != self.route or request.operation != "uia.snapshot@1" or request.inputs:
            raise ValueError("unregistered UIA operation")
        pool = self.native.pool
        with pool.lock:
            slot = pool._slot(self.native.workspace)
            before = slot.observe()
            output = slot.work / f"uia-{uuid4().hex}.json"
            desktop = slot.desktop
            name = desktop.name.rsplit("\\", 1)[-1]
            process = desktop.launch(pool.probe, (slot.pid, name, output), cwd=slot.work,
                                     env=runtime_environment(slot.shadow))
            try:
                deadline = monotonic() + 15
                exit_code = desktop.poll(process)
                while exit_code is None and monotonic() < deadline:
                    sleep(.05)
                    exit_code = desktop.poll(process)
                if exit_code != 0:
                    raise OSError(f"private UIA probe did not complete: {exit_code}")
                tree = json.loads(output.read_bytes())
            finally:
                desktop.stop(process)
                output.unlink(missing_ok=True)
            if (tree["schema"], tree["processId"], tree["desktop"]) != ("dmine-uia/v1", slot.pid, name):
                raise ValueError("UIA probe returned a different desktop or process identity")
            after = slot.pipe.call(Action.INSPECT)
            if after.revision != before["native_revision"]:
                state = slot.twin.update(slot.session_id, after)
                return {"blocked": True, "code": "MODAL_INTERCEPTED" if after.modal else "STALE_UI_REVISION",
                        "ui_state": state}
            return {"ui_state": slot.twin.update(slot.session_id, after, rows=tree["rows"]), "tree": tree}
