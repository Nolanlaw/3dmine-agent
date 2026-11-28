# 3DMine Agent 1.2.0

3DMine Agent 提供面向 3DMine 2017.5 的独立矿业审计与能力约束原生操作。原生层在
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
.venv\Scripts\dmine-cli --native --json repl
.venv\Scripts\dmine-mcp --native --transport stdio --profile hybrid
```

REPL 每行读取含 `tool` 和 `arguments` 的 JSON。HTTP 绑定回环端口，
地址为 `http://127.0.0.1:8765/mcp`，校验 Host 和 Origin。工具面为
`compact` 15 项、`hybrid` 22 项（JSON-RPC 清单低于 22,000 B）及 `code_mode` 4 项。

```python
from dmine_agent.sdk import MineClient

client = MineClient()
plan = client.plan("inspect-block", ["native.header@1"])
plan.add("header", "native.header@1",
         inputs={"file_ref": "work://copy/02_块体模型.blk"})
receipt = client.run(plan)
otlp = client.workspace.traces.export()
```

默认 MCP 工作区使用 L0。使用 `--native`、`DMINE_NATIVE_RUNTIME=1` 或 Python 的
`with Workspace.native() as workspace`，可启用 L1 ABI 桥、L2 Py2.7 与 L3 私有桌面。
原生操作覆盖命令、实体清单、导出、储量报告、类型化 Py2.7 过程和控件写入。
每次控件操作使用最新修订号，并显式指定预期模态窗口。CaMeL 编译器检查能力、代际、操作、数据端口和有序依赖，
缺项时返回待询问题，暂不派发。已审核的计算节点可增量复用。中段失败会撤销尚未
发布的缓存结果并记录私有会话补偿，已提交事实及未知结果保留在账本中供对账。

### 原生建模

在原生 CLI、MCP 或 Python SDK 中申请对应操作的能力范围，再把登记的
`work://drawing/…` 作为计划节点的 `file_ref`。

| 计划操作 | 输入 | 验收产物 |
| --- | --- | --- |
| `workflow.dtm_contour@1` | `.3ds` 高程散点 | 原生地形 `.3dm`、2 m 等高线和独立 XY 三角网复核 |
| `workflow.section_plot@1` | 单矿体 `.3dm` | 东西向切割线、300 DPI XZ 视口图和图像差分 |
| `workflow.tunnel_solid@1` | `.3ds` 直线测量中线段 | 封端巷道 `.3dm`、封闭网格与独立体积复核 |
| `workflow.pit_bench_road@1` | `.3ds` 单个闭合平面坡脚线 | 定高扩展的坡脚/坡顶线、台阶坡面 `.3dm` 和封顶包络体积 |

四条工作流均重新生成文件，并在新启动的私有桌面进程重开。
运行 `.venv\Scripts\python.exe scripts/run_wave5_modeling.py` 可复现示例，回执位于 `.wave5/`。

### 爆破 CAD 草稿与人工注册工程师签发门控

37 条爆破设计命令（`AppServerM10Ext::*` 中深孔布孔/装药/报告与 `AppServerM18::*`
露天台阶爆破设计）在所有默认调用中保持 `POLICY_RESTRICTED_DISCOVERY_ONLY` 拦截。
只有同时具备 `native.blasting_cad@1` 能力并显式传入
`draft_for_human_signoff=True`，原生桥才会在私有桌面的 VisualMine 中真实派发
这些命令；每条回执强制写入不可伪造的签发状态印章
`DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF`（`auto_field_execution_authorized` 恒为
`false`，标准依据 GB 6722，AI 职责限定为 CAD 草绘与参数计算），未获持证爆破
工程师审阅签字前不得下发现场。`workflow.blasting_cad@1` 驱动两份官方示范
（`08_地下采矿/06_中深孔设计` 地下中深孔与 `07_露天采矿/14_露天台阶爆破设计`
露天台阶爆破），经 `ui.observe@1`/`ui.act@1` 记录弹窗证据、导出全新 CAD 与
300-DPI 视口图，并由新 VisualMine 进程重开验证坐标漂移恰为 `0.0 m`。运行
`.venv\Scripts\python.exe scripts/run_wave5b_blasting_cad.py`，完整回执位于
`.wave5/wave5b-blasting-report.json`。

## 工程能力与实测

- **目录与 L0**　目录收录 753 个实时命令、27 个仅注释标识、37 个别名绑定、
  96 个静态类、59 个枚举和 231 个帮助页。Py2.7 实机探测 98 个类。L0 支持
  MDB 钻孔、最小曲率、区间与组合样、网格体积、地统计与块体、坐标和单位审计。
- **原生储量**　VC10 直调对两个矿体表面计算入选块体。独立进程重开结果一致，
  L0 体积、矿石吨位和金属量的相对残差均为 0。[ABI 与实测](docs/adr/ADR-011.md)
- **专题重开**　通风清空后解算并重开 30 条分支，边界净流量为 0。两次地下排产各重开 19 条
  分支，原生总掘进体积均为 8,951.15 m³，1 月与 2 月开工方案各自的首月进尺为 27 m 与 24 m。
  既有工程几何在独立进程中读回 3 个巷道曲面、15 个矿体曲面和 327 条折线。
- **境界优化**　新建 `.3dm` 的 10 个曲面在独立进程中重开，网格指纹全部一致。最优境界坑底
  60 m，最大面片倾角 82.35°，曲面面积 520,697.63 m²。L0 地表净挖方 35,609,299.94 m³，
  与原生报告相差 0.4465%。[专题回执](docs/DMINE_BENCH_V1.md#separate-native-workflow-receipts--原生专题回执)
- **命令策略**　所有已登记命令仍可检索。37 条爆破命令在台账和派发拒绝回执中标为
  `POLICY_RESTRICTED_DISCOVERY_ONLY`，并标注为受人工签发草稿门控（默认拦截、
  仅显式授权可执行）。
- **Digital Twin**　按稳定实体 ID 对比代际快照，输出体积、品位、包围盒和模态
  变化。原生视口按 300 DPI 导出，差异回执含 MSE、PSNR、SSIM 和像素包围盒。
- **geo-icd/v2**　支持 Surpac ASCII STR/DTM 与块表、MapGIS 明码、ArcGIS
  GeoJSON/WKT 与钻孔四表、CorelDRAW SVG/DXF 与 WPS 审计表。测试中九项
  属性完整保留，往返坐标漂移为 0 m。 [交换规范](docs/GEO_ICD_V2.md)
- **可观测性**　全流程六类 Span，支持 W3C TraceContext 与 OTLP JSON。真实管道
  与 Py2.7 故障可触发熔断、单探测半开和恢复。
- **评测与资质确认**　3DMineBench 共 134 题，按轨道计算 Wilson 95% 区间。
  IQ/OQ/PQ 核对安装指纹、回执、原生矿体体积和块体守恒，并复核爆破签发回执。
  [实测报告与复现](docs/DMINE_BENCH_V1.md)

交换验收覆盖规范中列出的文件剖面，接收端桌面应用的现场导入行为需要独立核对。
资源与储量审计要求显式品位和密度，正式分类与报告须落实适用标准和专业证据。

发布项包括 [Agent Skill](packaging/skill/SKILL.md)、
[MCPB 清单](packaging/mcpb/manifest.json)、[SPDX SBOM](packaging/sbom.spdx.json) 和
[架构决策](docs/adr/README.md)。打包脚本生成 `.wave5/3dmine-agent-1.2.0.mcpb`，
默认以 stdio 启动 hybrid，配置时选择安装后的 Python 和本地目录、样本。
