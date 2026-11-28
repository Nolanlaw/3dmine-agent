from math import sqrt

import pytest

from dmine_agent.baseline import PROJECT, load_baseline, sha256
from dmine_agent.headless.topic_audit import audit_schedule, audit_topic_geometry, audit_ventilation


def fixture_copy(name, relative_source):
    path = PROJECT / ".wave2/demo-topics" / name
    if not path.is_file():
        pytest.skip("requires the approved Wave 2 topic copies")
    assert sha256(path) == load_baseline()[relative_source][2]
    return path


def test_stored_vent_flows_expose_unsnapped_endpoint():
    path = fixture_copy("vent-network.3ds", "demo/专题示例/08_地下采矿/07_通风安全/05_三维通风系统.3ds")
    exact = audit_ventilation(path)
    assert exact["branch_count"] == exact["nonzero_flow_branches"] == 30
    assert exact["node_count"] == 23
    assert exact["unmarked_terminal_nodes"] == 1
    assert exact["max_internal_residual_m3_s"] == 7.786
    joined = audit_ventilation(path, snap_m=.002)
    assert joined["node_count"] == 22
    assert joined["merged_endpoint_groups"] == 1
    assert joined["boundary_nodes"] == 3
    assert joined["unmarked_terminal_nodes"] == 0
    assert joined["net_boundary_flow_m3_s"] == joined["max_internal_residual_m3_s"] == 0


def test_schedule_geometry_from_saved_branch_records():
    path = fixture_copy("ug-schedule.3ds", "demo/专题示例/08_地下采矿/04_地下排产/02_排产.3ds")
    result = audit_schedule(path)
    assert result["branch_count"] == 19
    assert result["segment_count"] == 22
    assert result["total_alignment_length_m"] == pytest.approx(1662.187824796)


def test_topic_surface_area_and_inclination():
    item = {"closed": False, "volume_m3": None, "vertices": [[0, 0, 0], [1, 0, 1], [0, 1, 0]],
            "faces": [[0, 1, 2]]}
    result, = audit_topic_geometry({"schema": "dmine-topic-geometry/v1", "surfaces": [item]})
    assert result["area_m2"] == pytest.approx(sqrt(2) / 2)
    assert result["max_face_inclination_deg"] == pytest.approx(45)
    assert result["boundary_edges"] == 3
    assert result["volume_relative_residual"] is None
