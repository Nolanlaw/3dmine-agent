"""Wave 5B: sign-off-gated blasting CAD drafts and the 37-command ledger."""

import json
from pathlib import Path
from uuid import uuid4

import pytest

from dmine_agent.baseline import PROJECT, sha256
from dmine_agent.command_registry import CommandRegistry, ENGINEERING_SIGNOFF, RESTRICTED, SIGNOFF_DRAFT_STATUS
from dmine_agent.executors.native_pipe_client import Action, Status
from dmine_agent.executors.native_workspace import NativeProcessPool, UiaExecutor
from dmine_agent.executors.ports import Route
from dmine_agent.qa.qualification import blasting_acceptance
from dmine_agent.sdk import MineClient, OPERATIONS, Workspace
from dmine_agent.shadow_launcher import prepare_shadow
from dmine_agent.surfaces import PROFILES, list_bytes

BRIDGE = PROJECT / "native/Module_99_AgentBridge/build/Module_99_AgentBridge.dll"
PROBE = PROJECT / "native/DmineUiaProbe/build/DmineUiaProbe.exe"

BLASTING_KEYS = {
    "AppServerM10Ext::CancelDesignMode", "AppServerM10Ext::ChargeHole", "AppServerM10Ext::CopyRingHoles",
    "AppServerM10Ext::CreateBlastLayout", "AppServerM10Ext::CreateHoleBoundary",
    "AppServerM10Ext::CreateParallelHole", "AppServerM10Ext::CreateRingBlastCell",
    "AppServerM10Ext::CreateRingHole", "AppServerM10Ext::CreateRingHole2",
    "AppServerM10Ext::CreateSingleHole", "AppServerM10Ext::CutBlastCellSolid",
    "AppServerM10Ext::DefineRigPosition", "AppServerM10Ext::DesignMode",
    "AppServerM10Ext::DisplayRingHole", "AppServerM10Ext::ModifyHole",
    "AppServerM10Ext::PlotBlastCell", "AppServerM10Ext::ReportGrade",
    "AppServerM10Ext::ReportHoleToExcel", "AppServerM10Ext::Setup",
    "AppServerM18::BlastAnimation", "AppServerM18::BlastCharge", "AppServerM18::BlastChargeSetup",
    "AppServerM18::BlastContoure", "AppServerM18::BlastCopyCharge", "AppServerM18::BlastFireSource",
    "AppServerM18::BlastHoleRenumber", "AppServerM18::BlastHoleSetup", "AppServerM18::BlastImportHole",
    "AppServerM18::BlastMoveDirect", "AppServerM18::BlastReport", "AppServerM18::BlastTie",
    "AppServerM18::BlastTimeEnvelope", "AppServerM18::CreateHoleAlongString",
    "AppServerM18::CreateManyHole", "AppServerM18::CreateSingleHole", "AppServerM18::DeleteBlastHole",
    "AppServerM18::DisplayBlastInfo",
}


def test_signoff_stamp_is_fixed_and_non_field_authorizing():
    assert ENGINEERING_SIGNOFF == {
        "status": "DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF",
        "auto_field_execution_authorized": False,
        "standard_reference": "GB 6722 / Licensed Blasting Engineer Review Required",
        "ai_role": "CAD_DRAFT_AND_CALCULATION_ONLY",
    }
    assert SIGNOFF_DRAFT_STATUS == ENGINEERING_SIGNOFF["status"]


def test_registry_and_ledger_gate_exactly_37_commands():
    registry = CommandRegistry()
    restricted = {key for key, blocked in registry.commands.items() if blocked}
    assert restricted == BLASTING_KEYS
    assert all(key.startswith(("AppServerM10Ext::", "AppServerM18::")) for key in restricted)
    ledger = json.loads((PROJECT / "data/reachability-ledger.json").read_bytes())
    rows = {row["key"]: row for row in ledger["commands"] if row["kind"] == "command"}
    gated = {key for key, row in rows.items() if row.get("draft_gate") == "SIGNOFF_DRAFT_GATED"}
    assert gated == BLASTING_KEYS
    for key in gated:
        assert rows[key]["status"] == RESTRICTED and rows[key]["route"] == "DISCOVERY_ONLY"
        assert rows[key]["gate_basis"].endswith("default calls keep returning POLICY_RESTRICTED_DISCOVERY_ONLY")
    assert not any("draft_gate" in row for key, row in rows.items() if key not in gated)


def test_new_operations_registered_with_routes_and_ports():
    assert OPERATIONS["native.blasting_cad@1"].route == Route.L1
    assert OPERATIONS["workflow.blasting_cad@1"].route == Route.L1
    ports = OPERATIONS["native.blasting_cad@1"].inputs
    assert ports["draft_for_human_signoff"].kind == "boolean"
    assert ports["command"].kind == "command_name"
    workflow = OPERATIONS["workflow.blasting_cad@1"].inputs
    assert workflow["variant"].kind == "control_text"
    assert workflow["design_ref"].data and workflow["design_ref"].required
    assert not workflow["unit_ref"].required


