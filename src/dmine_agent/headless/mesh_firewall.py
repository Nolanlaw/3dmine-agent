"""Closed orientable 2-manifold and triangle contact checks."""

from collections import defaultdict, deque
from itertools import combinations

import numpy as np
from shapely.geometry import LineString, Point, Polygon


def _mesh(vertices, faces):
    points, indices = np.asarray(vertices, dtype=float), np.asarray(faces)
    if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError("vertices must be a finite N×3 array")
    if (indices.ndim != 2 or indices.shape[1] != 3 or len(indices) == 0 or
            indices.dtype.kind not in "iu" or np.any(indices < 0) or np.any(indices >= len(points))):
        raise ValueError("faces must be valid integer triangle indices")
    return points, indices.astype(np.intp, copy=False)


def _topology(faces):
    edges, incident = defaultdict(list), defaultdict(set)
    for index, (a, b, c) in enumerate(faces.tolist()):
        for u, v in ((a, b), (b, c), (c, a)):
            edges[min(u, v), max(u, v)].append((index, u < v))
            incident[u].add(index)
    adjacent = defaultdict(list)
    vertex_links = defaultdict(lambda: defaultdict(set))
    for (u, v), owners in edges.items():
        for (i, forward_i), (j, forward_j) in combinations(owners, 2):
            if i == j:
                continue
            same = forward_i == forward_j
            adjacent[i].append((j, same))
            adjacent[j].append((i, same))
            for vertex in (u, v):
                vertex_links[vertex][i].add(j)
                vertex_links[vertex][j].add(i)
    split = []
    for vertex, around in incident.items():
        pending = [next(iter(around))]
        visited = set(pending)
        while pending:
            for neighbour in vertex_links[vertex][pending.pop()] - visited:
                visited.add(neighbour)
                pending.append(neighbour)
        if visited != around:
            split.append(vertex)
    return edges, adjacent, sorted(split)


def _components(n_faces, adjacent):
    flips, components = {}, []
    orientable = True
    for start in range(n_faces):
        if start in flips:
            continue
        queue, group = deque([start]), []
        flips[start] = False
        while queue:
            face = queue.popleft()
            group.append(face)
            for neighbor, same in adjacent[face]:
                requested = flips[face] ^ same
                if neighbor not in flips:
                    flips[neighbor] = requested
                    queue.append(neighbor)
                elif flips[neighbor] != requested:
                    orientable = False
        components.append(group)
    return components, flips, orientable


def _volumes(triangles, components):
    result = []
    for group in components:
        faces = triangles[group] - triangles[group[0], 0]
        result.append(float(np.einsum("ij,ij->i", faces[:, 0],
                                      np.cross(faces[:, 1], faces[:, 2])).sum() / 6))
    return result


def _inside(probe, triangles):
    # Sum oriented solid angles. The probe is on a different disjoint shell.
    a, b, c = (triangles - probe).transpose(1, 0, 2)
    na, nb, nc = (np.linalg.norm(v, axis=1) for v in (a, b, c))
    numerator = np.einsum("ij,ij->i", a, np.cross(b, c))
    denominator = (na * nb * nc + np.einsum("ij,ij->i", a, b) * nc +
                   np.einsum("ij,ij->i", a, c) * nb + np.einsum("ij,ij->i", b, c) * na)
    return abs(np.arctan2(numerator, denominator).sum()) > np.pi


def _target_windings(triangles, components):
    return [(-1 if sum(_inside(triangles[group[0], 0], triangles[other]) for j, other in enumerate(components)
                       if i != j) % 2 else 1) for i, group in enumerate(components)]


