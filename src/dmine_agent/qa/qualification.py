"""Deterministic report hashes and IQ/OQ/PQ readback for a local installation."""

from datetime import datetime, timezone
from importlib import metadata
from math import sqrt
import platform
from pathlib import Path
import sys

from .. import __version__
from ..baseline import BASELINE, PROJECT, WAVE5, is_link, load_baseline, sha256
from ..interchange import decode_json, digest, json_bytes


REPORT = PROJECT / ".wave5/dmine-bench-v1-report.json"
QUALIFICATION = PROJECT / ".wave5/dmine-iq-oq-pq.json"
VISUAL_EVIDENCE = REPORT.parent / "bench-evidence"
MODELING_REPORT = WAVE5 / "wave5-modeling-report.json"
BRIDGE = PROJECT / "native/Module_99_AgentBridge/build/Module_99_AgentBridge.dll"
PROBE = PROJECT / "native/DmineUiaProbe/build/DmineUiaProbe.exe"
PY27 = PROJECT / ".shadow-runtime/py27/python.exe"
TRACKS = {"protocol": 30, "engineering": 60, "adversarial": 30, "wave4": 7, "wave5_modeling": 4}
CASE_COUNT = sum(TRACKS.values())


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def seal(document):
    if "sha256" in document:
        raise ValueError("report has an existing seal")
    return document | {"sha256": digest(json_bytes(document))}


def open_sealed(document):
    expected = document.get("sha256")
    body = {key: value for key, value in document.items() if key != "sha256"}
    if digest(json_bytes(body)) != expected:
        raise ValueError("report integrity seal differs")
    return body


def wilson(successes, trials):
    if type(successes) is not int or type(trials) is not int or not 0 <= successes <= trials or trials <= 0:
        raise ValueError("invalid binomial observations")
    z = 1.959963984540054
    p = successes / trials
    denominator = 1 + z * z / trials
    centre = (p + z * z / (2 * trials)) / denominator
    half = z * sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denominator
    return [0.0 if successes == 0 else centre - half, 1.0 if successes == trials else centre + half]


def statistics(results):
    passed = sum(row["ok"] is True for row in results)
    total = len(results)
    return {"passed": passed, "total": total, "rate": passed / total,
            "wilson_95": wilson(passed, total), "seconds": sum(row["seconds"] for row in results)}


def suites():
    records = {}
    for track, count in TRACKS.items():
        leaf = "wave5_modeling.json" if track == "wave5_modeling" else f"{track}_{count}.json"
        path = PROJECT / "benchmarks/suites" / leaf
        suite = decode_json(path.read_bytes())
        if (suite["schema"], suite["track"], len(suite["cases"])) != ("3dmine-bench/v1", track, count):
            raise ValueError(f"invalid suite {track}")
        records[track] = suite["cases"]
    all_cases = [case for cases in records.values() for case in cases]
    if len({case["id"] for case in all_cases}) != CASE_COUNT:
        raise ValueError("benchmark case IDs must be unique")
    return records


def _modeling_artifact(record, folder):
    path = PROJECT / record["path"]
    if (not path.resolve().is_relative_to(folder) or is_link(path) or
            [path.stat().st_size, sha256(path)] != [record["bytes"], record["sha256"]] or not record["bytes"]):
        raise ValueError("modeling artifact differs from its native receipt")
    return path