@pytest.fixture(scope="module")
def shadow():
    mirror = Path(prepare_shadow()["path"])
    return Path(prepare_shadow(binary_mirror=mirror, instance=f"wave5b-test-{sha256(BRIDGE)[:12]}",
                               bridge=BRIDGE, enable_py27=True, graphics_device=0)["path"])


def run(client, operation, inputs=None):
    plan = client.plan("Wave5B-" + uuid4().hex, [operation]).add("run", operation, inputs=inputs)
    return client.run(plan)["outputs"]["run"]


def test_default_interception_and_draft_gate_remain_two_level(shadow):
    with NativeProcessPool({"wave5b": shadow}, probe=PROBE) as pool:
        native = pool.executor("wave5b")
        client = MineClient(Workspace(name="wave5b", executors=(native, UiaExecutor(native))))
        state = run(client, "bridge.inspect@1")["ui_state"]
        slot = pool._slot("wave5b")
        for key in ("AppServerM10Ext::Setup", "AppServerM10Ext::CreateRingHole", "AppServerM10Ext::ChargeHole",
                    "AppServerM18::BlastHoleSetup", "AppServerM18::BlastCharge", "AppServerM18::BlastReport"):
            denied = run(client, "bridge.command@1", {"command": key, "ui_tree_revision": state["ui_tree_revision"]})
            assert denied == {"blocked": True, "code": "POLICY_RESTRICTED_DISCOVERY_ONLY", "command": key}
            denied = run(client, "native.blasting_cad@1", {"command": key, "draft_for_human_signoff": False,
                                                           "ui_tree_revision": state["ui_tree_revision"]})
            assert denied == {"blocked": True, "code": "POLICY_RESTRICTED_DISCOVERY_ONLY", "command": key}
        assert slot.pipe.call(Action.RUN_COMMAND, state["native_revision"], "AppServerM10Ext::Setup").status == (
            Status.POLICY_RESTRICTED_DISCOVERY_ONLY)
        # The draft action only admits the restricted blasting set at the bridge layer.
        draft = slot.pipe.call(Action.RUN_DRAFT_COMMAND, state["native_revision"], "AppServerM8::PitBlastOreShap")
        assert draft.status == Status.POLICY_RESTRICTED_DISCOVERY_ONLY
        assert slot.pipe.call(Action.INSPECT).revision == state["native_revision"]
        # The capability is a separate mandatory layer: without it the plan cannot compile.
        plan = (client.plan("Wave5B-nocap-" + uuid4().hex, ["bridge.inspect@1"])
                .add("run", "native.blasting_cad@1",
                     inputs={"command": "AppServerM10Ext::Setup", "draft_for_human_signoff": True,
                             "ui_tree_revision": state["ui_tree_revision"]}))
        with pytest.raises(PermissionError, match="capability"):
            client.run(plan)


def test_blasting_report_and_independent_reopen():
    report = blasting_acceptance()
    for variant, case in report["cases"].items():
        receipt = case["receipt"]
        pids = receipt["native_pids"]
        assert len(pids) == 2 and len(set(pids)) == len(pids)
        assert receipt["signoff_status"] == SIGNOFF_DRAFT_STATUS
        assert receipt["engineering_signoff"] == ENGINEERING_SIGNOFF
        assert receipt["l0"]["coordinate_drift_m"] == 0.0
        for denial in receipt["denials"]:
            assert denial["code"] in {RESTRICTED, "CAPABILITY_REQUIRED"}
        expected_drafts = {"AppServerM10Ext::Setup", "AppServerM10Ext::DisplayRingHole",
                           "AppServerM10Ext::ReportGrade", "AppServerM10Ext::PlotBlastCell"}
        if variant == "open_pit":
            expected_drafts = {"AppServerM18::BlastHoleSetup", "AppServerM18::DisplayBlastInfo",
                               "AppServerM18::BlastReport", "AppServerM18::BlastCharge"}
        assert {row["command"] for row in receipt["drafts"]} == expected_drafts
        for draft in receipt["drafts"]:
            assert draft["status"] in {"OK", "MODAL_INTERCEPTED"}
            assert draft["engineering_signoff"] == ENGINEERING_SIGNOFF
            assert "modal" in draft or "observation" in draft
        for artifact in receipt["artifacts"]:
            path = PROJECT / artifact["path"]
            assert path.is_file()
            assert [path.stat().st_size, sha256(path)] == [artifact["bytes"], artifact["sha256"]]


def test_mcp_surface_budget_unchanged():
    assert {profile: len(tools) for profile, tools in PROFILES.items()} == {
        "compact": 15, "hybrid": 22, "code_mode": 4}
    assert list_bytes("hybrid") < 22000
