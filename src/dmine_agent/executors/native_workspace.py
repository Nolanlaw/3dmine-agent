"""Isolated VisualMine sessions, native dispatch receipts and UIA observation."""

from contextlib import ExitStack
import hashlib
import json
from math import isfinite
from pathlib import Path
import re
import shutil
from struct import pack, unpack_from
from tempfile import NamedTemporaryFile
from threading import RLock
from time import monotonic, sleep
from uuid import uuid4

from ..baseline import LEGACY_SHADOW_CACHE, PROJECT, PY27_HOME, SHADOW_CACHE, is_link, sha256
from ..camel_ir import BLASTING_CAD, MODELING_INPUTS, valid_ui_action
from ..command_registry import CommandRegistry, ENGINEERING_SIGNOFF, RESTRICTED
from ..digital_twin import DigitalTwin, UiConflict
from ..ledger import OperationLedger, WriteConflict, file_lock
from .native_pipe_client import Action, NativePipeClient, Status
from .ports import Dispatch, Route
from .private_desktop import PrivateDesktop, runtime_environment

_NATIVE_ACTIONS = {
    "bridge.open@1": Action.OPEN, "bridge.zoom_back@1": Action.ZOOM_BACK,
    "bridge.fit_world@1": Action.FIT_WORLD, "bridge.capture@1": Action.CAPTURE,
    "bridge.solid_geometry@1": Action.SOLID_GEOMETRY,
    "bridge.command@1": Action.RUN_COMMAND, "bridge.export@1": Action.SAVE_ACTIVE,
    "bridge.inventory@1": Action.INVENTORY,
    "bridge.block_reserves@1": Action.DIRECT_RESERVES,
    "native.blasting_cad@1": Action.RUN_DRAFT_COMMAND,
}
_ARTIFACT_SUFFIX = {Action.CAPTURE: ".bmp", Action.SOLID_GEOMETRY: ".json", Action.INVENTORY: ".json",
                    Action.DIRECT_RESERVES: ".json"}
_WORKSPACE_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,95}")
_OPEN_SUFFIXES = {".3dm", ".3ds", ".dxf", ".blk"}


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


def _inventory_receipt(path):
    if not path.is_file() or is_link(path):
        return None
    report = json.loads(path.read_bytes())
    if report["schema"] != "dmine-active-entities/v1" or not isinstance(report["entities"], list):
        raise ValueError("invalid active entity inventory")
    return {"path": str(path), "sha256": sha256(path), **report}


def _export_receipt(path):
    metadata = path.with_name(path.name + ".json")
    if not path.is_file() or is_link(path) or not metadata.is_file() or is_link(metadata):
        return None
    report = json.loads(metadata.read_bytes())
    if report["schema"] != "dmine-active-export/v1" or report["bytes"] != path.stat().st_size or not report["bytes"]:
        raise ValueError("native export readback differs from its receipt")
    return {"path": str(path), "format": path.suffix[1:], "sha256": sha256(path), **report}


def _reserve_receipt(path):
    if not path.is_file() or is_link(path):
        return None
    report = json.loads(path.read_bytes())
    if report["schema"] != "dmine-reserves/v1" or not all(
            isfinite(report[key]) and report[key] >= 0
            for key in ("volume_m3", "ore_tonnes", "other_tonnes", "grade_percent", "metal_tonnes")):
        raise ValueError("invalid native reserves report")
    return {"path": str(path), "sha256": sha256(path), **report}


def _reserve_payload(inputs):
    from ..headless.mesh_firewall import audit_mesh

    mesh = inputs["solid_ref"]
    vertices, faces = mesh["vertices"], mesh["faces"]
    if not (4 <= len(vertices) <= 100000 and 4 <= len(faces) <= 100000):
        raise ValueError("native reserves mesh exceeds the bridge bounds")
    geometry = audit_mesh(vertices, faces)
    if not geometry["ok"]:
        raise ValueError("native reserves requires a valid closed solid")
    fields = [inputs[key].encode("mbcs") for key in ("density_field", "category_field", "ore_label", "grade_field")]
    if any(not 0 < len(field) < 64 or b"\0" in field for field in fields):
        raise ValueError("native reserve field exceeds the ANSI ABI bound")
    header = pack("<IIIid64s64s64s64s", 0x31535244, len(vertices), len(faces), 0, 2.7, *fields)
    return (header + b"".join(pack("<ddd", *point) for point in vertices)
            + b"".join(pack("<iiii", 3, *face) for face in faces))


