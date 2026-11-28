"""Sign-off-gated blasting CAD drafts with real native dispatch and reopen readback.

Every restricted blasting command keeps its default POLICY_RESTRICTED_DISCOVERY_ONLY
interception. The explicit draft mode (native.blasting_cad@1 with
draft_for_human_signoff=True) dispatches the real vendor command inside the owned
private desktop and stamps the ledger receipt with
DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF. The two official demo recipes below
verify the denial surfaces, observe and safely close every raised dialog,
export fresh CAD geometry and a 300-DPI viewport PNG, and read the export back
through an independent VisualMine process with exact zero-metre drift.
"""

from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import shutil
from uuid import uuid4

import numpy as np

from ..baseline import PROJECT, WAVE5, is_link, sha256
from ..camel_ir import BLASTING_CAD
from ..command_registry import ENGINEERING_SIGNOFF, RESTRICTED, SIGNOFF_DRAFT_STATUS
from ..interchange import json_bytes
from ..ledger import file_lock
from ..qa.visual_diff import export_viewport
from ..shadow_launcher import prepare_shadow
from .workflow_runtime import WorkflowRuntime, write

BLASTING = WAVE5 / "blasting"

UNDERGROUND_DENIALS = ("AppServerM10Ext::Setup", "AppServerM10Ext::CreateRingHole",
                       "AppServerM10Ext::ChargeHole")
UNDERGROUND_DRAFTS = ("AppServerM10Ext::Setup", "AppServerM10Ext::DisplayRingHole",
                      "AppServerM10Ext::ReportGrade", "AppServerM10Ext::PlotBlastCell")
OPEN_PIT_DENIALS = ("AppServerM18::BlastHoleSetup", "AppServerM18::BlastCharge",
                    "AppServerM18::BlastReport")
OPEN_PIT_DRAFTS = ("AppServerM18::BlastHoleSetup", "AppServerM18::DisplayBlastInfo",
                   "AppServerM18::BlastReport", "AppServerM18::BlastCharge")
VARIANTS = {
    "underground": (UNDERGROUND_DENIALS, UNDERGROUND_DRAFTS,
                    ("design_ref", "tunnel_ref", "orebody_ref"), ("unit_ref", "plan_ref")),
    "open_pit": (OPEN_PIT_DENIALS, OPEN_PIT_DRAFTS,
                 ("design_ref", "pit_ref"), ("plan_ref",)),
}
BUTTON_PREFERENCES = ("取消", "Cancel", "关闭", "退出", "Close", "确定")


def artifact_record(path):
    return {"path": path.relative_to(PROJECT).as_posix(), "sha256": sha256(path), "bytes": path.stat().st_size}


@contextmanager
def _phase(shadow, raw, tag, pids):
    from ..sdk import Workspace

    with Workspace.native(raw, shadow=shadow) as workspace:
        run = WorkflowRuntime(workspace, raw, tag)
        run.inspect()
        if run.slot.pid in pids:
            raise ValueError("native readback requires a newly launched process")
        pids.append(run.slot.pid)
        active = run.slot.desktop.input_desktop_name()
        run.record({"pid": run.slot.pid, "desktop": run.slot.desktop.name, "tag": tag})
        try:
            yield run
        except BaseException:
            raise
        finally:
            if run.slot.desktop is not None and run.slot.desktop.input_desktop_name() != active:
                raise RuntimeError("blasting workflow could not verify the input desktop")


def _denied(run, operation, inputs):
    plan = run.client.plan("W5B-" + uuid4().hex, [operation]).add("step", operation, inputs=inputs)
    output = run.client.run(plan)["outputs"]["step"]
    if not output.get("blocked"):
        raise RuntimeError(f"{operation} unexpectedly admitted a default blasting dispatch")
    return output


def _record_denials(run, variant, denials):
    evidence = []
    for key in denials:
        revision = run.inspect()["ui_tree_revision"]
        for surface, inputs in (
            ("bridge.command@1", {"command": key, "ui_tree_revision": revision}),
            ("native.blasting_cad@1", {"command": key, "draft_for_human_signoff": False,
                                       "ui_tree_revision": revision}),
        ):
            denied = _denied(run, surface, inputs)
            if denied.get("code") != RESTRICTED:
                raise RuntimeError(f"{surface} changed its default interception for {key}: {denied}")
            evidence.append({"command": key, "surface": surface,
                             "draft_for_human_signoff": False, "code": denied["code"]})
    revision = run.inspect()["ui_tree_revision"]
    plan = (run.client.plan("W5B-nocap-" + uuid4().hex, ["bridge.inspect@1"])
            .add("step", "native.blasting_cad@1",
                 inputs={"command": denials[0], "draft_for_human_signoff": True,
                         "ui_tree_revision": revision}))
    try:
        run.client.run(plan)
    except PermissionError:
        evidence.append({"command": denials[0], "surface": "native.blasting_cad@1",
                         "draft_for_human_signoff": True,
                         "code": "CAPABILITY_REQUIRED"})
    else:
        raise RuntimeError("blasting draft ran without the declared native.blasting_cad@1 capability")
    run.record({"step": "denials", "variant": variant, "denials": evidence})
    return evidence


