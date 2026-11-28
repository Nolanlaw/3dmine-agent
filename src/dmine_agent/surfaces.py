"""Compact named tools with shared validation and structured results."""

from dataclasses import dataclass
import json
from typing import Callable

from jsonschema import Draft202012Validator, ValidationError

from .headless.blk_parser import audit_native, block_text_stats
from .headless.crs_guard import SpatialReference, assert_same_crs, audit_dxf, check_point
from .headless.geostat_cross import (Variogram, experimental_variogram, fit_variogram, idw, ordinary_kriging,
                                     resource_audit, swath_compare)
from .headless.mdb_drillhole import Interval, audit_mdb, composite, interval_issues
from .headless.mesh_firewall import audit_mesh, normalize_contour, repair_winding
from .protocol_fsm import verify
from .sdk import OPERATIONS, Workspace

STR, INT, NUM, OBJ = ({"type": name} for name in ("string", "integer", "number", "object"))
BOOL = {"type": "boolean"}


def array(items, *, exact=None, minimum=None, maximum=None):
    schema = {"type": "array", "items": items}
    if exact is not None:
        return schema | {"minItems": exact, "maxItems": exact}
    if minimum is not None:
        schema["minItems"] = minimum
    if maximum is not None:
        schema["maxItems"] = maximum
    return schema


def bounded(lower, upper):
    return INT | {"minimum": lower, "maximum": upper}


def object_schema(properties, required):
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


SPATIAL_KEYS = {"horizontal_crs_epsg": INT, "axis_order": STR, "xy_unit": STR, "z_unit": STR}
SPATIAL = object_schema(SPATIAL_KEYS, ["horizontal_crs_epsg"])
NODE = object_schema({"id": STR, "op": STR, "route": STR, "inputs": OBJ, "checks": OBJ,
                      "depends_on": array(STR)}, ["id", "op", "route"])
PLAN = object_schema({"schema": {"const": "3dmine-plan/v2"}, "operation_id": STR,
                      "expected_generation": INT, "capability_token": STR,
                      "spatial_reference": object_schema(SPATIAL_KEYS, list(SPATIAL_KEYS)),
                      "nodes": array(NODE, minimum=1, maximum=256)},
                     ["schema", "operation_id", "expected_generation", "capability_token", "nodes"])
MODEL = object_schema({"model": {"enum": ["spherical", "exponential"]}, "nugget": NUM,
                       "partial_sill": NUM, "range": NUM}, ["model", "nugget", "partial_sill", "range"])
INTERVAL = object_schema({"start": NUM, "end": NUM, "grade": {"type": ["number", "null"]}}, ["start", "end"])
XYZ = array(NUM, exact=3)
POINTS = array(XYZ, minimum=1, maximum=2500)
GRADES = array(NUM, minimum=1, maximum=2500)
VERTICES = array(XYZ, minimum=3, maximum=20000)
FACES = array(array(INT | {"minimum": 0}, exact=3), minimum=1, maximum=12000)
OUTPUT = {"type": "object", "properties": {"status": {"enum": ["ok", "blocked", "error"]}, "data": OBJ},
          "required": ["status", "data"], "additionalProperties": False}
PLAN_RESULT = {"status": STR, "operation_id": STR, "order": array(STR), "cache_keys": OBJ}
RESULTS = {
    "status": {"workspace": STR, "generation": INT, "tier": STR},
    "discover": {"hits": array(OBJ)},
    "catalog_info": {"journal_mode": STR, "command": INT, "alias": INT, "xml_comment": INT},
    "catalog_document": {"key": STR, "title": STR, "body": STR, "source_kind": STR},
    "workspace_assets": {"assets": array(OBJ)},
    "capability": {"token": STR, "generation": INT, "scopes": array(STR)},
    "plan_compile": PLAN_RESULT,
    "plan_run": PLAN_RESULT,
    "code_mode": PLAN_RESULT,
    "mdb_audit": {"row_counts": OBJ, "traces": OBJ, "composites": OBJ},
    "native_header": {"format": STR, "file_bytes": INT, "decode_scope": STR},
    "mesh_audit": {"ok": BOOL, "watertight": BOOL, "self_intersections": array(array(INT, exact=2))},
    "crs_check": {"horizontal_crs_epsg": INT},
    "geostat_variogram": {"lags": array(OBJ)},
    "geostat_kriging": {"ordinary_kriging": OBJ, "pointwise_idw": array(NUM)},
    "resource_audit": {"status": STR, "sg_volume_coverage": NUM, "missing_evidence": array(STR)},
    "block_text_stats": {"rows": INT, "statistics": OBJ},
    "contour_normalize": {"vertices": array(array(NUM, exact=2))},
    "drillhole_composite": {"issues": OBJ, "composites": array(OBJ)},
    "swath_compare": {axis: array(OBJ) for axis in "XYZ"},
    "dxf_audit": {"encoding": STR, "insunits": INT, "crs": OBJ},
    "mesh_repair": {"faces": FACES},
    "protocol_verify": {"states": INT, "transitions": INT, "invariant_violations": INT},
}