def _segment_hits(source, target):
    """Vectorized Möller–Trumbore edge/triangle tests, three edges per pair."""
    origin = source
    ray = np.roll(source, -1, axis=1) - origin
    edge1, edge2 = target[:, 1] - target[:, 0], target[:, 2] - target[:, 0]
    cross = np.cross(ray, edge2[:, None])
    det = np.sum(edge1[:, None] * cross, axis=2)
    size = np.linalg.norm(edge1, axis=1) * np.linalg.norm(edge2, axis=1)
    active = np.abs(det) > size[:, None] * np.linalg.norm(ray, axis=2) * 1e-12
    inv = np.divide(1, det, out=np.zeros_like(det), where=active)
    shift = origin - target[:, :1]
    u = np.sum(shift * cross, axis=2) * inv
    q = np.cross(shift, edge1[:, None])
    v = np.sum(ray * q, axis=2) * inv
    t = np.sum(edge2[:, None] * q, axis=2) * inv
    active &= (u >= -1e-10) & (v >= -1e-10) & (u + v <= 1 + 1e-10) & (t >= -1e-10) & (t <= 1 + 1e-10)
    return active, origin + np.clip(t, 0, 1)[:, :, None] * ray


def _point_on_shared(point, shared, eps):
    if len(shared) == 0:
        return False
    if len(shared) == 1:
        return np.linalg.norm(point - shared[0]) <= eps
    if len(shared) == 2:
        direction = shared[1] - shared[0]
        t = np.clip(np.dot(point - shared[0], direction) / np.dot(direction, direction), 0, 1)
        return np.linalg.norm(point - (shared[0] + t * direction)) <= eps
    return False  # A duplicate triangle is forbidden.


def _coplanar_hit(left, right, normal, shared, eps):
    axes = [axis for axis in range(3) if axis != np.argmax(np.abs(normal))]
    intersection = Polygon(left[:, axes]).intersection(Polygon(right[:, axes]))
    if intersection.is_empty:
        return False
    if len(shared) == 1:
        return not intersection.difference(Point(shared[0, axes]).buffer(eps * 4)).is_empty
    if len(shared) == 2:
        return not intersection.difference(LineString(shared[:, axes]).buffer(eps * 4)).is_empty
    return True


def _aabb_batches(points, triangles, valid, eps):
    low, high = triangles.min(axis=1), triangles.max(axis=1)
    axis = int(np.argmax(np.ptp(points, axis=0)))
    order = np.flatnonzero(valid)
    order = order[np.argsort(low[order, axis], kind="stable")]
    starts = low[order, axis]
    first, second = [], []
    for k, i in enumerate(order):
        end = np.searchsorted(starts, high[i, axis] + eps, side="right")
        candidates = order[k + 1:end]
        candidates = candidates[((low[candidates] <= high[i] + eps) &
                                 (high[candidates] >= low[i] - eps)).all(axis=1)]
        first.extend([i] * len(candidates))
        second.extend(candidates)
        if len(first) >= 32768:
            yield np.asarray(first), np.asarray(second)
            first, second = [], []
    if first:
        yield np.asarray(first), np.asarray(second)


def _intersections(points, indices, triangles, normal, valid, eps):
    contacts = []
    for i, j in _aabb_batches(points, triangles, valid, eps):
        left, right = triangles[i], triangles[j]
        hits_a, coords_a = _segment_hits(left, right)
        hits_b, coords_b = _segment_hits(right, left)
        plane_distances = np.einsum("ijk,ik->ij", right - left[:, :1], normal[i])
        coplanar = np.max(np.abs(plane_distances), axis=1) <= eps
        for k in np.flatnonzero(coplanar | hits_a.any(axis=1) | hits_b.any(axis=1)):
            shared = points[np.intersect1d(indices[i[k]], indices[j[k]])]
            if coplanar[k]:
                hit = _coplanar_hit(left[k], right[k], normal[i[k]], shared, eps)
            else:
                hits = np.concatenate((coords_a[k, hits_a[k]], coords_b[k, hits_b[k]]))
                hit = any(not _point_on_shared(point, shared, eps * 4) for point in hits)
            if hit:
                contacts.append(tuple(sorted((int(i[k]), int(j[k])))))
    return sorted(contacts)


