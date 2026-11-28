"""Local Python entry point for registered data and capability-bound plans."""

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
from threading import RLock
from types import MappingProxyType

from .baseline import PROJECT, is_link, sha256
from .camel_ir import CapabilityAuthority, DataBinding, InputPort, Operation, compile_plan
from .catalog_fts import Catalog
from .executors.ports import Dispatch, Route
from .headless.blk_parser import audit_native
from .headless.crs_guard import SpatialReference, check_point
from .headless.mdb_drillhole import audit_mdb
from .headless.mesh_firewall import audit_mesh, repair_winding

OPERATIONS = {
    "drillhole.mdb_audit@1": Operation(Route.L0, {
        "mdb_ref": InputPort("mdb", data=True), "grade_field": InputPort("field", required=False),
        "length": InputPort("positive", required=False),
    }, {"audit": "drillhole_audit"}, {"min_curvature": "boolean", "forbid_overlap": "boolean", "sentinel": "number"}),
    "solid.firewall_check@1": Operation(Route.L0, {"solid_ref": InputPort("mesh", data=True)},
                                       {"audit": "mesh_audit", "clean_solid": "mesh"},
                                       {"require_2_manifold": "boolean", "forbid_self_intersection": "boolean",
                                        "auto_fix_winding": "boolean"}),
    "native.header@1": Operation(Route.L0, {"file_ref": InputPort("native", data=True)}, {"header": "native_header"}),
    "mesh.volume@1": Operation(Route.L0, {"mesh_ref": InputPort("mesh", data=True)}, {"volume_m3": "number"},
                              requires_crs=True),
    "bridge.inspect@1": Operation(Route.L1, {}, {"ui_state": "ui_state"}),
    "bridge.open@1": Operation(Route.L1, {"file_ref": InputPort("drawing", data=True),
                                         "ui_tree_revision": InputPort("revision")}, {"ui_state": "ui_state"}),
    "bridge.zoom_back@1": Operation(Route.L1, {"ui_tree_revision": InputPort("revision")}, {"ui_state": "ui_state"}),
    "bridge.fit_world@1": Operation(Route.L1, {"ui_tree_revision": InputPort("revision")}, {"ui_state": "ui_state"}),
    "bridge.capture@1": Operation(Route.L1, {"ui_tree_revision": InputPort("revision")},
                                {"ui_state": "ui_state", "artifact": "viewport_artifact"}),
    "bridge.solid_geometry@1": Operation(Route.L1, {"ui_tree_revision": InputPort("revision")},
                                        {"ui_state": "ui_state", "artifact": "native_solid_report"}),
    "bridge.observe_outcome@1": Operation(Route.L1, {"dispatch_id": InputPort("dispatch_id")}, {}),
    "py27.probe@1": Operation(Route.L2, {}, {"runtime": "py27_runtime"}),
    "py27.point3d@1": Operation(Route.L2, {axis: InputPort("number") for axis in "xyz"}, {"point": "point3d"}),
    "uia.snapshot@1": Operation(Route.L3, {}, {"ui_state": "ui_state", "tree": "ui_tree"}),
}

DEFAULT_DIRECTORY = PROJECT / ".wave1/demo"
DEFAULT_CATALOG = PROJECT / ".wave1/catalog.sqlite"
ASSET_NAME = re.compile(r"[\w.-]{1,150}")
SUFFIXES = {"mdb": {".mdb"}, "native": {".blk", ".3dm", ".3ds"},
            "mesh": {".json"}, "block_text": {".txt", ".csv", ".tsv"}, "dxf": {".dxf"},
            "drawing": {".3dm", ".3ds", ".dxf"}}


@dataclass(frozen=True)
class _Asset:
    path: Path
    binding: DataBinding


class Workspace:
    def __init__(self, root: Path = DEFAULT_DIRECTORY, *, name="local", catalog: Path = DEFAULT_CATALOG,
                 executors=()):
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

    @classmethod
    def demo(cls, root: Path = DEFAULT_DIRECTORY, *, catalog: Path = DEFAULT_CATALOG):
        workspace = cls(root, catalog=catalog)
        if workspace.root.is_dir():
            for entry in sorted(workspace.root.iterdir()):
                kind = next((kind for kind, suffixes in SUFFIXES.items() if entry.suffix.lower() in suffixes), None)
                if entry.is_file() and kind and not is_link(entry):
                    workspace.register(entry.name, kind)
        return workspace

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

    def run(self, plan) -> dict:
        with self._lock:
            compiled = self.compile(plan)
            receipt = compiled.receipt()
            if compiled.elicitation:
                return receipt
            outputs = {}
            for node in compiled.nodes:
                spec = self.operations[node.op]
                args = {}
                for name, value in node.inputs.items():
                    port = spec.inputs[name]
                    if not port.data:
                        args[name] = value
                    elif value.startswith("@"):
                        upstream, field_name = value[1:].split(".")
                        args[name] = outputs[upstream][field_name]
                    else:
                        path = self.path_for(value, port.kind)
                        args[name] = json.loads(path.read_bytes()) if port.kind == "mesh" else path
                dispatch = Dispatch(compiled.operation_id, compiled.expected_generation, node.id, node.route,
                                    node.op, args, node.checks)
                if spec.requires_crs:
                    reference = SpatialReference(**plan["spatial_reference"])
                    for point in args["mesh_ref"]["vertices"]:
                        check_point(point, reference)
                response = self._executors[node.route].execute(dispatch)
                outputs[node.id] = response
                if response.get("blocked"):
                    return receipt | {"status": "blocked", "outputs": outputs, "blocked_node": node.id}
            return receipt | {"status": "completed", "outputs": outputs}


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

    def run(self, plan: MinePlan):
        return self.workspace.run(plan.as_dict())
