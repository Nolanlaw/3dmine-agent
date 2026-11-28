# 3DMine Agent 1.0.0

3DMine Agent 提供面向 3DMine 2017.5 的只读矿业审计与能力约束 SDK。原生层在
独占的 Windows 私有桌面启动 VisualMine 所有权会话，采集真实几何、视口及
UIA/MSAA 状态。 [English](README.md)

## 安装与自检

使用 Windows、64 位 Python 3.12、Access ODBC、`E:\3DMine` 的已授权冻结安装、
Visual Studio 2022 C++ Build Tools 及系统 .NET Framework 编译器。实机用例还需要
在 `.shadow-runtime\py27` 提供兼容的 64 位 Python 2.7.18 和合法本地许可。

```powershell
scripts\Install.cmd --samples
py -3.12 scripts/stage_wave2_topics.py
py -3.12 benchmarks/run_dmine_bench.py
scripts\Doctor.cmd --samples --prepare-shadow --iq-oq-pq
py -3.12 -m pytest -q
py -3.12 scripts/reachability_ledger.py --check
py -3.12 packaging/generate_sbom.py --check
py -3.12 packaging/build_mcpb.py
```

安装脚本在项目内创建 `.venv` 可编辑环境，核对实体样本副本并展开 CHM，构建
FTS5 目录、原生桥和探针后运行 Doctor。供应商安装及演示数据保留在本地。
如果依赖只安装在 `.venv` 中，以 `.venv\Scripts\python.exe` 代替上述
`py -3.12`。

## 通过 CLI、MCP 或 SDK 使用

```powershell
.venv\Scripts\dmine-cli --json discover '钻孔数据库'
.venv\Scripts\dmine-cli --json repl
.venv\Scripts\dmine-mcp --transport stdio --profile hybrid
.venv\Scripts\dmine-mcp --transport streamable-http --port 8765
```

REPL 每行读取含 `tool` 和 `arguments` 的 JSON。HTTP 绑定回环端口，
地址为 `http://127.0.0.1:8765/mcp`，校验 Host 和 Origin。工具面为
`compact` 15 项、`hybrid` 22 项（21,835 B）及 `code_mode` 4 项。

```python
from dmine_agent.sdk import MineClient

client = MineClient()
plan = client.plan("inspect-block", ["native.header@1"])
plan.add("header", "native.header@1",
         inputs={"file_ref": "work://copy/02_块体模型.blk"})
receipt = client.run(plan)
otlp = client.workspace.traces.export()
```

默认 MCP 工作区使用 L0。Python SDK 可显式接入 ABI 桥、隔离 Py2.7 和私有桌面
UIA/MSAA 三类执行器。CaMeL 编译器检查能力、代际、操作、数据端口和有序依赖，
缺项时返回待询问题，暂不派发。已审核的计算节点可增量复用。中段失败会撤销尚未
发布的缓存结果并记录私有会话补偿，已提交事实及未知结果保留在账本中供对账。

## 工程能力与实测

- **目录与 L0**　目录收录 753 个实时命令、27 个仅注释标识、37 个别名绑定、
  96 个静态类、59 个枚举和 231 个帮助页。Py2.7 实机探测 98 个类。L0 支持
  MDB 钻孔、最小曲率、区间与组合样、网格体积、地统计与块体、坐标和单位审计。
- **Digital Twin**　按稳定实体 ID 对比代际快照，输出体积、品位、包围盒和模态
  变化。原生视口按 300 DPI 导出，差异回执含 MSE、PSNR、SSIM 和像素包围盒。
- **geo-icd/v2**　支持 Surpac ASCII STR/DTM 与块表、MapGIS 明码、ArcGIS
  GeoJSON/WKT 与钻孔四表、CorelDRAW SVG/DXF 与 WPS 审计表。测试中九项
  属性完整保留，往返坐标漂移为 0 m。 [交换规范](docs/GEO_ICD_V2.md)
- **可观测性**　全流程六类 Span，支持 W3C TraceContext 与 OTLP JSON。真实管道
  与 Py2.7 故障可触发熔断、单探测半开和恢复。
- **评测与资质确认**　3DMineBench 共 120 题，120 题通过，总用时 69.219 s。Wilson 95% 区间为
  96.8981%–100%。IQ/OQ/PQ 核对安装指纹、回执、原生矿体体积和块体守恒。
  [实测报告与复现](docs/DMINE_BENCH_V1.md)

交换验收覆盖规范中列出的文件剖面，接收端桌面应用的现场导入行为需要独立核对。
资源与储量审计要求显式品位和密度，正式分类与报告须落实适用标准和专业证据。

发布项包括 [Agent Skill](packaging/skill/SKILL.md)、
[MCPB 清单](packaging/mcpb/manifest.json)、[SPDX SBOM](packaging/sbom.spdx.json) 和
[架构决策](docs/adr/README.md)。打包脚本生成 `.wave3/3dmine-agent-1.0.0.mcpb`，
默认以 stdio 启动 hybrid，配置时选择安装后的 Python 和本地目录、样本。
