"""Readback of Surpac topology and the scoped native command policy."""

import csv
import json
from struct import Struct

import pytest

from dmine_agent.baseline import PROJECT
from dmine_agent.camel_ir import MODELING_INPUTS
from dmine_agent.command_registry import CommandRegistry, RESTRICTED
from dmine_agent.executors.ports import Route
from dmine_agent.interchange.vectors import (dtm_neighbours, read_dtm, read_str, surpac_xy_checksum,
                                            write_dtm, write_str)
from dmine_agent.qa.qualification import model_acceptance
from dmine_agent.sdk import MineClient, Workspace
from dmine_agent.surfaces import PROFILES, list_bytes


SURPAC = PROJECT.parent / "surpac-ab"
SURPAC_CASES = (
    ("deliverables/SurpacAgent-0.3.3/runs/surpac-session/sp-88d5fd21b1962ca16dc87861/"
     "cmd-build-dtm-1793059330960/surface", "9020400000"),
    ("data/raw/course-bundle-v0/实习3/合并解译线", "1038891000"),
    ("deliverables/surpac-agent-github/runs/real_mine_autonomous_ws/ore1", "8078843500"),
    ("deliverables/surpac-agent-github/runs/live_shadow_pq_and_2024_drill/"
     "pq03_live_solid/pq03_box", "4420400000"),
)


def sample_points(raw):
    header, origin, records = raw.split(b"\n", 2)
    if records.startswith(bytes(5)):
        assert records.endswith(bytes(28) + b"END\0")
        record = Struct(">iddd")
        offset, end = 5, len(records) - 32
        while offset < end:
            string, y, x, z = record.unpack_from(records, offset)
            offset = records.index(b"\0", offset + record.size) + 1
            if string:
                yield x, y, z
        assert offset == end
    else:
        for string, y, x, z, *_ in csv.reader(records.decode("gb18030").splitlines()):
            if int(string):
                yield float(x), float(y), float(z)


@pytest.mark.parametrize(("relative", "expected"), SURPAC_CASES, ids=("surface", "section", "ore", "box"))
def test_surpac_reference_checksum(relative, expected):
    stem = SURPAC / relative
    string = stem.with_suffix(".str").read_bytes()
    header = stem.with_suffix(".dtm").read_bytes().split(b"\n", 1)[0]
    assert header.split(b",", 1)[1].decode("ascii").strip() == expected + ";algorithm=standard;fields=x,y"
    assert surpac_xy_checksum(sample_points(string)) == expected


@pytest.mark.parametrize(("relative", "archived_discrepancies"), [
    (SURPAC_CASES[0][0], []),
    (SURPAC_CASES[1][0], [(1, i) for i in (17, 20, 31, 99, 100, 101, 102, 103, 104)]),
    (SURPAC_CASES[2][0], []),
], ids=("surface", "section", "ore"))
def test_surpac_reference_adjacency(relative, archived_discrepancies):
    rows = csv.reader((SURPAC / relative).with_suffix(".dtm").read_text(encoding="gb18030").splitlines())
    groups = []
    for row in rows:
        if not row:
            continue
        if row[0].strip() == "TRISOLATION":
            groups.append([])
        elif groups and row[0].strip().isdigit():
            groups[-1].append([int(cell) for cell in row[:7]])
    assert groups
    differences = []
    for i, group in enumerate(groups, 1):
        assert [row[0] for row in group] == list(range(1, len(group) + 1))
        computed = dtm_neighbours([row[1:4] for row in group])
        differences.extend((i, row[0]) for row, expected in zip(group, computed, strict=True) if row[4:] != expected)
    assert differences == archived_discrepancies


