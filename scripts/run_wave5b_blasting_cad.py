"""Run the two sign-off-gated blasting CAD drafts against the frozen vendor demos."""

import argparse
from pathlib import Path
import shutil
from uuid import uuid4

from dmine_agent.baseline import INSTALL, PROJECT, WAVE5, load_baseline, sha256
from dmine_agent.executors.blasting_cad import artifact_record
from dmine_agent.executors.workflow_runtime import write
from dmine_agent.qa.qualification import seal
from dmine_agent.sdk import MineClient, NATIVE_BRIDGE, Workspace

FIXTURES = {
    "underground": {
        "design_ref": "demo/专题示例/08_地下采矿/06_中深孔设计/01_设计排线.3ds",
        "unit_ref": "demo/专题示例/08_地下采矿/06_中深孔设计/02_设计爆破单元.3ds",
        "plan_ref": "demo/专题示例/08_地下采矿/06_中深孔设计/03_计划.3ds",
        "tunnel_ref": "demo/专题示例/08_地下采矿/06_中深孔设计/04-巷道.3dm",
        "orebody_ref": "demo/专题示例/08_地下采矿/06_中深孔设计/05-矿体.3dm",
    },
    "open_pit": {
        "pit_ref": "demo/专题示例/07_露天采矿/14_露天台阶爆破设计/00_采坑现状.3dm",
        "design_ref": "demo/专题示例/07_露天采矿/14_露天台阶爆破设计/01_采坑现状.3ds",
        "plan_ref": "demo/专题示例/07_露天采矿/14_露天台阶爆破设计/02_（两个自由面）排间顺序微差起爆.3ds",
    },
}
STAGED_NAMES = {"design_ref": "design", "unit_ref": "unit", "plan_ref": "plan",
                "tunnel_ref": "tunnel", "orebody_ref": "orebody", "pit_ref": "pit"}
REPORT = WAVE5 / "wave5b-blasting-report.json"


def stage(variant, folder, baseline):
    fixture = {}
    for port, relative in FIXTURES[variant].items():
        source = INSTALL / relative
        frozen = baseline[relative]
        original = folder / ("source-" + STAGED_NAMES[port] + source.suffix.lower())
        shutil.copyfile(source, original)
        if [original.stat().st_size, sha256(original)] != frozen[1:]:
            raise ValueError(f"frozen sample copy differs: {relative}")
        working = folder / (STAGED_NAMES[port] + source.suffix.lower())
        shutil.copyfile(original, working)
        fixture[port] = {"source_relative": relative, "source": artifact_record(original),
                         "working": artifact_record(working), "port": port}
    return fixture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=tuple(FIXTURES), action="append")
    args = parser.parse_args()
    variants = tuple(dict.fromkeys(args.variant or tuple(FIXTURES)))
    run = WAVE5 / "staged" / "blasting" / uuid4().hex[:12]
    baseline = load_baseline()
    cases = {}
    for variant in variants:
        folder = run / variant
        folder.mkdir(parents=True)
        fixture = stage(variant, folder, baseline)
        inputs = {"variant": variant,
                  **{port: f"work://drawing/{STAGED_NAMES[port]}{Path(relative).suffix.lower()}"
                     for port, relative in FIXTURES[variant].items()}}
        operation = "workflow.blasting_cad@1"
        with Workspace.native(folder) as workspace:
            client = MineClient(workspace)
            plan = client.plan("Wave5B-" + uuid4().hex, [operation]).add("blasting", operation, inputs=inputs)
            result = client.run(plan)
        if result["status"] != "completed":
            raise RuntimeError(f"blasting draft did not commit: {result}")
        receipt = result["outputs"]["blasting"]["receipt"]
        cases[variant] = {"fixture": fixture, "receipt": receipt}
        write(run / "progress.json", cases)
        print(variant, receipt["native_pids"], receipt["l0"]["coordinate_drift_m"], flush=True)
    destination = REPORT if set(variants) == set(FIXTURES) else run / "report.json"
    write(destination, seal({"schema": "dmine-wave5b-blasting/v1", "bridge_sha256": sha256(NATIVE_BRIDGE),
                             "cases": cases}))
    print(destination.relative_to(PROJECT), flush=True)


if __name__ == "__main__":
    main()
