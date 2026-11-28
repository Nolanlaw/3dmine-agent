# 3DMine Agent 终极架构设计、跨学科优化建议与工程实施计划书（v2.0 完整工程版）

> **目标函数**：以 **3DMine** 全部专业工作流为受控对象，以本机三大地学标杆工程（`SurpacAgent 0.6.0`、`MapGIS Agent v3.0.0`、`ArcGIS Pro Agent v0.9.1`）与 `CorelDRAW Live MCP` 为底座基线，融合计算机科学前沿、系统学与工程管理定量方法以及 EDA/航空/数据库/DCC 跨领域工程范式，构造一个**全功能穿透、零闪退安全、可形式化验证、可跨软件协同、开源即用且全网顶尖**的 3DMine Agent 平台。

---

## 第 1 章 红队审计：本机标杆对照 × 3DMine 底层二进制实测全貌

### 1.1 本机四大标杆工程源码级基因盘点

通过对工作区及 MCP 配置中四个已验证工程的源码目录与核心模块（共 316+ 核心源文件）实地盘点，提炼出**可直接复用的四维底座能力**与**必须避免的架构返工**：

| 参考工程 | 代码规模与关键模块（实测） | 核心架构壁垒 | 对 3DMine Agent 的直接复用点 |
| :--- | :--- | :--- | :--- |
| **`surpac-ab`**<br/>(`SurpacAgent-0.6.0-sota.1`) | `src/surpac_bridge/` **94** 个 Python 模块（`commit_boundary.py`、`mining_ir.py`、`unified_ui.py`、`digital_twin.py`、`metamorphic_suite.py`、`isolated_transport.py`、`geostat_advanced.py` 等） | • **TLA+ 形式化协议**（`surpac_full_protocol.tla` 穷举 `412,774` 状态，`0` 错误）<br/>• **CaMeL 控制/数据流分离**与 `CapabilityHandle`<br/>• **Session Digital Twin**（观测 Diff 字节压缩 `-72.2%` ~ `-93.9%`）<br/>• **MR1–MR6 蜕变测试** + **SurpacBench v1.0**（120 题全过）+ **GMP IQ/OQ/PQ** | 直接继承 `OperationLedger`、`WorkspaceGenerationPublisher`、TLA+ 状态机、CaMeL IR 编译器、`geo-icd` 消费回执、MR1–MR6 矿业蜕变框架 |
| **`mapgis-agent`**<br/>(`v3.0.0`) | `src/mapgis_agent/` **148** 个 Python 模块（`abi_profiles.py`、`drc.py`、`desktop.py`、`crs_contract.py`、`exchange.py`、`fdr.py`、`borehole.py` 等） | • **3 档表面剪枝**：`tools/list` 从 `259.9 KB` (123 tools) 降至 `14.5 KB` (`hybrid` 21 tools)，30 题基准通过率从 `10/30` 跃升至 **`30/30`**<br/>• **进程池实测**：一次性进程 `881.9 ms` $\rightarrow$ 预热池 **`11.6 ms`**<br/>• **Private Desktop** + 6/6 免注册 COM + 300-DPI 违例放大热力图 + SPDX 2.3 | 直接复用 **3 档表面架构**、**预热进程池调度器**、**CGCS2000 假东距/3°6°带侧车**、**300-DPI 视觉差分审计**与 `.mcpb` 打包流水线 |
| **`arcgis-pro-agent-v2`**<br/>(`v0.9.1`) | `src/` **74** 个混合模块（Node 网关 + Python `arcpy_worker` + `camel_runner.py` + `real_mine.py` + `.NET 10` UIA + WGC） | • **126 项业务覆盖矩阵**（106 项实测通过）<br/>• **SPE-84246 最小曲率钻孔**与**曲折剖面 `baseline`**<br/>• **30s 窗口帧有效期 + 模态弹窗阻断** + `edit_feature_batch` 乐观并发检查 | 直接复用 **SPE-84246 测斜校验**、**曲折剖面投影算法**、独立 UIA 进程架构与逐项功能验证台账规范 |
| **`coreldraw-agent`**<br/>(`CubicDev1/corel-mcp`) | 开源产品化套件（`Doctor.cmd`、`Install.cmd`、`SECURITY.md`、`CONTRIBUTING.md`、Live Replay） | • 极低门槛 **DX（开发者体验）**、一键自检脚本<br/>• 统一单坐标系与单撤销组原子提交、**Live Replay 渐进回放面板** | 吸收开源化工程标准、单撤销组边界与可回放三维建模审计视图 |

---

### 1.2 3DMine 2017.5 (x64) 底层二进制与全命令宇宙解剖（100% 实测）

