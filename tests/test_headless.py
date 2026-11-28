from io import BytesIO
import math
from pathlib import Path

import numpy as np
import pytest

from dmine_agent.headless.blk_parser import audit_native, block_text_stats
from dmine_agent.headless.crs_guard import (SpatialReference, assert_same_crs, audit_dxf, check_point,
                                           read_sidecar, reproject, write_sidecar)
from dmine_agent.headless.geostat_cross import (Variogram, experimental_variogram, fit_variogram, idw,
                                                ordinary_kriging, resource_audit, swath_compare, swath_figure)
from dmine_agent.headless.mdb_drillhole import (Interval, Station, audit_mdb, composite, interval_issues,
                                                minimum_curvature, read_mdb)
from dmine_agent.headless.mesh_firewall import audit_mesh, normalize_contour, repair_winding
from dmine_agent.qa.metamorphic_suite import FACES, RELATIONS, box

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / ".wave1/demo"


@pytest.mark.parametrize("relation", RELATIONS, ids=[f"MR{i}" for i in range(1, 7)])
def test_metamorphic(relation):
    assert relation()


def test_spe84246_quarter_circle_and_zero_dogleg():
    trace = minimum_curvature((100, 200, 500), [Station(0, 90, -90), Station(30, 90, 0)], end_depth=45)
    radius = 60 / math.pi
    assert trace[1]["enr"] == pytest.approx((100 + radius, 200, 500 - radius))
    assert trace[1]["dogleg_deg"] == pytest.approx(90)
    assert trace[2]["enr"] == pytest.approx((115 + radius, 200, 500 - radius))
    assert trace[2]["dls_deg_per_30m"] == 0


def test_intervals_gaps_overlap_sentinel_and_zero():
    rows = [Interval(0, 1, 0), Interval(1, 2, -99), Interval(3, 5, 18)]
    assert interval_issues(rows)["gaps"] == [(2, 3)]
    bins = composite(rows, 1)
    assert [row["grade"] for row in bins] == [0.0, None, None, 18.0, 18.0]
    assert bins[1]["missing_grade_length"] == 1
    assert bins[2]["gap_length"] == 1
    invalid = rows + [Interval(1.5, 3.5, 10)]
    assert interval_issues(invalid)["overlaps"] == [(1.5, 2), (3, 3.5)]
    with pytest.raises(ValueError, match="overlap"):
        composite(invalid, 1)


def test_firewall_hole_and_nonmanifold():
    vertices = box()
    report = audit_mesh(vertices, FACES[:-1])
    assert not report["ok"] and len(report["open_edges"]) == 3
    assert not audit_mesh(vertices, np.vstack((FACES, FACES[0])))["ok"]
    with pytest.raises(ValueError, match="closed"):
        repair_winding(vertices, FACES[:-1])


def test_firewall_closed_mesh_self_intersection():
    vertices = np.vstack((box(), box((1, 1, 1), (3, 4, 5))))
    faces = np.vstack((FACES, FACES + 8))
    report = audit_mesh(vertices, faces)
    assert report["watertight"] and not report["ok"] and report["self_intersections"]
    with pytest.raises(ValueError, match="non-intersecting"):
        repair_winding(vertices, faces)


def test_firewall_coplanar_overlap():
    vertices = [[0, 0, 0], [2, 0, 0], [0, 2, 0], [1, 0, 0], [3, 0, 0], [1, 2, 0]]
    assert audit_mesh(vertices, [[0, 1, 2], [3, 4, 5]])["self_intersections"] == [(0, 1)]


def test_firewall_disconnected_vertex_link():
    vertices = np.vstack((box(), box((-2, -3, -4), (0, 0, 0))))
    adjacent = np.where(FACES == 6, 0, FACES + 8)
    assert audit_mesh(vertices, np.vstack((FACES, adjacent)))["nonmanifold_vertices"] == [0]