def _close_modal(run, key):
    observed = run.observe()
    state = observed["ui_state"]
    title = state["modal_title"]
    buttons = {row["name"]: row for row in observed["tree"]["rows"]
               if row["root"] == state["window"] and row["source"] == "MSAA"
               and row["windowClass"] == "Button" and row["nativeWindow"]}
    choice = next((name for name in BUTTON_PREFERENCES if name in buttons), None)
    evidence = {"title": title, "rows": len(observed["tree"]["rows"]), "buttons": sorted(buttons)}
    if choice is None:
        run.record({"step": "draft_modal_unclosable", "command": key, "modal": evidence})
        raise RuntimeError(f"draft dialog has no safe closing control: {title!r}")
    selector = {name: buttons[choice][name] for name in ("source", "hwnd", "path", "windowClass", "name", "role")}
    closed = run.act(observed, "click", selector, expected="closed")
    evidence["close_button"] = choice
    evidence["closure"] = closed["action"].get("observed")
    run.await_ready()
    return evidence


def _draft_dispatch(run, key):
    if run.inspect()["modal_title"] is not None:
        raise RuntimeError(f"a stale modal owns the session before dispatching {key}")
    result = run.draft_command(key)
    if result["engineering_signoff"] != ENGINEERING_SIGNOFF or not result["command"]["draft_bridge_flag"]:
        raise RuntimeError(f"draft receipt lacks the enforced sign-off stamp: {result}")
    evidence = {"command": key, "status": result["command"]["status"],
                "observed_modal": result["command"]["observed_modal"],
                "engineering_signoff": result["engineering_signoff"]}
    if result["ui_state"].get("modal_title") is not None:
        evidence["modal"] = _close_modal(run, key)
    else:
        observed = run.observe()
        evidence["observation"] = {"rows": len(observed["tree"]["rows"]),
                                   "modals": [row["title"] for row in observed["tree"]["modals"]]}
    run.record({"step": "draft_command", **evidence})
    return evidence


def _identity(report):
    return {
        "entities": dict(report.get("entities") or {}),
        "surfaces": [{"closed": surface["closed"], "vertices": surface["vertices"], "faces": surface["faces"]}
                     for surface in report["surfaces"]],
        "polylines": [{"closed": line["closed"], "vertices": line["vertices"]} for line in report["polylines"]],
    }


def _reopen_drift(first, second):
    if (first["entities"] != second["entities"] or
            len(first["surfaces"]) != len(second["surfaces"]) or
            len(first["polylines"]) != len(second["polylines"])):
        raise ValueError("native export changed its entity census on reopen")
    drift = 0.0
    for label in ("surfaces", "polylines"):
        for source, reopened in zip(first[label], second[label], strict=True):
            if source["closed"] != reopened["closed"] or (
                    label == "surfaces" and source["faces"] != reopened["faces"]):
                raise ValueError("native export changed topology on reopen")
            original = np.asarray(source["vertices"], dtype=float)
            current = np.asarray(reopened["vertices"], dtype=float)
            if original.shape != current.shape:
                raise ValueError("native export changed vertex counts on reopen")
            if original.size:
                drift = max(drift, float(np.max(np.abs(original - current))))
    return drift


