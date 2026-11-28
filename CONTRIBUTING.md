# Contributing to 3DMine Agent

Thank you for your interest in contributing to **3DMine Agent**! This project bridges formal software assurance with industrial 3D mining workflows — every contribution should preserve determinism, source-data safety, and verifiable engineering evidence.

## Development Setup

### Headless Development (Cross-Platform / No 3DMine License Required)

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[test]"
.venv/Scripts/python -m pytest tests/test_headless.py -k "not real_" -q
```

### Full Native Development (Windows x64 with Licensed 3DMine 2017.5)

Prerequisites:
- Windows 10/11 x64 with 64-bit Python 3.12+ and Microsoft Access ODBC Driver
- Licensed local `3DMine 2017.5` installation (kept strictly read-only at `E:\3DMine` or configured baseline path)
- Visual Studio 2022 C++ Build Tools (for `native/Module_99_AgentBridge`) and .NET Framework `csc.exe` (for `native/DmineUiaProbe`)
- Compatible 64-bit Python 2.7.18 runtime staged under `.shadow-runtime/py27`

```powershell
scripts\Install.cmd --samples
.venv\Scripts\python.exe scripts/stage_wave2_topics.py
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe benchmarks/run_dmine_bench.py
scripts\Doctor.cmd --samples --prepare-shadow --iq-oq-pq
```

## Non-Negotiable Engineering Invariants

1. **Zero Original-Installation Contamination**: Never write to the vendor installation directory (`E:\3DMine`) or user source files. All native sessions must run against NTFS write-denied shadow mirrors and workspace copies.
2. **Zero License/Vendor Redistribution**: Never commit vendor binaries, `.lic`/`.ini` files, CHM extractions, demo `.mdb`/`.blk`/`.3dm`/`.3ds` files, or private mine datasets. Use synthetic fixtures for unit tests and documentation renders.
3. **Independent Verification (DO-178C Style)**: Any new native export or geometric workflow must include independent verification — reopening the artifact in a fresh `VisualMine` process and/or reconciling metrics via Tier L0 math.
4. **Blasting CAD Safety Boundary**: Never weaken default `POLICY_RESTRICTED_DISCOVERY_ONLY` interception on the 37 blasting commands (`AppServerM10Ext::*` / `AppServerM18::*`), and never remove or alter the `DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF` (`auto_field_execution_authorized: false`, GB 6722) stamp.
5. **MCP Context Budget**: Keep the default `hybrid` MCP tool surface at or below `22,000` JSON-RPC bytes.

## Pull Request Checklist

- [ ] Headless unit tests pass (`pytest` on modified modules)
- [ ] `git diff --check` is clean (no trailing whitespace or broken line endings)
- [ ] `packaging/generate_sbom.py --check` reports `0 NOASSERTION` (if dependencies changed)
- [ ] `scripts/reachability_ledger.py --check` passes (if command registry changed)
- [ ] If native code, workflows, or benchmark suites changed on a licensed host: `run_dmine_bench.py` (`134/134`) and `Doctor --iq-oq-pq` (`ok: true`) pass
- [ ] User-visible changes are summarized in `CHANGELOG.md` under Keep a Changelog 1.1.0 categories
