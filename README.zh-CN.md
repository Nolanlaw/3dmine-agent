<div align="center">

# 3DMine Agent

### 可形式化验证的三维矿业工程与原生自动化平台 (v1.2.0)

**让 Antigravity、Claude、Codex 或 Cursor 化身零鼠标劫持、可独立复算的 3DMine 2017.5 专业工作站 —— 753/753 实时命令全可达、22 工具 `hybrid` MCP（`21.9 KB`）、`3DMineBench` 134/134 满分、Surpac 2020 `.dtm` 实机互认，以及符合 GB 6722 的人工签发门控爆破 CAD。**

<p>
  <a href="README.md"><img src="https://img.shields.io/badge/Language-English-0f172a?style=flat-square" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E8%AF%AD%E8%A8%80-%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-16a34a?style=flat-square" alt="简体中文"></a>
  <a href="https://github.com/Nolanlaw/3dmine-agent/releases/tag/v1.2.0"><img src="https://img.shields.io/badge/Release-v1.2.0-2563eb?style=flat-square" alt="Release v1.2.0"></a>
  <a href="https://github.com/Nolanlaw/3dmine-agent/actions/workflows/ci.yml"><img src="https://github.com/Nolanlaw/3dmine-agent/actions/workflows/ci.yml/badge.svg" alt="CI Status"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-f59e0b?style=flat-square" alt="Apache-2.0 License"></a>
  <a href="https://modelcontextprotocol.io"><img src="https://img.shields.io/badge/MCP-22%20%E5%B7%A5%E5%85%B7%20%C2%B7%2021.9%20KB-7c3aed?style=flat-square" alt="MCP Hybrid Surface"></a>
  <a href="docs/DMINE_BENCH_V1.md"><img src="https://img.shields.io/badge/3DMineBench-134%2F134%20(100%25)-10b981?style=flat-square" alt="3DMineBench 134/134"></a>
  <a href="docs/REACHABILITY_LEDGER.md"><img src="https://img.shields.io/badge/%E5%91%BD%E4%BB%A4%E8%A6%86%E7%9B%96-753%2F753%20(100%25)-0d9488?style=flat-square" alt="753/753 Commands"></a>
  <a href="packaging/sbom.spdx.json"><img src="https://img.shields.io/badge/SPDX%202.3-0%20NOASSERTION-0ea5e9?style=flat-square" alt="SPDX 2.3 SBOM"></a>
</p>

<p>
  <a href="#快速开始">快速开始</a> ·
  <a href="#为什么选择-3dmine-agent">为什么选它</a> ·
  <a href="#典型指令示例">提示词示例</a> ·
  <a href="#系统架构与四级穿透">系统架构</a> ·
  <a href="#原生专业工作流与爆破签发门控">工作流与爆破门控</a> ·
  <a href="#跨软件数字线程geo-icdv2">跨软件互通</a> ·
  <a href="#实测基准与-iqoqpq-资质">基准与验证</a> ·
  <a href="https://github.com/Nolanlaw/3dmine-agent/releases/latest">下载 .mcpb</a>
</p>

<br />

<img src="docs/assets/v1.2-showcase.png" alt="3DMine Agent v1.2.0 纯合成数据三维矿体与巷道网格防火墙、地质统计学变差函数/Swath审计、3DMineBench 134/134 实测汇总与 GB 6722 爆破签发门控总览图" width="96%" />

<sub><em>上方四联面板全部由纯合成测试夹具确定性渲染生成，不包含任何商业矿山或私有数据。</em></sub>

</div>

---

## 为什么选择 3DMine Agent？

传统桌面矿业软件接 AI 往往卡在五个底层死穴：**`VisualMine.exe` 零 COM/TypeLib 接口**、**`BCGCBPRO` 自绘控件对普通 UIA 不可见**、**非流形网格直接送入布尔或块体算子极易闪退**、**缺少 `python27.dll` 且不能污染原装目录**，以及**缺乏矿业法规与爆破现场签字红线**。

**3DMine Agent v1.2.0** 以“形式化编译器 + 独立审计防火墙”的工程范式一次性打穿这些问题：

