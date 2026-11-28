"""Exercise the private desktop, audited native dispatch, and capability routes."""

from pathlib import Path
import json
import os
import sqlite3
import shutil
from time import monotonic, sleep
from uuid import uuid4

import pytest

from dmine_agent.baseline import INSTALL, PROJECT, load_baseline, sha256
from dmine_agent.digital_twin import DigitalTwin, UiConflict
from dmine_agent.executors.native_pipe_client import Action, BridgeReply, Status
from dmine_agent.executors.native_workspace import NativeProcessPool, UiaExecutor
from dmine_agent.executors.py27_sandbox import Py27Sandbox
from dmine_agent.headless.mesh_firewall import audit_mesh
from dmine_agent.headless.topic_audit import audit_block_volume
from dmine_agent.sdk import DEFAULT_DIRECTORY, MineClient, Workspace
from dmine_agent.shadow_launcher import prepare_shadow
from dmine_agent.surfaces import PROFILES, list_bytes

BRIDGE = PROJECT / "native/Module_99_AgentBridge/build/Module_99_AgentBridge.dll"
PROBE = PROJECT / "native/DmineUiaProbe/build/DmineUiaProbe.exe"


def test_twin_modal_conflict_and_revision_after_restart(tmp_path):
    path = tmp_path / "revision"
    twin = DigitalTwin(path)
    reply = BridgeReply(Status.OK, 1, 21, 5, 0, "[A]")
    revision = twin.update("a", reply)["ui_tree_revision"]
    assert twin.consume(revision) == reply.revision
    with pytest.raises(UiConflict, match="STALE_UI_REVISION"):
        twin.consume(revision)
    dialog = BridgeReply(Status.MODAL_INTERCEPTED, 2, 22, 5, 1, "Report")
    modal = twin.update("a", dialog)
    assert modal["document_window_title"] == "[A]"
    with pytest.raises(UiConflict, match="MODAL_INTERCEPTED"):
        twin.consume(modal["ui_tree_revision"])
    assert DigitalTwin(path).update("b", reply)["ui_tree_revision"] > modal["ui_tree_revision"]


def test_native_requires_configured_adapter_and_keeps_tool_profiles():
    with pytest.raises(PermissionError):
        MineClient(Workspace()).plan("Read", ["bridge.inspect@1"])
    assert {key: len(value) for key, value in PROFILES.items()} == {"compact": 15, "hybrid": 22, "code_mode": 4}
    assert list_bytes("hybrid") < 22000


@pytest.fixture(scope="module")
def shadows():
    cache = PROJECT / ".shadow-runtime"
    if not (os.name == "nt" and INSTALL.is_dir() and BRIDGE.is_file() and PROBE.is_file()
            and (cache / "py27/python.exe").is_file()):
        pytest.skip("requires Windows, the frozen installation, and the local Wave 2 builds")
    mirror = Path(prepare_shadow()["path"])
    revision = sha256(BRIDGE)[:12]
    return {name: Path(prepare_shadow(binary_mirror=mirror, instance=f"accept-{revision}-{name}",
                                     bridge=BRIDGE, enable_py27=True, graphics_device=0)["path"])
            for name in ("a", "b")}


def run(client, operation, inputs=None, operation_id=None):
    plan = client.plan(operation_id or "Op-" + uuid4().hex, [operation]).add("node", operation, inputs=inputs)
    return client.run(plan)["outputs"]["node"]


def check_solid_geometry(client, state):
    result = run(client, "bridge.solid_geometry@1", {"ui_tree_revision": state["ui_tree_revision"]})
    assert result["state"] == "COMMITTED"
    report = json.loads(Path(result["artifact"]["path"]).read_bytes())
    compared = []
    for solid in report["solids"]:
        native = solid["native_volume_m3"]
        independent = audit_mesh(solid["vertices"], solid["faces"])
        assert independent["ok"] and independent["watertight"]
        l0 = independent["signed_volume"]
        assert abs(l0 - native) / native <= .005
        compared.append((solid["vertices"], solid["faces"], native, l0))
    assert len(compared) == 2
    return compared


