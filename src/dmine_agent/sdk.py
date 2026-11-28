"""Local Python entry point for registered data and capability-bound plans."""

from collections import OrderedDict
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import re
from threading import RLock
from types import MappingProxyType

from .baseline import PROJECT, is_link, sha256
from .camel_ir import BLASTING_CAD, MODELING_INPUTS, CapabilityAuthority, DataBinding, InputPort, Operation, OUTPUT, compile_plan
from .catalog_fts import Catalog
from .executors.ports import Dispatch, Route
from .executors.py27_sandbox import Py27SandboxError
from .headless.blk_parser import audit_native
from .headless.crs_guard import SpatialReference, check_point
from .headless.mdb_drillhole import audit_mdb
from .headless.mesh_firewall import audit_mesh, repair_winding
from .observability import CircuitBreaker, CircuitOpen, Trace, TraceBuffer, request_traceparent

_UI_REVISION = InputPort("revision", output_kind="ui_state")

OPERATIONS = {
    **{operation: Operation(Route.L1, {"file_ref": InputPort("drawing", data=True)},
                            {"receipt": "native_modeling_receipt"}) for operation in MODELING_INPUTS},
    "drillhole.mdb_audit@1": Operation(Route.L0, {
        "mdb_ref": InputPort("mdb", data=True), "grade_field": InputPort("field", required=False),
        "length": InputPort("positive", required=False),
    }, {"audit": "drillhole_audit"}, {"min_curvature": "boolean", "forbid_overlap": "boolean", "sentinel": "number"},
                                     cacheable=True),
    "solid.firewall_check@1": Operation(Route.L0, {"solid_ref": InputPort("mesh", data=True)},
                                       {"audit": "mesh_audit", "clean_solid": "mesh"},
                                       {"require_2_manifold": "boolean", "forbid_self_intersection": "boolean",
                                        "auto_fix_winding": "boolean"}, cacheable=True),
    "native.header@1": Operation(Route.L0, {"file_ref": InputPort("native", data=True)}, {"header": "native_header"},
                                 cacheable=True),
    "mesh.volume@1": Operation(Route.L0, {"mesh_ref": InputPort("mesh", data=True)}, {"volume_m3": "number"},
                              requires_crs=True, cacheable=True),
    "bridge.inspect@1": Operation(Route.L1, {}, {"ui_state": "ui_state"}),
    "bridge.open@1": Operation(Route.L1, {"file_ref": InputPort("drawing", data=True),
                                         "ui_tree_revision": _UI_REVISION}, {"ui_state": "ui_state"},
                                changes_session=True),
    "bridge.zoom_back@1": Operation(Route.L1, {"ui_tree_revision": _UI_REVISION}, {"ui_state": "ui_state"},
                                     changes_session=True),
    "bridge.fit_world@1": Operation(Route.L1, {"ui_tree_revision": _UI_REVISION}, {"ui_state": "ui_state"},
                                     changes_session=True),
    "bridge.command@1": Operation(Route.L1, {"ui_tree_revision": _UI_REVISION, "command": InputPort("command_name"),
                                             "profile": InputPort("control_text", required=False),
                                             "modal": InputPort("control_text", required=False)},
                                   {"ui_state": "ui_state", "command": "native_command_receipt"}, changes_session=True),
    "native.blasting_cad@1": Operation(Route.L1, {"ui_tree_revision": _UI_REVISION,
                                                  "command": InputPort("command_name"),
                                                  "draft_for_human_signoff": InputPort("boolean"),
                                                  "profile": InputPort("control_text", required=False),
                                                  "modal": InputPort("control_text", required=False)},
                                       {"ui_state": "ui_state", "command": "native_command_receipt",
                                        "engineering_signoff": "engineering_signoff"}, changes_session=True),
    **{operation: Operation(Route.L1, dict(ports), {"receipt": "native_blasting_receipt"})
       for operation, ports in BLASTING_CAD.items()},
    "bridge.export@1": Operation(Route.L1, {"ui_tree_revision": _UI_REVISION, "filename": InputPort("export_name")},
                                  {"ui_state": "ui_state", "artifact": "native_export"}),
    "bridge.inventory@1": Operation(Route.L1, {"ui_tree_revision": _UI_REVISION},
                                     {"ui_state": "ui_state", "artifact": "native_entity_inventory"}),
    "bridge.block_reserves@1": Operation(Route.L1, {"ui_tree_revision": _UI_REVISION,
                                        "solid_ref": InputPort("mesh", data=True),
                                        **{name: InputPort("control_text") for name in
                                           ("density_field", "category_field", "ore_label", "grade_field")}},
                                       {"ui_state": "ui_state", "artifact": "native_block_reserves"}),
    "bridge.capture@1": Operation(Route.L1, {"ui_tree_revision": _UI_REVISION},
                                {"ui_state": "ui_state", "artifact": "viewport_artifact"},
                                optional_outputs=frozenset({"ui_state"})),
    "bridge.solid_geometry@1": Operation(Route.L1, {"ui_tree_revision": _UI_REVISION},
                                        {"ui_state": "ui_state", "artifact": "native_solid_report"},
                                        optional_outputs=frozenset({"ui_state"})),
    "bridge.observe_outcome@1": Operation(Route.L1, {"dispatch_id": InputPort("dispatch_id")}, {}),
    "py27.probe@1": Operation(Route.L2, {}, {"runtime": "py27_runtime"}),
    "py27.point3d@1": Operation(Route.L2, {axis: InputPort("number") for axis in "xyz"}, {"point": "point3d"}),
    "py27.exec@1": Operation(Route.L2, {"procedure": InputPort("py27_procedure"),
                                       "ui_tree_revision": InputPort("revision", output_kind="ui_state", required=False)},
                             {"result": "py27_result", "ui_state": "ui_state"}, optional_outputs=frozenset({"ui_state"})),
    "uia.snapshot@1": Operation(Route.L3, {}, {"ui_state": "ui_state", "tree": "ui_tree"}),
    "ui.observe@1": Operation(Route.L3, {}, {"ui_state": "ui_state", "tree": "ui_tree"}),
    "ui.act@1": Operation(Route.L3, {"ui_tree_revision": _UI_REVISION, "action": InputPort("ui_action"),
                                    "parameter_ref": InputPort("parameters", data=True, required=False)},
                          {"ui_state": "ui_state", "action": "ui_action_receipt"}, changes_session=True),
}

