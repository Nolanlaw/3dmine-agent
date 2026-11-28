"""Run 3DMineBench against local services, native copies and modeling evidence."""

from contextlib import ExitStack, closing
import ctypes as C
from ctypes import wintypes as W
from functools import cached_property
import json
from math import dist
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from uuid import uuid4

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))
sys.path.insert(0, str(PROJECT / "scripts"))

from dmine_agent import __version__
from dmine_agent.baseline import load_baseline, sha256
from dmine_agent.camel_ir import CapabilityAuthority
from dmine_agent.cas import atomic_write
from dmine_agent.command_registry import CommandRegistry
from dmine_agent.digital_twin import EntitySnapshot, semantic_diff
from dmine_agent.executors.native_pipe_client import Action, NativePipeClient, Status
from dmine_agent.executors.native_workspace import NativeProcessPool, UiaExecutor
from dmine_agent.executors.py27_sandbox import Py27Sandbox, Py27SandboxError
from dmine_agent.headless.blk_parser import audit_native
from dmine_agent.headless.crs_guard import SpatialReference, check_point
from dmine_agent.headless.mesh_firewall import audit_mesh
from dmine_agent.headless.topic_audit import audit_block_volume
from dmine_agent.interchange import consume_bundle, export_bundle, facets_for, from_native_solids, json_bytes
from dmine_agent.ledger import OperationLedger, WriteConflict
from dmine_agent.observability import CircuitBreaker, CircuitOpen, CircuitState, SPAN_NAMES
from dmine_agent.protocol_fsm import verify
from dmine_agent.qa.data_plane import check_data_boundary
from dmine_agent.qa.metamorphic_suite import FACES, RELATIONS, box
from dmine_agent.qa.qualification import (
    BLASTING_REPORT, BRIDGE, CASE_COUNT, MODELING_REPORT, PROBE, REPORT, VISUAL_EVIDENCE,
    blasting_acceptance, environment, model_acceptance, seal, statistics, suites, utc_now,
)
from dmine_agent.qa.visual_diff import compare_visuals, export_viewport
from dmine_agent.sdk import DEFAULT_DIRECTORY, MineClient, Workspace
from dmine_agent.shadow_launcher import prepare_shadow
from dmine_agent.surfaces import ToolService, list_bytes
from dmine_doctor import DEMO, SAMPLE_NAMES, audit_samples
from run_wave4_topics import DESTINATION as TOPIC_FIXTURES, pit, prepare_topics, schedule


def require(predicate, reason):
    if not predicate:
        raise ValueError(reason)


def reject(action, exceptions):
    try:
        action()
    except exceptions as exc:
        return {"rejected": type(exc).__name__}
    raise ValueError("invalid input was accepted")


