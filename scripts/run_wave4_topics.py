"""Execute and inspect local mining workflows on private desktop sessions."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
from time import monotonic, sleep
from uuid import uuid4

from run_wave2_topics import BRIDGE, DESTINATION, FIXTURES, PROJECT, checked_record, clear_stored_flows, session

from dmine_agent.baseline import INSTALL, is_link, load_baseline, sha256
from dmine_agent.executors.native_pipe_client import Action, Status
from dmine_agent.executors.ports import Route
from dmine_agent.headless.topic_audit import (audit_alignment_intersections, audit_pit_excavation,
                                             audit_pit_report, audit_schedule, audit_schedule_periods,
                                             audit_topic_geometry, audit_ventilation, read_alignment_strings)
from dmine_agent.sdk import MineClient, Workspace
from dmine_agent.shadow_launcher import prepare_shadow


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class Runtime:
    def __init__(self, workspace, raw, tag):
        self.client = MineClient(workspace)
        self.slot = workspace._executors[Route.L1].pool._slot(workspace.name)
        self.raw, self.tag = raw, tag
        self.steps = []

    def run(self, op, inputs=None):
        plan = self.client.plan("Topic-" + uuid4().hex, [op]).add("step", op, inputs=inputs)
        result = self.client.run(plan)["outputs"]["step"]
        self.steps.append({"operation": op, "inputs": inputs, "result": result})
        write(self.raw / f"{self.tag}-steps.json", self.steps)
        if result.get("blocked") and op != "ui.observe@1":
            raise RuntimeError(f"{op} blocked: {result}")
        return result

    def inspect(self):
        return self.run("bridge.inspect@1")["ui_state"]

    def open(self, name):
        return self.run("bridge.open@1", {"file_ref": f"work://drawing/{name}",
                                         "ui_tree_revision": self.inspect()["ui_tree_revision"]})["ui_state"]

    def command(self, key, *, modal=None):
        args = {"command": key, "ui_tree_revision": self.inspect()["ui_tree_revision"]}
        return self.run("bridge.command@1", args | ({"modal": modal} if modal else {}))

    def observe(self):
        for _ in range(6):
            result = self.run("ui.observe@1")
            if not result.get("blocked"):
                return result
            sleep(.15)
        raise RuntimeError(f"UI observation did not stabilize: {result}")

    def act(self, observed, verb, selector, *, parameter=None, **options):
        state = observed["ui_state"]
        action = {"verb": verb, "selector": {"root": state["window"], **selector},
                  "modal": state["modal_title"], **options}
        args = {"ui_tree_revision": state["ui_tree_revision"], "action": action}
        if parameter:
            args["parameter_ref"] = parameter
        return self.run("ui.act@1", args)

    def export(self, leaf):
        state = self.inspect()
        receipt = self.run("bridge.export@1", {"filename": leaf, "ui_tree_revision": state["ui_tree_revision"]})
        saved = self.raw / leaf
        shutil.copyfile(receipt["artifact"]["path"], saved)
        if sha256(saved) != receipt["artifact"]["sha256"]:
            raise ValueError("archive copy differs from the native export")
        return saved


def reopen_native(shadow, raw, tag, path):
    with session(shadow, raw, tag) as owned:
        opened = owned.open(path)
        inventory = owned.report(Action.INVENTORY, "inventory")
        return {"pid": owned.pid, "entity_count": len(inventory["entities"]), "sha256": sha256(opened)}


def schedule(shadow, raw, tag):
    source = DESTINATION / "ug-schedule.3ds"
    before = audit_schedule(source)
    runs = []
    with Workspace.native(DESTINATION, shadow=shadow) as workspace:
        r = Runtime(workspace, raw, tag)
        r.open(source.name)
        active = r.slot.desktop.input_desktop_name()
        native_report = r.slot.work / "报告文件.txt"
        for requested in ("2010-01-01", "2010-02-01"):
            setup = r.command("AppServerM16::SchedularSetup", modal="排产参数")
            date = r.act(r.observe(), "set_date", {"source": "MSAA", "windowClass": "SysDateTimePick32", "path": "0"},
                         text=requested)
            closed = r.act(r.observe(), "click", {"source": "MSAA", "windowClass": "Button", "path": "0", "name": "确定"},
                           expected="closed")
            if native_report.is_symlink() or (native_report.exists() and is_link(native_report)):
                raise ValueError("native schedule report must be a physical file")
            previous = native_report.stat().st_mtime_ns if native_report.is_file() else 0
            report = r.command("AppServerM16::UgSchedularReport")
            if (not native_report.is_file() or is_link(native_report) or
                    native_report.stat().st_mtime_ns <= previous or native_report.stat().st_size > 65536):
                raise ValueError("scheduler did not produce a fresh native text report")
            archived = raw / f"{tag}-{requested}.txt"
            shutil.copyfile(native_report, archived)
            saved = r.export(f"{tag}-{requested}.3ds")
            timeline = audit_schedule_periods(saved, archived)
            if timeline["start_date"] != requested or date["action"]["observed"] != requested:
                raise ValueError("native schedule date does not match the confirmed input")
            runs.append({"setup": setup["command"], "confirmed_date": requested,
                         "closure": closed["action"]["observed"], "report": report["command"],
                         "native_report_file": archived.name, "native_report_sha256": sha256(archived),
                         "drawing": saved.name, "plan": timeline})
        pid = r.slot.pid
        if active != r.slot.desktop.input_desktop_name():
            raise ValueError("native schedule changed the input desktop")
    for i, run in enumerate(runs):
        saved = raw / run["drawing"]
        reopened = reopen_native(shadow, raw, f"{tag}-reopen-{i}", saved)
        after = audit_schedule(saved)
        if (pid == reopened["pid"] or before != after or reopened["entity_count"] != after["branch_count"]):
            raise ValueError(f"schedule readback differs: {before}, {after}, {reopened}")
        run.update(after=after, reopened=reopened)
    first, second = (run["plan"] for run in runs)
    if (first["finish_date"] == second["finish_date"] or first["native_volume_m3"] != second["native_volume_m3"]
            or first["months"][0]["length_m"] == second["months"][0]["length_m"]):
        raise ValueError("schedule date comparison did not distinguish the monthly plans")
    return {"pid": pid, "before": before, "runs": runs}


def ventilation(shadow, raw, tag):
    derived = raw / f"{tag}-cleared.3ds"
    clear_stored_flows(DESTINATION / "vent-network.3ds", derived)
    with Workspace.native(raw, shadow=shadow) as workspace:
        r = Runtime(workspace, raw, tag)
        r.open(derived.name)
        solve = r.command("AppServerM9::VentSimulate")
        saved = r.export(f"{tag}-solved.3ds")
        pid = r.slot.pid
    reopened = reopen_native(shadow, raw, tag + "-reopen", saved)
    cleared = audit_ventilation(derived, snap_m=.002)
    solved = audit_ventilation(saved, snap_m=.002)
    if (cleared["nonzero_flow_branches"] or solved["nonzero_flow_branches"] != 30
            or solved["branch_count"] != reopened["entity_count"] or reopened["pid"] == pid
            or solved["net_boundary_flow_m3_s"] != 0 or solved["max_internal_residual_m3_s"] > .002):
        raise ValueError(f"native ventilation did not satisfy flow conservation: {solved}")
    return {"command": solve["command"], "pid": pid, "cleared": cleared, "solved": solved, "reopened": reopened}


def pit_parameters(run, raw, tag):
    base = "demo/专题示例/07_露天采矿/03_境界优化"
    original = INSTALL / base / "04_优化参数.opt"
    source_terrain = INSTALL / base / "01_原始地表.3dm"
    baseline = load_baseline()
    for path in (original, source_terrain):
        if not checked_record(path, baseline[path.relative_to(INSTALL).as_posix()]):
            raise ValueError("pit options or terrain differ from the frozen inputs")
    terrain = run.slot.work / f"{tag}-terrain.3dm"
    shutil.copyfile(source_terrain, terrain)
    data = original.read_bytes()
    offset = data.index(b"D:\\")
    end = offset + data[offset - 1]
    if not data[offset:end].endswith(b".3dm"):
        raise ValueError("unexpected original terrain path in the OPT file")
    relative = str(terrain).encode("mbcs")
    leaf = f"{tag}-options.opt"
    (raw / leaf).write_bytes(data[:offset - 1] + bytes([len(relative)]) + relative + data[end:])
    return run.client.workspace.register(leaf, "parameters")


def setup_pit(run, parameter):
    button = {"source": "MSAA", "windowClass": "Button", "path": "0"}
    run.command("AppServerM14::PitOptimise", modal="露天境界优化")
    run.act(run.observe(), "click", button | {"name": "导入参数"}, expected="modal", next_modal="打开")
    run.act(run.observe(), "set_text", {"source": "UIA", "windowClass": "Edit", "path": "0/2/0/0",
                                      "name": "文件名(N):"}, parameter=parameter, text="")
    run.act(run.observe(), "click", {"source": "UIA", "windowClass": "Button", "path": "0/4", "name": "打开(O)"},
            expected="modal", next_modal="露天境界优化")
    snapshot = run.observe()
    candidates = [row for row in snapshot["tree"]["rows"] if row["root"] == snapshot["ui_state"]["window"]
                  and row["source"] == "MSAA" and row["windowClass"] == "ComboBox" and row["name"] == "比重"]
    if len(candidates) != 1:
        raise ValueError("native specific-gravity dropdown is ambiguous")
    row = candidates[0]
    run.act(snapshot, "set_combo", {"source": "MSAA", "hwnd": row["hwnd"], "path": "0"},
            index=int(row["path"].rsplit("/", 1)[1]))
    return button


def pit(shadow, raw, tag):
    source = DESTINATION / "pit-blocks.blk"
    shutil.copyfile(source, raw / source.name)
    with Workspace.native(raw, shadow=shadow) as workspace:
        run = Runtime(workspace, raw, tag)
        run.open(source.name)
        before = run.run("bridge.inventory@1", {"ui_tree_revision": run.inspect()["ui_tree_revision"]})
        if before["artifact"]["entities"]:
            raise ValueError("pit source drawing must have a clean active document")
        parameter = pit_parameters(run, raw, tag)
        terrain = run.slot.work / f"{tag}-terrain.3dm"
        button = setup_pit(run, parameter)
        report = run.slot.work / "优化报告.txt"
        previous = report.stat().st_mtime_ns if report.is_file() else 0
        run.act(run.observe(), "click", button | {"name": "运行"}, expected="closed")
        statuses = []
        deadline = monotonic() + 240
        while monotonic() < deadline:
            state = run.slot.pipe.call(Action.INSPECT)
            if state.modal:
                break
            status = run.slot.pipe.call(Action.PROBE, state.revision).status
            statuses.append(status.name)
            if status not in (Status.BUSY, Status.STALE_UI_REVISION):
                sleep(.2)
            else:
                sleep(.3)
        if state.title != "基本统计" or not state.modal:
            raise RuntimeError(f"native pit solver did not reach the statistics dialog: {state}")
        if not report.is_file() or report.stat().st_mtime_ns <= previous:
            raise ValueError("native solver did not write a fresh optimisation report")
        archive = raw / f"{tag}-report.txt"
        shutil.copyfile(report, archive)
        statistics = audit_pit_report(archive)
        observed = run.observe()
        buttons = {row["name"] for row in observed["tree"]["rows"] if row["root"] == observed["ui_state"]["window"]
                   and row["source"] == "MSAA" and row["windowClass"] == "Button" and row["path"] == "0"}
        close_button = "确定" if "确定" in buttons else "取消"
        if close_button not in buttons:
            raise ValueError("pit statistics window has no verified closing control")
        run.act(observed, "click", button | {"name": close_button}, expected="closed")
        first_file = run.slot.work / f"{tag}-surfaces.json"
        receipt = run.slot.pipe.call(Action.TOPIC_GEOMETRY, run.inspect()["native_revision"], first_file.name)
        if receipt.status != Status.OK or not first_file.is_file():
            raise RuntimeError(f"pit solver did not expose new surfaces in its active drawing: {receipt}")
        shutil.copyfile(first_file, raw / first_file.name)
        first = json.loads(first_file.read_bytes())
        layers = [surface["layer"] for surface in first["surfaces"]]
        if len(set(layers)) != len(layers) or set(layers) != {row["name"] for row in statistics["scenarios"]}:
            raise ValueError(f"new pit layers do not match the solver statistics: {layers}")
        saved = run.export(f"{tag}-shells.3dm")
        pid = run.slot.pid

    def mesh_hash(surface):
        geometry = [surface["vertices"], surface["faces"]]
        return hashlib.sha256(json.dumps(geometry, separators=(",", ":")).encode()).hexdigest()

    hashes = {mesh_hash(surface): surface["layer"] for surface in first["surfaces"]}
    with session(shadow, raw, tag + "-reopen") as owned:
        owned.open(saved)
        reopened = owned.report(Action.TOPIC_GEOMETRY, "shape")
        reopen_pid = owned.pid
    readback = {mesh_hash(surface): surface for surface in reopened["surfaces"]}
    if (len(hashes) != len(layers) or set(readback) != set(hashes) or len(reopened["surfaces"]) != len(layers)
            or pid == reopen_pid):
        raise ValueError("fresh native process did not reproduce the ten exported pit surfaces")
    for key, surface in readback.items():
        surface["source_layer"] = hashes[key]
    audits = audit_topic_geometry(reopened)
    for summary, surface in zip(audits, reopened["surfaces"]):
        summary.update(source_layer=surface["source_layer"], reopened_layer=surface["layer"],
                       mesh_sha256=mesh_hash(surface))
    optimum = next(surface for surface in reopened["surfaces"] if surface["source_layer"] == "优化境界")
    optimum_summary = next(row for row in audits if row["source_layer"] == "优化境界")
    with session(shadow, raw, tag + "-terrain") as owned:
        owned.open(terrain)
        ground, = owned.report(Action.TOPIC_GEOMETRY, "shape")["surfaces"]
    cut = audit_pit_excavation(optimum, ground)
    target = statistics["optimum"]
    residual = abs(cut["terrain_referenced_net_cut_m3"] - target["volume_m3"]) / target["volume_m3"]
    if (not math.isclose(optimum_summary["elevation_m"][0], target["floor_m"], abs_tol=.01)
            or optimum_summary["non_manifold_edges"] or not 0 < optimum_summary["max_face_inclination_deg"] < 90
            or residual > .005):
        raise ValueError(f"native optimisation report and exported terrain geometry do not reconcile: {residual:.6f}")
    return {"pid": pid, "reopen_pid": reopen_pid, "report": archive.name, "sha256": sha256(archive),
            "filename": saved.name, "model_sha256": sha256(saved), "statistics": statistics,
            "solver_statuses": statuses, "statistics_window": "基本统计", "close_button": close_button,
            "optimum_geometry": optimum_summary | cut | {"report_volume_relative_difference": residual},
            "surfaces": audits}


def engineering_geometry(shadow, raw, tag):
    lines = INSTALL / "demo/专题示例/08_地下采矿/06_中深孔设计/01_设计排线.3ds"
    relative = lines.relative_to(INSTALL).as_posix()
    if not checked_record(lines, load_baseline()[relative]):
        raise ValueError("alignment fixture differs from the frozen input")
    inputs = {"tunnel": DESTINATION / "ring-tunnel.3dm", "orebody": DESTINATION / "ring-orebody.3dm",
              "lines": lines}
    result = {}
    geometries = {}
    for kind, path in inputs.items():
        receipts = []
        for step in ("first", "reopen"):
            with session(shadow, raw, f"{tag}-{kind}-{step}") as owned:
                owned.open(path, "sample" + path.suffix)
                native = owned.report(Action.TOPIC_GEOMETRY, "geometry")
                if kind == "lines":
                    saved = owned.work / f"{owned.tag}-readback.3ds"
                    owned.staged.extend((saved, saved.with_name(saved.name + ".json")))
                    state = owned.invoke(Action.SAVE_ACTIVE, saved.name)
                    if state.status != Status.OK or not saved.is_file():
                        raise RuntimeError(f"alignment copy failed native save: {state}")
                    exported = raw / saved.name
                    shutil.copyfile(saved, exported)
                    native["polylines"] = read_alignment_strings(exported)
                    if len(native["polylines"]) != sum(native["entities"].values()):
                        raise ValueError("alignment export and native inventory counts differ")
                if step == "first":
                    geometries[kind] = native
                geometry = {"surfaces": [{k: surface[k] for k in ("closed", "vertices", "faces")}
                                          for surface in native["surfaces"]],
                            "polylines": [{k: line[k] for k in ("closed", "vertices")} for line in native["polylines"]],
                            "entities": native["entities"]}
                digest = hashlib.sha256(json.dumps(geometry, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
                receipts.append({"pid": owned.pid, "sha256": digest, "entities": native["entities"],
                                 "surfaces": audit_topic_geometry(native), "polyline_count": len(native["polylines"])})
        if receipts[0]["pid"] == receipts[1]["pid"] or receipts[0]["sha256"] != receipts[1]["sha256"]:
            raise ValueError(f"geometry did not reproduce in a fresh process: {kind}")
        if not receipts[0]["entities"]:
            raise ValueError(f"geometry has no readback entities: {kind}")
        result[kind] = receipts
    result["alignment_audit"] = audit_alignment_intersections(
        geometries["lines"]["polylines"], geometries["tunnel"]["surfaces"] + geometries["orebody"]["surfaces"])
    return result


def prepare_topics():
    baseline = load_baseline()
    for name in ("ug-schedule.3ds", "vent-network.3ds", "ring-tunnel.3dm", "ring-orebody.3dm", "pit-blocks.blk"):
        if not checked_record(DESTINATION / name, baseline[FIXTURES[name]]):
            raise ValueError(f"topic fixture does not match the installation: {name}")
    mirror = Path(prepare_shadow()["path"])
    digest = sha256(BRIDGE)
    return Path(prepare_shadow(binary_mirror=mirror, instance=f"wave4-topics-{digest[:12]}",
                               bridge=BRIDGE, enable_py27=True, graphics_device=0)["path"])


def main():
    handlers = {"schedule": schedule, "ventilation": ventilation, "geometry": engineering_geometry, "pit": pit}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", choices=handlers, action="append")
    args = parser.parse_args()
    shadow = prepare_topics()
    tag = uuid4().hex[:8]
    raw = PROJECT / ".wave4" / "topics" / tag
    raw.mkdir(parents=True)
    results = {"schema": "dmine-wave4-topics/v1", "bridge_sha256": sha256(BRIDGE)}
    for topic in args.topic or handlers:
        results[topic] = handlers[topic](shadow, raw, tag + "-" + topic)
        write(raw / "result.json", results)
        print(topic, raw.relative_to(PROJECT), flush=True)


if __name__ == "__main__":
    main()