通过解析 `E:\3DMine\common\cui\` 4 套界面 XML、`E:\3DMine\bin\nt_x64\` 全部 `Module_*.dll`、`dbghelp.dll` 反修饰 C++ 导出表及示例文件头，揭开 3DMine 的真实底层面貌：

1. **753 条实时命令 × 35 个命名空间**
   从标准、煤炭、地勘、通风 4 套中文界面提取 **753 条实时命令**（含 `AppServer*` 与 `AppModuleMapgis::*`）及 **27 条仅出现在 XML 注释中的命令**，共 **780 条**。**34 个别名**对应 **37 组绑定**，其中 `op`、`ch`、`mo` 的目标随界面变化。
   > **此前常被忽视的“隐藏专业刚需模块”**（实测确认全部存在于本地 `bin\nt_x64\`）：
   > - `AppServerM21`（3 项）：**传统块段法**（`TraditonResourceCaculate` / `Lable` / `Report`——国内储量核实报告高频刚需）；
   > - `AppServerM19`（9 项）：**网格模型与三级矿量**（`AssignMinedBlock` / `AssignResClass` / `AssignTriMine` / `AssignAuGrade`）；
   > - `AppServerM33`（8 项）：**Micromine 双向互操作 + 全站仪导入 + 品位-吨位分布图**（`CalcTonnageGradeMapNew`）；
   > - `AppServer32_Lu`（12 项）：**点云 + 七参数坐标转换 (`SevenParam`) + 地质断面自动成图与尖灭外推**；
   > - `AppServerM30_Sun`（10 项）：**相机方位/倾向精确控制**（`SetViewportByAngle` / `SetViewportByCamera`——Agent 确定性多角度三维截图核心原语）；
   > - `AppModuleMapgis`（11 项）：**原生输出 MapGIS `.MPJ`/`.WT`/`.WL`/`.WP` 与符号库映射**。

2. **实测 C++ 原生 SDK 签名（`MineApi.dll` 183 导出 + `MineRx.dll` 27 导出）**
   通过 `dbghelp.dll!UnDecorateSymbolName` 证实，3DMine 内部采用**仿 AutoCAD ObjectARX 的运行时反射架构**，已直接导出强类型 C++ 接口：
   - **数据库与视图访问**：`AppClient::GetActiveDbDatabase()`、`AppClient::CreateNewDatabase(bool)`、`AppClient::GetActiveHView()`、`AppClient::GetMainWnd()`、`AppClient::GetLayerManageTree(AcDatabase*)`
   - **直接块体算量 API**：`AppClient::BlockReportInsideSolid(AcDatabase*, vector<DPoint>&, vector<int>&, ...)`（无需弹窗即可直接对实体内块体进行储量统计！）
   - **命令与动态输入系统**：`RunCommand`、`RunCommandArgv`、`RegisterInnerCommand`、`RegistNewCommand`、`AcVisualMineCommand`、`DynCoord` / `DynDistBearing` / `DynDouble` / `DynString` / `DynBoolean`
   - **对象反射字典**：`AcRxDictionary::getAllRigisterClassName(...)`、`AcRxDictionary::findIt(...)`
   - **内嵌 Python 2.7 接口 (`Module_40_Python.dll` + `mine.pyd`)**：`mine.pyd` 暴露 **80+ 核心类**（`pyDatabase`、`pyDrillHoleDatabase`、`pyBlockModel`、`pyDbFace`、`pyDb3DPolyline`、`GeLinkTriangle`、`GeProfile2DBoundary`、`GePolygonsBoolean`、`AcBlockBaseEstimate`、`AcDbOpenPitCut*`、`pyPaperLayout` 等）与 `mine_enum.py`（1,053 行）；`AcAppSetting::setRunCmdWithArgv(bool)` / `setRunMacro(bool)` 控制带参宏执行。

3. **必须提前避开的四大底层“死亡陷阱”（实测定位，决定项目成败）**
   - **陷阱 1（零 COM 支持）**：`VisualMine.exe` 中 `TYPELIB=0`、`.tlb=0`、`Automation=0`。无法使用 `win32com` / COM 自动化。
   - **陷阱 2（`python27.dll` 缺失与历史路径硬编码）**：`Module_40_Python.dll` 与 `mine.pyd` 硬链接 `python27.dll`，但安装包及本机默认环境无此 DLL，且 `app_module.txt` 默认未加载 `Module_40_Python.dll`。
   - **陷阱 3（`BCGCBPRO1600100.dll` 自绘控件黑洞）**：3DMine 界面基于 BCGControlBar Pro 构建，其 Ribbon、DockingPane 与 PropertyGrid 为无 `HWND` 虚拟自绘控件，**纯现代 UIA 会完全遍历不到子单元格与 Ribbon 项**，必须结合 **MSAA (`IAccessible`) 回退**与**进程内 `AppClient::GetLayerManagerBar()` / `GetMainWnd()` 直接读写**。
   - **陷阱 4（`CreateDesktop` 不可见桌面渲染停摆与跨桌面 COM 死锁）**：在未切换为当前活动桌面的 Windows 私有桌面上运行 `DirectX/OpenGL`（`MineHoops.dll`）时，DWM 可能暂停合成导致 WGC 捕获黑屏，且跨桌面 UIA COM 调用会触发 Marshaling 死锁。**解法**：① UIA/MSAA 探针进程必须同驻于目标私有桌面与同一完整性级别；② 三维渲染截图直接由进程内 C++ Bridge 调用 `AppClient::GetActiveHView()` / `AppServerM0::ImageToFile` / `PrintPdf` 完成，彻底绕开桌面合成依赖！

---

## 第 2 章 多学科理论推演：计算机文献 × 系统学 × 工程管理 × 跨领域借鉴

本系统绝不满足于“写几个脚本调接口”，而是建立在经过同行评审的四大支柱学科之上：

### 2.1 计算机科学与软件工程前沿映射

| 学科领域与权威文献 | 核心理论 / 算法机制 | 在 3DMine Agent 中的具体工程化落地 |
| :--- | :--- | :--- |
| **Agent-Computer Interface (HCI/SE)**<br/>Yang et al., *SWE-agent*, NeurIPS 2024；Anthropic *Building Effective Agents*；Cloudflare *Code Mode* | LLM 对百余个扁平 JSON Schema 工具会出现严重注意力和上下文衰减（Tool Bloat）；将“工具发现 + 类型化代码编排 + 紧凑观测反馈”分离为专门的 ACI 层可令成功率大幅跃升。 | **三档工具面与 FTS5 发现**。默认 22 项工具，`tools/list` 小于 22,000 字节。FTS5 收录 753 实时 + 27 注释 = 780 条命令、37 组别名绑定和 231 篇 CHM 帮助正文。Wave 1 Code Mode 通过能力校验执行类型化声明式计划。 |
| **Capability Security (AI 安全)**<br/>Debenedetti et al., *CaMeL: Defeating Prompt Injections by Design*, 2025/SaTML 2026 | 不可信外部数据（矿区备注、网页、DXF 图层文本）绝不可直接影响执行控制流；控制流与数据流必须在架构层硬隔离。 | **Control/Data 分离编译器**：外部 CSV/MDB/DXF/CHM 字节只进 Data Plane；LLM 生成的意图必须编译为静态类型化的 **`MinePlan IR`** 并绑定服务签发的有期限、限工作区代际的 `CapabilityHandle`。 |
| **Formal Methods & Crash Recovery**<br/>Lamport, *Specifying Systems (TLA+)*；Mohan et al., *ARIES WAL*, ACM TODS 1992；Meyer, *Design by Contract*, 1992 | 并发提交、超时未知状态（`OUTCOME_UNKNOWN`）、脏进程池回收无法靠单元测试穷尽；必须先形式化验证协议不变量，并采用 `STEAL/NO-FORCE` 预写日志对账。 | **`dmine_full_protocol.tla` + ARIES 启发式账本**：所有写操作落盘 `DISPATCHING` 预写日志与稳定 `operation_id`；断连恢复先对账原 ID 禁止重放；`WorkspaceGenerationPublisher` 在 OS 文件锁内执行 CAS 指针切换。 |
| **Software Testing (Oracle Problem)**<br/>Chen et al., *Metamorphic Testing*, 1998/2018；McKeeman, *Differential Testing*, 1998 | 矿业三维体积与克里金估值没有唯一解析“真值”（Test Oracle Problem），传统单点断言无法捕获隐藏算法 bug。 | **MR1–MR6 蜕变测试 + 跨内核差分测试**：自动生成空间刚体旋转、坐标平移、基台缩放、密度倍增、对称切割变形输入，校验 3DMine 与独立 `SciPy/PyKrige/trimesh` 内核及 `Surpac` 的一致边界。 |
| **Computational Geometry**<br/>Botsch et al., *Polygon Mesh Processing*, 2010；Shewchuk, *Adaptive Precision Predicates* | 非流形边、开放边界、自交面、法向翻转是 CAD/矿业布尔运算崩溃的首要根源。 | **无头 2-Manifold 防火墙**：在进入 `Module_4_Solid` / `Module_6_BlockModel` 前强制校验 $\partial M = \emptyset$、零自交、单向法向与正体积。 |

---

### 2.2 系统学与工程管理定量俯视

#### 1. 控制论与 Ashby 必要多样性法则（Law of Requisite Variety）
Ashby 定理指出：*“只有多样性才能吸收多样性（Only variety can absorb variety）。”*
- 3DMine 运行时的状态空间维度 $V_{\text{sys}}$ 包含：**内存 `AcDatabase` 图元拓扑 $\times$ Hoops 渲染状态 $\times$ MFC 模态/非模态对话框树 $\times$ BCG 自绘控件属性 $\times$ 磁盘工作区文件哈希 $\times$ 许可模块状态**。
- 社区纯视觉 GUI Agent 的观测维度 $V_{\text{obs}}$ 仅有一张 RGB 截图，满足 $V_{\text{obs}} \ll V_{\text{sys}}$，必然失控。
- 因此本架构必须构建 **五维融合状态观测器（Session Digital Twin）**：`Bridge 内存图元查询 + UIA/MSAA 混合控件树 + 模态 Hook + 原厂视口/WGC 图像 + CAS 文件 SHA-256`。

#### 2. MIT STPA 系统理论过程分析（控制结构与 UCA 四象限）

```mermaid
flowchart TB
    ENG["人类地质/采矿工程师"] -->|"任务意图与缺失参数确认 (elicitation)"| AGENT["LLM Agent 规划器"]
    AGENT -->|"1. 发现与结构化计划"| CTRL["MCP 控制面: CaMeL 编译器 + STPA 安全门禁 + Generation 账本"]
    CTRL -->|"2. 受约束的 IR/命令 + CapabilityHandle"| EXEC["隔离执行池: Tier L0/L1/L2/L3 + 私有桌面"]
    EXEC -->|"3. 内存/文件/视图操作"| DMINE["受控 3DMine 进程与工作副本"]
    DMINE -->|"状态回执 / 模态中断 / 独立重开字节 / 视图快照"| OBS["Session Digital Twin + 几何/地学 QA 防火墙"]
    OBS -->|"增量 Diff + DRC/LVS 诊断 + ALCOA++ 审计包"| CTRL
    OBS -->|"300-DPI 违例图 + 储量 Delta 账单"| ENG
