<div align="center">

# 3DMine Agent

### Verifiable 3D Mining Engineering & Native Automation Platform (v1.2.0)

**Turn Antigravity, Claude, Codex, or Cursor into a formally verified, zero-hijack 3DMine 2017.5 workstation — 753/753 reachable commands, 22-tool hybrid MCP (`21.9 KB`), 134/134 `3DMineBench`, live Surpac 2020 `.dtm` parity, and GB 6722 sign-off-gated blasting CAD.**

<p>
  <a href="README.md"><img src="https://img.shields.io/badge/Language-English-0f172a?style=flat-square" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E8%AF%AD%E8%A8%80-%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-16a34a?style=flat-square" alt="简体中文"></a>
  <a href="https://github.com/Nolanlaw/3dmine-agent/releases/tag/v1.2.0"><img src="https://img.shields.io/badge/Release-v1.2.0-2563eb?style=flat-square" alt="Release v1.2.0"></a>
  <a href="https://github.com/Nolanlaw/3dmine-agent/actions/workflows/ci.yml"><img src="https://github.com/Nolanlaw/3dmine-agent/actions/workflows/ci.yml/badge.svg" alt="CI Status"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-f59e0b?style=flat-square" alt="Apache-2.0 License"></a>
  <a href="https://modelcontextprotocol.io"><img src="https://img.shields.io/badge/MCP-22%20tools%20%C2%B7%2021.9%20KB-7c3aed?style=flat-square" alt="MCP Hybrid Surface"></a>
  <a href="docs/DMINE_BENCH_V1.md"><img src="https://img.shields.io/badge/3DMineBench-134%2F134%20(100%25)-10b981?style=flat-square" alt="3DMineBench 134/134"></a>
  <a href="docs/REACHABILITY_LEDGER.md"><img src="https://img.shields.io/badge/Commands-753%2F753%20Reachable-0d9488?style=flat-square" alt="753/753 Commands"></a>
  <a href="packaging/sbom.spdx.json"><img src="https://img.shields.io/badge/SPDX%202.3-0%20NOASSERTION-0ea5e9?style=flat-square" alt="SPDX 2.3 SBOM"></a>
</p>

<p>
  <a href="#-quick-start">Quick Start</a> ·
  <a href="#-why-3dmine-agent">Why This Project</a> ·
  <a href="#-try-these-prompts">Try These Prompts</a> ·
  <a href="#-architecture">Architecture</a> ·
  <a href="#-native-workflows--blasting-sign-off-gate">Workflows &amp; Blasting Gate</a> ·
  <a href="#-cross-software-digital-thread-geo-icdv2">Cross-App Interop</a> ·
  <a href="#-benchmarks--verification">Benchmarks</a> ·
  <a href="https://github.com/Nolanlaw/3dmine-agent/releases/latest">Download .mcpb</a>
</p>

<br />

<img src="docs/assets/v1.2-showcase.png" alt="3DMine Agent v1.2.0 Synthetic 3D Orebody & Tunnel Mesh Firewall, Geostatistics Variogram/Swath Audit, 134/134 3DMineBench Results, and GB 6722 Blasting Draft Sign-Off Gate" width="96%" />

<sub><em>All four panels above are deterministic renders generated exclusively from synthetic test fixtures for v1.2.0 documentation — zero proprietary or private mine data.</em></sub>

</div>

---

## Why 3DMine Agent?

Industrial mining CAD suites like **3DMine 2017.5** were built for manual clicks, not autonomous AI agents: `VisualMine.exe` exposes **zero COM/TypeLib automation**, relies on custom `BCGCBPRO` owner-drawn controls invisible to standard UIA, crashes hard when non-manifold meshes reach boolean or block-constraint engines, lacks a bundled `python27.dll`, and has no built-in safety boundary between exploratory CAD drafts and statutory field sign-off.

**3DMine Agent v1.2.0** treats 3D mining automation like a formally verified compiler and industrial control plane:

