# 3DMine Agent

Wave 1 provides a local catalog and read-only, headless mining audits for the 3DMine 2017.5 demonstration data. It includes a Python SDK, a CLI and MCP over stdio or loopback Streamable HTTP. [简体中文](README.zh-CN.md)

## Set up the workspace

Use 64-bit Python 3.12 or later on Windows, with the 64-bit Microsoft Access ODBC driver for MDB auditing.

```powershell
py -3.12 -m pip install -e '.[test]'
py -3.12 scripts/build_catalog_fts.py
scripts\Doctor.cmd --samples --prepare-shadow
py -3.12 -m pytest -q
```

The build uses the four Chinese CUI profiles in `E:\3DMine` and HTML extracted from `common\help_chn\3dmine_help.chm`. Keep the 231 HTML pages in `.wave1\chm-probe\extract` or pass `--help-root`. On Windows, run `hh.exe -decompile <output-folder> <local-help-copy.chm>` to populate an empty extraction folder. Keep physical copies of the four named metal-mine demo files from `E:\3DMine\demo\金属矿山示例` in `.wave1\demo` or pass `--sample-root` to Doctor and `--assets` to the service.

The offline index tracks 753 live command identifiers across 35 namespaces, 27 comment-only identifiers, 34 alias names with 37 profile bindings, 96 statically identified Boost.Python classes, 59 Python enum classes and 231 HTML pages. The SQLite database, vendor files, extracted help and shadow runtime stay local. The repository includes the frozen installation inventory and the labeled Top-5 query cases.

## Run the interfaces

```powershell
dmine-cli --json discover '钻孔数据库'
dmine-cli --json call dmine_workspace_assets
dmine-cli --json repl
dmine-mcp --transport stdio --profile hybrid
dmine-mcp --transport streamable-http --port 8765
```

The REPL takes one JSON object per line with `tool` and `arguments`. A capability issued within a REPL or server instance remains usable there until it expires or the workspace generation changes. MCP clients use `http://127.0.0.1:8765/mcp` for HTTP. Profiles are `compact` (15 tools), `hybrid` (22) and `code_mode` (4). Code mode runs a typed declarative program through the same capability checks.

```python
from dmine_agent.sdk import MineClient

client = MineClient()
plan = client.plan("inspect-block", ["native.header@1"])
plan.add("header", "native.header@1",
         inputs={"file_ref": "work://copy/02_块体模型.blk"})
receipt = client.run(plan)
```

## Interpret the audits

- Access rows are read with ACE ODBC from a disposable physical copy. Station azimuth is clockwise from north, dip is negative down and coordinates use East, North and elevation in metres. The audit reports measured surveys, extrapolated endpoints, interval gaps, overlaps and separate counts for `-99`, zero and NULL. Composites use recovered sample length and report the unsampled length.
- The legacy BLK reader decodes the observed header and attribute dictionary. The 3DM reader decodes the signature and first entity class. Both report the remaining opaque byte count. The 3DS reader counts style and XYZ records. Mesh topology checks accept explicit vertex and face arrays.
- The geostatistics module returns X/Y/Z swath data. Use `swath_figure` with the `plot` extra for a Matplotlib figure.
- Resource and reserve arithmetic requires positive SG coverage over every input block and declared classification evidence. Supply bulk density in tonnes per cubic metre and specify the grade units. The receipt supports an engineering audit of the inputs and calculations. Formal reporting still requires the applicable geological, technical and professional evidence. [GB/T 17766-2020](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=3F98C03DE9AB232432B3732A491983E7) · [JORC 2012](https://jorc.org/docs/JORC_code_2012.pdf)
- The shadow preparer copies and fingerprints `bin\nt_x64`, sets read-only protection and writes a separate GB18030 configuration. Preparation leaves the 3DMine process stopped. Native integration routes belong to later waves.

See [SECURITY.md](SECURITY.md) for the local trust boundary and [the architecture decisions](docs/adr/ADR-001.md) for the recovery and storage design.

The local acceptance run records Doctor output, TLC output and pytest output in `.wave1/doctor.json`, `.wave1/tlc.log` and `.wave1/pytest.log`. The catalog is `.wave1/catalog.sqlite`; the read-only binary mirror is under `.shadow-runtime`.
