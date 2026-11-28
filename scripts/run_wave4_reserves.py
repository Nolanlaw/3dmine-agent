"""Run the VC10 reserves API and an independent reduction in fresh Windows processes."""

from datetime import datetime, timezone
import json
import math
from pathlib import Path
from uuid import uuid4

from run_wave2_topics import BRIDGE, DESTINATION, FIXTURES, PROJECT, checked_record, session

from dmine_agent.baseline import load_baseline, sha256
from dmine_agent.executors.native_pipe_client import Action
from dmine_agent.executors.native_workspace import _reserve_payload
from dmine_agent.headless.topic_audit import audit_reserve_grid
from dmine_agent.shadow_launcher import prepare_shadow


FIELDS = {"density_field": "比重", "category_field": "类型", "ore_label": "矿", "grade_field": "TFe"}


def native_totals(owned):
    owned.open(DESTINATION / "metal-orebody.3dm", "cells.3dm")
    owned.open(DESTINATION / "metal-blocks.blk", "cells.blk")
    geometry = owned.report(Action.TOPIC_GEOMETRY, "shape")
    if not geometry["surfaces"] or not all(item["closed"] for item in geometry["surfaces"]):
        raise ValueError("expected one or more closed native solids")
    records = []
    for index, mesh in enumerate(geometry["surfaces"]):
        name = f"direct-{index}"
        payload = owned.work / f"{owned.tag}-{name}.res"
        owned.staged.append(payload)
        with payload.open("xb") as stream:
            stream.write(_reserve_payload(FIELDS | {"solid_ref": mesh}))
        records.append(owned.report(Action.DIRECT_RESERVES, name))
    print("native", json.dumps(records), flush=True)
    keys = ("volume_m3", "ore_tonnes", "other_tonnes", "metal_tonnes")
    totals = {key: math.fsum(record[key] for record in records) for key in keys}
    if totals["ore_tonnes"] <= 0:
        raise ValueError("native report contains no classified ore")
    totals["grade_percent"] = totals["metal_tonnes"] / totals["ore_tonnes"] * 100
    cells = owned.report(Action.RESERVE_CELLS, "cells")["rows"]
    independent = audit_reserve_grid(cells, geometry["surfaces"], divisions=1, ore_label=FIELDS["ore_label"],
                                     default_density=2.7)
    print("independent", json.dumps(independent), flush=True)
    return {"pid": owned.pid, "solids": records, "native": totals, "independent": independent,
            "cell_count": len(cells)}


def main():
    assets = ("metal-blocks.blk", "metal-orebody.3dm")
    baseline = load_baseline()
    if not all(checked_record(DESTINATION / name, baseline[FIXTURES[name]]) for name in assets):
        raise ValueError("reserve fixtures differ from the frozen installation")
    mirror = Path(prepare_shadow()["path"])
    bridge_hash = sha256(BRIDGE)
    shadow = Path(prepare_shadow(binary_mirror=mirror, instance=f"reserves-{bridge_hash[:12]}",
                                 bridge=BRIDGE, enable_py27=True, graphics_device=0)["path"])
    tag = uuid4().hex[:8]
    raw = PROJECT / ".wave5" / "wave4-reserves" / tag
    raw.mkdir(parents=True)
    with session(shadow, raw, tag + "-first") as owned:
        first = native_totals(owned)
    with session(shadow, raw, tag + "-reopen") as owned:
        reopened = native_totals(owned)
    residuals = {key: abs(first["native"][key] - first["independent"][key]) / first["independent"][key]
                 for key in ("volume_m3", "ore_tonnes", "metal_tonnes")}
    result = {"schema": "dmine-wave4-reserves/v1", "utc": datetime.now(timezone.utc).isoformat(),
              "bridge_sha256": bridge_hash, "fields": FIELDS, "first": first, "reopened": reopened,
              "relative_residuals": residuals, "raw": str(raw.relative_to(PROJECT))}
    (raw / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if first["pid"] == reopened["pid"] or any(first[key] != reopened[key] for key in ("native", "independent", "cell_count")):
        raise ValueError("native reserves did not reproduce after independent reopen")
    if residuals["volume_m3"] > .005 or max(residuals["ore_tonnes"], residuals["metal_tonnes"]) > .01:
        raise ValueError(f"native reserves reconciliation out of tolerance: {residuals}")
    print(json.dumps(result, ensure_ascii=True), flush=True)


if __name__ == "__main__":
    main()