_READ_ARTIFACT = {Action.CAPTURE: _capture_receipt, Action.SOLID_GEOMETRY: _geometry_receipt,
                  Action.SAVE_ACTIVE: _export_receipt, Action.INVENTORY: _inventory_receipt,
                  Action.DIRECT_RESERVES: _reserve_receipt}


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
                                 env=runtime_environment(self.shadow, PY27_HOME))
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
        for name, given in shadows.items():
            path = Path(given)
            root = path.resolve(strict=True)
            if (not _WORKSPACE_ID.fullmatch(name) or root.parent not in {LEGACY_SHADOW_CACHE, SHADOW_CACHE}
                    or "-runtime-" not in root.name or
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
        self._commands = None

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
        reserves = None
        expected_inputs = {"ui_tree_revision"}
        extra = {Action.OPEN: {"file_ref"}, Action.RUN_COMMAND: {"command"}, Action.SAVE_ACTIVE: {"filename"},
                 Action.RUN_DRAFT_COMMAND: {"command", "draft_for_human_signoff"}}
        extra[Action.DIRECT_RESERVES] = {"solid_ref", "density_field", "category_field", "ore_label", "grade_field"}
        expected_inputs |= extra.get(action, set())
        optional = {"profile", "modal"} if action in {Action.RUN_COMMAND, Action.RUN_DRAFT_COMMAND} else set()
        if not expected_inputs <= request.inputs.keys() <= expected_inputs | optional:
            raise ValueError("incorrect native action inputs")
        expected_modal = None
        if action == Action.OPEN:
            file = request.inputs["file_ref"]
            if not isinstance(file, Path) or file.suffix.lower() not in _OPEN_SUFFIXES or is_link(file):
                raise ValueError("OpenFile requires a physical 3DM, 3DS, DXF or BLK asset")
            leaf = prefix + file.suffix.lower()
            identity = sha256(file)
        elif action in _ARTIFACT_SUFFIX:
            leaf = prefix + _ARTIFACT_SUFFIX[action]
            if action == Action.DIRECT_RESERVES:
                reserves = _reserve_payload(request.inputs)
                identity = hashlib.sha256(reserves).hexdigest()
        elif action in {Action.RUN_COMMAND, Action.RUN_DRAFT_COMMAND}:
            if self._commands is None:
                self._commands = CommandRegistry()
            key = self._commands.resolve(request.inputs["command"], request.inputs.get("profile"))
            if action == Action.RUN_COMMAND:
                if self._commands.commands[key]:
                    return {"blocked": True, "code": RESTRICTED, "command": key}
            elif not self._commands.commands[key]:
                return {"blocked": True, "code": "NOT_A_BLASTING_DRAFT_COMMAND", "command": key}
            elif request.inputs["draft_for_human_signoff"] is not True:
                # The default interception is byte-for-byte preserved: an explicit
                # blasting draft dispatch still returns the Wave 4 policy refusal
                # unless the caller declared the human sign-off draft flag.
                return {"blocked": True, "code": RESTRICTED, "command": key}
            leaf = key
            expected_modal = request.inputs.get("modal")
        elif action == Action.SAVE_ACTIVE:
            leaf = request.inputs["filename"]
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,48}\.(?:3dm|3ds|blk|dxf)", leaf):
                raise ValueError("unsafe native export filename")
        payload = _json({"action": int(action), "file": leaf, "input_sha256": identity,
                         "asset_generation": request.expected_generation,
                         "ui_tree_revision": request.inputs["ui_tree_revision"]}
                        | ({"expected_modal": expected_modal} if action in {Action.RUN_COMMAND, Action.RUN_DRAFT_COMMAND}
                           else {}))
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
            if reserves is not None:
                with (slot.work / leaf).with_suffix(".res").open("xb") as stream:
                    stream.write(reserves)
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
            if action == Action.RUN_DRAFT_COMMAND and not reply.draft:
                # Fail closed: a bridge that does not confirm the draft bit on
                # its own snapshot has not acknowledged the sign-off gate.
                slot.ledger.mark_unknown(operation_id)
                slot.stop()
                return {"blocked": True, "code": "OUTCOME_UNKNOWN", "operation_id": operation_id,
                        "state": "OUTCOME_UNKNOWN", "ui_state": state}
            confirmed_modal = (action == Action.RUN_COMMAND and expected_modal is not None and
                               reply.status == Status.MODAL_INTERCEPTED and reply.title == expected_modal)
            draft_observed = (action == Action.RUN_DRAFT_COMMAND and
                              reply.status in {Status.OK, Status.MODAL_INTERCEPTED} and
                              (expected_modal is None or
                               (reply.status == Status.MODAL_INTERCEPTED and reply.title == expected_modal)))
            if reply.status != Status.OK and not confirmed_modal and not draft_observed:
                if reply.status in {Status.MODAL_INTERCEPTED, Status.OUTCOME_UNKNOWN, Status.FAILED}:
                    slot.ledger.mark_unknown(operation_id)
                else:
                    slot.ledger.reconcile(operation_id)
                return {"blocked": True, "code": reply.status.name, "ui_state": state,
                        "operation_id": operation_id, "state": slot.ledger.status(operation_id)["state"]}
            result = {"ui_state": state}
            if action == Action.RUN_COMMAND:
                result["command"] = {"key": leaf, "status": reply.status.name}
                if expected_modal is not None and not confirmed_modal:
                    slot.ledger.reconcile(operation_id)
                    return result | {"blocked": True, "code": "EXPECTED_MODAL_MISSING", "operation_id": operation_id,
                                     "state": "ABORTED"}
            elif action == Action.RUN_DRAFT_COMMAND:
                if expected_modal is not None and not draft_observed:
                    slot.ledger.reconcile(operation_id)
                    return result | {"blocked": True, "code": "EXPECTED_MODAL_MISSING", "operation_id": operation_id,
                                     "state": "ABORTED"}
                result["command"] = {"key": leaf, "status": reply.status.name,
                                     "draft_bridge_flag": bool(reply.draft),
                                     "observed_modal": reply.title if reply.modal else None}
                result["engineering_signoff"] = dict(ENGINEERING_SIGNOFF)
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
            if request.operation in MODELING_INPUTS:
                from .modeling import run_workflow

                return run_workflow(request, self.workspace)
            if request.operation in BLASTING_CAD:
                from .blasting_cad import run_workflow

                return run_workflow(request, self.workspace)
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
        self._observation = None

    def invalidate_connection(self):
        self._observation = None
        self.native.invalidate_connection()

    def compensate_session(self, session_id):
        self._observation = None
        return self.native.compensate_session(session_id)

    def _probe(self, slot, action=None):
        pool = self.native.pool
        output = slot.work / f"uia-{uuid4().hex}.json"
        desktop = slot.desktop
        name = desktop.name.rsplit("\\", 1)[-1]
        args = (slot.pid, name, output)
        if action is not None:
            args += ("--act", _json(action).decode())
        process = desktop.launch(pool.probe, args, cwd=slot.work, env=runtime_environment(slot.shadow))
        try:
            deadline = monotonic() + 15
            exit_code = desktop.poll(process)
            while exit_code is None and monotonic() < deadline:
                sleep(.05)
                exit_code = desktop.poll(process)
            if exit_code != 0:
                raise OSError(f"private UIA probe did not complete: {exit_code}")
            data = json.loads(output.read_bytes())
        finally:
            desktop.stop(process)
            output.unlink(missing_ok=True)
        schema = "dmine-uia/v1" if action is None else "dmine-uia-action/v1"
        if (data["schema"], data["processId"], data["desktop"]) != (schema, slot.pid, name):
            raise ValueError("UIA probe returned a different desktop or process identity")
        return data

    def _observe(self, slot):
        before = slot.observe()
        tree = self._probe(slot)
        after = slot.pipe.call(Action.INSPECT)
        modal_visible = {"hwnd": after.window, "title": after.title} in tree["modals"]
        if after.revision != before["native_revision"] or bool(tree["modals"]) != after.modal or (
                after.modal and not modal_visible):
            self._observation = None
            state = slot.twin.update(slot.session_id, after)
            return {"blocked": True, "code": "MODAL_INTERCEPTED" if after.modal else "STALE_UI_REVISION",
                    "ui_state": state}
        state = slot.twin.update(slot.session_id, after, rows=tree["rows"])
        self._observation = (state, tree)
        return {"ui_state": state, "tree": tree}

    def _act(self, slot, request):
        action = request.inputs["action"]
        if not valid_ui_action(action):
            raise ValueError("invalid UI action")
        action_id = f"{request.operation_id}/{request.node_id}"
        revision = request.inputs["ui_tree_revision"]
        parameters = request.inputs.get("parameter_ref")
        parameter_hash = None
        if parameters is not None:
            if (not isinstance(parameters, Path) or parameters.suffix.lower() != ".opt" or is_link(parameters)
                    or action["verb"] not in {"set_text", "set_value"} or action.get("text") != ""):
                raise ValueError("a registered OPT file can only populate an empty text control")
            parameter_hash = sha256(parameters)
        payload = _json({"action": "ui.act@1", "input": action, "ui_tree_revision": revision,
                         "asset_generation": request.expected_generation, "parameter_sha256": parameter_hash})
        try:
            old = slot.ledger.status(action_id)
        except KeyError:
            pass
        else:
            row, _ = slot.ledger.reserve(action_id, old["expected"], payload)
            return self.native._result(slot, row)
        pending = slot.ledger.pending()
        if pending is not None:
            return self.native._result(slot, pending)

        state = slot.observe()
        observed, tree = self._observation or ({}, {})
        if state != observed or revision != observed.get("ui_tree_revision"):
            return {"blocked": True, "code": "STALE_UI_REVISION", "ui_state": state}
        modals = tree["modals"]
        modal = state["window"] if state["modal_title"] is not None else None
        if ((modal is None and modals) or
                (modal is not None and {"hwnd": modal, "title": state["modal_title"]} not in modals) or
                action.get("modal") != state["modal_title"]):
            return {"blocked": True, "code": "MODAL_INTERCEPTED", "ui_state": state}
        matches = [row for row in tree["rows"] if all(row[key] == value for key, value in action["selector"].items())]
        if len(matches) != 1:
            return {"blocked": True, "code": "TARGET_AMBIGUOUS" if matches else "TARGET_MISSING", "ui_state": state}
        target = matches[0]
        if modal is not None and target["root"] != modal:
            return {"blocked": True, "code": "MODAL_INTERCEPTED", "ui_state": state}
        expected = action.get("expected", "target")
        if expected == "closed" and modal is None:
            raise ValueError("closed postcondition requires an observed modal")
        try:
            slot.twin.consume(revision, modal_window=modal, require_tree=True)
        except UiConflict as exc:
            return {"blocked": True, "code": exc.code, "ui_state": exc.state}
        self._observation = None
        _, inserted = slot.ledger.reserve(action_id, slot.ledger.publisher.current().generation, payload)
        if not inserted:
            return self.native._result(slot, slot.ledger.status(action_id))
        wire = {key: target[key] for key in ("source", "hwnd", "root", "path", "windowClass", "role", "name")}
        wire.update(revision=revision, modal=modal or 0, modalTitle=state["modal_title"], modals=modals, verb=action["verb"],
                    text=action.get("text"), index=action.get("index", 0), key=action.get("key"),
                    expected=expected, nextModal=action.get("next_modal"))
        try:
            if parameters is not None:
                target = slot.work / (hashlib.sha256(action_id.encode()).hexdigest()[:40] + ".opt")
                with target.open("xb") as destination, parameters.open("rb") as source:
                    shutil.copyfileobj(source, destination)
                if sha256(target) != parameter_hash:
                    raise WriteConflict("parameter file changed during staging")
                wire["text"] = str(target)
            receipt = self._probe(slot, wire)["action"]
            after = slot.pipe.call(Action.INSPECT)
            after_state = slot.twin.update(slot.session_id, after, force_revision=True)
            if receipt["consumedRevision"] != revision:
                raise ValueError("wrong revision in UI action readback")
            previous_modals = {item["hwnd"]: item["title"] for item in modals}
            current_modals = {item["hwnd"]: item["title"] for item in receipt["modals"]}
            transitions = len(previous_modals.keys() ^ current_modals.keys())
            code = receipt["status"]
            modal_identity_ok = (all(previous_modals[hwnd] == current_modals[hwnd]
                                     for hwnd in previous_modals.keys() & current_modals.keys()) and
                                 (after.window in current_modals if after.modal else not current_modals))
            if (after.revision != state["native_revision"] + transitions or not modal_identity_ok) and code == "OK":
                code = "MODAL_INTERCEPTED"
            if (expected == "closed" and modal in current_modals or
                    expected == "modal" and after.title != action["next_modal"]):
                if code == "OK":
                    code = "POSTCONDITION_FAILED"
            result = {"ui_state": after_state, "action": receipt | {"status": code}}
            if code != "OK":
                if code == "OUTCOME_UNKNOWN":
                    raise OSError("UI control outcome unknown")
                slot.ledger.reconcile(action_id)
                return result | {"blocked": True, "code": code, "operation_id": action_id, "state": "ABORTED"}
            slot.ledger.record_native_receipt(action_id, _json(result))
            slot.ledger.publish_native(action_id)
            return self.native._result(slot, slot.ledger.status(action_id))
        except (OSError, ValueError, WriteConflict, KeyError):
            slot.ledger.mark_unknown(action_id)
            slot.stop()
            return {"blocked": True, "code": "OUTCOME_UNKNOWN", "operation_id": action_id,
                    "state": "OUTCOME_UNKNOWN", "ui_state": state}

    def execute(self, request: Dispatch):
        if request.route != self.route:
            raise PermissionError("UI executor received a different route")
        pool = self.native.pool
        with pool.lock:
            slot = pool._slot(self.workspace)
            if request.operation in {"uia.snapshot@1", "ui.observe@1"} and not request.inputs:
                return self._observe(slot)
            if (request.operation == "ui.act@1" and
                    {"ui_tree_revision", "action"} <= request.inputs.keys() <= {"ui_tree_revision", "action", "parameter_ref"}):
                return self._act(slot, request)
            raise ValueError("unregistered UIA operation")