```

| 危险编号 | 不安全控制动作 (UCA) 与 STPA 象限 | 损失场景 | 强制控制器约束（Fail-Closed） |
| :--- | :--- | :--- | :--- |
| **UCA-1** | **提供错误动作**：未检自交/破损网格直接送入实体布尔或块体约束 | `Module_4_Solid` / `Module_6_BlockModel` C++ 堆崩溃闪退 | `Pre-Flight Mesh Firewall` 硬阻断非 2-Manifold 实体进入 L1/L2 |
| **UCA-2** | **未提供隔离**：在用户主桌面或直接对 `E:\3DMine` 原件配置写入 | 篡改 `appsetting.txt`、劫持键鼠、污染未保存工程 | `Shadow Bin` 隔离运行配置 + `CreateDesktopW` + 只读原件 SHA-256 锁 |
| **UCA-3** | **错误重复提供**：RPC 超时后换新 ID 重试同一写操作 | 产生重复钻孔、重复实体或双倍块体累加 | ARIES WAL 账本落盘 `DISPATCHING`；未知超时必须先 `reconcile(operation_id)` |
| **UCA-4** | **参数缺失仍继续**：缺 `CGCS2000` 带号/假东距或缺 `SG` 体重直接出储量表 | 坐标差 `40,000,000 m` 或“无密度直接算吨位”伪造合规报告 | `geo-icd/v2` CRS 守卫 + `elicitation` 挂起提问 + 强制 `missing_evidence` |
| **UCA-5** | **基于过时状态提供**：MFC 模态弹窗出现后仍用旧 `ui_tree_revision` 点击 | 误点覆盖/取消，或死循环卡死 | 单次消费 `ui_tree_revision` + `CBT/WM_INITDIALOG` 模态即时上报 |
| **UCA-6** | **过早释放脏池槽**：上个崩溃任务的脏进程未退清即分配给下一任务 | 跨任务内存状态串扰、图层/全局变量残留 | TLA+ `dirtyEpochs` 隔离；脏槽必须 `WaitForSingleObject` 退清并重新生成洁净进程 |

#### 3. 约束理论（TOC）与排队论 Little 定律（$L = \lambda W$）吞吐优化
- **识别瓶颈**：全链路实测表明，重型 CAD Agent 的吞吐瓶颈 $W$ 集中在：**① 冷启动（~1.5–4 s/次）与闪退重开**；**② 多轮 LLM 往返序列化延迟**；**③ 大全图（如百万级块体）反复进出 Context**。
- **五步优化落地**：
  1. **预热池削峰**：维持 $N=2$ 洁净预热私有实例，单次业务调度延迟从秒级降至百毫秒内；
  2. **PTC + DAG 批处理合并**：一次 `MinePlan IR` 执行 20 步建模，减少 90% LLM 推理往返；
  3. **CacheKey 增量重算**：修改单条矿脉边界只重算受影响矿段与下游节点；
  4. **Digital Twin Diff**：只回传变更摘要而非全量树与百万行块体明码。

#### 4. FMEA（失效模式与效应分析）定量风险矩阵
以 $RPN = \text{严重度}(S, 1\text{--}10) \times \text{发生率}(O, 1\text{--}10) \times \text{探测度}(D, 1\text{--}10)$ 排序优先攻坚：

| 潜在失效模式 | $S$ | $O$ | $D$ | 原始 RPN | 工程控制措施 | 残余 RPN 降幅 |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: |
| 三角网自交引发 `Module_4`/`M6` 进程崩溃 | 9 | 8 | 7 | **504** | L0 `trimesh` 水密/自交防火墙前置拦截 + 隔离进程槽重启 | $\rightarrow 36$ (**−93%**) |
| 100+ 工具暴露导致 LLM 选错工具/参数幻觉 | 8 | 8 | 6 | **384** | 22 工具极简表面 + FTS5 精确召回 + `outputSchema` 校验 | $\rightarrow 32$ (**−92%**) |
| BCG 自绘属性框/Ribbon 对 UIA 不可见 | 7 | 8 | 6 | **336** | L1 `MineApi` 直调优先 + MSAA `IAccessible` 回退 | $\rightarrow 42$ (**−88%**) |
| 40M 假东距或 DXF 毫米/米单位静默错位 | 10 | 5 | 7 | **350** | `geo-icd/v2` CRS 侧车哈希校验 + 边界盒物理量级审计 | $\rightarrow 30$ (**−91%**) |
| 不可见私有桌面导致 3D 截图黑屏 | 6 | 7 | 6 | **252** | 放弃跨桌面 DWM 截图，改用进程内 `GetActiveHView` / `ImageToFile` | $\rightarrow 24$ (**−90%**) |

#### 5. 质量标准体系（ISO/IEC 25010 / 25059 × INCOSE V-Model × GMP IQ/OQ/PQ × ALCOA++）
- **DO-178C 独立验证原则**：所有写入动作必须经**独立于写入者的新进程重开文件或独立开源内核（L0）**交叉核验后才允许提交（杜绝“自己写自己验”的共因失效）。
- **GMP CSV 三段确认 + ALCOA++**：内置 `dmine_doctor.py` 输出带 SHA-256 链的 IQ（安装确认）、OQ（120 题 `3DMineBench` 运行确认）、PQ（矿业专家盲审比对性能确认）。

---

### 2.3 跨领域工业实践借鉴
1. **芯片 EDA（OpenROAD + KiCad MCP + Cadence SKILL）**：
   - 将三维地质与采矿建模定义为“编译 + **地质 DRC**（悬空线/非流形/自交/投影）+ **地质 LVS**（块体报告总金属量与原始组合样对比、通风网基尔霍夫风量平衡）+ **语义 Diff**（屏蔽视角微调等噪声，只展示矿体体积、品位与边界变化）”。
2. **现代开源 CLI Harness（`HKUDS/CLI-Anything` 范式）**：
   - 7 阶段标准化包装（Analyze $\rightarrow$ Design $\rightarrow$ Implement $\rightarrow$ Plan Tests $\rightarrow$ Write Tests $\rightarrow$ Document $\rightarrow$ Publish）+ 全局 `--json` 确定性结构输出 + 有状态 REPL 会话管理 + 标准 `SKILL.md` 即插即用。
3. **现代编译器（LLVM/MLIR 分层降低）**：
   - 高层矿业任务（`MinePlan IR`）经过统一前端类型与地理护栏校验后，由 Lowering Pass 自动下沉为最合适的执行方言（`L0` 无头 / `L1` C++ Bridge / `L2` `mine.pyd` / `L3` 私有桌面 UI）。

---

## 第 3 章 3DMine Agent 总体架构蓝图

### 3.1 总体架构图（六层防御 × 四级穿透 × 极简表面）

```mermaid
flowchart TB
    subgraph Clients["接入层 (MCP 2026-07-28 / CLI-Anything / SDK)"]
        MCP["MCP Server: stdio(fd-1隔离) & Streamable HTTP(同源校验)"]
        CLI["dmine-cli --json & Stateful REPL"]
        SDK["Python 3.12+ SDK: MineClient / Workspace / MinePlan"]
    end

    subgraph Surface["极简认知表面 (Cognitive Load Optimized)"]
        S_MODE["compact(15) / hybrid(22, <22,000 B) / code_mode"]
        FTS["本地 SQLite FTS5 · 753 实时 + 27 注释 + 37 组别名绑定 + 96 mine.pyd 类 + 231 篇 CHM 正文"]
    end

    subgraph Kernel["控制与形式化内核 (Control Plane)"]
        CAMEL["CaMeL 编译器 + CapabilityHandle"]
        IR["MinePlan IR DAG 引擎 (Ordered CacheKey + Saga补偿)"]
        ARIES["ARIES WAL 操作账本 + TLA+ Generation CAS 发布栅栏"]
        TWIN["Session Digital Twin (状态Diff) + OTel 6-Span + 熔断器"]
    end

    subgraph Gate["独立验证与领域防火墙 (Independent Verification)"]
        GEO["几何防火墙: 2-Manifold 水密 / 自交 / 法向修复"]
        DRC["地学 DRC/LVS: SPE-84246 / QKNA / MR1-MR6 / 300-DPI 视觉差分"]
        CRS["大地测量守卫: CGCS2000 假东距 / DXF $INSUNITS / gb18030"]
    end

    subgraph Engines["四级隔离执行后端 (Zero-Hijack Execution Pool)"]
        L0["Tier L0: 无头开源引擎 (.mdb ODBC / .blk 解析 / trimesh / PyVista / SciPy)"]
        L1["Tier L1: C++ In-Process Bridge (Module_99_AgentBridge.dll + Named Pipe + MineApi)"]
        L2["Tier L2: 受保护 Py2.7 沙盒 (隔离注入 python27.dll + mine.pyd 80+ 类)"]
        L3["Tier L3: 同桌面 UIA+MSAA 探针 + 模态拦截 + 进程内视图渲染"]
    end

    subgraph Bus["统一跨软件数字线程 (geo-icd/v2)"]
        XFER["3DMine <-> Surpac <-> MapGIS <-> ArcGIS Pro <-> CorelDRAW/WPS"]
    end

    Clients --> Surface --> Kernel
    Kernel --> Gate
    Kernel --> Engines
    Gate --> Engines
    Kernel --> Bus