def test_firewall_zero_area_and_winding():
    vertices = box()
    assert audit_mesh(vertices, [[0, 1, 1]])["zero_area_faces"] == [0]
    invalid = FACES.copy()
    invalid[0] = invalid[0, ::-1]
    assert audit_mesh(vertices, invalid)["winding_edges"]
    fixed = repair_winding(vertices, invalid)
    assert audit_mesh(vertices, fixed)["signed_volume"] == pytest.approx(24)
    nested = np.vstack((vertices, box((.5, .5, .5), (1.5, 1.5, 1.5))))
    nested_faces = np.vstack((FACES, FACES + 8))
    normalized = audit_mesh(nested, repair_winding(nested, nested_faces))
    assert normalized["component_signed_volumes"] == pytest.approx([24, -1])


def test_contour_reverses_and_rejects_crossing():
    result = normalize_contour([(0, 0), (2, 0), (2, 2), (0, 2), (0, 0)], clockwise=True)
    assert np.linalg.det([result[1] - result[0], result[2] - result[0]]) < 0
    with pytest.raises(ValueError, match="intersecting"):
        normalize_contour([(0, 0), (2, 2), (2, 0), (0, 2)])


def test_cgcs2000_false_easting_firewall_and_explicit_conversion(tmp_path):
    zone, central = SpatialReference(4528), SpatialReference(4549)
    with pytest.raises(ValueError, match="40,000,000"):
        assert_same_crs(zone, central)
    with pytest.raises(ValueError, match="prefix"):
        check_point((500000, 4000000, 30), zone)
    with pytest.raises(ValueError, match="prefix"):
        check_point((40500000, 4000000, 30), central)
    assert reproject((40500000, 4000000, 30), zone, central) == pytest.approx((500000, 4000000, 30))
    sidecar = tmp_path / "site.crs.json"
    write_sidecar(sidecar, zone)
    assert read_sidecar(sidecar) == zone and zone.metadata()["false_easting_m"] == 40500000
    geo = SpatialReference(4490, "LON_LAT_Z_UP", "degree")
    assert reproject((120, 37, 20), geo, zone)[0] == pytest.approx(40500000)


def test_dxf_unit_and_encoding_guards(tmp_path):
    file = tmp_path / "sample.dxf"
    content = "0\nSECTION\n2\nHEADER\n9\n$INSUNITS\n70\n6\n9\n$DWGCODEPAGE\n3\nANSI_936\n0\nENDSEC\n999\n矿体\n0\nEOF\n"
    file.write_bytes(content.encode("gb18030"))
    assert audit_dxf(file, SpatialReference(4549))["insunits"] == 6
    file.write_bytes(content.replace("\n70\n6\n", "\n70\n4\n").encode("gb18030"))
    with pytest.raises(ValueError, match="INSUNITS"):
        audit_dxf(file, SpatialReference(4549))
    file.write_bytes(content.encode("gb18030") + b"\x81")
    with pytest.raises(UnicodeDecodeError):
        audit_dxf(file, SpatialReference(4549))


def test_density_firewall_rejects_partial_coverage():
    blocks = [{"volume_m3": 20, "SG": 2.5, "grade": 15}, {"volume_m3": 30, "grade": 18}]
    evidence = dict(density_basis="dry measured bulk", classification_basis="test model",
                    economic_extraction_basis="screened shell", competent_person="test field")
    for standard, category in (("GB/T 17766-2020", "控制资源量"), ("JORC 2012", "Indicated")):
        report = resource_audit(blocks, standard=standard, category=category, evidence=evidence)
        assert report["status"] == "blocked" and report["tonnes"] is None
        assert report["sg_volume_coverage"] == .4 and report["missing_evidence"] == ["SG"]
        result = resource_audit([blocks[0]], standard=standard, category=category, evidence=evidence)
        assert result["tonnes"] == 50 and result["contained_metal_tonnes"] == 7.5
    bad_reserve = resource_audit([blocks[0]], standard="JORC 2012", category="Proved", evidence=evidence | {
        "source_resource_category": "Inferred", "technical_study": "PFS", "modifying_factors": "assessed"})
    assert bad_reserve["tonnes"] is None and "eligible_source_resource_category" in bad_reserve["missing_evidence"]