| 核心维度 | 常规视觉 RPA / 模拟点击 | 朴素 700+ 工具平铺 MCP | **3DMine Agent v1.2.0** |
| :--- | :---: | :---: | :---: |
| **桌面与键鼠零干扰** | 抢占鼠标焦点与当前桌面 | 易附着用户活跃窗口 | **零劫持** —— Windows 私有桌面（`CreateDesktopW`）+ 进程内 C++ 原生桥 |
| **上下文 Token 开销** | 频繁截图高消耗 | 753 命令全暴露严重膨胀 | **22 工具 `hybrid`（`21,929 B`）** / `compact`（15） / `code_mode`（4）+ 本地 FTS5（Top-5 命中 `100%`） |
| **原件与软件安全** | 直接改写业务文件/配置 | 覆盖原件、无崩溃回滚 | **`E:\3DMine` 3,582 条目 SHA-256 零变动** + NTFS 写拒绝影分身 + ARIES WAL 账本 |
| **形式化与工程校验** | 无独立验算 | 盲跑单次导出无复核 | **TLA+ 130 状态 0 违例**、CaMeL 能力隔离、MR1–MR6 蜕变测试 + **独立新进程重开 `0.0 m` 漂移** |
| **爆破与储量合规红线** | 误点风险或一刀切禁死 | 无注册工程师签字边界 | **37 条爆破命令默认拦截**；显式草稿模式强制加盖 `DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF`（GB 6722） |
| **跨软件地学数字线程** | 手工倒腾格式易丢坐标 | 假东距/属性静默错位 | **`geo-icd/v2` 9 维零漂移交换** —— **Surpac 2020 (`v7.2.0`) 实机 MCP `COMMITTED`（`0.0 m` 漂移）** |

---

## 典型指令示例

接入 Antigravity、Claude Desktop、Codex 或 Cursor 后，可直接下达工程级指令：

> *“对 `00_数据库.mdb` 做 SPE-84246 最小曲率测斜与 From-To 区间体检，再通过原生 `BlockReportInsideSolid` 计算 `02_块体模型.blk` 在 `07_矿体.3dm` 内的入选矿石量与金属量，并与独立 L0 算法交叉核对。”*

> *“基于测量中线 `.3ds` 生成封端水密巷道实体、按 65° 坡角构建 12 m 露天台阶坡面，并导出东西向 300 DPI 剖面图；每个产物都在新启动的私有 VisualMine 进程重开确认 `0.0 m` 漂移。”*

> *“把验算通过的 3DMine 矿体实体导出为带 CGCS2000 EPSG:4549 侧车的 Surpac 2020 `.dtm + .str`，校验坐标校验和与邻接拓扑零误差。”*

> *“在显式开启 `native.blasting_cad@1` 且 `draft_for_human_signoff=True` 的受控草稿模式下，生成地下中深孔扇形爆破 CAD 草图与 300 DPI 出图，供持证爆破工程师按 GB 6722 审核签字。”*

---

## 系统架构与四级穿透

```mermaid
flowchart TB
    subgraph Clients["多端接入面 (MCP · CLI · SDK)"]
        MCP["MCP 服务: stdio (fd-1 隔离) & Loopback Streamable HTTP"]
        CLI["dmine-cli --json 与有状态 REPL"]
        SDK["Python 3.12+ SDK: MineClient / Workspace / MinePlan"]
    end

    subgraph Surface["极简认知表面 (< 22 KB)"]
        PROF["compact (15) · hybrid (22, 21.9 KB) · code_mode (4)"]
        FTS["本地 SQLite FTS5 目录: 753 命令 · 37 别名 · 96 静态类 · 59 枚举 · 231 CHM 帮助页"]
    end

    subgraph Kernel["形式化控制平面"]
        CAMEL["CaMeL 控制/数据分离编译器 + 作用域 CapabilityHandle"]
        IR["MinePlan IR v2 有向无环图 (有序 CacheKey + Saga 补偿)"]
        LEDGER["ARIES WAL 操作账本 + TLA+ 代际围栏"]
        TWIN["Session Digital Twin + OTel 6-Span + 半开熔断器"]
    end

    subgraph Gate["独立校验与法定签发门控"]
        GEO["2-Manifold 网格防火墙 · SPE-84246 · QKNA / Swath · MR1–MR6"]
        BLAST["爆破 CAD 双重门控 (默认 fail-closed · GB 6722 人工签发印章)"]
    end

    subgraph Engines["四级隔离执行引擎"]
        L0["Tier L0: 无头 Python 3.12 (Access ODBC · SciPy/Shapely · PROJ · .blk/.3dm/.3ds)"]
        L1["Tier L1: Module_99_AgentBridge.dll (VC10 进程内桥 · ACL 管道 · WH_CBT 模态拦截)"]
        L2["Tier L2: 隔离 Python 2.7.18 沙盒 (mine.pyd · 实机 98 类)"]
        L3["Tier L3: Windows 私有桌面 (CreateDesktopW) + DmineUiaProbe.exe (UIA + MSAA)"]
    end

    subgraph Bus["跨软件数字线程 (geo-icd/v2)"]
        XFER["3DMine ↔ Surpac 2020 (实机互认) · MapGIS · ArcGIS · CorelDRAW · WPS"]
    end

    Clients --> Surface --> Kernel
    Kernel --> Gate --> Engines
    Kernel --> Bus
```

