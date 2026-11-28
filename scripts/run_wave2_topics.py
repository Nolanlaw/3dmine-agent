"""Run the approved topic fixtures in owned VisualMine sessions."""

from contextlib import contextmanager
import hashlib
import json
import math
from pathlib import Path
import shutil
from time import monotonic, sleep
from uuid import uuid4

from stage_wave2_topics import DESTINATION, FIXTURES, PROJECT, checked_record

from dmine_agent.baseline import load_baseline, sha256
from dmine_agent.executors.native_pipe_client import Action, NativePipeClient, Status
from dmine_agent.executors.private_desktop import PrivateDesktop, runtime_environment
from dmine_agent.headless.topic_audit import (
    audit_block_volume, audit_schedule, audit_topic_geometry, audit_ventilation,
)
from dmine_agent.shadow_launcher import prepare_shadow

BRIDGE = PROJECT / "native/Module_99_AgentBridge/build/Module_99_AgentBridge.dll"
PROBE = PROJECT / "native/DmineUiaProbe/build/DmineUiaProbe.exe"
EVIDENCE = PROJECT / ".wave2/topic-evidence.json"


class Session:
    def __init__(self, desktop, shadow, pid, raw, tag):
        self.desktop, self.shadow, self.pid, self.raw, self.tag = desktop, shadow, pid, raw, tag
        self.pipe = NativePipeClient(pid)
        self.work = shadow / "work"
        self.staged = []

    def invoke(self, action, argument=""):
        return self.pipe.call(action, self.pipe.call(Action.INSPECT).revision, argument)

    def stage(self, source, name):
        target = self.work / (self.tag + "-" + name)
        self.staged.append(target)
        with target.open("xb") as stream, Path(source).open("rb") as original:
            shutil.copyfileobj(original, stream)
        if sha256(target) != sha256(Path(source)):
            raise ValueError(f"shadow input differs from {name}")
        return target

    def open(self, source, name=None):
        target = self.stage(source, name or Path(source).name)
        reply = self.invoke(Action.OPEN, target.name)
        if reply.status != Status.OK or (target.suffix != ".blk" and target.stem not in reply.title):
            raise RuntimeError(f"native open did not reach {target.name}: {reply}")
        return target

    def report(self, action, name):
        path = self.work / (self.tag + "-" + name + ".json")
        self.staged.append(path)
        reply = self.invoke(action, path.name)
        if reply.status != Status.OK or not path.is_file():
            raise RuntimeError(f"{action.name} did not produce a report: {reply}")
        shutil.copyfile(path, self.raw / path.name)
        return json.loads(path.read_bytes())

    def save_strings(self, name):
        path = self.work / (self.tag + "-" + name + ".3ds")
        self.staged.append(path)
        report = self.report(Action.SAVE_TOPIC_STRINGS, name)
        if report["schema"] != "dmine-topic-strings/v1" or not report["saved"] or not path.is_file():
            raise RuntimeError(f"native strings were not saved: {report}")
        output = self.raw / path.name
        shutil.copyfile(path, output)
        return output

    def command(self, command, controls=()):
        reply = self.invoke(Action.TOPIC_COMMAND, command)
        evidence = {"bridge_status": reply.status.name, "bridge_return_code": int(reply.status)}
        if reply.status != Status.MODAL_INTERCEPTED:
            return evidence
        output = self.raw / (self.tag + "-" + command + "-uia.json")
        probe_pid = self.desktop.launch(PROBE, (self.pid, self.desktop.name.rsplit("\\", 1)[-1], output),
                                        cwd=self.work, env=runtime_environment(self.shadow))
        deadline = monotonic() + 15
        try:
            code = self.desktop.poll(probe_pid)
            while code is None and monotonic() < deadline:
                sleep(.05)
                code = self.desktop.poll(probe_pid)
            if code != 0:
                raise RuntimeError(f"owned UIA probe did not finish: {code}")
        finally:
            self.desktop.stop(probe_pid)
        snap = json.loads(output.read_bytes())
        if snap["processId"] != self.pid or snap["desktop"] != self.desktop.name.rsplit("\\", 1)[-1]:
            raise ValueError("private UIA identity mismatch")
        dialogs = [w["title"] for w in self.desktop.windows(self.pid)
                   if w["visible"] and w["class"] == "#32770" and w["title"]]
        observed = {row["name"] for row in snap["rows"]}
        if reply.title not in dialogs or not set(controls) <= observed:
            raise ValueError(f"expected dialog controls were not observed: {reply.title!r}")
        return evidence | {"title": reply.title, "controls": list(controls), "status": "INTERACTIVE_ONLY"}