def model_acceptance(report_path=MODELING_REPORT):
    """Read and cross-check the private-desktop acceptance report and its delivered files."""
    report = open_sealed(decode_json(report_path.read_bytes()))
    tests = suites()["wave5_modeling"]
    if (report["schema"] != "dmine-wave5-modeling/v1" or report["bridge_sha256"] != sha256(BRIDGE) or
            set(report["cases"]) != {case["topic"] for case in tests}):
        raise ValueError("missing current Wave 5 modeling evidence")
    baseline = load_baseline()
    for case in tests:
        topic = case["topic"]
        data = report["cases"][topic]
        fixture, receipt = data["fixture"], data["receipt"]
        pids = receipt["native_pids"]
        if (receipt["schema"] != "dmine-modeling/v1" or receipt["inputs"]["operation"] != f"workflow.{topic}@1" or
                len(pids) != case["sessions"] or len(set(pids)) != len(pids) or
                any(type(pid) is not int or pid <= 0 for pid in pids)):
            raise ValueError("Wave 5 workflow lacks independent native sessions")
        _modeling_artifact(fixture["source"], WAVE5 / "staged")
        _modeling_artifact(fixture["working"], WAVE5 / "staged")
        frozen = baseline[fixture["source_relative"]]
        if (frozen[1:] != [fixture["source"]["bytes"], fixture["source"]["sha256"]] or
                fixture["working"]["sha256"] != receipt["inputs"]["source_sha256"]):
            raise ValueError("modeling evidence is not bound to its frozen and working inputs")
        products = [_modeling_artifact(item, WAVE5 / "modeling") for item in receipt["artifacts"]]
        if [path.name for path in products] != case["products"] or len({path.parent for path in products}) != 1:
            raise ValueError("modeling products do not match the benchmark case")
        raw = products[0].parent
        if decode_json((raw / "result.json").read_bytes()) != receipt:
            raise ValueError("native operation receipt differs from the acceptance report")
        opens = []
        for path in raw.glob("*-steps.json"):
            stages = decode_json(path.read_bytes())
            opens.extend(row for row in stages if "pid" in row and "opened" in row)
        if sorted(row["pid"] for row in opens) != sorted(pids) or any(
                not row["desktop"].startswith("WinSta0\\Dmine-") for row in opens):
            raise ValueError("native workflow phases do not match their owned process identities")
        for field, expected in case["equals"].items():
            actual = receipt["l0"]
            for part in field.split("."):
                actual = actual[part]
            if actual != expected:
                raise ValueError(f"{topic} benchmark field {field} differs")
        for field, limit in case["maximum"].items():
            actual = receipt["l0"]
            for part in field.split("."):
                actual = actual[part]
            if not 0 <= actual <= limit:
                raise ValueError(f"{topic} benchmark field {field} exceeds tolerance")
    return report


def environment(*, baseline=BASELINE, catalog=None, samples=()):
    catalog = PROJECT / ".wave1/catalog.sqlite" if catalog is None else catalog
    tracked = sorted((PROJECT / "src/dmine_agent").rglob("*.py"))
    tracked.extend(sorted((PROJECT / "benchmarks").rglob("*.py")))
    tracked.extend(sorted((PROJECT / "benchmarks/suites").glob("*.json")))
    tracked.extend(PROJECT / "scripts" / name for name in
                   ("run_wave4_topics.py", "run_wave2_topics.py", "stage_wave2_topics.py", "run_wave5_modeling.py"))
    evidence = {"host": platform.platform(), "python": platform.python_version(),
                "python_executable_sha256": sha256(Path(getattr(sys, "_base_executable", sys.executable))),
                "versions": {name: metadata.version(name) for name in ("mcp", "numpy", "scipy", "shapely", "pyproj", "Pillow")},
                "baseline_sha256": sha256(baseline), "catalog_sha256": sha256(catalog),
                "native": {path.name: sha256(path) for path in (BRIDGE, PROBE, PY27)},
                "source": {path.relative_to(PROJECT).as_posix(): sha256(path) for path in tracked},
                "samples": {path.name: sha256(path) for path in samples}}
    return seal(evidence)