@pytest.mark.parametrize("model", ["spherical", "exponential"])
def test_variogram_known_parameters_and_empirical(model):
    points = np.array([[0, 0, 0], [1, 0, 0], [3, 0, 0]])
    lags = experimental_variogram(points, [2, 4, 10], bins=3)
    assert sum(row["pairs"] for row in lags) == 3
    assert sum(row["pairs"] * row["gamma"] for row in lags) == 52
    true_model = Variogram(model, .3, 2.7, 4)
    synthetic = [{"lag": x, "gamma": float(true_model.semivariance(x)), "pairs": 20}
                 for x in np.linspace(.1, 9, 20)]
    result = fit_variogram(synthetic, model)
    assert result["weighted_rmse"] < 1e-7
    assert result["variogram"]["range"] == pytest.approx(4, rel=2e-5)


def test_ok_idw_qkna_and_swath():
    points = [[0, 0, 0], [1, 0, 0], [3, 0, 0]]
    grades = [10, 20, 40]
    model = Variogram("spherical", 0, 1, 10)
    exact = ordinary_kriging(points, grades, [points[0]], model)
    assert exact["estimate"] == pytest.approx(10)
    assert exact["KE"] == pytest.approx(1)
    assert exact["R"] == pytest.approx(1)
    outside = ordinary_kriging(points, grades, [[.5, 0, 0]], model)
    assert sum(outside["weights"]) == pytest.approx(1) and outside["negative_weights"] >= 1
    assert idw(points, grades, [[.5, 0, 0]], neighbors=2) == [15]
    swath = swath_compare(points, grades, points, [11, 22, 33], bins=2)
    assert [(row["observed_n"], row["bias"]) for row in swath["X"]] == [(2, 1.5), (1, -7)]
    assert len(swath["Y"]) == len(swath["Z"]) == 1
    figure = swath_figure(swath, value_label="TFe (%)")
    image = BytesIO()
    figure.savefig(image, format="png")
    assert image.getvalue()[:8] == b"\x89PNG\r\n\x1a\n"
    assert [a.get_xlabel() for a in figure.axes] == ["X", "Y", "Z"]


def test_real_native_sample_headers_and_xyz_stats(tmp_path):
    blk = audit_native(DEMO / "02_块体模型.blk")
    assert (blk["format"], blk["decoded_bytes"]) == ("3DMine_Block_Model_2.0", 142)
    assert [field["name"] for field in blk["fields"]] == ["TFe", "类型", "比重"]
    solid = audit_native(DEMO / "07_矿体.3dm")
    assert (solid["first_entity_class"], solid["decoded_bytes"]) == ("AcDbFace", 29)
    strings = audit_native(DEMO / "08_矿体线.3ds")
    assert strings["vertex_records"] == 1697 and strings["style_records"] == 3
    export = tmp_path / "blocks.txt"
    export.write_text("X,Y,Z,TFe,SG\n0,1,2,-99,2.3\n1,2,3,0,2.7\n", encoding="gb18030")
    assert block_text_stats(export)["statistics"]["tfe"] == {
        "count": 1, "missing": 1, "min": 0, "max": 0, "mean": 0}


def test_real_mdb_reads_all_rows_and_audits():
    sample = DEMO / "00_数据库.mdb"
    tables = read_mdb(sample)
    assert len(tables) == 9 and sum(len(table["rows"]) for table in tables.values()) == 2447
    assert set(tables["化验表"]["columns"]) == {"工程号", "从", "至", "TFe", "TFe111", "TFe55"}
    doc = audit_mdb(sample)
    assert doc["row_counts"]["测斜表"] == 45 and len(doc["traces"]) == 43
    assert not doc["survey_issues"] and len(doc["composites"]) == 32
    issues = doc["interval_findings"]["化验表"]
    assert issues["ZK6"]["invalid_intervals"] == [
        {"start": 148.26, "end": 140.9, "reason": "invalid From-To interval"}]
    assert "ZK6" not in doc["composites"]
    assert sum(len(row["gaps"]) for row in issues.values()) == 78
