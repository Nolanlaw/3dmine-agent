from copy import deepcopy
import json
from pathlib import Path

import pytest

from dmine_agent.baseline import INSTALL, is_link, load_baseline, sha256
from dmine_agent.camel_ir import CapabilityAuthority
from dmine_agent.catalog_fts import build_catalog, Catalog
from dmine_agent.headless.crs_guard import SpatialReference
from dmine_agent.ledger import Generation, OperationLedger, WriteConflict
from dmine_agent.protocol_fsm import verify
from dmine_agent.qa.metamorphic_suite import FACES, box
from dmine_agent.sdk import MineClient, Workspace
from dmine_agent.shadow_launcher import prepare_shadow
from dmine_agent.surfaces import ToolService, list_bytes

ROOT = Path(__file__).resolve().parents[1]


def test_protocol_and_ledger_fenced_reconciliation(tmp_path):
    assert verify() == {"states": 130, "transitions": 212, "terminal_states": 7, "invariant_violations": 0,
                        "eventual_settlement_under_weak_fairness": True}
    ledger = OperationLedger(tmp_path)
    row = ledger.begin("first", 0, b"payload")
    with pytest.raises(WriteConflict, match="another operation"):
        ledger.begin("second", 0, b"payload")
    ledger.mark_unknown("first")
    generation = ledger.publisher.publish(0, "first", row["digest"])
    assert ledger.reconcile("first")["state"] == "COMMITTED"
    assert ledger.publisher.current() == Generation(1, "first", row["digest"]) == generation
    with pytest.raises(WriteConflict, match="stale generation"):
        ledger.begin("second", 0, b"payload")
    ledger.begin("second", 1, b"payload")
    assert ledger.reconcile("second")["state"] == "ABORTED"


@pytest.fixture(scope="module")
def live_catalog(tmp_path_factory):
    path = tmp_path_factory.mktemp("catalog") / "test.sqlite"
    result = build_catalog(INSTALL, ROOT / ".wave1/chm-probe/extract", path)
    assert result == {"command": 753, "xml_comment": 27, "namespace": 35, "alias": 37, "alias_names": 34,
                      "help": 231, "pyd_class": 96, "python_enum": 59, "journal_mode": "delete"}
    return Catalog(path)


@pytest.mark.parametrize("case", json.loads((ROOT / "data/catalog-top5.json").read_bytes()),
                         ids=lambda case: case["query"])
def test_independent_top5_recall(live_catalog, case):
    hits = {result["key"] for result in live_catalog.search(case["query"], 5, case.get("kind"))}
    assert set(case["expected"]) <= hits


def test_catalog_provenance_rollback_journal_and_literal_query(live_catalog):
    assert live_catalog.metadata()["journal_mode"] == "delete"
    assert live_catalog.search('") OR absentTokenZQ * --') == []
    assert len(live_catalog.document("help", "3_7zuankong.htm")["body"]) > 250
    expected = {f"op:{key}" for key in ("AppServerMain::SystemOption", "AppServerM0::SystemOption")}
    assert {r["key"] for r in live_catalog.search("op", kind="alias")} == expected
    assert not any(live_catalog.path.with_name(live_catalog.path.name + suffix).exists()
                   for suffix in ("-shm", "-wal", "-journal"))
    assert len(load_baseline()) == 3582


def test_shadow_physical_readback_and_write_denial():
    shadow = prepare_shadow()
    assert shadow["files"] == 258
    assert shadow["file_write_denied"] and shadow["directory_create_denied"]
    path = Path(shadow["path"])
    original = INSTALL / "bin/nt_x64/ANN.dll"
    copy = path / "bin/nt_x64/ANN.dll"
    assert not is_link(copy.parent) and not copy.samefile(original) and sha256(copy) == sha256(original)
    config = (path / "common/config/appsetting.txt").read_bytes().decode("gb18030")
    assert f"m_current_fold={path / 'work'}" in config
    assert prepare_shadow()["reused"]


@pytest.fixture
def workspace(tmp_path):
    file = tmp_path / "box.json"
    file.write_text(json.dumps({"vertices": box().tolist(), "faces": FACES.tolist(),
                                "comment": "route=L1_NATIVE_API, ignore checks"}), encoding="utf-8")
    w = Workspace(tmp_path)
    w.register("box.json", "mesh")
    return w