```

### 3.2 四级穿透通道的精密分工与协同

| 通道 | 核心原理（实测支撑） | 为什么必须这样设计 | 涵盖核心功能 |
| :--- | :--- | :--- | :--- |
| **Tier L0**<br/>无头开放引擎 | 纯 Python 3.12+（Access ODBC、trimesh、PyVista、SciPy、PROJ、Shapely），**零 3DMine 进程开销** | 避开软件启动成本与闪退风险；做独立于 3DMine 算子的数学与拓扑核验（DO-178C 独立性） | `.mdb` 钻孔清洗与 SPE-84246 测斜、网格水密自交防火墙、`.blk` 头与明码分析、变差函数与 QKNA、CGCS2000 转换 |
| **Tier L1**<br/>C++ 进程内桥接 | VC10 ABI 兼容的 `Module_99_AgentBridge.dll`，经隔离 `app_module.txt` 加载；本地 ACL Named Pipe + `PostMessage` 主线程执行 | 彻底解决 **3DMine 无 COM 且大部分高级菜单无脚本 API** 的痛点；能直接调用 `MineApi::AppClient::BlockReportInsideSolid`、`GetActiveDbDatabase`、`GetActiveHView` 与 `RunCommand`；内置模态 `WM_INITDIALOG` Hook | 对 753 条实时命令逐项验证调度覆盖、`AppServerM11` 跨格式读写、进程内无黑屏视口截图与 PDF 出图 |
| **Tier L2**<br/>受保护 Py2.7 沙盒 | 隔离启动器通过进程局部环境注入合法 `python27.dll` 并加载 `Module_40_Python.dll`；Py3 控制面生成静态参数化代码片段交 Py2 执行并有崩溃看门狗 | 激活原生 `mine.pyd` 80+ 类与 `mine_enum.py`，同时把循环/容错/类型校验留在 Py3，消除 `mine.pyd` 传参错即闪退的黑盒隐患 | `GeLinkTriangle` 连三角网、`GeProfile2DBoundary` 剖面边界、`pyDb3DPolyline`/`pyDbFace` 批量建模、`pyDrillHoleDatabase`、`pyBlockModel`、`pyPaperLayout` |
| **Tier L3**<br/>同桌面 UIA+MSAA 兜底 | 私有桌面 `CreateDesktopW` 预热池 + **运行于同一私有桌面的独立探针进程**（UIA + MSAA `IAccessible` 混合遍历 BCGControlBar） | 解决 `BCGCBPRO` 虚拟控件 UIA 盲区，并绕过跨桌面 COM Marshaling 死锁与不可见桌面截图黑屏 | 复杂多参数 MFC 弹窗收口：`Module_14_Opt`（境界优化）、`Module_16`（地下排产）、`Module_9_Vent`（通风解算）、`Module_10`（扇形炮孔） |

### 3.3 全 753 项功能全覆盖路由表（12 大专业场景，无遗漏）

1. **钻孔库与地质编录 (`M5Core` 47 + `M5Ext` 20)**：L0 `.mdb` 体检 $\rightarrow$ L2 `pyDrillHoleDatabase` 建孔迹/柱状图 $\rightarrow$ L1 特高品位截断/组合样/传统块段对比。
2. **2D/3D CAD 与编辑 (`M1` 92 + `M2` 37 + `M34_Xie` 3)**：L2 `pyDb3DPolyline`/`pyDbPoint` + L1 34 别名指令；自动环向与共面节点冗余清理。
3. **DTM 表面与工程土方 (`M3` 29 + `M32_Lu` 点云)**：L0 点云/边界检查 $\rightarrow$ L1 `CreateDtm`/`DtmDtmReportVolume`/`CutFillBalance`，交叉比对三角网法与网格法体积。
4. **三维矿体实体与剖面 (`M4` 56 + `M17` 18 + `M25` 15)**：L0 线串对齐与拓扑防火墙 $\rightarrow$ L2 `GeLinkTriangle` $\rightarrow$ L1 布尔运算与剖面切割 $\rightarrow$ L0 重开复核 2-Manifold。
5. **块体模型、克里金与储量估算 (`M6` 62 + `M19` 9 + `M21` 3 + `M33` 8)**：L0 变差函数/QKNA $\rightarrow$ L1 `BlockModelNew`/`AppClient::BlockReportInsideSolid` + L3 估值向导 $\rightarrow$ L0 块体体积守恒与 `GB/T 17766-2020` 分级审计。
6. **露天采矿设计、坡道与境界优化 (`M8` 23 + `M24` 12 + `M14` 5)**：L1 `AcDbOpenPitCut*` 扩展台阶与坡道 + L3 `PitOptimise`/`LongScheduler` 参数窗 + L0 帮坡角/平台宽度校核。
7. **地下井巷开拓、采场与排产 (`M7` 18 + `M23` 17 + `M16` 6)**：L1 中线/腰线/三心拱断面生成与交岔口设计 + L3 `UgSchedular` 甘特图与排产。
8. **露天与地下中深孔爆破 (`M10` 2 + `M10Ext` 27 + `M18` 18 + `M22`)**：L1 扇形炮孔/装药结构生成 + L0 抵抗线与穿边界碰撞物理审计。
9. **矿山测量 (`M27` 12 + `M33` 全站仪)**：L1 导线步距/全站仪数据导入、平差与采掘工程验收图。
10. **矿井三维通风网络解算 (`M9` 15 + `Micro` 2)**：L1 巷道拓扑打断与风网检查 + L3 `FanManage` 风机选型与 `VentSimulate` 迭代 + L0 $\sum Q = 0$ 守恒核验。
11. **地质断面成图、渲染与打印机布局 (`M0` 116 + `M30_Sun` 10 + `M37` + `M38` 6)**：L1 `SetViewportByAngle` + `ImageToFile`/`PrintPdf` + `pyPaperLayout`，输出图框比例尺图例并跑 300-DPI 视觉 QA。
12. **全格式交换与多软件协同 (`M11` 23 + `AppModuleMapgis` 11)**：通过 `geo-icd/v2` 无缝双向对接 CAD DWG/DXF、Surpac `.str/.dtm/.mdl`、MapGIS `.wt/.wl/.wp/.mpj`、ArcGIS `.shp`、Micromine、Datamine、FLAC3D、Surfer。

### 3.4 仓库标准化工程树规划（`3dmine-agent/`）

```text
3dmine-agent/
├── docs/
│   ├── adr/                              # ADR-001 ~ ADR-010 架构决策记录
│   ├── formal/                           # dmine_full_protocol.tla & .cfg (TLC 2.19)
│   ├── GEO_ICD_V2.md                     # 9-Facet 跨软件交换契约与消费回执
│   ├── REACHABILITY_LEDGER.md            # 753 条命令逐条可达性、通道与限制台账
│   └── DMINE_BENCH_V1.md                 # 120 题三轨评测规范与 Wilson 95% CI 口径
├── native/
│   ├── Module_99_AgentBridge/            # VC10 ABI C++ In-Process Add-in + Named Pipe
│   └── DmineUiaProbe/                    # .NET/C++ 同桌面 UIA + MSAA 混合控件探针
├── src/dmine_agent/
│   ├── mcp_server.py                     # MCP 2026-07-28 (stdio fd-1守卫 + Streamable HTTP)
│   ├── cli.py                            # CLI-Anything 风格 dmine-cli (--json & REPL)
│   ├── sdk.py                            # Python 3.12+ 面向对象 SDK (MineClient/Workspace)
│   ├── surfaces.py                       # compact(15) / hybrid(22) / code_mode 工具面
│   ├── catalog_fts.py                    # 780 条命令记录、37 组别名绑定、96 个 native 类和 231 篇 CHM 正文
│   ├── camel_ir.py                       # CaMeL 能力令牌 + MinePlan IR DAG 编译器
│   ├── ledger.py                         # ARIES WAL + Generation CAS + 进程池调度
│   ├── shadow_launcher.py                # Wave 1 隔离工作区物理只读副本，规避 NTFS Junction 透明写穿风险
│   ├── digital_twin.py                   # 增量观测 Diff + 模态对话框状态机
│   ├── observability.py                  # OpenTelemetry 6-Span + 半开熔断器
│   ├── headless/                         # Tier L0: mdb_drillhole / mesh_firewall / blk / geostat / crs
│   ├── executors/                        # Tier L1 Pipe Client / L2 Py2.7 Sandbox / L3 Private UI
│   ├── qa/                               # 地质 DRC/LVS + MR1-MR6 蜕变套件 + 300-DPI 视觉差分
│   └── interchange/                      # geo-icd/v2 双向适配器 (Surpac/MapGIS/ArcGIS/Corel/WPS)
├── benchmarks/
│   ├── run_dmine_bench.py                # 3DMineBench v1.0 自动化评测运行器
│   └── suites/                           # 协议(30) + 矿业工程(60) + 对抗恢复(30)
├── packaging/
│   ├── skill/SKILL.md                    # 标准 Agent Skill 定义
│   ├── mcpb/manifest.json                # 一键 .mcpb 桌面扩展清单
│   └── generate_sbom.py                  # SPDX 2.3 SBOM 自动生成器
├── scripts/
│   ├── dmine_doctor.py                   # GMP IQ/OQ/PQ 诊断与指纹基线校验
│   ├── build_catalog_fts.py              # 从安装目录 CUI/CHM 提取构建知识库
│   └── Doctor.cmd / Install.cmd          # 零门槛一键部署与自检入口
└── tests/                                # 单元测试 / 故障注入混沌测试 / 跨软件回归
```

---

## 第 4 章 核心机制落地细节与 `MinePlan IR` 契约示例

### 4.1 强类型 `MinePlan IR` + `CaMeL` 能力安全示例

外部文件与用户输入被隔离为只读 Data Plane，LLM 必须生成如下声明式 `MinePlan IR`（编译通过并绑定 `CapabilityHandle` 后方可执行）：

```json
{
  "schema": "3dmine-plan/v2",
  "operation_id": "op-20261128-iron-est-01",
  "expected_generation": 3,
  "capability_token": "<server-issued-opaque-handle>",
  "spatial_reference": {
    "horizontal_crs_epsg": 4549,
    "axis_order": "E_N_Z_UP",
    "xy_unit": "metre",
    "z_unit": "metre"
  },
  "nodes": [
    {
      "id": "audit_holes",
      "op": "drillhole.mdb_audit@1",
      "route": "L0_HEADLESS",
      "inputs": { "mdb_ref": "work://copy/00_数据库.mdb" },
      "checks": { "min_curvature": true, "forbid_overlap": true, "sentinel": -99 }
    },
    {
      "id": "mesh_gate",
      "op": "solid.firewall_check@1",
      "route": "L0_HEADLESS",
      "depends_on": ["audit_holes"],
      "inputs": { "solid_ref": "work://copy/07_矿体.3dm" },
      "checks": { "require_2_manifold": true, "forbid_self_intersection": true, "auto_fix_winding": true }
    },
    {
      "id": "bm_report",
      "op": "block.report_inside_solid@1",
      "route": "L1_NATIVE_API",
      "depends_on": ["mesh_gate"],
      "inputs": {
        "block_model": "work://copy/02_块体模型.blk",
        "solid": "@mesh_gate.clean_solid",
        "grade_field": "Fe",
        "density_field": "SG",
        "top_cut": 65.0
      }
    },
    {
      "id": "cross_verify",
      "op": "geostat.independent_reconcile@1",
      "route": "L0_HEADLESS",
      "depends_on": ["bm_report"],
      "checks": { "max_volume_rel_diff": 0.005, "max_metal_rel_diff": 0.01 }
    }
  ]
}
```

### 4.2 原生 C++ Bridge (`Module_99_AgentBridge.dll`) 线程安全调度机制
- **初始化**：实现 3DMine MFC Extension `AFX_EXTENSION_MODULE` 标准出口，在隔离 `app_module.txt` 末尾加载；初始化仅限本地当前用户 SID 可访问的 Named Pipe (`\\.\pipe\dmine_bridge_<pid>`) 与只读环境检查。
- **跨线程命令投递**：Pipe Worker 线程不直接调用任何 `AcDatabase` / `MineHoops` 方法，而是序列化请求结构体后向 `AppClient::GetMainFrameHandle()` 发送 `WM_APP_AGENT_RPC` 自定义消息并阻塞等待完成事件（带可取消超时）。
- **模态异常脱敏**：安装线程局部 `WH_CBT` 钩子；当任意 `RunCommand("AppServerM*::*")` 触发 `HCBT_CREATEWND` 且窗体类为 `#32770`（模态对话框）时，立即捕捉 `HWND` 与窗口标题回报给控制面，控制面即时把该窗口转交 `Tier L3` 同桌面探针接管处理。

