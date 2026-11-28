"""Native modeling recipes with isolated process readback and L0 reconciliation."""

from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import shutil
from time import monotonic, sleep

import numpy as np
from PIL import Image
from scipy.ndimage import label

from ..baseline import PROJECT, WAVE5, is_link, sha256
from ..camel_ir import MODELING_INPUTS
from ..headless import modeling as audit
from ..interchange import json_bytes
from ..ledger import file_lock
from ..qa.visual_diff import compare_visuals, export_viewport
from ..shadow_launcher import prepare_shadow
from .native_pipe_client import Action, Status
from .workflow_runtime import WorkflowRuntime, write


MODELING = WAVE5 / "modeling"


def _visible_picks(path, count=1):
    with Image.open(path) as image:
        rgb = np.asarray(image.convert("RGB"), dtype=np.int32)
    h, w, _ = rgb.shape
    bg = np.median(rgb[[0, 0, -1, -1], [0, -1, 0, -1]], axis=0)
    foreground = np.max(np.abs(rgb - bg), axis=2) > 32
    if count == 1:
        masks = [foreground]
    else:
        components, _ = label(foreground, structure=np.ones((3, 3)))
        sizes = np.bincount(components.ravel())
        candidates = np.argsort(sizes[1:])[-count:] + 1
        if len(candidates) != count or any(sizes[i] < 40 for i in candidates):
            raise ValueError("separate native rim targets are not visible")
        masks = [components == i for i in candidates]
    points = []
    for mask in masks:
        y, x = np.nonzero(mask)
        interior = (y > h * .14) & (y < h * .86) & (x > w * .14) & (x < w * .86)
        y, x = y[interior], x[interior]
        if not len(x):
            raise ValueError("no visible geometry in the native viewport")
        centre = .55 if count > 1 else .5
        i = np.argmin((x - w * centre) ** 2 + (y - h * .5) ** 2)
        points.append((float(x[i] / w), float(y[i] / h)))
    return points


@contextmanager
def _phase(shadow, raw, tag, name, pids):
    from ..sdk import Workspace

    with Workspace.native(raw, shadow=shadow) as workspace:
        run = WorkflowRuntime(workspace, raw, tag)
        run.open(name)
        active = run.slot.desktop.input_desktop_name()
        if run.slot.pid in pids:
            raise ValueError("native readback requires a newly launched process")
        pids.append(run.slot.pid)
        run.record({"pid": run.slot.pid, "desktop": run.slot.desktop.name, "opened": name})
        try:
            yield run
        finally:
            if run.slot.desktop is None or run.slot.desktop.input_desktop_name() != active:
                raise RuntimeError("native workflow could not verify the input desktop")


def _terrain(shadow, raw, source, pids):
    with _phase(shadow, raw, "build", source.name, pids) as run:
        run.command("AppServerM3::CreateDtm", modal="生成DTM参数")
        run.click("确定", expected="closed")
        run.await_ready()
        created = run.geometry("terrain")
        dtm = run.export("terrain.3dm")

    with _phase(shadow, raw, "contour", dtm.name, pids) as run:
        reopened = run.geometry("terrain")
        summary = audit.verify_surface_reopen(created, reopened)
        surface, _ = audit.one_surface(reopened)
        terrain = audit.terrain(np.concatenate(audit.strings(source)), surface)
        run.fit()
        view = run.viewport()
        result = run.invoke(Action.RUN_COMMAND, "AppServerM3::CreateDtmContour")
        run.record({"operation": "AppServerM3::CreateDtmContour", "status": result.status.name})
        if result.status != Status.OUTCOME_UNKNOWN or result.modal:
            raise RuntimeError(f"native contour command did not request a terrain selection: {result}")
        run.viewport_input(view, "pick")
        deadline = monotonic() + 5
        while monotonic() < deadline:
            state = run.invoke(Action.INSPECT)
            if state.modal:
                break
            sleep(.1)
        if not state.modal or state.title != "DTM等值线":
            raise RuntimeError(f"native terrain pick did not produce the contour dialog: {state}")
        run.click("确定", expected="closed")
        run.await_ready(view)
        contours = run.export("contours.3ds")

    with _phase(shadow, raw, "reopen", contours.name, pids) as run:
        saved = run.export("contours-readback.3ds")
        lines, drift = audit.verify_strings_reopen(contours, saved)
        contour_audit = audit.contours(lines, terrain["elevation_m"], 2)
    return [dtm, contours], {"terrain": terrain | summary, "contours": contour_audit | {"coordinate_drift_m": drift}}