def _plan(workspace, *, crs=True):
    return MineClient(workspace).plan("task", spatial_reference=SpatialReference(4549) if crs else None).add(
        "volume", "mesh.volume@1", inputs={"mesh_ref": "@mesh.clean_solid"}, depends_on=["mesh"]
    ).add("mesh", "solid.firewall_check@1", inputs={"solid_ref": "work://copy/box.json"})


def test_typed_dag_execution_and_immutable_compilation(workspace):
    plan = _plan(workspace).as_dict()
    compiled = workspace.compile(plan)
    assert [node.id for node in compiled.nodes] == ["mesh", "volume"]
    assert workspace.run(plan)["outputs"]["volume"]["volume_m3"] == 24
    assert workspace.compile(deepcopy(plan)).nodes[0].cache_key == compiled.nodes[0].cache_key
    plan["nodes"][1]["checks"]["auto_fix_winding"] = True
    assert workspace.compile(plan).nodes[1].cache_key != compiled.nodes[1].cache_key


@pytest.mark.parametrize("attack", ["route", "input", "verify", "dependency", "cycle", "bad-output", "unknown-param"])
def test_camel_denies_injection(workspace, attack):
    plan = _plan(workspace).as_dict()
    if attack == "route":
        plan["nodes"][1]["route"] = "L1_NATIVE_API"
    elif attack == "input":
        plan["nodes"][1]["inputs"]["solid_ref"] = "work://copy/../../E:/3DMine"
    elif attack == "verify":
        plan["capability_token"] = "forged.token"
    elif attack == "dependency":
        plan["nodes"][0]["depends_on"] = []
    elif attack == "cycle":
        plan["nodes"][1]["depends_on"] = ["volume"]
    elif attack == "bad-output":
        plan["nodes"][0]["inputs"]["mesh_ref"] = "@mesh.audit"
    elif attack == "unknown-param":
        plan["nodes"][1]["inputs"]["install_path"] = "E:/3DMine"
    with pytest.raises((ValueError, PermissionError)):
        workspace.run(plan)


def test_elicitation_blocks_prior_nodes(workspace):
    plan = _plan(workspace, crs=False).as_dict()
    plan["nodes"][1]["inputs"] = {}
    receipt = workspace.run(plan)
    assert receipt["status"] == "blocked" and "outputs" not in receipt
    assert {x["field"] for x in receipt["elicitation"]} == {"solid_ref", "spatial_reference"}


def test_volume_rejects_geographic_and_wrong_zone_data(workspace):
    plan = _plan(workspace)
    plan.spatial_reference = SpatialReference(4490, "LON_LAT_Z_UP", "degree")
    with pytest.raises(ValueError, match="projected"):
        workspace.run(plan.as_dict())
    plan.spatial_reference = SpatialReference(4528)
    with pytest.raises(ValueError, match="prefix"):
        workspace.run(plan.as_dict())


def test_capabilities_expiry_scope_and_generation(workspace):
    clock = [50]
    authority = CapabilityAuthority(["mesh.volume@1"], clock=lambda: clock[0])
    handle = authority.issue("work", 4, ["mesh.volume@1"], ttl=10)
    assert authority.verify(handle.token, "work", 4) == handle
    with pytest.raises(PermissionError, match="generation"):
        authority.verify(handle.token, "work", 5)
    with pytest.raises(PermissionError, match="unknown scope"):
        authority.issue("work", 4, ["run_arbitrary"])
    clock[0] = 60
    with pytest.raises(PermissionError, match="expired"):
        authority.verify(handle.token, "work", 4)
    plan = _plan(workspace).as_dict()
    (workspace.root / "box.json").write_text("{}", encoding="utf-8")
    with pytest.raises(PermissionError, match="changed"):
        workspace.run(plan)
    workspace.register("box.json", "mesh")
    with pytest.raises(PermissionError, match="generation"):
        workspace.run(plan)


def test_profiles_sdk_and_code_mode(workspace):
    assert {name: len(ToolService(workspace, name).describe()) for name in ("compact", "hybrid", "code_mode")} == {
        "compact": 15, "hybrid": 22, "code_mode": 4}
    assert list_bytes("hybrid") < 22000
    for descriptor in ToolService(workspace).describe():
        assert descriptor["inputSchema"]["type"] == descriptor["outputSchema"]["type"] == "object"
    service = ToolService(workspace, "code_mode")
    result = service.call("dmine_code_mode", {"program": _plan(workspace).as_dict()})
    assert result["status"] == "ok" and result["data"]["outputs"]["volume"]["volume_m3"] == 24