def test_visualmine_pool_modal_uia_and_reconciliation(shadows, monkeypatch, tmp_path):
    from PIL import Image

    with NativeProcessPool(shadows, probe=PROBE) as pool:
        a, b = (pool.executor(name) for name in ("a", "b"))
        clients = {native.workspace: MineClient(Workspace(DEFAULT_DIRECTORY, name=native.workspace, executors=(
            native, Py27Sandbox(shadows[native.workspace]), UiaExecutor(native))))
                   for native in (a, b)}
        client_a, client_b = clients["a"], clients["b"]
        a_start = run(client_a, "bridge.inspect@1")["ui_state"]
        slot_a = pool._slot("a")
        active = slot_a.desktop.input_desktop_name()
        probe = slot_a.pipe.call(Action.PROBE, a_start["native_revision"])
        assert probe.status == Status.OK and probe.ui_thread == a_start["ui_thread"]
        assert probe.flags & (4 | 8 | 16 | 32) == (4 | 8 | 16 | 32)
        runtime = run(client_a, "py27.probe@1")["runtime"]
        assert len(runtime["classes"]) == 98 and len(runtime["enums"]) == 59
        asset = client_a.workspace.register(next(DEFAULT_DIRECTORY.glob("07*.3dm")).name, "drawing")
        current = run(client_a, "bridge.open@1", {"file_ref": asset,
                                                  "ui_tree_revision": a_start["ui_tree_revision"]})
        assert current["state"] == "COMMITTED"
        a_open = run(client_a, "bridge.inspect@1")["ui_state"]
        b_start = run(client_b, "bridge.inspect@1")["ui_state"]
        slot_b = pool._slot("b")
        assert slot_a.pid != slot_b.pid and slot_a.desktop.name != slot_b.desktop.name
        assert slot_a.work != slot_b.work and not list(slot_b.work.glob("*.3dm"))
        assert a_open["session_id"] != b_start["session_id"]
        for _ in range(10):
            assert run(client_b, "bridge.inspect@1")["ui_state"] == b_start
            assert run(client_a, "bridge.inspect@1")["ui_state"] == a_open
        compared = check_solid_geometry(client_a, a_open)
        tree_result = run(client_a, "uia.snapshot@1")
        rows = tree_result["tree"]["rows"]
        assert {row["source"] for row in rows} == {"UIA", "MSAA"}
        assert any("BCGPToolBar" in row["windowClass"] for row in rows)

        old = tree_result["ui_state"]
        modal_reply = slot_a.pipe.call(Action.TEST_MODAL, old["native_revision"])
        assert modal_reply.status == Status.MODAL_INTERCEPTED and modal_reply.revision > old["native_revision"]
        for _ in range(10):
            blocked = run(client_a, "bridge.zoom_back@1", {"ui_tree_revision": old["ui_tree_revision"]})
            assert blocked["code"] == "MODAL_INTERCEPTED"
        assert slot_a.pipe.call(Action.CLOSE_TEST_MODAL, modal_reply.revision).status == Status.OK
        deadline = monotonic() + 5
        while slot_a.pipe.call(Action.INSPECT).modal and monotonic() < deadline:
            sleep(.05)
        blocked = run(client_a, "bridge.zoom_back@1", {"ui_tree_revision": old["ui_tree_revision"]})
        assert blocked["code"] == "STALE_UI_REVISION"

        state = run(client_a, "bridge.inspect@1")["ui_state"]
        state = run(client_a, "bridge.zoom_back@1", {"ui_tree_revision": state["ui_tree_revision"]})["ui_state"]
        state = run(client_a, "bridge.fit_world@1", {"ui_tree_revision": state["ui_tree_revision"]})["ui_state"]
        operation_id = "Capture-" + uuid4().hex
        dispatch_id = operation_id + "/node"
        before = slot_a.ledger.publisher.current().generation
        original = slot_a.pipe.call

        def disconnect(action, *args, **kwargs):
            reply = original(action, *args, **kwargs)
            if action == Action.CAPTURE:
                assert reply.status == Status.OK
                assert slot_a.ledger.status(dispatch_id)["state"] == "DISPATCHING"
                slot_a.desktop.stop(slot_a.pid)
                raise ConnectionError("lost reply after the private VisualMine was killed")
            return reply

        monkeypatch.setattr(slot_a.pipe, "call", disconnect)
        capture_input = {"ui_tree_revision": state["ui_tree_revision"]}
        unknown = run(client_a, "bridge.capture@1", capture_input, operation_id)
        assert unknown["code"] == unknown["state"] == "OUTCOME_UNKNOWN"
        assert slot_a.ledger.publisher.current().generation == before
        resolved = run(client_a, "bridge.observe_outcome@1", {"dispatch_id": dispatch_id})
        assert resolved["state"] == "COMMITTED"
        artifact = Path(resolved["artifact"]["path"])
        assert sha256(artifact) == resolved["artifact"]["sha256"]
        with Image.open(artifact) as screenshot:
            pixels = screenshot.convert("RGB")
            assert pixels.size == (resolved["artifact"]["width"], resolved["artifact"]["height"])
            assert sum(count for count, rgb in pixels.getcolors(1 << 24) if rgb != (0, 0, 0)) > 1000
            png = tmp_path / "native-viewport.png"
            pixels.save(png)
        with Image.open(png) as screenshot:
            screenshot.verify()
        assert run(client_a, "bridge.capture@1", capture_input, operation_id) == resolved
        assert slot_a.ledger.publisher.current().generation == before + 1
        with sqlite3.connect(slot_a.ledger.path) as db:
            assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
            assert [state for state, in db.execute(
                "SELECT state FROM events WHERE operation_id = ? ORDER BY sequence", (dispatch_id,)
            )] == ["DISPATCHING", "OUTCOME_UNKNOWN", "COMMITTED"]
        assert run(client_b, "bridge.inspect@1")["ui_state"] == b_start
        restarted = run(client_a, "bridge.inspect@1")["ui_state"]
        assert restarted["session_id"] != a_start["session_id"]
        assert restarted["ui_tree_revision"] > state["ui_tree_revision"]
        reopened = run(client_a, "bridge.open@1", {"file_ref": asset,
                                                   "ui_tree_revision": restarted["ui_tree_revision"]})
        for first, second in zip(compared, check_solid_geometry(client_a, reopened["ui_state"]), strict=True):
            assert first[:2] == second[:2]
            assert first[2:] == pytest.approx(second[2:], rel=1e-12)
        assert active == slot_a.desktop.input_desktop_name() == slot_b.desktop.input_desktop_name()