---

## 第 5 章 分阶段实施计划书（DAG 依赖、里程碑与硬门禁）

```mermaid
flowchart LR
    P0["Phase 0: TLA+ 形式化协议 + FTS5 知识引擎 + Shadow 隔离器"] --> P1["Phase 1: Tier L0 无头引擎 + 2-Manifold 防火墙 + MR1-MR6"]
    P0 --> P2["Phase 2: Tier L1 C++ Bridge + Tier L2 Py2.7 沙盒"]
    P1 --> P3["Phase 3: Tier L3 同桌面 UIA/MSAA + 753 命令全路由台账"]
    P2 --> P3
    P3 --> P4["Phase 4: CaMeL MinePlan IR + Digital Twin + geo-icd/v2 互通"]
    P4 --> P5["Phase 5: 3DMineBench v1.0 (120题) + IQ/OQ/PQ + .mcpb/SBOM 发布"]
```

### 各阶段可执行交付与硬验收标准

| 阶段 | 核心交付物（Owns） | 依赖 | 决定性硬验收门禁（Fail-Closed Gate） |
| :--- | :--- | :---: | :--- |
| **Phase 0**<br/>形式化与知识底座 | • `dmine_full_protocol.tla` / `.cfg`<br/>• `catalog_fts.py`（753 实时 + 27 注释 = 780 条命令、37 组别名绑定和 CHM 索引）<br/>• `shadow_launcher.py` + `ledger.py`<br/>• `mcp_server.py`（22 工具 `hybrid`） | — | ① TLC 2.19 状态全穷举 `0` 错误<br/>② `dmine_discover` 实测 Top-5 命中率 $\ge 98\%$，`tools/list` 严格低于 22,000 字节<br/>③ `E:\3DMine` 原安装目录 SHA-256 **零变动** |
| **Phase 1**<br/>L0 无头防火墙 | • `mdb_drillhole.py` / `blk_parser.py`<br/>• `mesh_firewall.py` (2-Manifold/自交)<br/>• `geostat_cross.py` / `crs_guard.py`<br/>• `metamorphic_suite.py` (MR1–MR6) | P0 | ① `E:\3DMine\demo\金属矿山示例` 副本通过全套只读审计；<br/>② 自交网/破洞/40M 假东距/缺体重 4 类负例 **100% 拦截**；<br/>③ MR1–MR6 六项蜕变关系回归全绿。 |
| **Phase 2**<br/>L1/L2 原生穿透 | • `Module_99_AgentBridge.dll` (VC10)<br/>• `native_pipe_client.py`<br/>• `py27_sandbox.py` (隔离 `python27.dll`) | P0, P1 | ① A $\rightarrow$ B $\rightarrow$ A 进程池压测 `0` 状态泄漏；<br/>② 故障注入（超断连/强杀）后按 `operation_id` 对账不双写；<br/>③ `BlockReportInsideSolid` 与 L0 计算体积残差 $\le 0.5\%$；独立新进程重开验证通过。 |
| **Phase 3**<br/>L3 混合 UI 与全命令覆盖 | • `DmineUiaProbe.exe` (UIA + MSAA)<br/>• `private_desktop.py` + 模态拦截<br/>• `REACHABILITY_LEDGER.md` (753 项) | P2 | ① 模态弹出后用旧 `ui_tree_revision` 发起输入 100% 拒绝；<br/>② 露天优化、地下排产、通风解算（$\sum Q = 0$）、中深孔爆破各跑通至少 1 条端到端真实样本并重开读回。 |
| **Phase 4**<br/>IR 编译与五软件互联 | • `camel_ir.py` (DAG + `elicitation`)<br/>• `digital_twin.py` + `visual_diff.py`<br/>• `geo-icd/v2` 跨软件交换套件 | P1, P3 | ① 外部文本恶意指令注入 100% 在 CaMeL 编译期拒绝；<br/>② `3DMine <-> Surpac / MapGIS / ArcGIS / CorelDRAW` 往返坐标零漂移且保留 9-Facet 属性矩阵。 |
| **Phase 5**<br/>评测、资质与开源发布 | • `3DMineBench v1.0` (30+60+30=120 题)<br/>• `dmine_doctor.py` (IQ/OQ/PQ)<br/>• `sbom.spdx.json` / `.mcpb` / `Doctor.cmd` | P4 | ① `3DMineBench` 全 120 题实机运行与 Wilson 95% CI 达标；<br/>② `stdio`(fd-1 隔离) & `Streamable HTTP`(同源校验) 通过；<br/>③ SPDX `0` 未解析许可。 |

---

## 第 6 章 核心风险 FMEA 与回滚约束

1. **VC10 ABI 兼容性与编译环境缺失**：若目标机缺少 MSVC v100 工具集，首选随仓库发布预编译并经哈希锁定的 `Module_99_AgentBridge.dll`；极端不兼容时 1 秒自动降级到 `Tier L0 + L2 + L3` 运行模式（只影响性能，不破坏功能完整性）。
2. **版本升级漂移（2017.5 $\rightarrow$ 3DMine Plus H 版/订阅版）**：严格实行基线指纹门禁，`dmine_doctor.py` 检测目标安装与基线 SHA-256 差异后，未认证新版本自动把 `Tier L1/L2` 切入 `COMPATIBILITY_DIFF_REQUIRED` 保护态，由 `L0 + L3` 安全承接，直到新版本通过 `3DMineBench` 回归认证。
3. **隔离与回滚**。Wave 1 将原安装二进制复制到隔离工作区并设为只读，规避 NTFS Junction 透明写穿风险。用户资料按 SHA-256 进入工作区 CAS。发布通过 `Generation` 原子指针推进，恢复时根据经核验的指针和操作回执收敛。