@contextmanager
def session(shadow, raw, tag):
    active = None
    owned = None
    try:
        with PrivateDesktop() as desktop:
            active = desktop.input_desktop_name()
            binary = shadow / "bin/nt_x64"
            pid = desktop.launch(binary / "VisualMine.exe", cwd=binary,
                                 env=runtime_environment(shadow, shadow.parent / "py27"))
            owned = Session(desktop, shadow, pid, raw, tag)
            try:
                yield owned
            finally:
                if active != desktop.input_desktop_name():
                    raise RuntimeError("user input desktop changed during private acceptance")
    finally:
        if owned:
            for path in owned.staged:
                path.unlink(missing_ok=True)


def geometry(owned, name):
    report = owned.report(Action.TOPIC_GEOMETRY, name)
    surfaces = audit_topic_geometry(report)
    meshes = [(s["vertices"], s["faces"]) for s in report["surfaces"]]
    digest = hashlib.sha256(json.dumps(meshes, separators=(",", ":")).encode()).hexdigest()
    if not surfaces:
        raise ValueError("no native surfaces to check")
    residuals = [s["volume_relative_residual"] for s in surfaces if s["volume_relative_residual"] is not None]
    result = {"surface_count": len(surfaces), "closed_surface_count": sum(s["closed"] for s in surfaces),
              "vertex_count": sum(s["vertices"] for s in surfaces),
              "triangle_count": sum(s["triangles"] for s in surfaces),
              "area_m2": math.fsum(s["area_m2"] for s in surfaces),
              "elevation_m": [min(s["elevation_m"][0] for s in surfaces), max(s["elevation_m"][1] for s in surfaces)],
              "max_face_inclination_deg": max(s["max_face_inclination_deg"] for s in surfaces),
              "max_closed_volume_relative_residual": max(residuals, default=None),
              "mesh_sha256": digest, "native_pids": [owned.pid]}
    return result


def geometry_reopen(shadow, raw, tag, asset, operation=None):
    first, second = None, None
    with session(shadow, raw, tag + "-first") as owned:
        owned.open(DESTINATION / asset)
        first = geometry(owned, "shape")
        command = operation(owned) if operation else None
    with session(shadow, raw, tag + "-reopen") as owned:
        owned.open(DESTINATION / asset)
        second = geometry(owned, "shape")
    if first["mesh_sha256"] != second["mesh_sha256"] or first["native_pids"] == second["native_pids"]:
        raise ValueError(f"{asset} failed independent native geometry readback")
    first["native_pids"] += second["native_pids"]
    return first, command


def clear_stored_flows(source, target):
    lines = source.read_text(encoding="gb18030").splitlines()
    for i, line in enumerate(lines):
        if line.startswith("DbVentBranch,"):
            count = int(lines[i + 3])
            lines[i + 12 + count] = "0.000"
    target.write_text("\n".join(lines) + "\n", encoding="gb18030", newline="\r\n")
    if audit_ventilation(target)["nonzero_flow_branches"]:
        raise ValueError("ventilation test input still has precomputed flows")


