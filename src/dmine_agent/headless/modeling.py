"""Independent geometry checks for fresh VisualMine modeling products."""

from collections import Counter
from math import ceil, floor, fsum

import numpy as np
from scipy.spatial import Delaunay
from shapely.geometry import LineString, Polygon
from shapely.ops import triangulate, unary_union

from .mesh_firewall import audit_mesh, repair_winding
from .topic_audit import audit_topic_geometry, read_alignment_strings

MODEL_TOLERANCE_M = 2e-5


def one_surface(report):
    summaries = audit_topic_geometry(report)
    if len(summaries) != 1:
        raise ValueError("expected one native surface")
    return report["surfaces"][0], summaries[0]


def verify_surface_reopen(first, second):
    source, _ = one_surface(first)
    reopened, summary = one_surface(second)
    if source["closed"] != reopened["closed"] or source["faces"] != reopened["faces"]:
        raise ValueError("fresh native surface topology changed on reopen")
    original = np.asarray(source["vertices"])
    current = np.asarray(reopened["vertices"])
    if original.shape != current.shape:
        raise ValueError("fresh native surface vertex count changed on reopen")
    drift = float(np.max(np.linalg.norm(original - current, axis=1)))
    if drift > MODEL_TOLERANCE_M:
        raise ValueError(f"native surface drift {drift:g} m exceeds export precision")
    return summary | {"coordinate_drift_m": drift}


def strings(path):
    return [np.asarray(row["vertices"], dtype=float)[:, [1, 0, 2]] for row in read_alignment_strings(path)]


def verify_strings_reopen(first, second):
    left, right = strings(first), strings(second)
    if len(left) != len(right) or any(a.shape != b.shape for a, b in zip(left, right)):
        raise ValueError("native string topology changed on reopen")
    drift = max(float(np.max(np.linalg.norm(a - b, axis=1))) for a, b in zip(left, right, strict=True))
    if drift > MODEL_TOLERANCE_M:
        raise ValueError(f"native strings drifted {drift:g} m on reopen")
    return right, drift


def terrain(points, surface):
    sites = np.asarray(points, dtype=float)
    vertices = np.asarray(surface["vertices"])
    by_point = {tuple(point): i for i, point in enumerate(sites)}
    if len(sites) != len(vertices) or len(by_point) != len(sites) or set(map(tuple, vertices)) != by_point.keys():
        raise ValueError("native terrain vertices differ from the surveyed spot elevations")
    faces = {tuple(sorted(by_point[tuple(vertices[i])] for i in face)) for face in surface["faces"]}
    expected = {tuple(sorted(face)) for face in Delaunay(sites[:, :2]).simplices}
    if faces != expected:
        raise ValueError("native terrain and independent XY triangulation differ")
    return {"vertices": len(vertices), "triangles": len(faces),
            "elevation_m": [float(sites[:, 2].min()), float(sites[:, 2].max())]}


def contours(lines, elevation, step):
    levels = sorted({float(np.median(line[:, 2])) for line in lines})
    low, high = elevation
    expected = [i * step for i in range(ceil(low / step), floor(high / step) + 1) if low < i * step < high]
    if any(np.ptp(line[:, 2]) > MODEL_TOLERANCE_M for line in lines) or levels != expected:
        raise ValueError("native contour levels disagree with the interior terrain elevations")
    return {"polylines": len(lines), "levels_m": levels, "spacing_m": step}


def section(surface, lines):
    points = np.concatenate(lines)
    northing = float(np.median(points[:, 1]))
    if np.max(np.abs(points[:, 1] - northing)) > MODEL_TOLERANCE_M:
        raise ValueError("native section is outside the specified east-west slice")
    triangles = np.asarray(surface["vertices"])[np.asarray(surface["faces"])]
    segments = []
    for triangle in triangles:
        intersections = {}
        for start, end in zip(triangle, np.roll(triangle, -1, axis=0), strict=True):
            a, b = start[1] - northing, end[1] - northing
            if a == 0:
                intersections[tuple(start[[0, 2]])] = None
            if a * b < 0:
                xyz = start + (end - start) * (a / (a - b))
                intersections[tuple(xyz[[0, 2]])] = None
        if len(intersections) == 2:
            segments.append(LineString(list(intersections)))
    native = unary_union([LineString(line[:, [0, 2]]) for line in lines])
    independent = unary_union(segments)
    if independent.is_empty or native.is_empty:
        raise ValueError("section does not intersect the source shell")
    deviation = float(native.hausdorff_distance(independent))
    if deviation > .02:
        raise ValueError(f"native lines disagree with L0 section by {deviation:g} m")
    return {"polylines": len(lines), "northing_m": northing, "length_m": native.length,
            "independent_length_m": independent.length, "hausdorff_m": deviation}


