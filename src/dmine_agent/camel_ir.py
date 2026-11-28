"""Static control/data separation and scoped, server-issued capabilities."""

import base64
from dataclasses import dataclass, field
import hashlib
import hmac
import json
import math
import re
import secrets
import time
from types import MappingProxyType
from typing import Mapping

from .executors.ports import Route
from .headless.crs_guard import SpatialReference

IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,95}")
OUTPUT = re.compile(r"@([A-Za-z][A-Za-z0-9_-]{0,95})\.([A-Za-z][A-Za-z0-9_-]{0,95})")
DIGEST = re.compile(r"[a-f0-9]{64}")


def _json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def _encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _decode(value):
    return base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)


@dataclass(frozen=True)
class CapabilityHandle:
    token: str
    workspace: str
    generation: int
    scopes: frozenset[str]
    expires_at: int


class CapabilityAuthority:
    def __init__(self, scopes, *, clock=time.time):
        self._secret = secrets.token_bytes(32)
        self._scopes = frozenset(scopes)
        self._clock = clock

    def issue(self, workspace, generation, scopes, *, ttl=300) -> CapabilityHandle:
        scopes = frozenset(scopes)
        if not (scopes and scopes <= self._scopes and type(ttl) is int and 1 <= ttl <= 3600):
            raise PermissionError("unknown scope or invalid capability lifetime")
        if not IDENTIFIER.fullmatch(workspace) or type(generation) is not int or generation < 0:
            raise ValueError("invalid workspace binding or generation")
        expires = int(self._clock()) + ttl
        data = _json({"workspace": workspace, "generation": generation, "scopes": sorted(scopes),
                      "expires": expires, "nonce": secrets.token_hex(12)})
        tag = hmac.digest(self._secret, data, "sha256")
        return CapabilityHandle(_encode(data) + "." + _encode(tag), workspace, generation, scopes, expires)

    def verify(self, token, workspace, generation) -> CapabilityHandle:
        try:
            if not isinstance(token, str) or not 1 <= len(token) <= 8000:
                raise ValueError
            payload, signature = token.split(".")
            data, tag = _decode(payload), _decode(signature)
            if payload != _encode(data) or signature != _encode(tag) or not hmac.compare_digest(
                tag, hmac.digest(self._secret, data, "sha256")
            ):
                raise ValueError
            claims = json.loads(data)
        except (UnicodeError, ValueError) as exc:
            raise PermissionError("capability was not issued by this authority") from exc
        if claims["workspace"] != workspace or claims["generation"] != generation:
            raise PermissionError("capability workspace or generation mismatch")
        if self._clock() >= claims["expires"]:
            raise PermissionError("capability expired")
        return CapabilityHandle(token, workspace, generation, frozenset(claims["scopes"]), claims["expires"])


@dataclass(frozen=True)
class DataBinding:
    kind: str
    digest: str

    def __post_init__(self):
        if not DIGEST.fullmatch(self.digest):
            raise ValueError("data binding requires a SHA-256 digest")


@dataclass(frozen=True)
class InputPort:
    kind: str
    data: bool = False
    required: bool = True
    output_kind: str | None = None


@dataclass(frozen=True)
class Operation:
    route: Route
    inputs: Mapping[str, InputPort]
    outputs: Mapping[str, str]
    checks: Mapping[str, str] = field(default_factory=dict)
    requires_crs: bool = False
    cacheable: bool = False
    changes_session: bool = False
    optional_outputs: frozenset[str] = frozenset()


@dataclass(frozen=True)
class CompiledNode:
    id: str
    op: str
    route: Route
    inputs: Mapping[str, object]
    depends_on: tuple[str, ...]
    checks: Mapping[str, object]
    cache_key: str
    cacheable: bool


@dataclass(frozen=True)
class DataText:
    """An external text observation with provenance. It is never a control value."""

    source: str
    text: str


@dataclass(frozen=True)
class CompiledPlan:
    operation_id: str
    expected_generation: int
    nodes: tuple[CompiledNode, ...]
    elicitation: tuple[dict, ...]
    spatial_reference: SpatialReference | None = None

    def receipt(self):
        return {"status": "blocked" if self.elicitation else "ready", "operation_id": self.operation_id,
                "expected_generation": self.expected_generation, "elicitation": list(self.elicitation),
                "order": [n.id for n in self.nodes], "cache_keys": {n.id: n.cache_key for n in self.nodes},
                "lowering": {n.id: n.route.value for n in self.nodes}}


def _object(value, allowed, label):
    if type(value) is not dict or not value.keys() <= set(allowed):
        raise ValueError(f"unexpected fields or type in {label}")
    return value


def _identifier(value):
    return type(value) is str and bool(IDENTIFIER.fullmatch(value))


def _scalar(kind, value):
    if kind == "number":
        return (type(value) is int and value.bit_length() <= 1024 or
                type(value) is float and math.isfinite(value))
    if kind == "positive":
        return _scalar("number", value) and value > 0
    if kind == "boolean":
        return type(value) is bool
    if kind == "revision":
        return type(value) is int and 0 < value <= 2**53 - 1
    if kind == "dispatch_id":
        return isinstance(value, str) and len(value) <= 193 and "/" in value and all(
            _identifier(part) for part in value.split("/", 1))
    if kind == "field":
        return type(value) is str and bool(re.fullmatch(r"[\w]{1,64}", value))
    raise ValueError(f"unknown control port type {kind}")


