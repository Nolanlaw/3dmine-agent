"""Run all four private-desktop modeling recipes against frozen vendor examples."""

import argparse
from pathlib import Path
import shutil
from uuid import uuid4

from dmine_agent.baseline import INSTALL, PROJECT, WAVE5, load_baseline, sha256
from dmine_agent.executors.modeling import artifact_record
from dmine_agent.executors.workflow_runtime import write
from dmine_agent.qa.qualification import seal
from dmine_agent.sdk import MineClient, NATIVE_BRIDGE, Workspace

FIXTURES = {
    "dtm_contour": "03_表面模型/04_等值线/00_原始散点.3ds",
    "section_plot": "04_实体模型/02_实体操作/02_矿体.3dm",
    "tunnel_solid": "08_地下采矿/01_中线巷道/04_中线.3ds",
    "pit_bench_road": "07_露天采矿/01_采场设计/00_基坑.3ds",
}
REPORT = WAVE5 / "wave5-modeling-report.json"
STR_START = "0,0,0,0,0,0,0,0,"


def stage(topic, folder, baseline):
    relative = "demo/专题示例/" + FIXTURES[topic]
    source = INSTALL / relative
    original = folder / ("source" + source.suffix)
    expected = baseline[relative]
    shutil.copyfile(source, original)
    if [original.stat().st_size, sha256(original)] != expected[1:]:
        raise ValueError(f"frozen sample copy differs: {relative}")
    profile = "frozen source"
    working = original
    if topic in {"tunnel_solid", "pit_bench_road"}:
        rows = original.read_text(encoding="gb18030").splitlines()
        start = rows.index(STR_START) + 1
        end = next(i for i in range(start, len(rows)) if rows[i].startswith("0,"))
        if topic == "tunnel_solid":
            # A single surveyed span tests a new closed solid at a controlled bend radius.
            vertices = rows[start:start + 2]
            profile = "first surveyed centreline span; unchanged XYZ"
        else:
            # Set the design toe to its 150 m floor rather than cap a warped
            # surveyed outline. The vendor's XY boundary is preserved.
            vertices = []
            for row in rows[start:end]:
                fields = row.split(",")
                fields[3] = "150.000"
                vertices.append(",".join(fields))
            profile = "frozen toe XY at the 150 m design floor"
        working = folder / "input.3ds"
        working.write_text("\n".join([*rows[:start], *vertices, "0,0.000,0.000,0.000,",
                                       "0, 0.000, 0.000, 0.000, END", ""]),
                           encoding="gb18030", newline="\r\n")
    return working, {"source_relative": relative, "source": artifact_record(original),
                     "working": artifact_record(working), "profile": profile}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", choices=FIXTURES, action="append")
    args = parser.parse_args()
    topics = tuple(dict.fromkeys(args.topic or FIXTURES))
    run = WAVE5 / "staged" / uuid4().hex[:12]
    baseline = load_baseline()
    cases = {}
    for topic in topics:
        folder = run / topic
        folder.mkdir(parents=True)
        source, fixture = stage(topic, folder, baseline)
        op = f"workflow.{topic}@1"
        with Workspace.native(folder) as workspace:
            client = MineClient(workspace)
            plan = client.plan("Wave5-" + uuid4().hex, [op]).add(
                "model", op, inputs={"file_ref": f"work://drawing/{source.name}"})
            result = client.run(plan)
        if result["status"] != "completed":
            raise RuntimeError(f"modeling workflow did not commit: {result}")
        receipt = result["outputs"]["model"]["receipt"]
        cases[topic] = {"fixture": fixture, "receipt": receipt}
        write(run / "progress.json", cases)
        print(topic, receipt["native_pids"], receipt["artifacts"][0]["path"], flush=True)
    destination = REPORT if set(topics) == set(FIXTURES) else run / "report.json"
    write(destination, seal({"schema": "dmine-wave5-modeling/v1", "bridge_sha256": sha256(NATIVE_BRIDGE),
                             "cases": cases}))
    print(destination.relative_to(PROJECT), flush=True)


if __name__ == "__main__":
    main()