def qualify(installation, shadow, samples, catalog, *, baseline, report_path=REPORT):
    iq = seal({"stage": "IQ", "ok": bool(installation["ok"] and shadow["ok"] and catalog["ok"]),
               "installation": installation, "baseline_sha256": sha256(baseline),
               "catalog": catalog["metadata"], "shadow_protection": {
                   key: shadow.get(key) for key in ("files", "file_write_denied", "directory_create_denied")},
               "native_sha256": {path.name: sha256(path) for path in (BRIDGE, PROBE, PY27)}})
    errors = {}
    try:
        persisted = decode_json(report_path.read_bytes())
        report = open_sealed(persisted)
        open_sealed(report["environment"])
        results = report["results"]
        expected = [(track, case["id"], case["surface"]) for track, rows in suites().items() for case in rows]
        if [(row["track"], row["id"], row["surface"]) for row in results] != expected:
            raise ValueError("benchmark case receipts do not match the frozen suites")
        summary = {track: statistics([r for r in results if r["track"] == track]) for track in TRACKS}
        summary["total"] = statistics(results)
        if report["summary"] != summary or summary["total"]["passed"] != CASE_COUNT or report["version"] != __version__:
            raise ValueError("benchmark statistics, version, or passing coverage differ")
        run_environment = report["environment"]
        sample_paths = [PROJECT / name for name in report["sample_paths"]]
        if (not sample_paths or any(not path.resolve().is_relative_to(PROJECT) for path in sample_paths) or
                not report["seconds"] <= 180 or
                run_environment != environment(baseline=baseline, catalog=catalog["path"], samples=sample_paths)):
            raise ValueError("benchmark runtime, timing or input fingerprints differ")
        native_surfaces = {(row["track"], row["surface"]) for row in results if row["ok"]}
        if not {("engineering", "visualmine"), ("engineering", "py27"), ("engineering", "uia-msaa"),
                ("adversarial", "visualmine")} <= native_surfaces:
            raise ValueError("native benchmark coverage is incomplete")
        bench_digest = sha256(report_path)
        oq = seal({"stage": "OQ", "ok": True, "previous_sha256": iq["sha256"], "bench_sha256": bench_digest,
                   "bench_seal": persisted["sha256"], "environment_sha256": run_environment["sha256"],
                   "summary": summary})
        performance = report["performance"]
        visual = report["visual_artifacts"]
        topics = report["topic_artifacts"]
        modeling = report["modeling_report"]
        if set(topics) != {"pit", "schedule"}:
            raise ValueError("native topic benchmark receipts are incomplete")
        for artifacts, root in ((visual, VISUAL_EVIDENCE), (topics, VISUAL_EVIDENCE / "topics")):
            for item in artifacts.values():
                path = PROJECT / item["path"]
                if not path.resolve().is_relative_to(root) or sha256(path) != item["sha256"]:
                    raise ValueError("benchmark artifact fingerprint differs")
        if PROJECT / modeling["path"] != MODELING_REPORT or sha256(MODELING_REPORT) != modeling["sha256"]:
            raise ValueError("Wave 5 modeling report fingerprint differs")
        model_acceptance()
        samples_verified = all(run_environment["samples"].get(key) == value for key, value in samples["sha256"].items())
        ok = (samples["ok"] and samples_verified and performance["solid_count"] == 2
              and 0 <= performance["max_volume_relative_residual"] <= .005
              and performance["block_residual"] == 0 and performance["same_input_desktop"]
              and bool(visual) and performance["shutdown_verified"])
        pq = seal({"stage": "PQ", "ok": bool(ok), "previous_sha256": oq["sha256"], "bench_sha256": bench_digest,
                   "samples_sha256": samples["sha256"], "elapsed_seconds": report["seconds"], "performance": performance,
                   "visual_artifacts": visual, "topic_artifacts": topics, "modeling_report": modeling})
    except (ValueError, OSError, TypeError, KeyError) as exc:
        errors["bench"] = str(exc)
        oq = seal({"stage": "OQ", "ok": False, "previous_sha256": iq["sha256"], "errors": errors})
        pq = seal({"stage": "PQ", "ok": False, "previous_sha256": oq["sha256"]})
    return seal({"schema": "dmine-iq-oq-pq/v1", "utc": utc_now(), "version": __version__,
                 "ok": all(stage["ok"] for stage in (iq, oq, pq)), "IQ": iq, "OQ": oq, "PQ": pq})