def compile_plan(plan, *, workspace, generation, authority, operations, assets) -> CompiledPlan:
    _object(plan, ("schema", "operation_id", "expected_generation", "capability_token",
                   "nodes", "spatial_reference"), "plan")
    if plan.get("schema") != "3dmine-plan/v2" or not _identifier(plan.get("operation_id")):
        raise ValueError("3dmine-plan/v2 and a valid operation_id are required")
    if type(plan.get("expected_generation")) is not int or plan["expected_generation"] != generation:
        raise PermissionError("stale workspace generation")
    handle = authority.verify(plan.get("capability_token"), workspace, generation)
    spatial = plan.get("spatial_reference")
    reference = None
    if spatial is not None:
        # Reject metadata fields which are not part of the typed sidecar.
        signature = {"horizontal_crs_epsg", "axis_order", "xy_unit", "z_unit"}
        _object(spatial, signature, "spatial_reference")
        if spatial.keys() != signature:
            raise ValueError("partial spatial reference")
        reference = SpatialReference(**spatial)
    provided = plan.get("nodes")
    if type(provided) is not list or not 1 <= len(provided) <= 256:
        raise ValueError("a nonempty DAG of at most 256 nodes is required")
    definitions = {}
    for node in provided:
        _object(node, ("id", "op", "route", "inputs", "checks", "depends_on"), "node")
        name, op = node.get("id"), node.get("op")
        if not _identifier(name) or name in definitions:
            raise ValueError("invalid or duplicate node identifier")
        if not isinstance(op, str) or op not in operations or op not in handle.scopes:
            raise PermissionError("operation absent from capability or closed registry")
        spec = operations[op]
        if "route" in node and node["route"] != spec.route.value:
            raise PermissionError("operation route disagrees with closed registry")
        definitions[name] = (node, spec)
    compiled = {}
    elicitation = []
    stack = set()

    def visit(name):
        if name in stack:
            raise ValueError("cycle in plan DAG")
        if name in compiled:
            return compiled[name]
        if name not in definitions:
            raise ValueError(f"unknown dependency {name}")
        stack.add(name)
        node, spec = definitions[name]
        deps = node.get("depends_on", [])
        if type(deps) is not list or not all(map(_identifier, deps)) or len(set(deps)) != len(deps):
            raise ValueError("dependencies must be a unique ordered identifier list")
        dependency_hashes = [(dep, visit(dep).cache_key) for dep in deps]
        inputs = _object(node.get("inputs", {}), spec.inputs, f"inputs of {name}")
        checks = _object(node.get("checks", {}), spec.checks, f"checks of {name}")
        if spec.requires_crs:
            if reference is None:
                elicitation.append({"node": name, "field": "spatial_reference", "expected": "projected CGCS2000"})
            elif reference.xy_unit != "metre":
                raise ValueError(f"{name} requires projected CGCS2000 coordinates in metres")
        ordered_inputs = []
        for field_name, port in spec.inputs.items():
            if field_name not in inputs:
                if port.required:
                    elicitation.append({"node": name, "field": field_name, "expected": port.kind})
                continue
            value = inputs[field_name]
            ref = OUTPUT.fullmatch(value) if type(value) is str and (port.data or port.output_kind) else None
            if ref is not None:
                upstream, output = ref.groups()
                if upstream not in deps or definitions[upstream][1].outputs.get(output) != (port.output_kind or port.kind):
                    raise ValueError(f"incompatible or undeclared output reference in {name}.{field_name}")
                evidence = ["output", upstream, output, compiled[upstream].cache_key]
            elif port.data:
                if type(value) is not str:
                    raise ValueError(f"{name}.{field_name} requires a data reference")
                binding = assets.get(value)
                if binding is None or binding.kind != port.kind:
                    raise PermissionError(f"unregistered or incompatible data binding in {name}.{field_name}")
                evidence = ["asset", value, binding.digest]
            else:
                if not _scalar(port.kind, value):
                    raise ValueError(f"wrong control type for {name}.{field_name}")
                evidence = ["literal", value]
            ordered_inputs.append((field_name, evidence))
        for key, value in checks.items():
            if not _scalar(spec.checks[key], value):
                raise ValueError(f"wrong check type for {name}.{key}")
        cacheable = spec.cacheable and all(compiled[dep].cacheable for dep in deps)
        key = hashlib.sha256(_json(["dmine-cache/v1", workspace, node["op"], spec.route,
                                    spatial if spec.requires_crs else None,
                                    dependency_hashes, ordered_inputs, checks])).hexdigest()
        compiled[name] = CompiledNode(name, node["op"], spec.route, MappingProxyType(dict(inputs)),
                                      tuple(deps), MappingProxyType(dict(checks)), key, cacheable)
        stack.remove(name)
        return compiled[name]

    for name in definitions:
        visit(name)
    return CompiledPlan(plan["operation_id"], generation, tuple(compiled.values()), tuple(elicitation), reference)