### 四级穿透分工

| 层级 | 核心实现 | 设计目的 | 实测能力范围 |
| :--- | :--- | :--- | :--- |
| **Tier L0** | `src/dmine_agent/headless/`（Python 3.12） | 零启动开销 + 独立于商业软件的数学与拓扑审计基准 | MDB 钻孔体检与组合样、2-Manifold 水密自交防火墙、`.blk`/`.3dm`/`.3ds` 解析、变差函数/克里金/IDW/QKNA/Swath、CGCS2000 与 DXF 守卫 |
| **Tier L1** | `native/Module_99_AgentBridge/`（VC10 C++ DLL） | 攻克 3DMine 无 COM 难题，经 ACL Named Pipe 投递 MFC 主线程 | VC10 直调 `AppClient::BlockReportInsideSolid`、全 `753` 命令派发、`Action::RunDraftCommand`、`WH_CBT` 模态捕获、进程内 300 DPI 截屏 |
| **Tier L2** | `src/dmine_agent/executors/py27_sandbox.py` | 子进程级注入合法 `Python 2.7.18`，不污染系统环境变量 | 类型化驱动 `mine.pyd`（实机探测 **98** 类），超时/崩溃自动隔离 |
| **Tier L3** | `native/DmineUiaProbe/`（C# UIA + MSAA） | 突破 `BCGCBPRO` 虚拟控件盲区并规避跨桌面 COM 死锁 | 同桌面 UIA+MSAA 混合控件树、`ui.observe@1`/`ui.act@1`、修订号绑定防竞态点击 |

---

## 原生专业工作流与爆破签发门控

所有原生工作流均运行在独立私有桌面（`WinSta0\Dmine-*`），输出全新工作区副本，并由**第二套独立启动的 `VisualMine` 进程重开核验**：

| 专业场景 | 入口操作 | 实机实测指标 |
| :--- | :--- | :--- |
| **块体模型与储量算量** | `bridge.block_reserves@1` | 全模型 81,709 块 / 矿体内 18,249 块（`9,124,500 m³`）；VC10 与 L0 体积/矿石量/金属量**相对残差 `0.0`** |
| **露天最终境界优化** | `PitOptimise`（`run_wave4_topics.py`） | 生成 10 层嵌套境界（坑底 `60 m`，最大倾角 `82.35°`）；净挖方 `35,609,299.94 m³`（与原生报表相差 **0.4465%**），10/10 曲面重开一致 |
| **地下掘进进度排产** | `UgSchedular`（`run_wave4_topics.py`） | 19 条分支（`1,662.19 m`），总掘进体积 `8,951.15 m³`；1 月与 2 月开工首月进尺准确对比（`27 m` vs `24 m`） |
| **矿井三维通风解算** | `VentSimulate`（`run_wave2_topics.py`） | 重算并独立重开 30 条通风分支，**边界净流量残差 `0.0`** |
| **DTM 地表与 2 m 等高线** | `workflow.dtm_contour@1` | 16 顶点 / 23 三角面（`316.256–358.522 m`），2 m 间距生成 **64** 条等高线，独立 XY 三角网复核 |
| **地质剖面切割与 300 DPI 出图** | `workflow.section_plot@1` | 2 条东西向剖面线（`1,271.80 m`，Hausdorff `0.000103 m`），300 DPI XZ 视口重开 **`SSIM = 1.0`**，**漂移 `0.0 m`** |
| **三维水密巷道实体** | `workflow.tunnel_solid@1` | 22 顶点 / 40 三角面封端实体，水密 0 自交，体积 `14.34682355 m³`（**相对残差 `3.84e-15`**），**漂移 `0.0 m`** |
| **露天台阶与坡面设计** | `workflow.pit_bench_road@1` | 64 顶点 / 64 三角面（`150–162 m`，12 m 台阶，最大坡角 `65.00°`，包络土方 `446,715.46 m³`），**漂移 `0.0 m`** |
| **地下中深孔爆破草稿** | `workflow.blasting_cad@1`（`underground`） | `Setup`/`DisplayRingHole`/`ReportGrade`/`PlotBlastCell` 弹窗取证，`686` 实体重开全量一致，**漂移 `0.0 m`** |
| **露天台阶爆破草稿** | `workflow.blasting_cad@1`（`open_pit`） | `BlastHoleSetup`/`DisplayBlastInfo`/`BlastReport`/`BlastCharge` 弹窗取证，全新 `.3dm`/`.3ds`/PNG 重开，**漂移 `0.0 m`** |

