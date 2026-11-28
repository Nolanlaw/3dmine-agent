"""Verify the local installation, read-only sample inputs and IQ/OQ/PQ evidence."""

import argparse
import json
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))

from dmine_agent.baseline import BASELINE, INSTALL, load_baseline, sha256, verify_install
from dmine_agent.cas import atomic_write
from dmine_agent.catalog_fts import Catalog, EXPECTED
from dmine_agent.headless.blk_parser import audit_native
from dmine_agent.headless.mdb_drillhole import audit_mdb
from dmine_agent.protocol_fsm import verify
from dmine_agent.qa.qualification import QUALIFICATION, REPORT, qualify
from dmine_agent.shadow_launcher import prepare_shadow
from dmine_agent.surfaces import PROFILES, list_bytes

DEMO = "demo/金属矿山示例"
SAMPLE_NAMES = ("00_数据库.mdb", "02_块体模型.blk", "07_矿体.3dm", "08_矿体线.3ds")


def catalog_check(path, cases):
    catalog = Catalog(path)
    metadata = catalog.metadata()
    evidence = []
    for case in json.loads(cases.read_bytes()):
        actual = [row["key"] for row in catalog.search(case["query"], 5, case.get("kind"))]
        expected = set(case["expected"])
        evidence.append({"query": case["query"], "ok": expected.issubset(actual), "top5": actual})
    if len(evidence) < 20:
        raise ValueError("catalog acceptance requires at least 20 queries")
    hits = sum(row["ok"] for row in evidence)
    clean = not any(path.with_name(path.name + suffix).exists() for suffix in ("-wal", "-shm", "-journal"))
    return {"ok": (metadata["journal_mode"] == "delete" and clean and hits / len(evidence) >= .98
                   and all(metadata[key] == value for key, value in EXPECTED.items()) and metadata["pyd_class"] >= 80),
            "metadata": metadata, "top5_hits": hits, "query_count": len(evidence),
            "recall": hits / len(evidence), "queries": evidence}


def audit_samples(root, manifest):
    expected = load_baseline(manifest)
    fingerprints = {}
    for name in SAMPLE_NAMES:
        sample = root / name
        fingerprint = sha256(sample)
        if fingerprint != expected[f"{DEMO}/{name}"][2]:
            raise ValueError(f"sample copy fingerprint differs: {name}")
        fingerprints[name] = fingerprint
    db_path = root / SAMPLE_NAMES[0]
    mdb = audit_mdb(db_path)
    if sha256(db_path) != fingerprints[SAMPLE_NAMES[0]]:
        raise ValueError("original MDB sample copy changed")
    counts = mdb["row_counts"]
    required = {"定位表": 43, "测斜表": 45, "化验表": 646, "岩性表": 123, "组合样表": 1550}
    natives = {name: audit_native(root / name) for name in SAMPLE_NAMES[1:]}
    intervals = {table: {issue: sum(len(row.get(issue, [])) for row in holes.values())
                         for issue in ("gaps", "overlaps", "out_of_bounds", "invalid_intervals")}
                 for table, holes in mdb["interval_findings"].items()}
    invalid = {table: {hole: row["invalid_intervals"] for hole, row in holes.items()
                       if row.get("invalid_intervals")} for table, holes in mdb["interval_findings"].items()}
    passed = (all(counts.get(key) == value for key, value in required.items()) and len(mdb["traces"]) == 43 and
              not mdb["survey_issues"] and bool(mdb["composites"]) and
              all(value["overlaps"] == value["out_of_bounds"] == 0 for value in intervals.values()))
    return {"ok": passed, "sha256": fingerprints, "native": natives,
            "mdb": {"row_counts": counts, "traces": len(mdb["traces"]),
                    "holes_with_composites": len(mdb["composites"]),
                    "composite_bins": sum(map(len, mdb["composites"].values())),
                    "sentinel_count": mdb["sentinel_count"], "zero_count": mdb["zero_count"],
                    "null_count": mdb["null_count"], "interval_issues": intervals, "invalid_records": invalid}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path, default=INSTALL)
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--catalog", type=Path, default=PROJECT / ".wave1/catalog.sqlite")
    parser.add_argument("--cases", type=Path, default=PROJECT / "data/catalog-top5.json")
    parser.add_argument("--sample-root", type=Path, default=PROJECT / ".wave1/demo")
    parser.add_argument("--samples", action="store_true", help="run the four copied demo files through L0")
    parser.add_argument("--prepare-shadow", action="store_true", help="build or verify the protected binary mirror")
    parser.add_argument("--iq-oq-pq", action="store_true", help="qualify the installation and verify the frozen benchmark")
    parser.add_argument("--bench-report", type=Path, default=REPORT)
    args = parser.parse_args(argv)
    report = {}
    profiles = {profile: {"count": len(tools), "list_bytes": list_bytes(profile)}
                for profile, tools in PROFILES.items()}
    report["protocol"] = verify()
    report["profiles"] = profiles
    checks = {"catalog": lambda: catalog_check(args.catalog, args.cases)}
    if args.samples or args.iq_oq_pq:
        checks["samples"] = lambda: audit_samples(args.sample_root, args.baseline)
    if args.prepare_shadow or args.iq_oq_pq:
        checks["shadow"] = lambda: prepare_shadow(args.install, args.baseline) | {"ok": True}
    checks["installation"] = lambda: verify_install(args.install, args.baseline)
    for name, check in checks.items():
        try:
            report[name] = check()
        except (OSError, ValueError, KeyError) as exc:
            report[name] = {"ok": False, "error": str(exc)}
    if args.iq_oq_pq:
        try:
            report["qualification"] = qualify(report["installation"], report["shadow"], report["samples"],
                                              report["catalog"] | {"path": args.catalog},
                                              baseline=args.baseline, report_path=args.bench_report)
        except (OSError, ValueError, KeyError) as exc:
            report["qualification"] = {"ok": False, "error": str(exc)}
        modeling = report["qualification"].get("PQ", {}).get("modeling_report")
        if modeling is not None:
            report["modeling"] = modeling
        blasting = report["qualification"].get("PQ", {}).get("blasting_report")
        if blasting is not None:
            report["blasting"] = blasting
        atomic_write(QUALIFICATION, (json.dumps(report["qualification"], ensure_ascii=False,
                                               sort_keys=True, indent=2) + "\n").encode("utf-8"))
    valid_surface = (profiles["compact"]["count"] == 15 and profiles["hybrid"]["count"] == 22
                     and profiles["code_mode"]["count"] == 4 and profiles["hybrid"]["list_bytes"] < 22000)
    report["ok"] = valid_surface and all(report[name]["ok"] for name in checks)
    if args.iq_oq_pq:
        report["ok"] &= report["qualification"]["ok"]
    print(json.dumps(report, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