def tunnel(surface, summary):
    report = audit_mesh(surface["vertices"], surface["faces"])
    if not (surface["closed"] and report["watertight"] and report["orientable"]) or report["self_intersections"]:
        raise ValueError(f"native tunnel failed manifold or self-intersection audit: {report}")
    faces = repair_winding(surface["vertices"], surface["faces"])
    checked = audit_mesh(surface["vertices"], faces)
    volume = summary["native_volume_m3"]
    residual = abs(checked["signed_volume"] - volume) / volume
    if not checked["ok"] or residual > 1e-6:
        raise ValueError(f"native tunnel volume or winding differs: {residual:g}")
    return {"native_volume_m3": volume, "independent_volume_m3": checked["signed_volume"],
            "volume_relative_residual": residual, "self_intersections": 0,
            "watertight": True, "l0_winding_normalized": not report["ok"]}


def bench(surface, rings):
    """Check that the slope connects the exact toe and crest, then integrate the capped volume."""
    toe, crest = sorted(rings, key=lambda ring: float(np.mean(ring[:, 2])))
    if not all(np.array_equal(ring[0], ring[-1]) for ring in (toe, crest)):
        raise ValueError("bench toe and crest must be closed rings")
    polygons = [Polygon(ring[:, :2]) for ring in (toe, crest)]
    if not all(p.is_valid and p.area > 0 for p in polygons) or not polygons[1].covers(polygons[0]):
        raise ValueError("bench crest must enclose its toe footprint")
    vertices, faces = np.asarray(surface["vertices"]), np.asarray(surface["faces"])
    edges = Counter(tuple(sorted((int(a), int(b)))) for face in faces
                    for a, b in zip(face, np.roll(face, -1), strict=True))
    boundary = {v for edge, uses in edges.items() if uses == 1 for v in edge}
    if any(uses > 2 for uses in edges.values()) or len(boundary) != len(toe) + len(crest) - 2:
        raise ValueError("native bench mesh has unexpected rim topology")
    cap_faces = []
    for ring, polygon in zip((toe, crest), polygons, strict=True):
        distances = np.linalg.norm(ring[:-1, None] - vertices, axis=2)
        ids = distances.argmin(axis=1)
        if any(i not in boundary for i in ids) or np.max(distances[np.arange(len(ids)), ids]) > MODEL_TOLERANCE_M:
            raise ValueError("native bench rim differs from the design boundaries")
        lookup = {tuple(point[:2]): int(i) for point, i in zip(ring[:-1], ids, strict=True)}
        triangles = [triangle for triangle in triangulate(polygon) if polygon.covers(triangle)]
        if abs(fsum(triangle.area for triangle in triangles) - polygon.area) > 1e-6:
            raise ValueError("bench cap triangles do not cover the footprint")
        cap_faces.extend([lookup[point] for point in list(triangle.exterior.coords)[:3]] for triangle in triangles)

    mesh = np.concatenate((faces, np.asarray(cap_faces)))
    # The native rim is saved on a 10 μm coordinate grid. Near-parallel
    # cap/side intersections at common vertices need the readback tolerance.
    initial = audit_mesh(vertices, mesh, tolerance=MODEL_TOLERANCE_M)
    if not initial["watertight"] or initial["self_intersections"]:
        raise ValueError("design slope and caps do not make a closed earthwork envelope")
    oriented = repair_winding(vertices, mesh, tolerance=MODEL_TOLERANCE_M)
    triangles = vertices[oriented]
    origin = triangles[0, 0]
    a, b, c = (triangles - origin).transpose(1, 0, 2)
    volume = fsum(np.einsum("ij,ij->i", a, np.cross(b, c))) / 6
    integral = fsum(triangles[:, :, 2].mean(axis=1) * np.cross(b - a, c - a)[:, 2]) / 2
    if volume <= 0 or abs(integral - volume) / volume > 1e-6:
        raise ValueError("bench earthwork volume disagrees with the signed vertical integral")
    return {"toe_area_m2": polygons[0].area, "crest_area_m2": polygons[1].area,
            "height_m": float(np.mean(crest[:, 2]) - np.mean(toe[:, 2])),
            "elevation_m": [float(vertices[:, 2].min()), float(vertices[:, 2].max())],
            "earthwork_envelope_m3": volume, "vertical_integral_m3": integral,
            "intersection_tolerance_m": MODEL_TOLERANCE_M,
            "rim_vertices": len(boundary)}