### 爆破 CAD 双重人工签发门控（37 / 37 命令，GB 6722）

全部 **37** 条爆破设计命令（`AppServerM10Ext::*` 地下中深孔与 `AppServerM18::*` 露天台阶爆破）默认保持失败关闭：
1. 默认调用 `bridge.command@1`、`Action::RunCommand`、`draft_for_human_signoff=False` 或缺失 `native.blasting_cad@1` 能力时，一律返回 `POLICY_RESTRICTED_DISCOVERY_ONLY` / `PermissionError`，不改动原生修订号。
2. 仅当同时授予 `native.blasting_cad@1` 能力并显式设置 `draft_for_human_signoff=True` 时，C++ 桥 `Action::RunDraftCommand`（且反方向拒绝非爆破命令）才会派发草稿命令，并在所有回执强制打上不可伪造印章：

```json
"engineering_signoff": {
  "status": "DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF",
  "auto_field_execution_authorized": false,
  "standard_reference": "GB 6722 / Licensed Blasting Engineer Review Required",
  "ai_role": "CAD_DRAFT_AND_CALCULATION_ONLY"
}
```

---

## 跨软件数字线程（`geo-icd/v2`）

所有交换包在 UTF-8 与 GB18030 下完整保留 **9 维元数据剖面**（EPSG 坐标系、轴序、XY/Z 单位、源文件 SHA-256、编码、品位单位、岩性/语义、时间戳、消费回执哈希），往返坐标漂移为 **`0.0 m`**（详见 [docs/GEO_ICD_V2.md](docs/GEO_ICD_V2.md)）：

| 对接软件 | 交换格式 | 实测验收状态 |
| :--- | :--- | :--- |
| **GEOVIA Surpac 2020** | ASCII `.str` + `.dtm`（已还原精确列模 10 校验和与三角面邻接拓扑）+ 块表 CSV | **双桌面实机 MCP 验收通过**：Surpac 2020 `v7.2.0` `geometry.mesh_inspect@1` 返回 **`COMMITTED`**、`native_reopen_verified: true`，12 三角面、0 退化、**`0.0 m` 漂移** |
| **MapGIS 6.7** | 明码 `.WL`/`.WT`/`.WP` + `CGCS2000` 带号假东距侧车 | 9 维零漂移往返校验通过（桌面端实时导入依赖本机 x86 商业许可） |
| **ArcGIS Pro** | GeoJSON / WKT + 钻孔四表 | 9 维零漂移往返校验通过（测试机未安装 ArcGIS Pro） |
| **CorelDRAW** | 可编辑 SVG / DXF（`$INSUNITS` 单位守卫） | 9 维零漂移往返校验通过（尊重 `existing_only` 桌面附着策略） |
| **WPS Office（表格/文字）** | 储量与钻孔审计表 | 9 维往返与表格审计校验通过 |

---

## 快速开始

### 1. 无头审计模式（跨平台，无需 3DMine 许可）

```bash
git clone https://github.com/Nolanlaw/3dmine-agent.git
cd 3dmine-agent
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[test]"
.venv/Scripts/python -m pytest tests/test_headless.py -k "not real_" -q
```

### 2. 全功能原生模式（Windows x64 + 已授权 3DMine 2017.5）

前置要求：Windows 10/11 x64、64 位 Python 3.12+、Access ODBC 驱动、冻结的 `3DMine 2017.5` 安装（`E:\3DMine`）、VS 2022 C++ Build Tools、.NET Framework `csc.exe`，以及置于 `.shadow-runtime\py27` 下的兼容 64 位 Python 2.7.18。

```powershell
scripts\Install.cmd --samples
.venv\Scripts\python.exe scripts/stage_wave2_topics.py
.venv\Scripts\python.exe scripts/run_wave5_modeling.py
.venv\Scripts\python.exe scripts/run_wave5b_blasting_cad.py
.venv\Scripts\python.exe benchmarks/run_dmine_bench.py
scripts\Doctor.cmd --samples --prepare-shadow --iq-oq-pq
```

