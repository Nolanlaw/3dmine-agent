# 3DMine Agent 1.2.0

3DMine Agent provides independent mining audits and capability-bound native
automation for 3DMine 2017.5. It operates an owned VisualMine session on a
private Windows desktop. [简体中文](README.zh-CN.md)

## Install and qualify

Use Windows with 64-bit Python 3.12, Access ODBC, the frozen installation
at `E:\3DMine`, Visual Studio 2022 C++ Build Tools and the system .NET Framework
compiler. For native tests, provide a licensed runtime and a compatible
64-bit Python 2.7.18 under `.shadow-runtime\py27`. Keep vendor data local.

```powershell
scripts\Install.cmd --samples
py -3.12 benchmarks/run_dmine_bench.py
scripts\Doctor.cmd --samples --prepare-shadow --iq-oq-pq
py -3.12 -m pytest -q
py -3.12 scripts/reachability_ledger.py --check
py -3.12 packaging/generate_sbom.py --check
py -3.12 packaging/build_mcpb.py
```

The installer creates a project-local editable environment in `.venv`,
checks the local demo and CHM inputs, builds the FTS5 catalog and native
components, then runs Doctor. `stage_wave2_topics.py` prepares the additional
licensed sample copies for the Wave 2 native/topic tests. The installer checks
existing demo copies against frozen hashes and checks the 231-page extraction.
The 134-case
benchmark and the IQ/OQ/PQ check use those local binaries and files.
For a host whose Python dependencies are installed only in `.venv`, use
`.venv\Scripts\python.exe` in place of `py -3.12` in these commands.

## Use the CLI, MCP or SDK

```powershell
.venv\Scripts\dmine-cli --json discover '钻孔数据库'
.venv\Scripts\dmine-cli --json repl
.venv\Scripts\dmine-mcp --transport stdio --profile hybrid
.venv\Scripts\dmine-mcp --transport streamable-http --port 8765
.venv\Scripts\dmine-cli --native --json repl
.venv\Scripts\dmine-mcp --native --transport stdio --profile hybrid
```

The REPL accepts one JSON object per line with `tool` and `arguments`.
HTTP binds loopback at `http://127.0.0.1:8765/mcp` and enforces same-origin
Host/Origin checks. The hybrid profile lists 22 tools below a 22,000-byte
JSON-RPC budget. Compact and code modes offer 15 and 4 tools.

```python
from dmine_agent.sdk import MineClient

client = MineClient()
plan = client.plan("inspect-block", ["native.header@1"])
plan.add("header", "native.header@1",
         inputs={"file_ref": "work://copy/02_块体模型.blk"})
result = client.run(plan)
trace = client.workspace.traces.export()
```

The default launcher exposes the headless workspace. Set `DMINE_NATIVE_RUNTIME=1`,
pass `--native`, or use `with Workspace.native() as workspace` to enable L1,
L2 and L3. Native operations include `bridge.command@1`, `bridge.inventory@1`,
`bridge.export@1`, `bridge.block_reserves@1`, `py27.exec@1`, `ui.observe@1` and
`ui.act@1`. Use the latest observation for each write and declare any expected modal.
The compiler derives routes from the instrumented
registry, then checks capability scope, generation, input types and ordered
dependencies. It requests missing information before dispatch. Each plan
reports lowering, cache keys and reuse. A failed plan discards staged
results and records compensation for its owned native session.

### Native modeling

Register a drawing and pass its `work://drawing/…` reference as `file_ref`
in a capability-bound plan. The same operation scopes work through the
native CLI, MCP and Python SDK.

| Plan operation | Input | Verified output |
| --- | --- | --- |
| `workflow.dtm_contour@1` | Unconstrained spot elevations in `.3ds` | Native `.3dm` terrain, 2 m contours, and an independent XY triangulation check |
| `workflow.section_plot@1` | A single orebody `.3dm` | East–west section strings, 300-DPI XZ viewport PNGs, and measured geometry and image differences |
| `workflow.tunnel_solid@1` | A straight surveyed centreline span in `.3ds` | Native capped tunnel `.3dm` and independent closed-mesh and volume checks |
| `workflow.pit_bench_road@1` | One closed planar toe in `.3ds` | Fixed-height toe/crest strings, a native bench slope `.3dm`, and a capped bench volume |

Each recipe exports new files and verifies them in fresh private-desktop
processes. Run `.venv\Scripts\python.exe scripts/run_wave5_modeling.py` to
reproduce the four frozen examples and publish the report under `.wave5/`.

### Blasting CAD drafts under the engineer sign-off gate

