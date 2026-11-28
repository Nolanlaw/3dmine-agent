"""Independent checks for the 2017.5 topic evidence."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from itertools import product
import math
from pathlib import Path
import re

import numpy as np
from scipy.spatial import cKDTree
from shapely import STRtree, area, centroid, get_x, get_y, intersection, polygons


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


def audit_schedule_periods(path, report_path):
    """Read native report totals and reconcile monthly quantities with the saved branches."""
    lines = Path(report_path).read_text(encoding="gb18030").splitlines()
    if "掘进计划报告" not in lines:
        raise ValueError("not a native development schedule report")
    fields = dict(re.split(r"[:=]", line, maxsplit=1) for line in lines if ":" in line or "=" in line)
    try:
        begin, end = (date(*map(int, fields[key].split("-"))) for key in ("开始日期", "结束日期"))
        horizon = int(fields["工程总时间"].removesuffix("天"))
        peak = int(fields["最大活动数"].removesuffix("个"))
        count = int(fields["掘进分枝数目"].removesuffix("个"))
        native_length = float(fields["总长度"].removesuffix("米"))
        native_volume = float(fields["总掘进体积"].removesuffix("立方米"))
    except KeyError as exc:
        raise ValueError(f"missing development schedule field {exc}") from exc
    if (not 0 < horizon <= 36525 or (end - begin).days != horizon or
            not all(math.isfinite(x) and x > 0 for x in (native_length, native_volume))):
        raise ValueError("invalid development schedule totals")

    branches, profiles = [], set()
    for row in _entities(path, "DbUgSchedularBranch"):
        vertices = int(row[6])
        if vertices < 2 or len(row) != vertices + 13:
            raise ValueError("unsupported schedule branch layout")
        points = _points(row[7:7 + vertices])
        length = math.fsum(math.dist(a, b) for a, b in zip(points, points[1:]))
        offset, advance = int(row[1]), float(row[7 + vertices])
        if offset < 0 or not 0 < advance < math.inf or not 0 < length < math.inf:
            raise ValueError("invalid development branch timing")
        branches.append((offset, advance, length))
        profiles.add(tuple(row[2:6]))

    total = math.fsum(length for _, _, length in branches)
    bounds = [(offset, offset + math.ceil(length / advance)) for offset, advance, length in branches]
    events = Counter()
    for start, stop in bounds:
        events[start] += 1
        events[stop] -= 1
    active = actual_peak = 0
    for day in sorted(events):
        active += events[day]
        actual_peak = max(actual_peak, active)
    if (len(branches) != count or len(profiles) != 1 or not bounds or abs(total - native_length) > .01
            or max(b for _, b in bounds) != horizon or actual_peak != peak):
        raise ValueError("saved branches do not reconcile with the uniform-profile native report")
    section_area = native_volume / total
    periods = []
    start = begin
    while start < end:
        next_month = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
        stop = min(next_month, end)
        lo, hi = (start - begin).days, (stop - begin).days
        amount = math.fsum(min(length, max(0, (hi - offset) * rate)) -
                           min(length, max(0, (lo - offset) * rate)) for offset, rate, length in branches)
        periods.append({"from": start.isoformat(), "until": stop.isoformat(),
                        "length_m": amount, "allocated_volume_m3": amount * section_area})
        start = stop
    return {"start_date": begin.isoformat(), "finish_date": end.isoformat(), "duration_days": horizon,
            "peak_active_branches": peak, "branch_count": count, "native_length_m": native_length,
            "native_volume_m3": native_volume, "months": periods}


def audit_pit_report(path):
    """Check the native optimisation table and its reported mass balances."""
    text = Path(path).read_text(encoding="gb18030")
    if not text.startswith("3DMine境界优化报告"):
        raise ValueError("not a native pit optimisation report")
    scenarios = []
    for line in text.splitlines():
        cols = [part.strip() for part in line.split("\t")]
        if len(cols) != 8 or not cols[0].startswith(("优化境界", "嵌套坑_")):
            continue
        floor, volume, ore, rock, total, strip, value = map(float, cols[1:])
        if (not all(map(math.isfinite, (floor, volume, ore, rock, total, strip, value)))
                or min(volume, ore, rock) < 0 or abs(ore + rock - total) > .021):
            raise ValueError("native report mass balance or numeric fields are invalid")
        scenarios.append({"name": cols[0], "floor_m": floor, "volume_m3": volume, "ore_tonnes": ore,
                          "rock_tonnes": rock, "total_tonnes": total, "strip_ratio": strip, "value": value})
    if len(scenarios) < 2 or scenarios[0]["name"] != "优化境界":
        raise ValueError("native report has no result and scenarios")
    return {"optimum": scenarios[0], "scenario_count": len(scenarios) - 1, "scenarios": scenarios}


def read_alignment_strings(path):
    lines = Path(path).read_text(encoding="gb18030").splitlines()
    if len(lines) < 4 or lines[1] != "file_version=3DMine_2009":
        raise ValueError("unsupported native alignment file")
    start = lines.index("0,0,0,0,0,0,0,0,") + 1
    polylines, points = [], []
    for line in lines[start:]:
        if not line.strip() or line == "end_of_model_file":
            break
        row = line.split(",")
        if row[0] == "0":
            if not points:
                raise ValueError("native alignment terminator has no preceding vertices")
            polylines.append({"vertices": points, "closed": len(points) > 2 and points[0] == points[-1]})
            points = []
        else:
            if not row[0].isdigit() or len(row) < 4:
                raise ValueError("invalid native alignment record")
            points.extend(_points([",".join(row[1:4])]))
    if points or not polylines:
        raise ValueError("native alignment has missing polyline terminators")
    return polylines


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
        residual = independent = None
        if surface["closed"] and volume and volume > 0:
            origin = vertices[0]
            signed = np.einsum("ij,ij->i", a - origin, np.cross(b - origin, c - origin))
            independent = abs(math.fsum(signed)) / 6
            residual = abs(independent - volume) / volume
        summaries.append({"vertices": len(vertices), "triangles": len(faces), "closed": surface["closed"],
                          "boundary_edges": sum(count == 1 for count in edges.values()),
                          "non_manifold_edges": sum(count > 2 for count in edges.values()),
                          "xyz_bounds": [vertices.min(axis=0).tolist(), vertices.max(axis=0).tolist()],
                          "area_m2": float(math.fsum(magnitude) / 2),
                          "elevation_m": [float(vertices[:, 2].min()), float(vertices[:, 2].max())],
                          "max_face_inclination_deg": float(incline.max()), "native_volume_m3": volume,
                          "independent_volume_m3": independent, "volume_relative_residual": residual})
    return summaries


def audit_pit_excavation(pit, ground):
    """Integrate the two piecewise-linear elevations over the pit's plan footprint."""
    def planes(surface):
        triangles = np.asarray(surface["vertices"], dtype=float)[np.asarray(surface["faces"])]
        origin = triangles[:, 0]
        edges = triangles[:, 1:] - origin[:, None]
        planar = edges[:, :, :2]
        if not len(triangles) or not np.isfinite(triangles).all() or np.any(np.linalg.det(planar) == 0):
            raise ValueError("pit and terrain must be finite elevation triangulations")
        slopes = np.linalg.solve(planar, edges[:, :, 2, None])[:, :, 0]
        return origin, slopes, polygons(triangles[:, :, :2])

    pit_origin, pit_slopes, pit_tiles = planes(pit)
    ground_origin, ground_slopes, ground_tiles = planes(ground)
    i, j = STRtree(ground_tiles).query(pit_tiles, predicate="intersects")
    shared = intersection(pit_tiles[i], ground_tiles[j])
    weights = area(shared)
    nonempty = weights > 0
    i, j, weights = i[nonempty], j[nonempty], weights[nonempty]
    centers = centroid(shared[nonempty])
    xy = np.stack((get_x(centers), get_y(centers)), axis=1)
    ground_z = ground_origin[j, 2] + np.sum((xy - ground_origin[j, :2]) * ground_slopes[j], axis=1)
    pit_z = pit_origin[i, 2] + np.sum((xy - pit_origin[i, :2]) * pit_slopes[i], axis=1)
    footprint = area(pit_tiles)
    covered = np.bincount(i, weights, minlength=len(footprint))
    if not np.allclose(covered, footprint, rtol=1e-8, atol=1e-8):
        raise ValueError("native terrain does not cover the pit footprint exactly once")
    # A linear height difference integrates exactly as its centroid value times area.
    volume = math.fsum(weights * (ground_z - pit_z))
    return {"footprint_m2": math.fsum(footprint), "terrain_referenced_net_cut_m3": volume}