def tool_output(name):
    expected = RESULTS[name.removeprefix("dmine_")]
    return OUTPUT | {
        "properties": OUTPUT["properties"] | {"data": OBJ | {"properties": expected | {"message": STR}}},
        "if": {"properties": {"status": {"const": "error"}}},
        "then": {"properties": {"data": {"required": ["message"]}}},
        "else": {"properties": {"data": {"required": list(expected)}}},
    }


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_schema: dict
    run: Callable

    def descriptor(self):
        return {"name": self.name, "description": self.description,
                "inputSchema": self.input_schema, "outputSchema": tool_output(self.name)}


def tool(name, description, properties, required, handler):
    return Tool("dmine_" + name, description, object_schema(properties, required), handler)


def _status(workspace):
    operations = workspace.operations
    return {"workspace": workspace.name, "generation": workspace.generation,
            "tier": max(spec.route for spec in operations.values()).value, "operations": list(operations)}


def _capability(workspace, scopes=None, ttl=300):
    result = workspace.capability(scopes, ttl=ttl)
    return {"token": result.token, "generation": result.generation, "expires_at": result.expires_at,
            "workspace": result.workspace, "scopes": sorted(result.scopes)}


def _crs(_, reference, coordinate=None, compare=None):
    declared = SpatialReference(**reference)
    if compare is not None:
        assert_same_crs(declared, SpatialReference(**compare))
    result = declared.metadata()
    if coordinate is not None:
        result["coordinate"] = check_point(coordinate, declared)
    return result


def _variogram(_, points, grades, bins=12, max_lag=None, model=None):
    pairs = experimental_variogram(points, grades, bins=bins, max_lag=max_lag)
    return {"lags": pairs, "fit": fit_variogram(pairs, model) if model else None}


def _kriging(_, points, grades, support, variogram, neighbors=None):
    return {"ordinary_kriging": ordinary_kriging(points, grades, support, Variogram(**variogram), neighbors=neighbors),
            "pointwise_idw": idw(points, grades, support, neighbors=neighbors)}


def _composite(_, intervals, length):
    rows = [Interval(**row) for row in intervals]
    issues = interval_issues(rows)
    return {"status": "blocked" if issues["overlaps"] else "computed", "issues": issues,
            "composites": [] if issues["overlaps"] else composite(rows, length)}