class Bench:
    def __init__(self, stack, folder):
        self.stack, self.folder = stack, folder
        self.workspace = Workspace.demo()
        self.report_artifacts = {}
        self.topic_artifacts = {}
        self.performance = {}
        self.modal_revision = None
        self.initial_desktop = None
        self.native_pids = set()
        self.geometry_opened = False
        self.case_sources = list(DEFAULT_DIRECTORY / name for name in SAMPLE_NAMES)
        self.case_sources.extend(TOPIC_FIXTURES / name for name in ("pit-blocks.blk", "ug-schedule.3ds"))

    @cached_property
    def topic_shadow(self):
        return prepare_topics()

    @cached_property
    def baseline(self):
        return load_baseline()

    @cached_property
    def samples(self):
        result = audit_samples(DEFAULT_DIRECTORY, PROJECT / "data/dmine-baseline-2017.5.json")
        require(result["ok"], "sample hashes or MDB audit differ")
        return result

    @cached_property
    def shadow(self):
        mirror = Path(prepare_shadow()["path"])
        return Path(prepare_shadow(binary_mirror=mirror, instance=f"wave3-bench-{sha256(BRIDGE)[:12]}",
                                   bridge=BRIDGE, enable_py27=True, graphics_device=0)["path"])

    @cached_property
    def native(self):
        self.pool = self.stack.enter_context(NativeProcessPool({"bench": self.shadow}, probe=PROBE))
        executor = self.pool.executor("bench")
        workspace = Workspace(DEFAULT_DIRECTORY, name="bench", executors=(
            executor, self.py27, UiaExecutor(executor)))
        self.drawing = workspace.register(SAMPLE_NAMES[2], "drawing")
        self.secondary_drawing = workspace.register(SAMPLE_NAMES[3], "drawing")
        require(sha256(workspace.path_for(self.drawing, "drawing")) == self.baseline[f"{DEMO}/{SAMPLE_NAMES[2]}"][2],
                "3DM native sample copy differs from installation manifest")
        return MineClient(workspace)

    @cached_property
    def py27(self):
        return Py27Sandbox(self.shadow)

    @property
    def slot(self):
        _ = self.native
        return self.pool._slot("bench")

    def run_native(self, operation, inputs=None):
        client = self.native
        plan = client.plan("Bench-" + uuid4().hex).add("one", operation, inputs=inputs)
        result = client.run(plan)["outputs"]["one"]
        if self.slot.pid:
            self.native_pids.add(self.slot.pid)
        return result

    def observe(self):
        return self.run_native("bridge.inspect@1")["ui_state"]

    @cached_property
    def geometry(self):
        state = self.observe()
        slot = self.slot
        self.initial_desktop = slot.desktop.input_desktop_name()
        require(slot.desktop.name != self.initial_desktop, "private desktop is active input desktop")
        if not self.geometry_opened:
            opened = self.run_native("bridge.open@1", {"ui_tree_revision": state["ui_tree_revision"], "file_ref": self.drawing})
            require(opened.get("state") == "COMMITTED", "native drawing open failed")
            state = opened["ui_state"]
        output = self.run_native("bridge.solid_geometry@1", {"ui_tree_revision": state["ui_tree_revision"]})
        artifact = Path(output["artifact"]["path"])
        require(output["state"] == "COMMITTED" and sha256(artifact) == output["artifact"]["sha256"],
                "native solids receipt not committed")
        raw = json.loads(artifact.read_bytes())
        compared = []
        for solid in raw["solids"]:
            local = audit_mesh(solid["vertices"], solid["faces"])
            native = solid["native_volume_m3"]
            compared.append({"native_m3": native, "l0_m3": local["signed_volume"], "watertight": local["watertight"],
                             "ok": local["ok"], "relative_residual": abs(native - local["signed_volume"]) / native})
        self.performance.update(solid_count=len(compared),
                                max_volume_relative_residual=max(s["relative_residual"] for s in compared))
        return raw, compared

    @cached_property
    def tree(self):
        result = self.run_native("uia.snapshot@1")
        require(not result.get("blocked"), "private desktop UIA probe blocked")
        rows = result["tree"]["rows"]
        return {"sources": sorted({row["source"] for row in rows}), "rows": len(rows),
                "toolbar": any("BCGPToolBar" in row["windowClass"] for row in rows),
                "state": result["ui_state"]}

    @cached_property
    def visuals(self):
        raw, compared = self.geometry
        document = from_native_solids(raw, SpatialReference(4549), source_sha256=sha256(self.case_sources[2]))
        entities = []
        for feature in document["features"]:
            xyz = list(zip(*feature["coordinates"]))
            bbox = tuple(map(min, xyz)) + tuple(map(max, xyz))
            entities.append(EntitySnapshot(feature["id"], "solid", feature["geology"]["native_volume_m3"], bbox_m=bbox))
        current = self.observe()
        twin = self.slot.twin
        before = twin.snapshot(self.slot.ledger.publisher.current().generation, entities)
        def capture(name, observation):
            frame = self.run_native("bridge.capture@1", {"ui_tree_revision": observation["ui_tree_revision"]})
            path = self.folder / f"{name}.png"
            export_viewport(frame["artifact"]["path"], path)
            self.report_artifacts[name] = {"path": path.relative_to(PROJECT).as_posix(), "sha256": sha256(path)}
            return frame["ui_state"]

        current = capture("before", current)
        current = self.run_native("bridge.fit_world@1", {"ui_tree_revision": current["ui_tree_revision"]})["ui_state"]
        after = twin.snapshot(self.slot.ledger.publisher.current().generation, entities)
        opened = self.run_native("bridge.open@1", {"file_ref": self.secondary_drawing,
                                                   "ui_tree_revision": current["ui_tree_revision"]})
        require(opened.get("state") == "COMMITTED", "native string drawing open failed")
        capture("after", opened["ui_state"])
        path = self.folder / "heatmap.png"
        visualization = compare_visuals(self.folder / "before.png", self.folder / "after.png", path)
        self.report_artifacts["heatmap"] = {"path": path.relative_to(PROJECT).as_posix(), "sha256": sha256(path)}
        return visualization, semantic_diff(before, after)

    @cached_property
    def blocks(self):
        _ = self.geometry
        stem = "bench-block-" + uuid4().hex[:14]
        slot = self.slot
        for source in self.case_sources[1:3][::-1]:
            target = slot.work / (stem + source.suffix)
            atomic_write(target, source.read_bytes())
            require(sha256(target) == self.baseline[f"{DEMO}/{source.name}"][2], "native block fixture differs")
            reply = slot.pipe.call(Action.OPEN, slot.pipe.call(Action.INSPECT).revision, target.name)
            require(reply.status == Status.OK, "native block fixture could not be opened")
        path = slot.work / (stem + ".json")
        require(slot.pipe.call(Action.BLOCK_REPORT, slot.pipe.call(Action.INSPECT).revision, path.name).status ==
                Status.OK, "native block report failed")
        raw = json.loads(path.read_bytes())
        require(raw["constraint_accepted"], "block report rejected orebody constraint")
        result = audit_block_volume(raw)
        self.performance["block_residual"] = max(row["relative_residual"] for row in result.values())
        return result

    @cached_property
    def protocol(self):
        return verify()

    def profile(self, case):
        profile = case["profile"]
        count, size = len(ToolService(self.workspace, profile).describe()), list_bytes(profile)
        require(count == case["count"] and (profile != "hybrid" or size < 22000), "MCP tool surface differs")
        return {"count": count, "bytes": size}

    def ledger(self, case):
        with TemporaryDirectory(prefix=case["id"] + "-", dir=self.folder) as folder:
            ledger = OperationLedger(Path(folder))
            data = b"benchmark receipt"
            ledger.begin("first", 0, data)
            mode = case["mode"]
            if mode == "conflict":
                return reject(lambda: ledger.begin("second", 0, data), (WriteConflict,))
            if mode == "wal":
                with closing(sqlite3.connect(ledger.path)) as db:
                    actual, = db.execute("PRAGMA journal_mode").fetchone()
                require(actual == "wal", "operation ledger is not WAL")
                return actual
            if mode == "abort":
                return ledger.reconcile("first")["state"]
            require(ledger.apply("first").generation == 1, "generation did not advance")
            if mode == "stale":
                return reject(lambda: ledger.begin("second", 0, data), (WriteConflict,))
            return ledger.status("first")["state"]

    def capability(self, case):
        clock = [0]
        authority = CapabilityAuthority(["native.header@1"], clock=lambda: clock[0])
        token = authority.issue("bench", 1, ["native.header@1"], ttl=5).token
        mode = case["mode"]
        if mode == "expired":
            clock[0] = 5
        if mode == "valid":
            return sorted(authority.verify(token, "bench", 1).scopes)
        if mode == "forged":
            token += "x"
        return reject(lambda: authority.verify(token, "other" if mode == "workspace" else "bench",
                                                2 if mode == "generation" else 1), (PermissionError,))

    def trace(self, _):
        ref = next(a["ref"] for a in self.workspace.assets() if a["kind"] == "native")
        client = MineClient(self.workspace)
        plan = client.plan("Trace").add("one", "native.header@1", inputs={"file_ref": ref})
        parent = "00-" + "1" * 32 + "-" + "2" * 16 + "-01"
        require(client.run(plan, traceparent=parent)["status"] == "completed", "trace plan failed")
        spans = self.workspace.traces.export()["resourceSpans"][0]["scopeSpans"][0]["spans"]
        actual = [row for row in spans if row["traceId"] == "1" * 32]
        require([row["name"] for row in actual] == list(SPAN_NAMES) and actual[0]["parentSpanId"] == "2" * 16,
                "trace context or phases differ")
        atomic_write(self.folder / "trace.otlp.json", json_bytes(self.workspace.traces.export()))
        return [row["name"] for row in actual]

    def catalog(self, case):
        rows = self.workspace.catalog.search(case["query"], 5, case.get("kind"))
        keys = [row["key"] for row in rows]
        require(set(case["expected_keys"]) <= set(keys), "catalog result omitted expected identifiers")
        return keys

    def numeric_box(self, case):
        x, y, z = case["size"]
        report = audit_mesh(box((510000, 3000000, 0), (510000 + x, 3000000 + y, z)), FACES)
        require(report["ok"] and abs(report["signed_volume"] - case["volume"]) < 1e-8, "box volume differs")
        return report["signed_volume"]

    def exchange(self, case):
        reference = SpatialReference(case.get("epsg", 4549))
        square = box((reference.easting_prefix * 1_000_000 + 500001, 3000000, -1),
                     (reference.easting_prefix * 1_000_000 + 500003, 3000003, 3)).tolist()
        facets = facets_for(reference, source_sha256="9" * 64, assay_units={
            "Cu": {"role": "grade", "unit": "percent", "source": "bench sample"}})
        extra = {"assays": {"Cu": 1.35}, "geology": {"lithology": "矽卡岩"}, "semantic": "orebody"}
        document = {"schema": "geo-icd/v2", "facets": facets, "blocks": [], "drillholes": {}, "features": [
            extra | {"id": "solid", "kind": "mesh", "coordinates": square, "faces": FACES.tolist()}]}
        files, sidecar, fingerprint = export_bundle(document, case["target"], encoding=case.get("encoding", "utf-8"))
        if case.get("reject") == "crs":
            return reject(lambda: consume_bundle(files, sidecar, expected_sha256=fingerprint,
                                                expected_crs=SpatialReference(4528)), (ValueError,))
        if case.get("reject") == "hash":
            return reject(lambda: consume_bundle(files, sidecar, expected_sha256=None, expected_crs=reference), (ValueError,))
        decoded, receipt = consume_bundle(files, sidecar, expected_sha256=fingerprint, expected_crs=reference)
        points = decoded["features"][0]["coordinates"]
        drift = max(dist(a, b) for a, b in zip(square, points, strict=True))
        require(drift <= 1e-9 and receipt["facets_retained"] == 9, "geo-icd precision or retention differs")
        return {"drift_m": drift, "facets": receipt["facets_retained"], "receipt_sha256": receipt["sha256"]}

    def point(self, case):
        receipt = self.run_native("py27.point3d@1", dict(zip("xyz", case["xyz"], strict=True)))["point"]
        require(receipt["xyz"] == case["xyz"], "native Point3d drift")
        return receipt["xyz"]

    def projection(self, case):
        crs = SpatialReference(case["epsg"])
        result = check_point(case["xyz"], crs)
        require(crs.easting_prefix == case["band"], "projected prefix differs")
        return list(result)

    def chained_lowering(self, _):
        client = self.native
        copied_file = client.workspace.register(SAMPLE_NAMES[3], "native")
        plan = (client.plan("BenchLower-" + uuid4().hex)
                .add("source", "native.header@1", inputs={"file_ref": copied_file})
                .add("inspect", "bridge.inspect@1", depends_on=["source"])
                .add("open", "bridge.open@1", inputs={"file_ref": self.drawing, "ui_tree_revision": "@inspect.ui_state"},
                     depends_on=["inspect"])
                .add("coordinate", "py27.point3d@1", inputs={"x": 1.25, "y": 2.5, "z": -3}, depends_on=["open"])
                .add("probe", "uia.snapshot@1", depends_on=["open", "coordinate"]))
        result = client.run(plan)
        require(result["status"] == "completed" and result["outputs"]["open"]["state"] == "COMMITTED" and
                result["outputs"]["coordinate"]["point"]["xyz"] == [1.25, 2.5, -3] and
                {row["source"] for row in result["outputs"]["probe"]["tree"]["rows"]} == {"UIA", "MSAA"},
                "chained lowering did not exercise each native port")
        self.native_pids.add(self.slot.pid)
        self.geometry_opened = True
        return sorted(set(result["lowering"].values()))

    def modal(self, _):
        current = self.observe()
        modal = self.slot.pipe.call(Action.TEST_MODAL, current["native_revision"])
        require(modal.modal and modal.status == Status.MODAL_INTERCEPTED, "native modal did not intercept")
        self.modal_revision = current["ui_tree_revision"]
        rejected = self.run_native("bridge.zoom_back@1", {"ui_tree_revision": self.modal_revision})
        return rejected["code"]

    def stale(self, _):
        slot = self.slot
        modal = slot.pipe.call(Action.INSPECT)
        require(modal.modal and slot.pipe.call(Action.CLOSE_TEST_MODAL, modal.revision).status == Status.OK,
                "owned modal did not close")
        limit = monotonic() + 5
        while slot.pipe.call(Action.INSPECT).modal and monotonic() < limit:
            sleep(.05)
        return self.run_native("bridge.zoom_back@1", {"ui_tree_revision": self.modal_revision})["code"]

    def saga(self, _):
        client = self.native
        current = self.observe()
        plan = (client.plan("BenchSaga-" + uuid4().hex)
                .add("open", "bridge.open@1", inputs={"ui_tree_revision": current["ui_tree_revision"],
                                                      "file_ref": self.drawing})
                .add("stale", "bridge.fit_world@1", inputs={"ui_tree_revision": current["ui_tree_revision"]},
                     depends_on=["open"]))
        result = client.run(plan)
        require(result["status"] == "blocked" and self.slot.pid is None and
                result["saga"]["compensations"] == [{"node": "open", "state": "SESSION_RETIRED"}],
                "mid-plan failure did not retire the changed session")
        self.retired = current
        return result["saga"]["state"]

    def restart(self, _):
        state = self.observe()
        require(state["session_id"] != self.retired["session_id"] and
                state["ui_tree_revision"] > self.retired["ui_tree_revision"], "native restart reused a revision")
        return True

    def native_chaos(self, _):
        _ = self.observe()
        slot = self.slot
        retired_pid = slot.pid
        clock = [0]
        service = CircuitBreaker(2, 1, clock=lambda: clock[0])
        client = NativePipeClient(retired_pid, timeout=.1)
        slot.stop()
        for _ in range(2):
            reject(lambda: service.call(lambda: client.call(Action.INSPECT)), (TimeoutError, OSError))
        require(service.state == CircuitState.OPEN, "retired pipe failures did not open the circuit")
        reject(lambda: service.call(self.observe), (CircuitOpen,))
        clock[0] = 1
        reject(lambda: service.call(lambda: client.call(Action.INSPECT)), (TimeoutError, OSError))
        require(service.state == CircuitState.OPEN, "failed half-open retry was admitted")
        clock[0] = 2
        service.call(self.observe)
        require(slot.pid != retired_pid and service.state == CircuitState.CLOSED, "fresh native probe failed")
        return {"retired_pid": retired_pid, "fresh_pid": slot.pid, "state": service.state.value}

    def py27_timeout(self, _):
        sandbox = Py27Sandbox(self.shadow, timeout=1e-6)
        outcome = reject(sandbox.probe, (Py27SandboxError,))
        require(self.py27.probe()["python"] == [2, 7, 18], "fresh Python child failed after timeout")
        return outcome

    def uia_recovery(self, _):
        result = self.run_native("uia.snapshot@1")
        rows = result["tree"]["rows"]
        require({row["source"] for row in rows} == {"UIA", "MSAA"}, "fresh session accessibility observations differ")
        return True

    def desktop_isolation(self, _):
        slot = self.slot
        require(self.initial_desktop is not None and slot.desktop.input_desktop_name() == self.initial_desktop
                and slot.desktop.name != self.initial_desktop, "active input desktop changed")
        self.performance["same_input_desktop"] = True
        return True

    def readback(self, case):
        source = case["record"]
        if source == "visual":
            report, delta = self.visuals
            return delta["equal"] if case["field"] == "semantic_equal" else report[case["field"]]
        if source == "solid":
            _, values = self.geometry
            if case["field"] == "valid":
                return all(row["ok"] and row["watertight"] for row in values)
            return len(values) if case["field"] == "count" else max(row["relative_residual"] for row in values)
        if source == "mdb":
            return self.samples["mdb"][case["field"]]
        if source == "block":
            return self.blocks[case["subset"]][case["field"]]
        if source == "tree":
            return self.tree[case["field"]]
        if source == "py27":
            runtime = self.py27.probe()
            return runtime["python"] if case["field"] == "python" else len(runtime[case["field"]])
        return audit_native(self.case_sources[case["file"]])[case["field"]]

    def run_case(self, case):
        if case["check"] == "wave5_modeling":
            receipt = self.modeling["cases"][case["topic"]]["receipt"]
            return {"native_pids": receipt["native_pids"], "l0": receipt["l0"],
                    "artifacts": receipt["artifacts"]}
        if case["check"] == "wave5b_blasting_cad":
            receipt = self.blasting["cases"][case["variant"]]["receipt"]
            return {"native_pids": receipt["native_pids"], "l0": receipt["l0"],
                    "signoff": receipt["engineering_signoff"], "artifacts": receipt["artifacts"]}
        handlers = {
            "fsm": lambda c: self.protocol[c["field"]], "profile": self.profile, "ledger": self.ledger,
            "capability": self.capability, "trace": self.trace, "catalog": self.catalog,
            "mr": lambda c: RELATIONS[c["number"] - 1](), "box": self.numeric_box, "exchange": self.exchange,
            "point": self.point, "projection": self.projection, "readback": self.readback,
            "chained_lowering": self.chained_lowering,
            "data_plane": lambda c: check_data_boundary(self.workspace, c["source"], c["boundary"]),
            "modal": self.modal, "stale": self.stale, "saga": self.saga, "restart": self.restart,
            "native_chaos": self.native_chaos, "py27_timeout": self.py27_timeout, "uia_recovery": self.uia_recovery,
            "desktop_isolation": self.desktop_isolation,
            "wave4": self.wave4, "wave5b_gate": self.wave5b_gate,
        }
        evidence = handlers[case["check"]](case)
        if "equals" in case:
            require(evidence == case["equals"], f"{case['id']} expected {case['equals']!r}, got {evidence!r}")
        if "maximum" in case:
            require(0 <= evidence <= case["maximum"], "value exceeded tolerance")
        if "minimum" in case:
            require(evidence >= case["minimum"], "value fell short of threshold")
        return evidence

    @cached_property
    def modeling(self):
        return model_acceptance()

    @cached_property
    def blasting(self):
        return blasting_acceptance()

    def wave5b_gate(self, case):
        registry = CommandRegistry()
        ledger = json.loads((PROJECT / "data/reachability-ledger.json").read_bytes())
        rows = {row["key"]: row for row in ledger["commands"] if row["kind"] == "command"}
        restricted = {key for key, blocked in registry.commands.items() if blocked}
        gated = {key for key, row in rows.items() if row.get("draft_gate") == "SIGNOFF_DRAFT_GATED"}
        require(len(restricted) == 37 and gated == restricted, "ledger sign-off gate annotation differs")
        entries = [json.loads("[" + line.strip().rstrip(",").strip("{}") + "]") for line in
                   (PROJECT / "native/Module_99_AgentBridge/build/commands.inc").read_text(encoding="ascii").splitlines()
                   if line.strip()]
        frozen = {key for name, key, entry_restricted in entries if entry_restricted}
        require(frozen == restricted, "frozen bridge allowlist differs from the registry")
        state = self.observe()
        slot = self.slot
        raw = slot.pipe.call(Action.RUN_COMMAND, state["native_revision"], "AppServerM10Ext::Setup")
        require(raw.status == Status.POLICY_RESTRICTED_DISCOVERY_ONLY, "default command policy was bypassed")
        draft = slot.pipe.call(Action.RUN_DRAFT_COMMAND, state["native_revision"], "AppServerM8::PitBlastOreShap")
        require(draft.status == Status.POLICY_RESTRICTED_DISCOVERY_ONLY, "draft action admitted a non-blasting command")
        require(slot.pipe.call(Action.INSPECT).revision == state["native_revision"],
                "policy refusals moved the native revision")
        return {"restricted": len(restricted), "gated": len(gated),
                "draft_action_refuses_non_restricted": True, "default_action_refuses_setup": True}

    def wave4(self, case):
        operation = case["operation"]
        if operation == "policy":
            state = self.observe()
            key = "AppServerM18::BlastCharge"
            service = self.run_native("bridge.command@1", {"command": key, "ui_tree_revision": state["ui_tree_revision"]})
            raw = self.slot.pipe.call(Action.RUN_COMMAND, state["native_revision"], key)
            require(raw.status == Status.POLICY_RESTRICTED_DISCOVERY_ONLY and raw.revision == state["native_revision"],
                    "native command policy was bypassed")
            return service["code"]
        if operation in {"vector", "cuboid"}:
            result = self.run_native("py27.exec@1", {"procedure": {"operation": operation, "points": case["points"]}})
            return result["result"][case["field"]]
        if operation == "inventory":
            opened = self.run_native("bridge.open@1", {"file_ref": self.drawing,
                                     "ui_tree_revision": self.observe()["ui_tree_revision"]})
            result = self.run_native("bridge.inventory@1", {"ui_tree_revision": opened["ui_state"]["ui_tree_revision"]})
            return len(result["artifact"]["entities"])
        if operation in {"schedule", "pit"}:
            tag = uuid4().hex[:8]
            raw = self.folder / "topics" / tag
            raw.mkdir(parents=True)
            outcome = {"schedule": schedule, "pit": pit}[operation](self.topic_shadow, raw, tag)
            self.native_pids.add(outcome["pid"])
            if operation == "schedule":
                first, second = outcome["runs"]
                self.native_pids.update(run["reopened"]["pid"] for run in outcome["runs"])
                value = first["plan"]["months"][0]["length_m"] - second["plan"]["months"][0]["length_m"]
            else:
                self.native_pids.add(outcome["reopen_pid"])
                value = outcome["optimum_geometry"]["report_volume_relative_difference"]
            receipt = raw / "result.json"
            atomic_write(receipt, json_bytes(outcome) + b"\n")
            self.topic_artifacts[operation] = {"path": receipt.relative_to(PROJECT).as_posix(),
                                               "sha256": sha256(receipt)}
            return value
        state = self.observe()
        reply = self.slot.pipe.call(Action.TEST_MODAL, state["native_revision"])
        require(reply.status == Status.MODAL_INTERCEPTED, "no test modal to close")
        for _ in range(5):
            observed = self.run_native("ui.observe@1")
            if not observed.get("blocked"):
                break
            sleep(.1)
        candidates = [row for row in observed["tree"]["rows"] if row["source"] == "MSAA" and row["nativeWindow"]
                      and row["windowClass"] == "Button" and row["root"] == reply.window]
        require(len(candidates) == 1, "test modal has no unique confirmation control")
        result = self.run_native("ui.act@1", {"ui_tree_revision": observed["ui_state"]["ui_tree_revision"],
            "action": {"selector": {"source": "MSAA", "hwnd": candidates[0]["hwnd"], "path": "0"},
                       "verb": "click", "modal": reply.title, "expected": "closed"}})
        require(result["state"] == "COMMITTED" and result["ui_state"]["modal_title"] is None,
                "native action did not close its declared modal")
        return result["action"]["backend"]