DEFAULT_DIRECTORY = PROJECT / ".wave1/demo"
DEFAULT_CATALOG = PROJECT / ".wave1/catalog.sqlite"
NATIVE_BRIDGE = PROJECT / "native/Module_99_AgentBridge/build/Module_99_AgentBridge.dll"
NATIVE_PROBE = PROJECT / "native/DmineUiaProbe/build/DmineUiaProbe.exe"
ASSET_NAME = re.compile(r"[\w.-]{1,150}")
SUFFIXES = {"mdb": {".mdb"}, "native": {".blk", ".3dm", ".3ds"},
            "mesh": {".json"}, "block_text": {".txt", ".csv", ".tsv"}, "dxf": {".dxf"},
            "parameters": {".opt"},
            "drawing": {".3dm", ".3ds", ".dxf", ".blk"}}


@dataclass(frozen=True)
class _Asset:
    path: Path
    binding: DataBinding


class Workspace:
    def __init__(self, root: Path = DEFAULT_DIRECTORY, *, name="local", catalog: Path = DEFAULT_CATALOG,
                 executors=(), trace_buffer=None):
        self.root = Path(root).resolve()
        self.name = name
        self.catalog = Catalog(catalog)
        self._generation = 0
        self._assets = {}
        self._executors = {Route.L0: _HeadlessExecutor()}
        for executor in executors:
            if executor.route in self._executors or not isinstance(executor.route, Route):
                raise ValueError("workspace routes require one executor per route")
            if getattr(executor, "workspace", self.name) != self.name:
                raise ValueError("executor belongs to a different workspace")
            self._executors[executor.route] = executor
        self.operations = MappingProxyType({name: spec for name, spec in OPERATIONS.items()
                                            if spec.route in self._executors})
        self._authority = CapabilityAuthority(self.operations)
        self._lock = RLock()
        self._cache = OrderedDict()
        self.traces = TraceBuffer() if trace_buffer is None else trace_buffer
        self._circuits = {route: CircuitBreaker() for route in self._executors if route != Route.L0}
        self._lifetime = ExitStack()

    @classmethod
    def demo(cls, root: Path = DEFAULT_DIRECTORY, *, catalog: Path = DEFAULT_CATALOG):
        workspace = cls(root, catalog=catalog)
        workspace._register_directory()
        return workspace

    @classmethod
    def native(cls, root: Path = DEFAULT_DIRECTORY, *, catalog: Path = DEFAULT_CATALOG, name="local",
               instance=None, shadow: Path | None = None, probe: Path = NATIVE_PROBE):
        """Own a capability workspace and its fenced native executors until close."""
        from .executors.native_workspace import NativeProcessPool, UiaExecutor
        from .executors.py27_sandbox import Py27Sandbox
        from .shadow_launcher import prepare_shadow

        if os.name != "nt":
            raise OSError("native VisualMine runtime requires Windows")
        if shadow is None:
            if not NATIVE_BRIDGE.is_file() or not probe.is_file():
                raise FileNotFoundError("build the workspace native bridge and UIA probe")
            mirror = Path(prepare_shadow()["path"])
            instance = f"{instance or 'surface'}-{sha256(NATIVE_BRIDGE)[:12]}"
            shadow = Path(prepare_shadow(binary_mirror=mirror, instance=instance, bridge=NATIVE_BRIDGE,
                                         enable_py27=True, graphics_device=0)["path"])
        with ExitStack() as lifetime:
            pool = lifetime.enter_context(NativeProcessPool({name: shadow}, probe=probe))
            native = pool.executor(name)
            workspace = cls(root, catalog=catalog, name=name, executors=(
                native, Py27Sandbox(shadow, native=native), UiaExecutor(native)))
            workspace._register_directory(native=True)
            workspace._lifetime = lifetime.pop_all()
        return workspace

    def _register_directory(self, *, native=False):
        if self.root.is_dir():
            for entry in sorted(self.root.iterdir()):
                kind = next((kind for kind, suffixes in SUFFIXES.items() if entry.suffix.lower() in suffixes), None)
                if entry.is_file() and kind and not is_link(entry):
                    self.register(entry.name, kind)
                    if native and kind != "drawing" and entry.suffix.lower() in SUFFIXES["drawing"]:
                        self.register(entry.name, "drawing")

    def close(self):
        self._lifetime.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    @property
    def generation(self):
        return self._generation

    def register(self, relative_name: str, kind: str) -> str:
        if not ASSET_NAME.fullmatch(relative_name) or relative_name in {".", ".."}:
            raise ValueError("workspace asset must be a simple filename")
        path = self.root / relative_name
        if path.suffix.lower() not in SUFFIXES.get(kind, set()) or is_link(path) or not path.is_file():
            raise ValueError("asset is not a physical workspace file of the declared type")
        key = f"work://{'drawing' if kind == 'drawing' else 'copy'}/{relative_name}"
        asset = _Asset(path, DataBinding(kind, sha256(path)))
        with self._lock:
            if self._assets.get(key) != asset:
                self._assets[key] = asset
                self._generation += 1
        return key

    def assets(self) -> list[dict]:
        with self._lock:
            return [{"ref": key, "kind": asset.binding.kind, "sha256": asset.binding.digest}
                    for key, asset in sorted(self._assets.items())]

    def path_for(self, ref, kind) -> Path:
        with self._lock:
            asset = self._assets.get(ref)
            if asset is None or asset.binding.kind != kind or is_link(asset.path):
                raise PermissionError("unregistered or incompatible workspace asset")
            if sha256(asset.path) != asset.binding.digest:
                raise PermissionError("workspace asset changed after registration")
            return asset.path

    def capability(self, scopes=None, *, ttl=300):
        with self._lock:
            return self._authority.issue(self.name, self.generation, self.operations if scopes is None else scopes,
                                         ttl=ttl)

    def compile(self, plan):
        with self._lock:
            return compile_plan(plan, workspace=self.name, generation=self.generation,
                                authority=self._authority, operations=self.operations,
                                assets={ref: asset.binding for ref, asset in self._assets.items()})

    def _arguments(self, node, outputs, assets):
        args = {}
        for name, value in node.inputs.items():
            port = self.operations[node.op].inputs[name]
            ref = OUTPUT.fullmatch(value) if type(value) is str and (port.data or port.output_kind) else None
            if ref:
                upstream, field_name = ref.groups()
                result = outputs[upstream][field_name]
                args[name] = result[name] if port.output_kind else result
            elif port.data:
                path = assets[value]
                args[name] = json.loads(path.read_bytes()) if port.kind == "mesh" else path
            else:
                args[name] = value
        return args

    def _dispatch(self, request):
        executor = self._executors[request.route]
        if request.route == Route.L0 or request.operation == "bridge.observe_outcome@1":
            return executor.execute(request)
        try:
            return self._circuits[request.route].call(
                lambda: executor.execute(request),
                invalidate=getattr(executor, "invalidate_connection", None),
                is_failure=lambda response: response.get("code") == "OUTCOME_UNKNOWN",
                transport_errors=(OSError, Py27SandboxError),
            )
        except CircuitOpen:
            return {"blocked": True, "code": "CIRCUIT_OPEN"}

    def _compensate(self, changes, pending, *, uncertain=False):
        events = []
        retired = set()
        for node, session in reversed(changes):
            if session in retired:
                state = "SESSION_ALREADY_RETIRED"
            else:
                try:
                    state = self._executors[node.route].compensate_session(session)
                    retired.add(session)
                except Exception as exc:
                    state = "FAILED"
                    events.append({"node": node.id, "state": state, "error_type": type(exc).__name__})
                    continue
            events.append({"node": node.id, "state": state})
        return {"cache_entries_discarded": len(pending), "compensations": events,
                "state": "RECONCILE_REQUIRED" if uncertain or any(e["state"] == "FAILED" for e in events)
                else "ROLLED_BACK"}

    def run(self, plan, *, traceparent=None) -> dict:
        trace = Trace(request_traceparent.get() if traceparent is None else traceparent)
        try:
            with self._lock, trace.span("mcp.request"):
                return self._run(plan, trace)
        finally:
            self.traces.record(trace)

    def _run(self, plan, trace):
        with trace.span("camel.compile"):
            compiled = self.compile(plan)
        receipt = compiled.receipt()
        if compiled.elicitation:
            return receipt

        with trace.span("ledger.fence", generation=compiled.expected_generation):
            assets = {}
            for node in compiled.nodes:
                for name, value in node.inputs.items():
                    port = self.operations[node.op].inputs[name]
                    if port.data and not OUTPUT.fullmatch(value) and value not in assets:
                        assets[value] = self.path_for(value, port.kind)
        outputs, pending, changes = {}, {}, []
        cache_hits = []
        for node in compiled.nodes:
            spec = self.operations[node.op]
            cached = node.cacheable and (node.cache_key in pending or node.cache_key in self._cache)
            try:
                with trace.span("tier.dispatch", node=node.id, route=node.route.value, cache_hit=cached) as span:
                    if cached:
                        source = pending if node.cache_key in pending else self._cache
                        response = deepcopy(source[node.cache_key])
                        cache_hits.append(node.id)
                    else:
                        args = self._arguments(node, outputs, assets)
                        if spec.requires_crs:
                            for point in args["mesh_ref"]["vertices"]:
                                check_point(point, compiled.spatial_reference)
                        response = self._dispatch(Dispatch(compiled.operation_id, compiled.expected_generation, node.id,
                                                           node.route, node.op, args, node.checks))
                    if response.get("blocked"):
                        span["status"] = {"code": 2}
                with trace.span("l0.verify", node=node.id) as span:
                    if response.get("blocked"):
                        span["status"] = {"code": 2}
                    elif spec.outputs.keys() - spec.optional_outputs - response.keys():
                        raise ValueError(f"executor omitted a declared output of {node.id}")
            except Exception as exc:
                with trace.span("twin.commit", committed=False):
                    exc.saga = self._compensate(changes, pending)
                raise
            outputs[node.id] = response
            if response.get("blocked"):
                with trace.span("twin.commit", committed=False):
                    saga = self._compensate(changes, pending, uncertain=(
                        response.get("state") == "OUTCOME_UNKNOWN" or response.get("code") == "RECONCILE_REQUIRED"))
                return receipt | {"status": "blocked", "outputs": outputs, "blocked_node": node.id,
                                  "cache_hits": cache_hits, "saga": saga}
            if spec.changes_session:
                changes.append((node, response["ui_state"]["session_id"]))
            if node.cacheable and not cached:
                pending[node.cache_key] = deepcopy(response)

        with trace.span("twin.commit", committed=True):
            self._cache.update(pending)
            while len(self._cache) > 128:
                self._cache.popitem(last=False)
        return receipt | {"status": "completed", "outputs": outputs, "cache_hits": cache_hits}