def test_native_block_report_with_frozen_orebody(shadows):
    fixtures = PROJECT / ".wave2/demo-topics"
    sources = {"metal-orebody.3dm": "07_矿体.3dm", "metal-blocks.blk": "02_块体模型.blk"}
    if not all((fixtures / name).is_file() for name in sources):
        pytest.skip("requires the approved Wave 2 topic copies")
    expected = load_baseline()
    for name, source in sources.items():
        assert sha256(fixtures / name) == expected[f"demo/金属矿山示例/{source}"][2]
    stem = "block-" + uuid4().hex
    with NativeProcessPool({"a": shadows["a"]}, probe=PROBE) as pool:
        slot = pool._slot("a")
        slot.start()
        assert (slot.shadow / "common/temp").is_dir()
        for name in sources:
            target = slot.work / (stem + Path(name).suffix)
            shutil.copyfile(fixtures / name, target)
            reply = slot.pipe.call(Action.OPEN, slot.pipe.call(Action.INSPECT).revision, target.name)
            assert reply.status == Status.OK
        report = slot.work / (stem + ".json")
        reply = slot.pipe.call(Action.BLOCK_REPORT, slot.pipe.call(Action.INSPECT).revision, report.name)
        assert reply.status == Status.OK
        data = json.loads(report.read_bytes())
        assert data["constraint_accepted"]
        rows = audit_block_volume(data)
        assert rows["full_model"]["block_count"] == 81709
        assert rows["full_model"]["native_volume_m3"] == 533000000
        assert rows["inside_solid"]["block_count"] == 18249
        assert rows["inside_solid"]["native_volume_m3"] == 9124500
        assert all(row["relative_residual"] == 0 for row in rows.values())