def running_images():
    class ProcessEntry(C.Structure):
        _fields_ = [("size", W.DWORD), ("usage", W.DWORD), ("pid", W.DWORD), ("heap", C.c_size_t),
                    ("module", W.DWORD), ("threads", W.DWORD), ("parent", W.DWORD),
                    ("base_priority", W.LONG), ("flags", W.DWORD), ("name", W.WCHAR * 260)]

    kernel = C.WinDLL("kernel32", use_last_error=True)
    snapshot = kernel.CreateToolhelp32Snapshot
    snapshot.argtypes, snapshot.restype = [W.DWORD, W.DWORD], W.HANDLE
    close = kernel.CloseHandle
    close.argtypes, close.restype = [W.HANDLE], W.BOOL
    first, following = kernel.Process32FirstW, kernel.Process32NextW
    for function in (first, following):
        function.argtypes, function.restype = [W.HANDLE, C.POINTER(ProcessEntry)], W.BOOL
    handle = snapshot(2, 0)
    if handle == C.c_void_p(-1).value:
        raise C.WinError(C.get_last_error())
    entry = ProcessEntry()
    entry.size = C.sizeof(entry)
    images = set()
    try:
        if not first(handle, C.byref(entry)):
            raise C.WinError(C.get_last_error())
        while True:
            images.add(entry.name.casefold())
            if not following(handle, C.byref(entry)):
                if C.get_last_error() != 18:  # ERROR_NO_MORE_FILES
                    raise C.WinError(C.get_last_error())
                return images
    finally:
        close(handle)