class _HeadlessExecutor:
    route = Route.L0

    def execute(self, request: Dispatch):
        args, checks = request.inputs, request.checks
        if request.route != self.route:
            raise PermissionError("headless executor received a non-headless route")
        if request.operation == "drillhole.mdb_audit@1":
            if checks.get("min_curvature", True) is False or checks.get("sentinel", -99) != -99:
                raise ValueError("MDB convention requires minimum curvature and the -99 sentinel")
            result = audit_mdb(args["mdb_ref"], grade_field=args.get("grade_field", "TFe"), length=args.get("length", 2.0))
            issues = [v for holes in result["interval_findings"].values() for v in holes.values()]
            overlap = any(v.get("overlaps") for v in issues)
            blocked = any(v.get("invalid_intervals") or v.get("out_of_bounds") for v in issues)
            return {"audit": result, "blocked": blocked or overlap and checks.get("forbid_overlap", True)}
        if request.operation == "native.header@1":
            return {"header": audit_native(args["file_ref"])}
        if request.operation == "solid.firewall_check@1":
            mesh = args["solid_ref"]
            report = audit_mesh(mesh["vertices"], mesh["faces"])
            if not report["ok"] and checks.get("auto_fix_winding", False) and report["watertight"] and not report["self_intersections"]:
                mesh = {**mesh, "faces": repair_winding(mesh["vertices"], mesh["faces"]).tolist()}
                report = audit_mesh(mesh["vertices"], mesh["faces"])
            return {"audit": report, "clean_solid": mesh} if report["ok"] else {"audit": report, "blocked": True}
        if request.operation == "mesh.volume@1":
            mesh = args["mesh_ref"]
            report = audit_mesh(mesh["vertices"], mesh["faces"])
            return {"volume_m3": report["signed_volume"]} if report["ok"] else {"audit": report, "blocked": True}
        raise ValueError("unregistered headless operation")


