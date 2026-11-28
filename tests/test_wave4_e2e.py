"""Windows acceptance for Wave 4 native dispatch."""

import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

import pytest

from dmine_agent.baseline import PROJECT, sha256
from dmine_agent.executors.native_pipe_client import Action, Status
from dmine_agent.executors.native_workspace import NativeProcessPool, UiaExecutor
from dmine_agent.executors.ports import Route
from dmine_agent.headless.topic_audit import audit_schedule
from dmine_agent.sdk import MineClient, Workspace
from dmine_agent.shadow_launcher import prepare_shadow


BRIDGE = PROJECT / "native/Module_99_AgentBridge/build/Module_99_AgentBridge.dll"
PROBE = PROJECT / "native/DmineUiaProbe/build/DmineUiaProbe.exe"


@pytest.fixture(scope="module")
def shadow():
    mirror = Path(prepare_shadow()["path"])
    return Path(prepare_shadow(binary_mirror=mirror, instance=f"wave4-test-{sha256(BRIDGE)[:12]}",
                               bridge=BRIDGE, enable_py27=True, graphics_device=0)["path"])


def run(client, operation, inputs=None):
    plan = client.plan("Wave4-" + uuid4().hex, [operation]).add("run", operation, inputs=inputs)
    return client.run(plan)["outputs"]["run"]


def test_uia_consumes_observed_modal_revision_and_reads_back_close(shadow):
    with NativeProcessPool({"acceptance": shadow}, probe=PROBE) as pool:
        native = pool.executor("acceptance")
        client = MineClient(Workspace(name="acceptance", executors=(native, UiaExecutor(native))))
        run(client, "bridge.inspect@1")
        slot = pool._slot("acceptance")
        active = slot.desktop.input_desktop_name()
        assert slot.pipe.call(Action.TEST_MODAL, slot.pipe.call(Action.INSPECT).revision).status == Status.MODAL_INTERCEPTED
        modal = "DMine bridge modal test"
        observed = run(client, "ui.observe@1")
        state = observed["ui_state"]
        assert state["modal_title"] == modal
        candidates = [row for row in observed["tree"]["rows"]
                      if row["root"] == state["window"] and row["source"] == "MSAA"
                      and row["nativeWindow"] and row["windowClass"] == "Button"]
        assert len(candidates) == 1
        selector = {key: candidates[0][key] for key in ("source", "hwnd", "path", "windowClass", "name", "role")}
        args = {"ui_tree_revision": state["ui_tree_revision"],
                "action": {"selector": selector, "verb": "click", "expected": "closed"}}
        assert run(client, "ui.act@1", args)["code"] == "MODAL_INTERCEPTED"
        args["action"]["modal"] = modal
        result = run(client, "ui.act@1", args)
        assert result["state"] == "COMMITTED", result
        assert result["action"]["observed"] == {"closed": state["window"]}
        assert result["ui_state"]["modal_title"] is None
        assert result["ui_state"]["ui_tree_revision"] > state["ui_tree_revision"]
        assert run(client, "ui.act@1", args)["code"] == "STALE_UI_REVISION"
        assert slot.desktop.input_desktop_name() == active