| Capability | Typical GUI RPA / Mouse Bots | Naive 700+ Tool MCP Wrapper | **3DMine Agent v1.2.0** |
| :--- | :---: | :---: | :---: |
| **Desktop & Cursor Safety** | Hijacks mouse & active window | Attaches to user's live session | **Zero hijacking** — Windows Private Desktop (`CreateDesktopW`) + in-process C++ bridge |
| **Context Window Cost** | Heavy screenshot token burn | Massive schema bloat (`753` cmds) | **22-tool `hybrid` (`21,929 B`)** / `compact` (`15`) / `code_mode` (`4`) + local FTS5 (`100%` Top-5 recall) |
| **Vendor & Source Integrity** | Mutates live config & files | Overwrites inputs in place | **SHA-256 read-only lock (`3,582` entries)** + NTFS write-denied shadow mirror + ARIES WAL |
| **Formal & Engineering QA** | None | Blind single-pass execution | **TLA+ 130-state protocol (`0` violations)**, CaMeL capability compiler, MR1–MR6 & **independent new-process reopen (`0.0 m` drift)** |
| **Blasting & Reserve Governance** | Unchecked clicks or total block | No legal / human sign-off gate | **37 blasting commands fail-closed by default**; explicit draft mode stamps `DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF` (GB 6722) |
| **Cross-App Digital Thread** | Manual file conversions | Lossy CRS / attribute drops | **`geo-icd/v2` 9-facet zero-drift exchange** — live verified on **Surpac 2020 (`v7.2.0`) MCP** (`COMMITTED`, `0.0 m` drift) |

---

## Try These Prompts

Once connected to Antigravity, Claude Desktop, Codex, or Cursor:

> *"Audit `00_数据库.mdb` for invalid From-To intervals and dogleg anomalies using SPE-84246 minimum curvature, then reconcile `02_块体模型.blk` ore tonnage and metal inside `07_矿体.3dm` via native `BlockReportInsideSolid` against independent L0 math."*

> *"Generate a watertight capped tunnel solid from our surveyed centreline `.3ds`, build a 12 m open-pit bench slope surface at 65°, export 300-DPI east–west section views, and verify every deliverable in a fresh VisualMine process with `0.0 m` coordinate drift."*

> *"Convert our verified 3DMine orebody solid to Surpac 2020 `.dtm + .str` with CGCS2000 EPSG:4549 metadata and confirm checksum, triangle adjacency, and zero-metre drift."*

> *"Using `native.blasting_cad@1` with `draft_for_human_signoff=True`, prepare an underground mid-deep-hole ring-blast CAD draft and 300-DPI layout for our licensed blasting engineer to review and sign off under GB 6722."*

---

## Architecture

```mermaid
flowchart TB
    subgraph Clients["Access Surfaces (MCP · CLI · SDK)"]
        MCP["MCP Server: stdio (fd-1 guard) & Loopback Streamable HTTP"]
        CLI["dmine-cli --json & Stateful REPL"]
        SDK["Python 3.12+ SDK: MineClient / Workspace / MinePlan"]
    end

    subgraph Surface["Minimal Cognitive Surface (< 22 KB)"]
        PROF["compact (15) · hybrid (22, 21.9 KB) · code_mode (4)"]
        FTS["SQLite FTS5 Catalog: 753 cmds · 37 aliases · 96 classes · 59 enums · 231 CHM pages"]
    end

    subgraph Kernel["Formal Control Plane"]
        CAMEL["CaMeL Control/Data Compiler + Scoped CapabilityHandle"]
        IR["MinePlan IR v2 DAG (Ordered CacheKey + Saga Compensation)"]
        LEDGER["ARIES WAL OperationLedger + TLA+ Generation Fencing"]
        TWIN["Session Digital Twin + OTel 6-Span + Half-Open Circuit Breaker"]
    end

    subgraph Gate["Independent Verification & Sign-Off Gates"]
        GEO["2-Manifold Mesh Firewall · SPE-84246 · QKNA / Swath · MR1–MR6"]
        BLAST["Two-Tier Blasting CAD Gate (Default Fail-Closed · GB 6722 Draft Stamp)"]
    end

    subgraph Engines["Four-Tier Isolated Execution Pool"]
        L0["Tier L0: Headless Python 3.12 (ODBC · trimesh/SciPy · PROJ · .blk/.3dm/.3ds)"]
        L1["Tier L1: Module_99_AgentBridge.dll (VC10 In-Process · ACL Named Pipe · WH_CBT)"]
        L2["Tier L2: Isolated Python 2.7.18 Sandbox (mine.pyd · 98 live classes)"]
        L3["Tier L3: Private Desktop (CreateDesktopW) + DmineUiaProbe.exe (UIA + MSAA)"]
    end

    subgraph Bus["Cross-Software Digital Thread (geo-icd/v2)"]
        XFER["3DMine ↔ Surpac 2020 (Live Verified) · MapGIS · ArcGIS · CorelDRAW · WPS"]
    end

    Clients --> Surface --> Kernel
    Kernel --> Gate --> Engines
    Kernel --> Bus
```