The 37 blasting design commands (`AppServerM10Ext::*` mid-deep-hole layout,
charging and reports plus `AppServerM18::*` open-pit bench design) keep their
default `POLICY_RESTRICTED_DISCOVERY_ONLY` interception on every call. The
explicit draft mode requires both the `native.blasting_cad@1` capability and
`draft_for_human_signoff=True`; only then does the native bridge dispatch the
real command inside the owned private desktop. Every receipt carries the
unforgeable stamp

```json
"engineering_signoff": {
  "status": "DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF",
  "auto_field_execution_authorized": false,
  "standard_reference": "GB 6722 / Licensed Blasting Engineer Review Required",
  "ai_role": "CAD_DRAFT_AND_CALCULATION_ONLY"
}
```

so CAD drafts and parameter reports can never be released to the field without
a licensed blasting engineer's review. `workflow.blasting_cad@1` runs the two
official demos (underground mid-deep holes from `08_地下采矿/06_中深孔设计` and
open-pit bench blasting from `07_露天采矿/14_露天台阶爆破设计`) through
`ui.observe@1`/`ui.act@1` dialog evidence, fresh CAD exports and 300-DPI viewport
PNGs, then reopens each export in a new VisualMine process and verifies exact
`0.0 m` coordinate drift. Run
`.venv\Scripts\python.exe scripts/run_wave5b_blasting_cad.py` and read
`.wave5/wave5b-blasting-report.json`.

## Engineering evidence and exchange

- FTS5 covers 753 live commands, 27 comment-only identifiers, 37 alias
  bindings, 96 statically discovered classes, 59 enums and 231 CHM pages.
  The live Py2.7 probe observes 98 exposed classes. The 37 blasting commands
  are marked `POLICY_RESTRICTED_DISCOVERY_ONLY` in the reachability ledger and
  annotated as sign-off draft gated (`native.blasting_cad@1` with
  `draft_for_human_signoff=True`; default calls stay intercepted).
- The direct VC10 reserves report reproduced across fresh processes and matched
  an independent centre-point block calculation for volume, ore mass and metal.
  [ABI and measured results](docs/adr/ADR-011.md)
- Private-desktop runs verified 30 recomputed ventilation branches with zero net
  boundary flow and read back 327 existing engineering polylines. Two native
  development reports and independent readbacks of their 19 branches linked the
  January and February start dates to monthly advance of 27 m and 24 m in their
  respective first months. Both reports total 8,951.15 m³ of development.
- `PitOptimise` produced a new `.3dm` export with ten surfaces. A fresh process
  reproduced the ten meshes. The optimum floor is 60 m and its maximum triangle
  inclination is 82.35°. L0 integrated 35,609,299.94 m³ of net cut against the
  original terrain, within 0.4465% of the native block report.
  [Native receipts](docs/DMINE_BENCH_V1.md#separate-native-workflow-receipts--原生专题回执)
- L0 audits MDB drillholes with minimum-curvature traces and intervals,
  checks mesh topology and volume, validates CRS and DXF units, and supports
  kriging, block audits and reserve arithmetic with declared SG and grades.
- The Digital Twin compares entity, volume, grade, extent and modal changes
  across generations. Native pixels export to 300-DPI PNGs with a heatmap,
  MSE, PSNR, SSIM and bounding-box change readback.
- geo-icd/v2 exchanges Surpac ASCII STR/DTM and block tables, MapGIS
  plaintext, ArcGIS GeoJSON/WKT and drillhole tables, CorelDRAW SVG/DXF,
  and WPS audit tables. Test receipts preserve nine facets with 0 m drift.
  [Exchange profiles](docs/GEO_ICD_V2.md)
- OQ checks all 134 cases and computes a Wilson 95% interval. PQ verifies two native solids against
  independent mesh volumes and checks block-volume conservation and
  native viewport artifacts. [Measured benchmark](docs/DMINE_BENCH_V1.md)

The catalog and bridge are pinned to the 2017.5 installation manifest.
Native file access is confined to owned copies and reserved commands. The
exchange qualification covers the documented file profiles and visual
evidence from local 3DMine. Live importer behavior in receiving desktops
requires a separate check. Reserve classification also requires applicable
geological and professional evidence.

The release includes [Agent Skill](packaging/skill/SKILL.md),
[MCPB manifest](packaging/mcpb/manifest.json), [SPDX SBOM](packaging/sbom.spdx.json)
and [architecture decisions](docs/adr/README.md). The build command creates
`.wave5/3dmine-agent-1.2.0.mcpb`. Use the generated bundle with the installed
Python environment, local catalog and samples.