def test_native_command_policy_inventory_and_export(shadow):
    source = PROJECT / ".wave2/demo-topics"
    with Workspace.native(source, shadow=shadow, probe=PROBE) as workspace:
        client = MineClient(workspace)
        state = run(client, "bridge.inspect@1")["ui_state"]
        native = workspace._executors[Route.L1]
        slot = native.pool._slot(workspace.name)
        denied = run(client, "bridge.command@1", {"command": "AppServerM18::BlastCharge",
                     "ui_tree_revision": state["ui_tree_revision"]})
        assert denied["code"] == "POLICY_RESTRICTED_DISCOVERY_ONLY"
        assert slot.pipe.call(Action.RUN_COMMAND, state["native_revision"], "AppServerM18::BlastCharge").status == (
            Status.POLICY_RESTRICTED_DISCOVERY_ONLY)
        assert slot.pipe.call(Action.INSPECT).revision == state["native_revision"]

        opened = run(client, "bridge.open@1", {"file_ref": "work://drawing/ug-schedule.3ds",
                     "ui_tree_revision": state["ui_tree_revision"]})
        assert opened["state"] == "COMMITTED", opened
        document = run(client, "py27.exec@1", {"procedure": {"operation": "document"},
                       "ui_tree_revision": opened["ui_state"]["ui_tree_revision"]})
        assert len(document["result"]["entities"]) == 19
        assert document["result"]["paper_layouts"] >= 0 and document["result"]["drillhole_databases"] >= 0
        exported = run(client, "bridge.export@1", {"filename": f"test-{uuid4().hex}.3ds",
                       "ui_tree_revision": document["ui_state"]["ui_tree_revision"]})
        result = audit_schedule(Path(exported["artifact"]["path"]))
        assert result["branch_count"] == 19
        assert result["total_alignment_length_m"] == pytest.approx(1662.187824796, abs=.02)


@pytest.mark.parametrize(("operation", "points", "key", "expected"), [
    ("vector", [[3, 4, 0], [0, 0, 2]], "length", 5),
    ("polyline", [[0, 0, 0], [3, 4, 0]], "length_m", 5),
    ("triangle", [[0, 0, 0], [3, 0, 0], [0, 4, 0]], "area_m2", 6),
    ("cuboid", [[0, 0, 0], [2, 3, 4]], "volume_m3", 24),
])
def test_py27_native_geometry_procedures(shadow, operation, points, key, expected):
    with Workspace.native(shadow=shadow, probe=PROBE) as workspace:
        client = MineClient(workspace)
        result = run(client, "py27.exec@1", {"procedure": {"operation": operation, "points": points}})
        assert result["result"][key] == pytest.approx(expected)
        with pytest.raises(ValueError, match="wrong control type"):
            run(client, "py27.exec@1", {"procedure": {"operation": "eval", "text": "0"}})


@pytest.mark.parametrize("topic", ("schedule", "pit"))
def test_native_topic_workflow_reopens_fresh_export(topic):
    invocation = subprocess.run(
        [sys.executable, "-X", "utf8", "scripts/run_wave4_topics.py", "--topic", topic],
        cwd=PROJECT, capture_output=True, encoding="utf-8", timeout=180,
    )
    assert invocation.returncode == 0, invocation.stdout + invocation.stderr
    directory = PROJECT / invocation.stdout.strip().splitlines()[-1].split(maxsplit=1)[1]
    receipt = json.loads((directory / "result.json").read_bytes())[topic]
    if topic == "pit":
        geometry = receipt["optimum_geometry"]
        assert sha256(directory / receipt["filename"]) == receipt["model_sha256"]
        assert receipt["pid"] != receipt["reopen_pid"] and len(receipt["surfaces"]) == 10
        assert geometry["elevation_m"][0] == pytest.approx(60.0, abs=.01)
        assert geometry["area_m2"] == pytest.approx(520697.63, abs=.1)
        assert geometry["max_face_inclination_deg"] == pytest.approx(82.35, abs=.01)
        assert geometry["report_volume_relative_difference"] <= .005
    else:
        first, second = receipt["runs"]
        assert first["plan"]["start_date"] == "2010-01-01"
        assert second["plan"]["start_date"] == "2010-02-01"
        assert first["plan"]["finish_date"] == "2013-01-10"
        assert second["plan"]["finish_date"] == "2013-02-10"
        for run_receipt, first_month_length in zip((first, second), (27, 24)):
            assert run_receipt["reopened"]["pid"] != receipt["pid"]
            assert sha256(directory / run_receipt["native_report_file"]) == run_receipt["native_report_sha256"]
            plan = run_receipt["plan"]
            assert plan["months"][0]["length_m"] == first_month_length
            assert sum(month["allocated_volume_m3"] for month in plan["months"]) == pytest.approx(8951.15)