REF = STR | {"minLength": 1, "maxLength": 240}
STANDARD = {"enum": ["GB/T 17766-2020", "JORC 2012"]}
COMPACT = (
    tool("status", "Inspect the workspace generation and supported operations.", {}, [], _status),
    tool("discover", "Rank local commands, aliases, Python classes and manual pages with FTS5.", {
        "query": STR | {"minLength": 1, "maxLength": 250}, "limit": bounded(1, 50),
        "kind": {"enum": ["command", "xml_comment", "alias", "pyd_class", "python_enum", "help"]},
    }, ["query"], lambda w, **kw: {"hits": w.catalog.search(**kw)}),
    tool("catalog_info", "Read local catalog counts and SQLite journal mode.", {}, [],
         lambda w: w.catalog.metadata()),
    tool("catalog_document", "Retrieve catalog text and provenance by kind and key.", {"kind": STR, "key": STR},
         ["kind", "key"], lambda w, **kw: w.catalog.document(**kw)),
    tool("workspace_assets", "List registered read-only workspace assets and fingerprints.", {}, [],
         lambda w: {"assets": w.assets()}),
    tool("capability", "Issue a short-lived capability for available operations.", {
        "scopes": array({"enum": list(OPERATIONS)}, minimum=1, maximum=len(OPERATIONS)), "ttl": bounded(1, 3600),
    }, [], _capability),
    tool("plan_compile", "Validate a 3dmine-plan/v2 DAG and report missing parameters.", {"plan": PLAN}, ["plan"],
         lambda w, plan: w.compile(plan).receipt()),
    tool("plan_run", "Compile and run a capability-bound DAG.", {"plan": PLAN}, ["plan"],
         lambda w, plan: w.run(plan)),
    tool("mdb_audit", "Read a registered Access asset and audit traces and From-To intervals.", {
        "ref": REF, "grade_field": STR, "length": NUM | {"exclusiveMinimum": 0},
    }, ["ref"], lambda w, ref, **kw: audit_mdb(w.path_for(ref, "mdb"), **kw)),
    tool("native_header", "Inspect a registered BLK, 3DM or 3DS asset and report decode scope.", {"ref": REF}, ["ref"],
         lambda w, ref: audit_native(w.path_for(ref, "native"))),
    tool("mesh_audit", "Inspect triangle topology, self-contact, normals and signed volume.", {
        "vertices": VERTICES, "faces": FACES}, ["vertices", "faces"], lambda _, **kw: audit_mesh(**kw)),
    tool("crs_check", "Check a CGCS2000 declaration, coordinate and compatibility.", {
        "reference": SPATIAL, "coordinate": XYZ, "compare": SPATIAL}, ["reference"], _crs),
    tool("geostat_variogram", "Compute an experimental variogram and optionally fit a model.", {
        "points": POINTS, "grades": GRADES, "bins": bounded(1, 1000), "max_lag": NUM,
        "model": {"enum": ["spherical", "exponential"]},
    }, ["points", "grades"], _variogram),
    tool("geostat_kriging", "Compute ordinary kriging, QKNA and pointwise IDW.", {
        "points": POINTS, "grades": GRADES, "support": array(XYZ, minimum=1, maximum=1000),
        "variogram": MODEL, "neighbors": bounded(1, 2500),
    }, ["points", "grades", "support", "variogram"], _kriging),
    tool("resource_audit", "Gate tonnage and metal on full SG coverage and declared evidence.", {
        "blocks": array(OBJ, minimum=1, maximum=20000), "standard": STANDARD, "category": STR,
        "evidence": OBJ, "grade_unit": {"enum": ["percent", "fraction", "g/t"]}, "cutoff": NUM,
    }, ["blocks", "standard", "category", "evidence"], lambda _, **kw: resource_audit(**kw)),
)
HYBRID = COMPACT + (
    tool("block_text_stats", "Summarize a registered XYZ block text export.", {"ref": REF}, ["ref"],
         lambda w, ref: block_text_stats(w.path_for(ref, "block_text"))),
    tool("contour_normalize", "Normalize winding of a simple closed planar contour.", {
        "vertices": array(array(NUM, exact=2), minimum=3, maximum=12000), "clockwise": {"type": "boolean"},
    }, ["vertices"], lambda _, **kw: {"vertices": normalize_contour(**kw).tolist()}),
    tool("drillhole_composite", "Check overlapping intervals and composite by recovered length.", {
        "intervals": array(INTERVAL, minimum=1, maximum=20000), "length": NUM,
    }, ["intervals", "length"], _composite),
    tool("swath_compare", "Compare observations and estimates by shared X, Y and Z bins.", {
        "observed_xyz": POINTS, "observed": GRADES, "estimated_xyz": POINTS, "estimated": GRADES,
        "bins": bounded(1, 1000),
    }, ["observed_xyz", "observed", "estimated_xyz", "estimated"], lambda _, **kw: swath_compare(**kw)),
    tool("dxf_audit", "Check GB18030 ASCII DXF header and its metre unit declaration.", {
        "ref": REF, "reference": SPATIAL,
    }, ["ref", "reference"], lambda w, ref, reference: audit_dxf(w.path_for(ref, "dxf"), SpatialReference(**reference))),
    tool("mesh_repair", "Repair winding while preserving verified closed-shell geometry.", {
        "vertices": VERTICES, "faces": FACES,
    }, ["vertices", "faces"], lambda _, **kw: {"faces": repair_winding(**kw).tolist()}),
    tool("protocol_verify", "Exhaust the finite protocol model and report convergence.", {}, [], lambda _: verify()),
)
CODE_MODE = (COMPACT[0], COMPACT[1], COMPACT[5], tool(
    "code_mode", "Run a typed declarative 3dmine-plan/v2 program through the same capability gate.",
    {"program": PLAN}, ["program"], lambda w, program: w.run(program),
))
PROFILES = {"compact": COMPACT, "hybrid": HYBRID, "code_mode": CODE_MODE}


class ToolService:
    def __init__(self, workspace: Workspace, profile="hybrid"):
        self.workspace = workspace
        self.tools = {entry.name: entry for entry in PROFILES[profile]}

    def describe(self):
        return [entry.descriptor() for entry in self.tools.values()]

    def call(self, name, arguments):
        try:
            entry = self.tools.get(name)
            if entry is None:
                raise ValueError("tool is outside the selected profile")
            Draft202012Validator(entry.input_schema).validate(arguments)
            result = entry.run(self.workspace, **arguments)
            status = "blocked" if (result.get("status") == "blocked" or result.get("ok") is False) else "ok"
            # Forward JSON primitives only, with no NaN or Infinity at the transport boundary.
            envelope = json.loads(json.dumps({"status": status, "data": result}, ensure_ascii=False, allow_nan=False))
            Draft202012Validator(tool_output(name)).validate(envelope)
        except (ValueError, PermissionError, TypeError, KeyError, OSError, ValidationError) as exc:
            message = exc.message if isinstance(exc, ValidationError) else str(exc)
            envelope = {"status": "error", "data": {"message": message}}
        return envelope


def list_bytes(profile: str) -> int:
    tools = [item.descriptor() for item in PROFILES[profile]]
    return len(json.dumps({"tools": tools}, ensure_ascii=False, separators=(",", ":")).encode())