def _section(shadow, raw, source, pids):
    with _phase(shadow, raw, "cut", source.name, pids) as run:
        run.fit()
        view = run.viewport()
        source_surface, _ = audit.one_surface(run.geometry("orebody"))
        run.command("AppServerM17::CreateCuttingPlane", modal="切割剖面")
        observed = run.observe()
        options = [row for row in observed["tree"]["rows"] if row["source"] == "UIA" and
                   row["root"] == observed["ui_state"]["window"] and row["name"] == "切割实体" and
                   row["role"] == "ControlType.CheckBox"]
        if not options or options[0]["toggleState"] not in {"On", "Off"}:
            raise ValueError("native section solid checkbox is unavailable")
        if options[0]["toggleState"] == "Off":
            run.click("切割实体")
        run.click("确定", expected="closed")
        for point in ((.18, .5), (.82, .5)):
            run.viewport_input(view, "pick", *point)
            sleep(.3)
        run.await_ready(view)
        cut = run.export("section.3ds")

    for tag in ("plot", "reopen"):
        with _phase(shadow, raw, tag, cut.name, pids) as run:
            run.command("AppServerM0::Plane_XZ")
            run.fit()
            readback = run.export(f"{tag}-section.3ds")
            lines, drift = audit.verify_strings_reopen(cut, readback)
            image = raw / f"{tag}-section.png"
            export_viewport(run.capture(f"{tag}-section.bmp"), image)

    compare = compare_visuals(raw / "plot-section.png", raw / "reopen-section.png", raw / "section-difference.png")
    if compare["ssim"] < .99:
        raise ValueError("native reopened section render differs from its print-size proof")
    result = audit.section(source_surface, lines)
    return [cut, raw / "plot-section.png", raw / "reopen-section.png", raw / "section-difference.png"], (
        result | {"coordinate_drift_m": drift, "visual": compare})


def _tunnel(shadow, raw, source, pids):
    with _phase(shadow, raw, "loft", source.name, pids) as run:
        run.fit()
        view = run.viewport()
        pick, = _visible_picks(run.capture("alignment.bmp"))
        run.command("AppServerM7::CenterLineUgBranchSolid", modal="绘制井巷参数")
        run.click("确定", expected="closed")
        run.viewport_input(view, "pick", *pick)
        sleep(.3)
        run.viewport_input(view, "finish", *pick)
        run.await_ready(view)
        created = run.geometry("tunnel")
        tunnel = run.export("tunnel.3dm")

    with _phase(shadow, raw, "reopen", tunnel.name, pids) as run:
        reopened = run.geometry("tunnel")
        summary = audit.verify_surface_reopen(created, reopened)
        surface, _ = audit.one_surface(reopened)
        result = audit.tunnel(surface, summary)
    return [tunnel], summary | result


