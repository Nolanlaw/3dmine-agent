# 3DMine Agent 1.0.0

3DMine Agent provides a read-only mining audit and a capability-bound Python
SDK for 3DMine 2017.5. It runs native commands in an owned VisualMine session
on a private Windows desktop. [简体中文](README.zh-CN.md)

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
The 120-case
benchmark and the IQ/OQ/PQ check use those local binaries and files.
For a host whose Python dependencies are installed only in `.venv`, use
`.venv\Scripts\python.exe` in place of `py -3.12` in these commands.

## Use the CLI, MCP or SDK

```powershell
.venv\Scripts\dmine-cli --json discover '钻孔数据库'
.venv\Scripts\dmine-cli --json repl
.venv\Scripts\dmine-mcp --transport stdio --profile hybrid
.venv\Scripts\dmine-mcp --transport streamable-http --port 8765
```

The REPL accepts one JSON object per line with `tool` and `arguments`.
HTTP binds loopback at `http://127.0.0.1:8765/mcp` and enforces same-origin
Host/Origin checks. The default stdio hybrid profile lists **22** tools
in **21,835 bytes**. Compact and code modes offer 15 and 4 tools.

```python
from dmine_agent.sdk import MineClient

client = MineClient()
plan = client.plan("inspect-block", ["native.header@1"])
plan.add("header", "native.header@1",
         inputs={"file_ref": "work://copy/02_块体模型.blk"})
result = client.run(plan)
trace = client.workspace.traces.export()
```

The default MCP launcher exposes the headless workspace. The SDK accepts
explicit executors for the protected ABI bridge, isolated Py2.7 runtime and
same-desktop UIA/MSAA probe. The compiler derives routes from the instrumented
registry, then checks capability scope, generation, input types and ordered
dependencies. It requests missing information before dispatch. Each plan
reports lowering, cache keys and reuse. A failed plan discards staged
results and records compensation for its owned native session.

## Engineering evidence and exchange

- FTS5 covers 753 live commands, 27 comment-only identifiers, 37 alias
  bindings, 96 statically discovered classes, 59 enums and 231 CHM pages.
  The live Py2.7 probe observes 98 exposed classes.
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
- OQ records **120/120** passing benchmark cases in **69.219 s** with an overall Wilson
  95% interval of **96.8981%–100%**. PQ verifies two native solids against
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
`.wave3/3dmine-agent-1.0.0.mcpb`. Use the generated bundle with the installed
Python environment, local catalog and samples.