def test_surpac_shared_edges_boundary_and_legacy_readback():
    points = [[0.0, 0.0, 2], [10.0, 0.0, 2.5], [10.0, 10.0, 3], [0.0, 10.0, 4]]
    faces = [[0, 1, 2], [0, 2, 3]]
    assert dtm_neighbours(faces) == [[0, 0, 2], [1, 0, 0]]
    string = write_str("g1", points, "mesh", "ascii")
    assert string.endswith(b"0, 0.000, 0.000, 0.000,\r\n0, 0.000, 0.000, 0.000, END\r\n")
    assert read_str(string, "mesh", "ascii") == points
    native = write_dtm("g1", points, faces, "ascii")
    assert read_dtm(native, "g1", points, "ascii") == faces
    with pytest.raises(ValueError, match="checksum"):
        read_dtm(native, "g1", [[1.0, 0.0, 2], *points[1:]], "ascii")
    with pytest.raises(ValueError, match="neighbour"):
        read_dtm(native.replace(b"0, 0, 2, ", b"0, 0, 0, "), "g1", points, "ascii")
    legacy = (b"g1.str,0;algorithm=standard;fields=x,y\r\n0,0,0,0,END\r\nOBJECT,1,\r\n"
              b"TRISOLATION,1,neighbours=no,validated=false,algorithm=standard\r\n"
              b"1,1,2,3,0,0,0,\r\n2,1,3,4,0,0,0,\r\nEND\r\n")
    assert read_dtm(legacy, "g1", points, "ascii") == faces


def test_surpac_closed_mesh_and_nonmanifold_rejection():
    points = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [0, 0, -1]]
    tetrahedron = [[0, 2, 1], [0, 1, 3], [1, 2, 3], [2, 0, 3]]
    assert all(all(row) for row in dtm_neighbours(tetrahedron))
    assert b"closed=yes,direction=solid" in write_dtm("g1", points, tetrahedron, "ascii")
    with pytest.raises(ValueError, match="more than two"):
        dtm_neighbours([*tetrahedron, [0, 1, 4]])


def test_wave5_unrestricts_only_named_geometry_and_grade_commands():
    expected = {
        "AppServerM8": ("PitBlastOreShap", "PitBlastVoronoiPlot", "PitIBlastDatabaseGradeGrid",
                        "PitIBlastDatabaseImportData", "PitIBlastDatabaseNew", "PitIBlastDatabasePlotting"),
        "AppServerM10Ext": ("CreareArc3By3HPoint", "CreateMinedStopeBoundary", "CreateStopeSolid",
                            "CreateVerticalPointByHeight", "DefineMineDate", "DrawVShap", "PlaneReport",
                            "SetStopeOffsetDist"),
    }
    registry = CommandRegistry()
    ledger = json.loads((PROJECT / "data/reachability-ledger.json").read_bytes())
    rows = {row["key"]: row for row in ledger["commands"] if row["kind"] == "command"}
    for namespace, leaves in expected.items():
        for command in leaves:
            key = f"{namespace}::{command}"
            assert not registry.commands[key]
            assert rows[key]["route"] == "L1" and rows[key]["status"] != RESTRICTED
    for key in rows:
        if key.startswith("AppServerM18::") or (
                key.startswith("AppServerM10Ext::") and key.split("::")[1] not in expected["AppServerM10Ext"]):
            assert registry.commands[key] and rows[key]["status"] == RESTRICTED


@pytest.fixture(scope="module")
def delivered_models():
    return model_acceptance()["cases"]


@pytest.mark.parametrize("operation", list(MODELING_INPUTS))
def test_wave5_plan_and_independent_native_receipt(operation, delivered_models):
    topic = operation.removeprefix("workflow.").removesuffix("@1")
    fixture = delivered_models[topic]["fixture"]
    receipt = delivered_models[topic]["receipt"]
    source = PROJECT / fixture["working"]["path"]
    assert operation not in Workspace.demo(source.parent).operations
    with Workspace.native(source.parent) as workspace:
        client = MineClient(workspace)
        assert workspace.operations[operation].route == Route.L1
        plan = client.plan("Wave5-compile", [operation]).add(
            "model", operation, inputs={"file_ref": f"work://drawing/{source.name}"})
        compiled = workspace.compile(plan.as_dict())
        assert not compiled.elicitation
        assert compiled.nodes[0].op == receipt["inputs"]["operation"]
    assert len(set(receipt["native_pids"])) >= 2
    assert {profile: len(tools) for profile, tools in PROFILES.items()} == {
        "compact": 15, "hybrid": 22, "code_mode": 4}
    assert list_bytes("hybrid") < 22000