def _bench(shadow, raw, source, pids):
    with _phase(shadow, raw, "expand", source.name, pids) as run:
        run.fit()
        view = run.viewport()
        pick, = _visible_picks(run.capture("toe.bmp"))
        run.command("AppServerM8::ExtendFixedHeight", modal="扩展台阶高度")
        run.click("确定", expected="closed")
        run.viewport_input(view, "pick", *pick)
        sleep(.3)
        run.viewport_input(view, "finish", *pick)
        run.await_ready(view)
        rings = run.export("toe-crest.3ds")

    with _phase(shadow, raw, "link", rings.name, pids) as run:
        run.fit()
        view = run.viewport()
        picks = _visible_picks(run.capture("toe-crest.bmp"), count=2)
        run.command("AppServerM4::TriangleBetweenSegment", modal="输入名称")
        run.click("确定", expected="closed")
        for point in picks:
            run.viewport_input(view, "pick", *point)
            sleep(.25)
        run.await_ready(view)
        created = run.geometry("bench")
        bench = run.export("bench.3dm")
        saved_rings = run.export("toe-crest-readback.3ds")
        curves, _ = audit.verify_strings_reopen(rings, saved_rings)

    with _phase(shadow, raw, "reopen", bench.name, pids) as run:
        reopened = run.geometry("bench")
        summary = audit.verify_surface_reopen(created, reopened)
        surface, _ = audit.one_surface(reopened)
        result = audit.bench(surface, curves)
    return [rings, bench], summary | result


def artifact_record(path):
    return {"path": path.relative_to(PROJECT).as_posix(), "sha256": sha256(path), "bytes": path.stat().st_size}


def run_workflow(request, workspace):
    """Stage authorized input, and publish a receipt only after independent native readback."""
    operation = request.operation
    if request.inputs.keys() != {"file_ref"} or operation not in MODELING_INPUTS:
        raise ValueError("unknown modeling operation or input")
    source = request.inputs["file_ref"]
    if not isinstance(source, Path) or source.suffix.lower() != MODELING_INPUTS[operation] or is_link(source):
        raise ValueError(f"{operation} requires a physical {MODELING_INPUTS[operation]} asset")
    scope = [workspace, request.operation_id, request.node_id]
    key = hashlib.sha256(json_bytes(scope)).hexdigest()[:24]
    raw = MODELING / key
    done = raw / "result.json"
    inputs = {"operation": operation, "asset_generation": request.expected_generation, "source_sha256": sha256(source)}
    with file_lock(MODELING / f"{key}.lock"):
        if raw.exists():
            if not done.is_file() or is_link(done):
                return {"blocked": True, "code": "MODELING_NOT_VERIFIED", "evidence": raw.relative_to(PROJECT).as_posix()}
            result = json.loads(done.read_bytes())
            if result["inputs"] != inputs:
                raise ValueError("modeling operation ID is already associated with another source")
            for artifact in result["artifacts"]:
                path = PROJECT / artifact["path"]
                if path.parent != raw or is_link(path) or artifact_record(path) != artifact:
                    raise ValueError("native workflow artifact changed since verification")
            return {"receipt": result}
        raw.mkdir(parents=True)
        staged = raw / ("input" + source.suffix.lower())
        shutil.copyfile(source, staged)
        if sha256(staged) != inputs["source_sha256"]:
            raise ValueError("registered source changed while making its work copy")
        from ..sdk import NATIVE_BRIDGE

        shadow = Path(prepare_shadow(instance=f"model-{key}", bridge=NATIVE_BRIDGE, enable_py27=True,
                                     graphics_device=0)["path"])
        handlers = dict(zip(MODELING_INPUTS, (_terrain, _section, _tunnel, _bench), strict=True))
        pids = []
        try:
            products, math = handlers[operation](shadow, raw, staged, pids)
        except (OSError, RuntimeError, ValueError) as exc:
            failure = raw / "failure.json"
            write(failure, {"inputs": inputs, "pid_history": pids, "type": type(exc).__name__, "error": str(exc)})
            return {"blocked": True, "code": "MODELING_NOT_VERIFIED", "evidence": failure.relative_to(PROJECT).as_posix()}
        result = {"schema": "dmine-modeling/v1", "inputs": inputs, "native_pids": pids,
                  "artifacts": [artifact_record(path) for path in products], "l0": math}
        write(done, result)
        return {"receipt": result}
