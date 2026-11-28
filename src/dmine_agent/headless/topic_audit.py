"""Independent checks for the 2017.5 topic evidence."""

from collections import Counter, defaultdict
from decimal import Decimal
import math
from pathlib import Path
import re

import numpy as np
from scipy.spatial import cKDTree


def _entities(path, entity):
    lines = Path(path).read_text(encoding="gb18030").splitlines()
    if len(lines) < 4 or lines[1] != "file_version=3DMine_2009":
        raise ValueError("unsupported topic string-file version")
    offset = lines.index("end_of_model_file") + 1
    if offset == len(lines):
        raise ValueError("topic contains no entities")
    while offset < len(lines):
        header = re.fullmatch(r"(\w+),([0-9]+),", lines[offset])
        if header is None or header[1] != entity:
            raise ValueError(f"unsupported entity header at line {offset + 1}")
        end = offset + 1 + int(header[2])
        if end > len(lines) or end <= offset + 1:
            raise ValueError(f"truncated entity at line {offset + 1}")
        yield lines[offset + 1:end]
        offset = end


def _points(lines):
    points = [tuple(map(float, line.rstrip(",").split(","))) for line in lines]
    if any(len(p) != 3 or not all(map(math.isfinite, p)) for p in points):
        raise ValueError("expected finite XYZ triplets")
    return points


def audit_ventilation(path, *, snap_m=0.0):
    """Check stored flow balances from signed branch flows and native XYZ endpoints."""
    if not math.isfinite(snap_m) or snap_m < 0:
        raise ValueError("endpoint tolerance must be finite and nonnegative")
    branches = []
    for rec in _entities(path, "DbVentBranch"):
        role, count = int(rec[1]), int(rec[2])
        if count < 2 or len(rec) - count not in {13, 26, 28}:
            raise ValueError("unsupported ventilation branch layout")
        points = _points(rec[3:3 + count])
        flow = Decimal(rec[count + 11])  # precedes pressure and any fan or regulator fields
        if not flow.is_finite():
            raise ValueError("nonfinite branch flow")
        branches.append((points[0], points[-1], role, flow))
    nodes = sorted({point for a, b, _, _ in branches for point in (a, b)})
    parent = list(range(len(nodes)))

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i

    pairs = cKDTree(nodes).query_pairs(snap_m) if snap_m else set()
    for i, j in sorted(pairs):
        parent[root(j)] = root(i)
    groups = defaultdict(list)
    resolved = {}
    for i, point in enumerate(nodes):
        representative = root(i)
        groups[representative].append(point)
        resolved[point] = representative
    if any(math.dist(a, b) > snap_m for members in groups.values()
           for i, a in enumerate(members) for b in members[i + 1:]):
        raise ValueError("ambiguous chained endpoint match")

    flux = defaultdict(list)
    for a, b, role, flow in branches:
        i, j = resolved[a], resolved[b]
        if i == j:
            raise ValueError("a branch collapses under the endpoint tolerance")
        flux[i].append((role, -flow))
        flux[j].append((role, flow))
    interior, external = [], []
    dangling = 0
    for incident in flux.values():
        balance = sum(q for _, q in incident)
        if len(incident) == 1 and incident[0][0] in {1, 2}:
            external.append(balance)
        else:
            interior.append(balance)
            dangling += len(incident) == 1
    return {"branch_count": len(branches), "node_count": len(groups),
            "boundary_nodes": len(external), "unmarked_terminal_nodes": dangling,
            "nonzero_flow_branches": sum(flow != 0 for _, _, _, flow in branches),
            "endpoint_tolerance_m": snap_m,
            "merged_endpoint_groups": sum(len(g) > 1 for g in groups.values()),
            "max_internal_residual_m3_s": float(max(map(abs, interior), default=0)),
            "net_boundary_flow_m3_s": float(sum(external))}


def audit_schedule(path):
    lengths = []
    segments = 0
    for rec in _entities(path, "DbUgSchedularBranch"):
        count = int(rec[6])
        if count < 2 or len(rec) != count + 13:
            raise ValueError("unsupported schedule branch layout")
        points = _points(rec[7:7 + count])
        lengths.append(math.fsum(math.dist(a, b) for a, b in zip(points, points[1:])))
        segments += count - 1
    return {"branch_count": len(lengths), "segment_count": segments,
            "total_alignment_length_m": math.fsum(lengths)}


def audit_topic_geometry(report):
    """Recompute surface area, face inclination and closed-shell volume from triangles."""
    if report["schema"] != "dmine-topic-geometry/v1":
        raise ValueError("unsupported topic geometry report")
    summaries = []
    for surface in report["surfaces"]:
        vertices = np.asarray(surface["vertices"], dtype=float)
        faces = np.asarray(surface["faces"])
        if (vertices.ndim != 2 or vertices.shape[1] != 3 or len(vertices) < 3
                or not np.isfinite(vertices).all() or faces.ndim != 2 or faces.shape[1] != 3
                or faces.dtype.kind not in "iu" or faces.min() < 0 or faces.max() >= len(vertices)):
            raise ValueError("invalid topic triangle geometry")
        a, b, c = vertices[faces].transpose(1, 0, 2)
        normal = np.cross(b - a, c - a)
        magnitude = np.linalg.norm(normal, axis=1)
        usable = magnitude > 0
        if not usable.any():
            raise ValueError("topic surface has no nondegenerate triangles")
        incline = np.degrees(np.arctan2(np.linalg.norm(normal[usable, :2], axis=1),
                                       np.abs(normal[usable, 2])))
        edges = Counter(tuple(sorted((x, y))) for a_id, b_id, c_id in faces
                        for x, y in ((a_id, b_id), (b_id, c_id), (c_id, a_id)))
        volume = surface["volume_m3"]
        residual = None
        if surface["closed"] and volume and volume > 0:
            origin = vertices[0]
            signed = np.einsum("ij,ij->i", a - origin, np.cross(b - origin, c - origin))
            independent = abs(math.fsum(signed)) / 6
            residual = abs(independent - volume) / volume
        summaries.append({"vertices": len(vertices), "triangles": len(faces), "closed": surface["closed"],
                          "boundary_edges": sum(count == 1 for count in edges.values()),
                          "area_m2": float(math.fsum(magnitude) / 2),
                          "elevation_m": [float(vertices[:, 2].min()), float(vertices[:, 2].max())],
                          "max_face_inclination_deg": float(incline.max()), "native_volume_m3": volume,
                          "volume_relative_residual": residual})
    return summaries


def audit_block_volume(report):
    """Sum cell volumes independently from native cell dimensions and counts."""
    if report["schema"] != "dmine-block-report/v1":
        raise ValueError("unsupported native block report")
    result = {}
    for key in ("full_model", "inside_solid"):
        record = report[key]
        if record is None:
            continue
        dimensions = record["size_counts"]
        if any(any(not math.isfinite(d) or d <= 0 for d in row[:3])
               or type(row[3]) is not int or row[3] < 1 for row in dimensions):
            raise ValueError("invalid native cell dimensions")
        count = sum(n for _, _, _, n in dimensions)
        native = record["volume_m3"]
        if count != record["block_count"] or not math.isfinite(native) or native <= 0:
            raise ValueError("block histogram disagrees with native report")
        independent = math.fsum(x * y * z * n for x, y, z, n in dimensions)
        result[key] = {"block_count": count, "native_volume_m3": native, "l0_volume_m3": independent,
                       "relative_residual": abs(independent - native) / native}
    return result