def run():
    baseline = load_baseline()
    for name, relative in FIXTURES.items():
        if not checked_record(DESTINATION / name, baseline[relative]):
            raise ValueError(f"fixture failed frozen readback: {name}")
    mirror = Path(prepare_shadow()["path"])
    bridge_sha = sha256(BRIDGE)
    shadow = Path(prepare_shadow(binary_mirror=mirror, instance=f"topics-{bridge_sha[:12]}", bridge=BRIDGE,
                                 enable_py27=True, graphics_device=0)["path"])
    tag = uuid4().hex[:8]
    raw = PROJECT / ".wave2/acceptance" / tag
    raw.mkdir(parents=True)

    def pit_dialog(owned):
        owned.open(DESTINATION / "pit-blocks.blk")
        return owned.command("pit", ("露天境界坡度", "导入参数", "运行"))

    pit, pit_command = geometry_reopen(shadow, raw, tag + "-pit", "pit-shells.3dm", pit_dialog)
    print("pit", pit["surface_count"], pit_command, flush=True)
    ug, _ = geometry_reopen(shadow, raw, tag + "-ug", "ug-development.3dm")
    schedule = audit_schedule(DESTINATION / "ug-schedule.3ds")
    with session(shadow, raw, tag + "-schedule") as owned:
        owned.open(DESTINATION / "ug-schedule.3ds")
        native_schedule = owned.save_strings("output")
        schedule_pid = owned.pid
        schedule_command = owned.command("schedule", ("排产开始日期", "确定"))
    with session(shadow, raw, tag + "-schedule-reopen") as owned:
        owned.open(native_schedule)
        schedule["native_pids"] = [schedule_pid, owned.pid]
    checked_schedule = audit_schedule(native_schedule)
    if (checked_schedule["branch_count"] != schedule["branch_count"]
            or not math.isclose(checked_schedule["total_alignment_length_m"],
                                schedule["total_alignment_length_m"], abs_tol=.02)):
        raise ValueError("native schedule export changed the alignment")
    print("underground", ug["surface_count"], schedule["branch_count"], schedule_command, flush=True)

    vent_input = DESTINATION / "vent-network.3ds"
    unsolved = raw / (tag + "-vent-unsolved.3ds")
    clear_stored_flows(vent_input, unsolved)
    with session(shadow, raw, tag + "-vent") as owned:
        owned.open(unsolved)
        vent_command = owned.command("vent")
        if vent_command["bridge_status"] != "OK":
            raise RuntimeError(f"vent solver did not return successfully: {vent_command}")
        solved = owned.save_strings("output")
        vent_pid = owned.pid
    with session(shadow, raw, tag + "-vent-reopen") as owned:
        owned.open(solved)
        vent_pids = [vent_pid, owned.pid]
    vent = {"exact_input": audit_ventilation(vent_input), "snapped_input": audit_ventilation(vent_input, snap_m=.002),
            "solver_input": audit_ventilation(unsolved, snap_m=.002),
            "native_output": audit_ventilation(solved, snap_m=.002), "native_pids": vent_pids,
            "native_output_sha256": sha256(solved)}
    if (vent["native_output"]["branch_count"] != vent["exact_input"]["branch_count"]
            or not vent["native_output"]["nonzero_flow_branches"]
            or vent["native_output"]["unmarked_terminal_nodes"]
            or vent["native_output"]["max_internal_residual_m3_s"] > .002
            or abs(vent["native_output"]["net_boundary_flow_m3_s"]) > .002):
        raise ValueError(f"native vent output did not pass the rounded-flow conservation check: {vent}")
    print("vent", vent["native_output"], flush=True)

    ring = {}
    for asset in ("ring-tunnel.3dm", "ring-orebody.3dm"):
        ring[Path(asset).stem], _ = geometry_reopen(shadow, raw, tag + "-" + Path(asset).stem, asset)
    print("ring geometry", [r["surface_count"] for r in ring.values()], flush=True)

    with session(shadow, raw, tag + "-block") as owned:
        owned.open(DESTINATION / "metal-orebody.3dm", "report.3dm")
        owned.open(DESTINATION / "metal-blocks.blk", "report.blk")
        native_report = owned.report(Action.BLOCK_REPORT, "report")
        block_pid = owned.pid
        block_dialog = owned.command("block", ("分类报告", "统计方法"))
    blocks = audit_block_volume(native_report)
    if set(blocks) != {"full_model", "inside_solid"} or any(r["relative_residual"] > .005 for r in blocks.values()):
        raise ValueError(f"native block report failed independent volume aggregation: {blocks}")
    with session(shadow, raw, tag + "-block-reopen") as owned:
        owned.open(DESTINATION / "metal-orebody.3dm", "report.3dm")
        owned.open(DESTINATION / "metal-blocks.blk", "report.blk")
        reopened = audit_block_volume(owned.report(Action.BLOCK_REPORT, "report"))
        block_pids = [block_pid, owned.pid]
    if blocks != reopened:
        raise ValueError("native block results changed after independent reopen")
    print("block", blocks, flush=True)

    evidence = {"schema": "dmine-wave2-topics/v1", "bridge_sha256": bridge_sha,
                "raw_directory": raw.relative_to(PROJECT).as_posix(),
                "fixtures": {name: {"source": relative, "sha256": baseline[relative][2]}
                             for name, relative in FIXTURES.items()},
                "pit": {"geometry": pit, "command": pit_command,
                        "scope": "Reopened the supplied pit-shell output. The parameter dialog was observed."},
                "underground": {"geometry": ug, "schedule": schedule, "command": schedule_command,
                                "scope": "Reopened development solids and the vendor read/write of the supplied schedule."},
                "ventilation": vent | {"command": vent_command},
                "ring_host_geometry": ring,
                "block_report": blocks | {"native_pids": block_pids, "command": block_dialog,
                                          "scope": "Native BlocksReport and independent aggregation of selected cell volumes."}}
    if any(len(set(pids)) != len(pids) for pids in
           (schedule["native_pids"], vent_pids, block_pids)):
        raise ValueError("readback did not use a fresh process")
    EVIDENCE.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run()