def audit_alignment_intersections(polylines, surfaces):
    """Check the existing polyline geometry against existing triangle boundaries."""
    segments, intersections, degenerate = 0, 0, 0
    length = []
    bounds = []
    triangles = []
    for surface in surfaces:
        vertices = np.asarray(surface["vertices"], dtype=float)
        a, b, c = vertices[np.asarray(surface["faces"], dtype=int)].transpose(1, 0, 2)
        triangles.append((a, b - a, c - a, np.minimum(np.minimum(a, b), c), np.maximum(np.maximum(a, b), c)))
    for line in polylines:
        points = np.asarray(line["vertices"], dtype=float)
        if not len(points):
            degenerate += 1
            continue
        if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
            raise ValueError("invalid existing polyline geometry")
        bounds.append(points)
        if len(points) < 2:
            degenerate += 1
            continue
        if line["closed"] and not np.array_equal(points[0], points[-1]):
            points = np.vstack((points, points[0]))
        for start, finish in zip(points, points[1:]):
            offset = finish - start
            segments += 1
            length.append(float(np.linalg.norm(offset)))
            low, high = np.minimum(start, finish), np.maximum(start, finish)
            hits = []
            for a, e1, e2, minimum, maximum in triangles:
                mask = ((minimum <= high) & (maximum >= low)).all(axis=1)
                base, b, c = a[mask], e1[mask], e2[mask]
                cross = np.cross(offset, c)
                det = np.einsum("ij,ij->i", b, cross)
                transversal = abs(det) > 1e-12
                origin, b, c, cross, det = (v[transversal] for v in (base, b, c, cross, det))
                rel = start - origin
                u = np.einsum("ij,ij->i", rel, cross) / det
                q = np.cross(rel, b)
                v = (q @ offset) / det
                t = np.einsum("ij,ij->i", c, q) / det
                valid = (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t >= -1e-9) & (t <= 1 + 1e-9)
                hits.extend(round(float(value), 8) for value in t[valid])
            intersections += len(set(hits))
    points = np.concatenate(bounds) if bounds else None
    return {"polylines": len(polylines), "segments": segments, "alignment_length_m": math.fsum(length),
            "xyz_bounds": None if points is None else [points.min(axis=0).tolist(), points.max(axis=0).tolist()],
            "transverse_boundary_intersections": intersections, "degenerate_polylines": degenerate}


