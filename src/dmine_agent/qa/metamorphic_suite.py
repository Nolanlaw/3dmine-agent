"""Reproducible MR1–MR6 on known supports, following the reference mining suite."""

import json
import math

import numpy as np

from ..headless.geostat_cross import Variogram, ordinary_kriging, resource_audit
from ..headless.mdb_drillhole import Interval, composite
from ..headless.mesh_firewall import audit_mesh


FACES = np.array([(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
                  (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)])


def box(low=(0, 0, 0), high=(2, 3, 4)):
    x, y, z = np.asarray(low)
    X, Y, Z = np.asarray(high)
    return np.array([(x, y, z), (X, y, z), (X, Y, z), (x, Y, z),
                     (x, y, Z), (X, y, Z), (X, Y, Z), (x, Y, Z)], dtype=float)


def _volume(vertices):
    result = audit_mesh(vertices, FACES)
    if not result["ok"]:
        raise AssertionError(f"metamorphic input failed topology audit: {result}")
    return result["signed_volume"]


def _close(actual, expected):
    np.testing.assert_allclose(actual, expected, atol=1e-9, rtol=1e-9)


def mr1_rigid_invariance():
    vertices = box()
    a = 0.731
    rotation = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    base, transformed = _volume(vertices), _volume(vertices @ rotation + [432000, 3820000, 500])
    _close(transformed, base)
    return {"volume_before": base, "volume_after": transformed}


def mr2_kriging_scale():
    points, grades = box(), [1, 4, 5, 3, 2, 1, 4, 3]
    target = [[1, 1, 1], [1, 2, 2]]
    base = ordinary_kriging(points, grades, target, Variogram("spherical", .1, 4, 5))
    scaled = ordinary_kriging(points * 7, grades, np.asarray(target) * 7, Variogram("spherical", .1, 4, 35))
    for key in ("estimate", "variance", "weights", "R", "KE"):
        _close(base[key], scaled[key])
    return {"estimate": base["estimate"], "scaled_estimate": scaled["estimate"]}


def mr3_plane_partition():
    whole = _volume(box())
    lower = _volume(box(high=(2, 3, 2)))
    upper = _volume(box(low=(0, 0, 2)))
    _close(lower + upper, whole)
    _close(lower, upper)
    return {"whole": whole, "lower": lower, "upper": upper}


def mr4_composite_conservation():
    intervals = [Interval(0, 1, 0), Interval(1, 4, 20), Interval(4, 5, -99), Interval(6, 7, 3)]
    rows = composite(intervals, 2.0)
    recovered = sum(row["sampled_length"] for row in rows)
    grade_length = sum(row["sampled_length"] * (row["grade"] or 0) for row in rows)
    _close([recovered, grade_length], [5, 63])
    _close(sum(row["missing_grade_length"] for row in rows), 1)
    _close(sum(row["gap_length"] for row in rows), 1)
    return {"sampled_length": recovered, "grade_length": grade_length}


def _report(blocks):
    return resource_audit(blocks, standard="GB/T 17766-2020", category="探明资源量", evidence={
        "density_basis": "synthetic bulk density in t/m³",
        "classification_basis": "synthetic class for arithmetic test",
        "economic_extraction_basis": "synthetic input",
    })


def mr5_density_scale():
    blocks = [{"volume_m3": 3, "SG": 2, "grade": 5}, {"volume_m3": 4, "SG": 2.5, "grade": 3}]
    base, after = _report(blocks), _report([block | {"SG": block["SG"] * 3} for block in blocks])
    for key in ("tonnes", "contained_metal_tonnes"):
        _close(after[key], base[key] * 3)
    return {"tonnes": base["tonnes"], "scaled_tonnes": after["tonnes"]}


def mr6_inherited_refinement():
    parent = {"volume_m3": _volume(box()), "SG": 2.5, "grade": 30}
    children = []
    for x, y, z in np.ndindex(2, 2, 2):
        corner = np.array([x, y * 1.5, z * 2.0])
        children.append(parent | {"volume_m3": _volume(box(corner, corner + [1, 1.5, 2]))})
    _close(sum(child["volume_m3"] for child in children), parent["volume_m3"])
    a, b = _report([parent]), _report(children)
    for key in ("tonnes", "contained_metal_tonnes"):
        _close(a[key], b[key])
    return {"parent_tonnes": a["tonnes"], "children_tonnes": b["tonnes"]}


RELATIONS = (mr1_rigid_invariance, mr2_kriging_scale, mr3_plane_partition, mr4_composite_conservation,
             mr5_density_scale, mr6_inherited_refinement)


def run_suite() -> dict:
    return {f"MR{index}": function() for index, function in enumerate(RELATIONS, 1)}


if __name__ == "__main__":
    print(json.dumps(run_suite(), sort_keys=True))