### Four-Tier Penetration Strategy

| Tier | Component | Why It Exists | Verified Scope |
| :--- | :--- | :--- | :--- |
| **Tier L0** | `src/dmine_agent/headless/` (Python 3.12) | Zero startup latency + DO-178C independent mathematical oracle | MDB drillholes (SPE-84246), 2-manifold mesh firewall, `.blk`/`.3dm`/`.3ds` inspection, variogram/OK/IDW/QKNA/Swath, CGCS2000 & DXF guards |
| **Tier L1** | `native/Module_99_AgentBridge/` (VC10 C++ DLL) | Bypasses 3DMine's lack of COM; executes directly on the MFC main thread via ACL Named Pipe | Direct `AppClient::BlockReportInsideSolid`, all `753` registered commands, `Action::RunDraftCommand`, `WH_CBT` modal interception, in-process 300-DPI capture |
| **Tier L2** | `src/dmine_agent/executors/py27_sandbox.py` | Injects isolated `Python 2.7.18` per child process without polluting system PATH | Typed execution over `mine.pyd` (**98** live runtime classes) with timeout/crash isolation |
| **Tier L3** | `native/DmineUiaProbe/` (C# UIA + MSAA) | Solves `BCGCBPRO` owner-drawn blind spots & cross-desktop COM deadlocks | Same-desktop UIA+MSAA control tree, `ui.observe@1` / `ui.act@1`, fenced modal consumption |

---

## Native Workflows & Blasting Sign-Off Gate

Every native workflow executes inside an owned Windows private desktop (`WinSta0\Dmine-*`), writes fresh workspace artifacts without touching source fixtures, and **independently reopens exports in a second `VisualMine` process** to verify zero drift.

| Domain / Workflow | Operation / Entry | Measured Real-Machine Result |
| :--- | :--- | :--- |
| **Block Reserves (VC10 Direct)** | `bridge.block_reserves@1` | 81,709 total cells / 18,249 ore blocks (`9,124,500 m³`); **`0.0` relative residual** vs L0 volume, ore mass & metal |
| **Open-Pit Optimization** | `PitOptimise` (`run_wave4_topics.py`) | 10 nested shells (floor `60 m`, max inclination `82.35°`); net cut `35,609,299.94 m³` (**0.4465%** vs native report); 10/10 reopened |
| **UG Development Scheduling** | `UgSchedular` (`run_wave4_topics.py`) | 19 branches (`1,662.19 m`), `8,951.15 m³` total; Jan vs Feb start verified (`27 m` vs `24 m` first month) |
| **Mine Ventilation Network** | `VentSimulate` (`run_wave2_topics.py`) | 30 recomputed branches reopened independently; **`0.0` net boundary airflow residual** |
| **DTM & 2 m Contours** | `workflow.dtm_contour@1` | 16 vertices / 23 triangles (`316.256–358.522 m`), **64** contour polylines at 2 m spacing, independent XY check |
| **Geological Section & Print** | `workflow.section_plot@1` | 2 E–W section polylines (`1,271.80 m`, Hausdorff `0.000103 m`), 300-DPI XZ PNG reopen **`SSIM = 1.0`**, **`0.0 m` drift** |
| **Watertight Tunnel Solid** | `workflow.tunnel_solid@1` | 22 vertices / 40 triangles capped solid, watertight, 0 self-intersections, `14.34682355 m³` (**`3.84e-15`** residual), **`0.0 m` drift** |
| **Open-Pit Bench & Slope** | `workflow.pit_bench_road@1` | 64 vertices / 64 triangles (`150–162 m`, `12 m` bench, max slope `65.00°`, envelope `446,715.46 m³`), **`0.0 m` drift** |
| **Underground Ring-Blast Draft** | `workflow.blasting_cad@1` (`underground`) | `Setup`/`DisplayRingHole`/`ReportGrade`/`PlotBlastCell` modal evidence, `686` entities exact reopen, **`0.0 m` drift** |
| **Open-Pit Bench Blast Draft** | `workflow.blasting_cad@1` (`open_pit`) | `BlastHoleSetup`/`DisplayBlastInfo`/`BlastReport`/`BlastCharge` modal evidence, fresh `.3dm`/`.3ds`/PNG reopen, **`0.0 m` drift** |

### Two-Tier Blasting CAD Sign-Off Gate (37 / 37 Commands, GB 6722)

All **37** blasting design commands (`AppServerM10Ext::*` underground mid-deep-hole design & `AppServerM18::*` open-pit bench blasting) stay **fail-closed by default**:
1. Calling `bridge.command@1`, `Action::RunCommand`, or `native.blasting_cad@1` with `draft_for_human_signoff=False` (or without the `native.blasting_cad@1` capability) always returns `POLICY_RESTRICTED_DISCOVERY_ONLY` / `PermissionError` without advancing the native revision.
2. Only explicit `native.blasting_cad@1` capability + `draft_for_human_signoff=True` dispatches through C++ `Action::RunDraftCommand` (which itself rejects non-blasting commands). Every authorized receipt carries the immutable stamp:

```json
"engineering_signoff": {
  "status": "DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF",
  "auto_field_execution_authorized": false,
  "standard_reference": "GB 6722 / Licensed Blasting Engineer Review Required",
  "ai_role": "CAD_DRAFT_AND_CALCULATION_ONLY"
}
```

---

## Cross-Software Digital Thread (`geo-icd/v2`)

Every exchange bundle preserves **9 metadata facets** (CRS EPSG, axis order, XY/Z units, source SHA-256, encoding, assay units, lithology/semantics, timestamps, and consumption receipt hash) with **`0.0 m` round-trip drift** across UTF-8 and GB18030 ([docs/GEO_ICD_V2.md](docs/GEO_ICD_V2.md)).

| Partner Ecosystem | Exchange Format | Verification Status |
| :--- | :--- | :--- |
| **GEOVIA Surpac 2020** | ASCII `.str` + `.dtm` (exact XY columnar mod-10 checksum & neighbor adjacency) + block CSV | **Live dual-desktop MCP verified**: Surpac 2020 `v7.2.0` `geometry.mesh_inspect@1` returned **`COMMITTED`**, `native_reopen_verified: true`, 12 triangles, 0 degenerate, **`0.0 m` drift** |
| **MapGIS 6.7** | Plaintext `.WL` / `.WT` / `.WP` + `CGCS2000` zone/false-easting sidecar | 9-facet zero-drift roundtrip & `geo-icd/v2` schema verified (desktop import requires local x86 commercial license) |
| **ArcGIS Pro** | GeoJSON / WKT + 4-table drillhole bundle | 9-facet zero-drift roundtrip verified (ArcGIS Pro not installed on test host) |
| **CorelDRAW** | Editable SVG / DXF (`$INSUNITS` guard) | 9-facet zero-drift roundtrip verified (`existing_only` desktop attach policy respected) |
| **WPS Office (ET/Writer)** | Audited reserve & drillhole tables | 9-facet roundtrip & table audit verified |

---

## Quick Start

### 1. Headless Mode (Cross-Platform Audit, Geostatistics, Interchange & MCP)

```bash
git clone https://github.com/Nolanlaw/3dmine-agent.git
cd 3dmine-agent
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[test]"
.venv/Scripts/python -m pytest tests/test_headless.py -k "not real_" -q
```

### 2. Full Native Mode (Windows x64 + Licensed 3DMine 2017.5)

Prerequisites: Windows 10/11 x64, 64-bit Python 3.12+, Access ODBC Driver, frozen licensed `3DMine 2017.5` (`E:\3DMine`), VS 2022 C++ Build Tools, .NET Framework `csc.exe`, and compatible 64-bit Python 2.7.18 under `.shadow-runtime\py27`.

```powershell
scripts\Install.cmd --samples
.venv\Scripts\python.exe scripts/stage_wave2_topics.py
.venv\Scripts\python.exe scripts/run_wave5_modeling.py
.venv\Scripts\python.exe scripts/run_wave5b_blasting_cad.py
.venv\Scripts\python.exe benchmarks/run_dmine_bench.py
scripts\Doctor.cmd --samples --prepare-shadow --iq-oq-pq
```

### 3. Connect Your AI Client

<details>
<summary><b>Antigravity / Claude Desktop / Cursor (MCP JSON)</b></summary>

```json
{
  "mcpServers": {
    "3dmine": {
      "command": "<REPO_PATH>/.venv/Scripts/python.exe",
      "args": [
        "-P", "-B", "-X", "utf8",
        "-m", "dmine_agent.mcp_server",
        "--native",
        "--transport", "stdio",
        "--profile", "hybrid",
        "--catalog", "<REPO_PATH>/.wave1/catalog.sqlite"
      ]
    }
  }
}
```

</details>

<details>
<summary><b>OpenAI Codex CLI (<code>~/.codex/config.toml</code>)</b></summary>

```toml
[mcp_servers.3dmine]
command = "<REPO_PATH>/.venv/Scripts/python.exe"
args = [
  "-P", "-B", "-X", "utf8",
  "-m", "dmine_agent.mcp_server",
  "--native", "--transport", "stdio", "--profile", "hybrid",
  "--catalog", "<REPO_PATH>/.wave1/catalog.sqlite"
]
```

</details>

<details>
<summary><b>CLI, Stateful REPL, Loopback HTTP &amp; Python SDK</b></summary>

```powershell
# CLI & JSON REPL
.venv\Scripts\dmine-cli --json discover "钻孔数据库"
.venv\Scripts\dmine-cli --native --json repl

# Streamable HTTP (127.0.0.1 loopback with Host/Origin checks)
.venv\Scripts\dmine-mcp --native --transport streamable-http --port 8765
```

```python
from dmine_agent.sdk import MineClient, Workspace

with Workspace.native() as workspace:
    client = MineClient(workspace)
    plan = client.plan("inspect-block", ["native.header@1"])
    plan.add("header", "native.header@1", inputs={"file_ref": "work://copy/02_块体模型.blk"})
    receipt = client.run(plan)
    otlp_trace = workspace.traces.export()
```

</details>

---

## Benchmarks & Verification

Measured on the qualified Windows x64 host (`v1.2.0`, [docs/DMINE_BENCH_V1.md](docs/DMINE_BENCH_V1.md)):

| Track | Passed / Total | Pass Rate | Wilson 95% CI | Case Time |
| :--- | :---: | :---: | :---: | :---: |
| Protocol & Safety (`TLA+`, `CaMeL`, `WAL`, `MCP`) | **30 / 30** | 100.00% | 88.65%–100.00% | 0.156 s |
| Mining Engineering (`L0` + `L1/L2/L3` + `geo-icd/v2`) | **60 / 60** | 100.00% | 93.98%–100.00% | 19.953 s |
| Adversarial & Fault Recovery (`Modal`, `Saga`, `Chaos`) | **30 / 30** | 100.00% | 88.65%–100.00% | 12.875 s |
| Wave 4 Native Operations (`PitOptimise`, `UgSchedular`, `UI Act`) | **7 / 7** | 100.00% | 64.57%–100.00% | 102.078 s |
| Wave 5 Modeling & Plotting (`M01–M04`) | **4 / 4** | 100.00% | 51.01%–100.00% | 0.078 s |
| Wave 5B Blasting CAD Sign-Off Gate (`B01–B03`) | **3 / 3** | 100.00% | 43.85%–100.00% | 0.079 s |
| **Overall (`3DMineBench v1.2`)** | **134 / 134** | **100.00%** | **97.21%–100.00%** | **135.265 s** |

- **Automated Test Suite (`pytest -q`)**: **139 passed**, 0 failed, 0 skipped.
- **GMP Qualification (`Doctor --samples --prepare-shadow --iq-oq-pq`)**: **IQ = PASS · OQ = PASS · PQ = PASS** (`block_residual = 0.0`, `max_volume_relative_residual = 6.46e-14`, 8 owned `VisualMine` PIDs cleanly retired with `0` stray processes).
- **Vendor Read-Only Integrity**: `E:\3DMine` baseline **`3,582` entries / `3,361` files** — `0` added, `0` modified, `0` missing.
- **Software Supply Chain**: SPDX 2.3 SBOM ([packaging/sbom.spdx.json](packaging/sbom.spdx.json)) tracks `53` packages / `81` relationships with **`0` `NOASSERTION`**; packaged into `.mcpb` (`v0.4`) and standard Python wheel.

---

## Repository Structure & Documentation

```text
3dmine-agent/
├── src/dmine_agent/            # MCP server, CLI, SDK, CaMeL IR, WAL ledger, L0/L1/L2/L3, geo-icd/v2, QA
├── native/
│   ├── Module_99_AgentBridge/  # VC10 C++ in-process bridge (Named Pipe, BlockReportInsideSolid, WH_CBT)
│   └── DmineUiaProbe/          # Same-desktop C# UIA + MSAA control probe
├── benchmarks/                 # 3DMineBench v1.2 runner + 6 frozen JSON suites (134 tasks)
├── data/                       # 753-command reachability ledger + 3,582-entry read-only install baseline
├── docs/                       # ADRs, TLA+ formal spec, GEO_ICD_V2, REACHABILITY_LEDGER, DMINE_BENCH_V1
├── packaging/                  # Agent Skill (SKILL.md), MCPB v0.4 manifest & builder, SPDX 2.3 SBOM
├── scripts/                    # Install.cmd, Doctor.cmd, FTS5 catalog builder, Wave 2/4/5 E2E runners
└── tests/                      # 139 automated tests (headless, protocol, transport, native, blasting gate)
```

- [Architecture Decision Records (`docs/adr/`)](docs/adr/README.md) · [Reachability Ledger (`753` cmds)](docs/REACHABILITY_LEDGER.md) · [`geo-icd/v2` Exchange Contract](docs/GEO_ICD_V2.md) · [Benchmark & Reproducibility](docs/DMINE_BENCH_V1.md) · [Agent Skill](packaging/skill/SKILL.md)
- [Changelog](CHANGELOG.md) · [Security Policy](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Third-Party & Legal Notice](NOTICE.md)

---

## Scope Boundaries & License

- **Clean-Room Repository**: No proprietary 3DMine binaries, help files, demo mine data, or license files are redistributed. Users supply their own licensed local 3DMine 2017.5 installation.
- **Professional Engineering Responsibility**: AI output is strictly decision support and CAD drafting (`CAD_DRAFT_AND_CALCULATION_ONLY`). Formal mineral resource/reserve sign-off (GB/T 17766, JORC, NI 43-101) and blasting field authorization (GB 6722) remain the sole responsibility of licensed human engineers.
- **License**: Licensed under the [Apache License 2.0](LICENSE). See [NOTICE.md](NOTICE.md) for trademark and third-party notices.