@dataclass
class MinePlan:
    operation_id: str
    token: str
    generation: int
    spatial_reference: SpatialReference | None = None
    nodes: list[dict] = field(default_factory=list)

    def add(self, name, operation, *, inputs=None, depends_on=(), checks=None):
        self.nodes.append({"id": name, "op": operation, "route": OPERATIONS[operation].route.value,
                           "inputs": inputs or {}, "depends_on": list(depends_on), "checks": checks or {}})
        return self

    def as_dict(self):
        data = {"schema": "3dmine-plan/v2", "operation_id": self.operation_id, "capability_token": self.token,
                "expected_generation": self.generation, "nodes": self.nodes}
        if self.spatial_reference is not None:
            data["spatial_reference"] = asdict(self.spatial_reference)
        return data


class MineClient:
    def __init__(self, workspace: Workspace | None = None):
        self.workspace = workspace if workspace is not None else Workspace.demo()

    def discover(self, query, limit=5, kind=None):
        return self.workspace.catalog.search(query, limit, kind)

    def plan(self, operation_id, scopes=None, *, spatial_reference=None):
        handle = self.workspace.capability(scopes)
        return MinePlan(operation_id, handle.token, handle.generation, spatial_reference)

    def compile(self, plan: MinePlan):
        return self.workspace.compile(plan.as_dict()).receipt()

    def run(self, plan: MinePlan, *, traceparent=None):
        return self.workspace.run(plan.as_dict(), traceparent=traceparent)