def _inside_vertical(points, vertices, faces):
    """Use triangle intersections on shared vertical rays through world-space XYZ."""
    xy, inverse = np.unique(points[:, :2], axis=0, return_inverse=True)
    a, b, c = vertices[faces].transpose(1, 0, 2)
    ab, ac = b - a, c - a
    determinant = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
    low, high = np.minimum(np.minimum(a[:, :2], b[:, :2]), c[:, :2]), np.maximum(
        np.maximum(a[:, :2], b[:, :2]), c[:, :2])
    centre, radius = (low + high) / 2, np.max(high - low, axis=1) / 2
    candidates = cKDTree(xy).query_ball_point(centre, radius + 1e-9, p=np.inf)
    heights = [[] for _ in xy]
    for i, indices in enumerate(candidates):
        if not indices or abs(determinant[i]) < 1e-14:
            continue
        delta = xy[indices] - a[i, :2]
        u = (delta[:, 0] * ac[i, 1] - delta[:, 1] * ac[i, 0]) / determinant[i]
        v = (ab[i, 0] * delta[:, 1] - ab[i, 1] * delta[:, 0]) / determinant[i]
        hits = (u >= -1e-10) & (v >= -1e-10) & (u + v <= 1 + 1e-10)
        z = a[i, 2] + u[hits] * ab[i, 2] + v[hits] * ac[i, 2]
        for ray, height in zip(np.asarray(indices)[hits], z):
            heights[ray].append(round(float(height), 9))
    order = np.argsort(inverse, kind="stable")
    boundaries = np.r_[0, np.cumsum(np.bincount(inverse, minlength=len(xy)))]
    inside = np.zeros(len(points), dtype=bool)
    for i, values in enumerate(heights):
        if values:
            row_ids = order[boundaries[i]:boundaries[i + 1]]
            crossings = np.unique(values)
            inside[row_ids] = np.searchsorted(crossings, points[row_ids, 2], side="right") % 2 != 0
    return inside


def audit_reserve_grid(rows, surfaces, *, divisions, ore_label, default_density):
    """Apply independent geometric sampling and mass-weighted grades to the complete block grid."""
    raw = np.asarray([row[:8] for row in rows], dtype=float)
    if (raw.ndim != 2 or raw.shape[1] != 8 or not np.isfinite(raw).all() or (raw[:, 3:6] <= 0).any()
            or not 1 <= divisions <= 3):
        raise ValueError("invalid reserve block grid")
    centre, size = raw[:, :3], raw[:, 3:6]
    grade, density = raw[:, 6], np.where(raw[:, 7] > 0, raw[:, 7], default_density)
    ore = np.asarray([ore_label in row[8] for row in rows])
    fractions = np.zeros(len(rows), dtype=float)
    offsets = (np.arange(divisions) + .5) / divisions - .5
    for surface in surfaces:
        vertices = np.asarray(surface["vertices"], dtype=float)
        faces = np.asarray(surface["faces"], dtype=int)
        lo, hi = vertices.min(axis=0), vertices.max(axis=0)
        subset, = np.where(((centre + size / 2 >= lo) & (centre - size / 2 <= hi)).all(axis=1))
        if not len(subset):
            continue
        for offset in product(offsets, repeat=3):
            points = centre[subset] + size[subset] * offset
            fractions[subset] += _inside_vertical(points, vertices, faces)
    volume = fractions * np.prod(size, axis=1) / divisions**3
    mass = volume * density
    if not np.any(mass[ore] > 0) or ((grade[ore & (mass > 0)] < 0) | (grade[ore & (mass > 0)] > 100)).any():
        raise ValueError("selected ore mass or grade is invalid")
    ore_tonnes = math.fsum(mass[ore])
    metal_tonnes = math.fsum(mass[ore] * grade[ore] / 100)
    return {"volume_m3": math.fsum(volume), "ore_tonnes": ore_tonnes,
            "other_tonnes": math.fsum(mass[~ore]), "metal_tonnes": metal_tonnes,
            "grade_percent": metal_tonnes * 100 / ore_tonnes,
            "sample_divisions": divisions, "selected_cells": int(np.count_nonzero(volume))}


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