def audit_mesh(vertices, faces, *, tolerance=None) -> dict:
    points, indices = _mesh(vertices, faces)
    points = points - points[indices[0, 0]]
    triangles = points[indices]
    scale = float(np.max(np.ptp(points[indices.ravel()], axis=0)))
    eps = max(scale * 1e-10, 1e-15) if tolerance is None else float(tolerance)
    if not np.isfinite(eps) or eps <= 0:
        raise ValueError("a positive length tolerance is required")
    cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    area2 = np.linalg.norm(cross, axis=1)
    max_edge = np.max(np.linalg.norm(np.roll(triangles, -1, axis=1) - triangles, axis=2), axis=1)
    valid = area2 > eps * max_edge
    normal = np.divide(cross, area2[:, None], out=np.zeros_like(cross), where=valid[:, None])
    edges, adjacent, split = _topology(indices)
    components, _, orientable = _components(len(indices), adjacent)
    opened = [edge for edge, owners in edges.items() if len(owners) == 1]
    nonmanifold = [edge for edge, owners in edges.items() if len(owners) > 2]
    winding = [edge for edge, owners in edges.items() if len(owners) == 2 and owners[0][1] == owners[1][1]]
    intersections = _intersections(points, indices, triangles, normal, valid, eps)
    degenerate = np.flatnonzero(~valid).tolist()
    geometry_valid = orientable and not (opened or nonmanifold or split or degenerate or intersections)
    watertight = not (opened or nonmanifold or split or degenerate)
    volumes = _volumes(triangles, components) if watertight and not winding else []
    reversed_shells = []
    if geometry_valid and not winding:
        for index, (volume, sign) in enumerate(zip(volumes, _target_windings(triangles, components))):
            if volume * sign <= eps ** 3:
                reversed_shells.append(index)
    accepted = geometry_valid and not (winding or reversed_shells)
    return {"ok": accepted, "watertight": watertight, "orientable": orientable,
            "open_edges": sorted(opened), "nonmanifold_edges": sorted(nonmanifold),
            "nonmanifold_vertices": split, "zero_area_faces": degenerate,
            "self_intersections": intersections, "winding_edges": sorted(winding),
            "reversed_shells": reversed_shells, "components": len(components),
            "component_signed_volumes": volumes, "signed_volume": sum(volumes) if volumes else None}


def repair_winding(vertices, faces, *, tolerance=None) -> np.ndarray:
    points, indices = _mesh(vertices, faces)
    report = audit_mesh(points, indices, tolerance=tolerance)
    if not (report["watertight"] and report["orientable"]) or report["self_intersections"]:
        raise ValueError("winding repair requires closed, non-degenerate, non-intersecting shells")
    _, adjacency, _ = _topology(indices)
    groups, flips, _ = _components(len(indices), adjacency)
    fixed = indices.copy()
    for face, flip in flips.items():
        if flip:
            fixed[face] = fixed[face, ::-1]
    triangles = points[fixed]
    for group, volume, sign in zip(groups, _volumes(triangles, groups), _target_windings(triangles, groups)):
        if volume * sign < 0:
            fixed[group] = fixed[group, ::-1]
    if not audit_mesh(points, fixed, tolerance=tolerance)["ok"]:
        raise ValueError("mesh did not pass after winding repair")
    return fixed


def normalize_contour(vertices, *, clockwise=False) -> np.ndarray:
    contour = np.asarray(vertices, dtype=float)
    if contour.ndim != 2 or contour.shape[1] != 2 or not np.isfinite(contour).all():
        raise ValueError("contour must be a finite N×2 array")
    if len(contour) and np.array_equal(contour[0], contour[-1]):
        contour = contour[:-1]
    if len(contour) < 3 or len(np.unique(contour, axis=0)) != len(contour):
        raise ValueError("simple contour requires at least three distinct vertices")
    polygon = Polygon(contour)
    if not polygon.is_valid or polygon.area == 0:
        raise ValueError("contour is self-intersecting or degenerate")
    return (contour[::-1] if polygon.exterior.is_ccw == clockwise else contour).copy()