def main():
    began, timestamp = monotonic(), utc_now()
    records = suites()
    folder = VISUAL_EVIDENCE
    folder.mkdir(parents=True, exist_ok=True)
    results = []
    with ExitStack() as stack:
        bench = Bench(stack, folder)
        for track, cases in records.items():
            for case in cases:
                started = monotonic()
                result = {"id": case["id"], "track": track, "surface": case["surface"]}
                try:
                    result.update(ok=True, evidence=bench.run_case(case))
                except Exception as exc:
                    result.update(ok=False, error=f"{type(exc).__name__}: {exc}")
                    print(f"{case['id']} {result['error']}", file=sys.stderr)
                result["seconds"] = monotonic() - started
                results.append(result)
    summary = {track: statistics([r for r in results if r["track"] == track]) for track in records}
    summary["total"] = statistics(results)
    bench.performance["shutdown_verified"] = not running_images() & {"visualmine.exe", "dmineuiaprobe.exe"}
    bench.performance["visualmine_pids"] = sorted(bench.native_pids)
    elapsed = monotonic() - began
    modeling = ({"path": MODELING_REPORT.relative_to(PROJECT).as_posix(),
                 "sha256": sha256(MODELING_REPORT)} if MODELING_REPORT.is_file() else None)
    blasting = ({"path": BLASTING_REPORT.relative_to(PROJECT).as_posix(),
                 "sha256": sha256(BLASTING_REPORT)} if BLASTING_REPORT.is_file() else None)
    report = seal({"schema": "3dmine-bench-report/v1", "version": __version__, "started_utc": timestamp,
                   "environment": environment(samples=bench.case_sources), "seconds": elapsed,
                   "summary": summary, "results": results, "visual_artifacts": bench.report_artifacts,
                   "topic_artifacts": bench.topic_artifacts, "modeling_report": modeling,
                   "blasting_report": blasting,
                   "performance": bench.performance, "sample_paths": [p.relative_to(PROJECT).as_posix()
                                                                     for p in bench.case_sources]})
    atomic_write(REPORT, json_bytes(report) + b"\n")
    print(json.dumps({"status": "completed", "seconds": elapsed, "summary": summary,
                      "environment_sha256": report["environment"]["sha256"], "report_sha256": sha256(REPORT)}))
    return 0 if summary["total"]["passed"] == CASE_COUNT and elapsed <= 180 and bench.performance["shutdown_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