### 3. 接入 AI 客户端

<details>
<summary><b>Antigravity / Claude Desktop / Cursor（MCP JSON 配置）</b></summary>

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
<summary><b>OpenAI Codex CLI（<code>~/.codex/config.toml</code>）</b></summary>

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
<summary><b>命令行 CLI、交互 REPL、本地 HTTP 与 Python SDK</b></summary>

```powershell
# CLI 与结构化 JSON REPL
.venv\Scripts\dmine-cli --json discover "钻孔数据库"
.venv\Scripts\dmine-cli --native --json repl

# 本机回环 Streamable HTTP（强制 Host/Origin 校验）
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

## 实测基准与 IQ/OQ/PQ 资质

在已认证 Windows x64 主机上的最新实测结果（`v1.2.0`，完整复现与指纹见 [docs/DMINE_BENCH_V1.md](docs/DMINE_BENCH_V1.md)）：

| 评测赛道 | 通过 / 总题数 | 通过率 | Wilson 95% 置信区间 | 题目用时 |
| :--- | :---: | :---: | :---: | :---: |
| 协议与安全（`TLA+` / `CaMeL` / `WAL` / `MCP`） | **30 / 30** | 100.00% | 88.65%–100.00% | 0.156 s |
| 矿业工程（`L0` + `L1/L2/L3` + `geo-icd/v2`） | **60 / 60** | 100.00% | 93.98%–100.00% | 19.953 s |
| 对抗与故障恢复（弹窗 / Saga / 崩溃熔断） | **30 / 30** | 100.00% | 88.65%–100.00% | 12.875 s |
| Wave 4 原生操作（`PitOptimise` / `UgSchedular` / 控件写） | **7 / 7** | 100.00% | 64.57%–100.00% | 102.078 s |
| Wave 5 高阶建模与出图（`M01–M04`） | **4 / 4** | 100.00% | 51.01%–100.00% | 0.078 s |
| Wave 5B 爆破受签发门控（`B01–B03`） | **3 / 3** | 100.00% | 43.85%–100.00% | 0.079 s |
| **总计（`3DMineBench v1.2`）** | **134 / 134** | **100.00%** | **97.21%–100.00%** | **135.265 s** |

- **全量自动化测试（`pytest -q`）**：**139 passed**，0 failed，0 skipped。
- **GMP 三段资质确认（`Doctor --samples --prepare-shadow --iq-oq-pq`）**：**IQ = PASS · OQ = PASS · PQ = PASS**（块体残差 `0.0`、双矿体相对体积残差 `6.46e-14`、8 个自有 `VisualMine` 进程全部干净退出无残留）。
- **原安装目录只读基线**：`E:\3DMine` `3,582` 条目 / `3,361` 文件 —— 0 新增、0 修改、0 缺失。
- **供应链与分发**：SPDX 2.3 SBOM（[packaging/sbom.spdx.json](packaging/sbom.spdx.json)）追踪 `53` 个包 / `81` 条关系，**`0` 个 `NOASSERTION`**；提供 `.mcpb`（v0.4）与标准 Python Wheel 交付包。

---

## 文档索引、合规声明与许可证

- [架构决策记录 (`docs/adr/`)](docs/adr/README.md) · [753 命令可达性台账](docs/REACHABILITY_LEDGER.md) · [`geo-icd/v2` 交换规范](docs/GEO_ICD_V2.md) · [3DMineBench 评测报告](docs/DMINE_BENCH_V1.md) · [Agent Skill](packaging/skill/SKILL.md)
- [更新日志 (`CHANGELOG.md`)](CHANGELOG.md) · [安全策略 (`SECURITY.md`)](SECURITY.md) · [贡献指南 (`CONTRIBUTING.md`)](CONTRIBUTING.md) · [第三方与法律声明 (`NOTICE.md`)](NOTICE.md)

**合规边界**：本仓库为纯净源码分发，不含任何商业软件可执行文件、帮助文档、演示矿山数据或授权文件；AI 输出严格限定于 CAD 草绘、几何与参数复算及交叉审计，正式储量报告（GB/T 17766 等）与爆破现场审批（GB 6722）依法仍须由持证人类专业工程师审阅签字。本项目基于 [Apache License 2.0](LICENSE) 发布。