def _run_variant(shadow, raw, pids, variant, files):
    denials, drafts, required, optional = VARIANTS[variant]
    for port in required:
        if port not in files:
            raise ValueError(f"{variant} requires {port}")
    for port in files:
        if port not in required and port not in optional:
            raise ValueError(f"{variant} does not accept {port}")
    dispatches = []
    if variant == "underground":
        order = [files["tunnel_ref"], files["orebody_ref"]] + [files[port] for port in optional if port in files]
        order.append(files["design_ref"])
        prefix = "ug-draft"
    else:
        order = [files["pit_ref"], files["design_ref"]] + [files[port] for port in optional if port in files]
        prefix = "op-draft"
    with _phase(shadow, raw, "draft", pids) as run:
        evidence = _record_denials(run, variant, denials)
        for staged in order:
            run.open(staged.name)
        run.fit()
        for key in drafts:
            dispatches.append(_draft_dispatch(run, key))
        run.fit()
        created = run.geometry(f"{variant}-draft")
        saved_3dm = run.export(f"{prefix}.3dm")
        saved_3ds = run.export(f"{prefix}-lines.3ds")
        png = raw / f"{variant}-draft.png"
        visual = export_viewport(run.capture(f"{variant}-draft.bmp"), png)
    with _phase(shadow, raw, "reopen", pids) as run:
        run.open(saved_3dm.name)
        run.open(saved_3ds.name)
        run.fit()
        reopened = run.geometry(f"{variant}-reopen")
        reopened_png = raw / f"{variant}-reopen.png"
        export_viewport(run.capture(f"{variant}-reopen.bmp"), reopened_png)
    drift = _reopen_drift(_identity(created), _identity(reopened))
    if drift != 0.0:
        raise ValueError(f"{variant} export drifted {drift:g} m on independent reopen")
    entities = dict(created.get("entities") or {})
    return {"schema": "dmine-blasting-cad/v1", "variant": variant, "native_pids": sorted(set(pids)),
            "denials": evidence, "drafts": dispatches, "signoff_status": SIGNOFF_DRAFT_STATUS,
            "engineering_signoff": dict(ENGINEERING_SIGNOFF),
            "artifacts": [artifact_record(saved_3dm), artifact_record(saved_3ds),
                          artifact_record(png), artifact_record(reopened_png)],
            "l0": {"coordinate_drift_m": drift, "surfaces": len(created["surfaces"]),
                   "polylines": len(created["polylines"]), "entities": entities,
                   "entity_count": sum(entities.values()),
                   "viewports": [{"name": png.name, **visual}, {"name": reopened_png.name, "dpi": 300}]}}


def run_workflow(request, workspace):
    """Stage the official demo copies and publish only after independent readback."""
    operation = request.operation
    if operation not in BLASTING_CAD or request.inputs.keys() > set(BLASTING_CAD[operation]):
        raise ValueError("unknown blasting operation or inputs")
    variant = request.inputs.get("variant")
    if variant not in VARIANTS or not isinstance(request.inputs.get("design_ref"), Path):
        raise ValueError("blasting draft requires a supported variant and design drawing")
    sources = {port: value for port, value in request.inputs.items() if isinstance(value, Path)}
    for port, source in sources.items():
        if is_link(source) or not source.is_file():
            raise ValueError(f"{port} must be a physical demo copy")
    scope = [workspace, request.operation_id, request.node_id]
    key = hashlib.sha256(json_bytes(scope)).hexdigest()[:24]
    raw = BLASTING / key
    done = raw / "result.json"
    inputs = {"operation": operation, "variant": variant, "asset_generation": request.expected_generation,
              "sources": {port: {"sha256": sha256(source), "bytes": source.stat().st_size}
                          for port, source in sorted(sources.items())}}
    with file_lock(BLASTING / f"{key}.lock"):
        if raw.exists():
            if not done.is_file() or is_link(done):
                return {"blocked": True, "code": "BLASTING_NOT_VERIFIED", "evidence": raw.relative_to(PROJECT).as_posix()}
            result = json.loads(done.read_bytes())
            if result["inputs"] != inputs:
                raise ValueError("blasting operation ID is already associated with another source")
            for artifact in result["artifacts"]:
                path = PROJECT / artifact["path"]
                if path.parent != raw or is_link(path) or artifact_record(path) != artifact:
                    raise ValueError("native blasting artifact changed since verification")
            return {"receipt": result}
        raw.mkdir(parents=True)
        staged = {}
        names = {"design_ref": "design", "unit_ref": "unit", "plan_ref": "plan",
                 "tunnel_ref": "tunnel", "orebody_ref": "orebody", "pit_ref": "pit"}
        for port, source in sorted(sources.items()):
            leaf = f"{names[port]}{source.suffix.lower()}"
            target = raw / leaf
            shutil.copyfile(source, target)
            if sha256(target) != inputs["sources"][port]["sha256"]:
                raise ValueError("registered source changed while making its blasting work copy")
            staged[port] = target
        from ..sdk import NATIVE_BRIDGE

        shadow = Path(prepare_shadow(instance=f"blast-{key}", bridge=NATIVE_BRIDGE, enable_py27=True,
                                     graphics_device=0)["path"])
        pids = []
        try:
            result = _run_variant(shadow, raw, pids, variant, staged)
            result = {"inputs": inputs, **result}
        except (OSError, RuntimeError, ValueError) as exc:
            failure = raw / "failure.json"
            write(failure, {"inputs": inputs, "pid_history": pids, "type": type(exc).__name__, "error": str(exc)})
            return {"blocked": True, "code": "BLASTING_NOT_VERIFIED", "evidence": failure.relative_to(PROJECT).as_posix()}
        write(done, result)
        return {"receipt": result}
