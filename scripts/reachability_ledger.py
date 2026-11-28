"""Build or check the Wave 2 reachability ledger against local evidence."""

import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))

from dmine_agent.baseline import BASELINE, INSTALL, load_baseline, sha256
from dmine_agent.catalog_fts import Catalog, cui_rows
from dmine_agent.command_registry import NON_BLAST_COMMANDS, RESTRICTED, restricted_command
from dmine_agent.executors.py27_sandbox import Py27Sandbox

CATALOG = PROJECT / ".wave1/catalog.sqlite"
OUTPUTS = (PROJECT / "data/reachability-ledger.json", PROJECT / "docs/REACHABILITY_LEDGER.md")
STATIC = "STATICALLY_MAPPED"
LIVE = "VERIFIED_LIVE"
HUMAN = "REQUIRES_HUMAN_OR_LICENSE"
INTERACTIVE = "INTERACTIVE_ONLY"
TOPIC_EVIDENCE = PROJECT / ".wave2/topic-evidence.json"

L0_EQUIVALENTS = {
    "AppServerM0::AquireVolume": "mesh.volume@1 computes the volume of an input closed, oriented mesh",
}
L1_COMMANDS = {
    "AppServerM0::ZoomBack": "RunCommand on the private desktop bridge",
}
HUMAN_COMMANDS = {
    "AppServerM14::PitOptimise",
    "AppServerM16::BranchSchedularSetup",
    "AppServerM16::SchedularSetup",
    "AppServerM9::CreateVentBranch",
    "AppServerM9::VentSimulate",
    "AppServerM10Ext::CreateBlastLayout",
    "AppServerM10Ext::CreateRingBlastCell",
    "AppServerM10Ext::CutBlastCellSolid",
}
EXPECTED = {"command": 753, "xml_comment": 27, "namespace": 35, "alias": 37, "alias_names": 34,
            "catalog_class": 96, "runtime_class": 98, "enum": 59}


def command_row(key, kind, title, body, source, observed):
    detail = observed.get(key)
    if kind == "xml_comment":
        route, status, basis = "COMMENT_ONLY", STATIC, "CUI XML comment"
    elif restricted_command(key, body.splitlines()):
        route, status, basis = "DISCOVERY_ONLY", RESTRICTED, (
            "Excluded from native command execution by default; the licensed-engineer sign-off draft "
            "gate (native.blasting_cad@1 with draft_for_human_signoff=True) may dispatch it on the "
            "private desktop, and the default call still returns POLICY_RESTRICTED_DISCOVERY_ONLY")
    elif detail is not None:
        route, status, basis = "L1", detail["status"], detail["basis"]
    elif key in L1_COMMANDS:
        route, status, basis = "L1", STATIC, L1_COMMANDS[key]
    elif key in NON_BLAST_COMMANDS:
        route, status, basis = "L1", STATIC, "Non-blasting geometry, production planning or grade data"
    elif key in L0_EQUIVALENTS:
        route, status, basis = "L0", STATIC, L0_EQUIVALENTS[key]
    elif key in HUMAN_COMMANDS or not body:
        route, status, basis = "INTERACTIVE_OR_HUMAN", HUMAN, "Vendor input or feature prerequisites require review"
    else:
        route, status, basis = "L3", STATIC, "CUI control annotation"
    row = {"key": key, "kind": kind, "route": route, "status": status, "basis": basis,
           "labels": body.splitlines(), "sources": source.splitlines()}
    if status == RESTRICTED:
        row["draft_gate"] = "SIGNOFF_DRAFT_GATED"
        row["gate_basis"] = ("Executable only under the licensed-engineer sign-off draft gate: "
                             "native.blasting_cad@1 with draft_for_human_signoff=True; "
                             "default calls keep returning POLICY_RESTRICTED_DISCOVERY_ONLY")
    if detail is not None and status != RESTRICTED:
        row["live_evidence"] = detail["evidence"]
    return row


def load_topics():
    if TOPIC_EVIDENCE.is_file():
        topics = json.loads(TOPIC_EVIDENCE.read_bytes())
    elif OUTPUTS[0].is_file():
        topics = json.loads(OUTPUTS[0].read_bytes()).get("topic_evidence")
    else:
        topics = None
    if topics is None:
        return None
    if topics["schema"] != "dmine-wave2-topics/v1":
        raise ValueError("unsupported topic evidence")
    baseline = load_baseline()
    if any(baseline[entry["source"]][2] != entry["sha256"] for entry in topics["fixtures"].values()):
        raise ValueError("topic evidence does not match the frozen input hashes")
    ventilation = topics["ventilation"]
    solved = ventilation["native_output"]
    if (ventilation["solver_input"]["nonzero_flow_branches"] or not solved["nonzero_flow_branches"]
            or solved["max_internal_residual_m3_s"] > .002 or abs(solved["net_boundary_flow_m3_s"]) > .002
            or solved["unmarked_terminal_nodes"]):
        raise ValueError("topic evidence does not establish a fresh, balanced vent result")
    return topics


def observed_commands(topics, wave4=None):
    if topics is None:
        return {}
    result = {}
    for key, topic in (("AppServerM14::PitOptimise", "pit"),
                       ("AppServerM16::SchedularSetup", "underground"),
                       ("AppServerM6::BlockReportSortBySolid", "block_report")):
        dialog = topics[topic]["command"]
        if dialog["status"] != INTERACTIVE or dialog["bridge_status"] != "MODAL_INTERCEPTED":
            raise ValueError(f"topic evidence is missing an observed modal: {key}")
        result[key] = {"status": INTERACTIVE, "basis": "Native command reached a parameter dialog",
                       "evidence": dialog}
    result["AppServerM9::VentSimulate"] = {
        "status": LIVE, "basis": "Native solver recomputed the cleared flow fields, then saved and reopened its output",
        "evidence": topics["ventilation"]["command"],
    }
    if wave4:
        for key, name, verification in (
            ("AppServerM16::SchedularSetup", "schedule", "Date set and confirmed on the private desktop"),
            ("AppServerM16::UgSchedularReport", "schedule", "Dated native reports, exported branches, and independent readback"),
            ("AppServerM14::PitOptimise", "pit", "Native solve, exported mesh, and independent terrain reconciliation"),
        ):
            item = wave4.get(name)
            if item:
                result[key] = {"status": LIVE, "basis": verification, "evidence": item}
    return result


def build(shadow, topics, wave4=None):
    sandbox = Py27Sandbox(shadow)
    runtime = sandbox.probe()
    runtime_classes, runtime_enums = set(runtime["classes"]), set(runtime["enums"])
    point = sandbox.point3d(1, -2, 3)["xyz"]
    with closing(Catalog(CATALOG)._connect()) as db:
        rows = [tuple(row) for row in db.execute(
            "SELECT key, kind, title, body, source FROM docs WHERE kind != 'help' ORDER BY id")]
    source_rows = list(cui_rows(INSTALL))
    catalog_rows = [row for row in rows if row[1] in {"command", "xml_comment", "alias"}]
    if source_rows != catalog_rows:
        raise ValueError("live CUI source rows differ from the frozen catalog")
    observed = observed_commands(topics, wave4)
    command_rows = [command_row(*row, observed) for row in source_rows if row[1] != "alias"]
    commands = {row["key"]: row for row in command_rows}
    aliases = []
    for key, kind, alias, body, source in source_rows:
        if kind == "alias":
            command = body.splitlines()[0]
            status = RESTRICTED if commands[command]["status"] == RESTRICTED else STATIC
            aliases.append({"key": key, "alias": alias, "command": command, "profiles": source.splitlines(),
                            "status": status, "route": commands[command]["route"]})
    catalog_classes = {key for key, kind, *_ in rows if kind == "pyd_class"}
    catalog_enums = {key for key, kind, *_ in rows if kind == "python_enum"}
    if not catalog_classes <= runtime_classes or catalog_enums != runtime_enums:
        raise ValueError("Py2.7 runtime names differ from catalog evidence")
    counts = dict(Counter(row["kind"] for row in command_rows))
    counts.update(namespace=len({row["key"].split("::")[0] for row in command_rows if row["kind"] == "command"}),
                  alias=len(aliases), alias_names=len({row["alias"] for row in aliases}),
                  catalog_class=len(catalog_classes), runtime_class=len(runtime_classes), enum=len(runtime_enums))
    if counts != EXPECTED:
        raise ValueError(f"reachability coverage differs from the Wave 2 contract: {counts}")
    classes = [{"key": name, "route": "L2", "status": LIVE, "catalog": name in catalog_classes,
                "basis": "Point3d constructor and XYZ readback" if name == "Point3d" else "Class exposed by mine.pyd"}
               for name in sorted(runtime_classes)]
    enums = [{"key": name, "route": "L2", "status": LIVE, "basis": "Enum exposed by mine_enum"}
             for name in sorted(runtime_enums)]
    data = {"schema": "3dmine-reachability/v1", "counts": counts, "python": runtime["python"],
            "point3d_readback": point, "commands": command_rows, "aliases": aliases,
            "classes": classes, "enums": enums}
    if topics is not None:
        data["topic_evidence"] = topics
    if wave4:
        data["wave4_evidence"] = wave4
    return data


def topic_markdown(topics):
    pit = topics["pit"]
    ug = topics["underground"]
    vent = topics["ventilation"]
    result = vent["native_output"]
    ring = topics["ring_host_geometry"]
    block = topics["block_report"]
    return [
        "## 专题实机验收",
        "",
        "| 专题 | 已验证的结果 | 命令状态 |",
        "| --- | --- | --- |",
        f"| 露天境界 | 独立进程重开 {pit['geometry']['surface_count']} 个既有嵌套坑曲面，三角网摘要一致。"
        "L0 从面片复算面积、高程及局部倾角。 | "
        f"`INTERACTIVE_ONLY`，返回 {pit['command']['bridge_return_code']}，窗口「{pit['command']['title']}」，"
        "看到坡度、参数导入和运行控件。 |",
        f"| 地下开拓与排产 | 独立进程重开 {ug['geometry']['surface_count']} 个开拓实体，"
        f"原生保存并重开 {ug['schedule']['branch_count']} 条排产分支，L0 长度合计 "
        f"{ug['schedule']['total_alignment_length_m']:,.3f} m。 | "
        f"`INTERACTIVE_ONLY`，返回 {ug['command']['bridge_return_code']}，窗口「{ug['command']['title']}」要求开始日期。 |",
        f"| 三维通风 | 清零派生输入的已存风量后实算，原生写出并重开 "
        f"{result['branch_count']} 条分支，{result['nonzero_flow_branches']} 条风量恢复非零。"
        f"{result['node_count']} 个节点以 2 mm 容差归并，最大内部残差 "
        f"{result['max_internal_residual_m3_s']:g} m³/s、边界净流量 {result['net_boundary_flow_m3_s']:g} m³/s。 | "
        "`VERIFIED_LIVE`，返回 0。 |",
        f"| 中深孔专题围岩几何 | 独立重开巷道样本 {ring['ring-tunnel']['surface_count']} 个曲面及"
        f"矿体样本 {ring['ring-orebody']['surface_count']} 个曲面，三角网摘要一致。 | 几何读取已验证。 |",
        f"| 块体体积 | 全模型 {block['full_model']['native_volume_m3']:,.0f} m³，"
        f"矿体约束内 {block['inside_solid']['native_volume_m3']:,.0f} m³。独立进程重开复报一致，"
        f"L0 按单元尺寸及数量复算，两个相对残差分别为 {block['full_model']['relative_residual']:g} 和 "
        f"{block['inside_solid']['relative_residual']:g}。 | "
        f"`INTERACTIVE_ONLY`，菜单返回 {block['command']['bridge_return_code']} 并打开「{block['command']['title']}」。"
        "体积由进程内 BlocksReport 输出。 |",
        "",
        "冻结通风样本按原坐标精确连接时，两个相距 1 mm 的端点分开，最大内部残差为 "
        f"{vent['exact_input']['max_internal_residual_m3_s']:g} m³/s。2 mm 是本次 L0 审计的连接容差。",
        "境界样本记录的是既有曲面，排产样本记录的是原生保存后重开的既有分支。块体 L0 核验覆盖"
        "选后单元的体积合计。中深孔部分覆盖普通巷道和矿体网格读回。",
        "部分地下和围岩网格在坐标量级约 10⁹ 时，厂商闭合体积与移到局部原点后的独立积分出现明显差异。"
        f"最大相对差异分别为地下 {ug['geometry']['max_closed_volume_relative_residual']:.2%}、"
        f"围岩巷道 {ring['ring-tunnel']['max_closed_volume_relative_residual']:.2%}、"
        f"围岩矿体 {ring['ring-orebody']['max_closed_volume_relative_residual']:.2%}。"
        "这三份专题证据的验收范围为几何重开，块体报告是另一项体积对账。",
        f"原生输出与 UIA 回执位于 `{topics['raw_directory']}`。原始样本和原生副本均位于 Git 忽略区。",
        "",
    ]


def markdown(data):
    route_counts = Counter(row["route"] for row in data["commands"])
    lines = [
        "# 3DMine 2017.5 命令可达性台账",
        "",
        "四套中文 CUI 共 753 条活动命令、35 个命名空间、27 条纯注释命令和 37 组别名绑定。",
        "独立 Python 2.7.18 进程读到 98 个类和 59 个枚举，其中 96 个类列入静态目录。",
        "完整标签和相对来源文件记录在 [JSON 台账](../data/reachability-ledger.json)。",
        "",
        "| 状态 | 证据范围 |",
        "| --- | --- |",
        "| `VERIFIED_LIVE` | 实机命令输出或 Python 类型的运行时发现。调用证据另见原生操作与对账。 |",
        "| `STATICALLY_MAPPED` | CUI、命令桥接入口、同类 L0 运算或 XML 注释的静态证据。 |",
        "| `REQUIRES_HUMAN_OR_LICENSE` | 需要核对业务输入、许可或交互前置条件。 |",
        "| `INTERACTIVE_ONLY` | 实机达到需要人确认参数的窗口。 |",
        "| `POLICY_RESTRICTED_DISCOVERY_ONLY` | 供检索和审计。原生命令桥拒绝执行。 |",
        "",
        "命令路由统计 · " + " · ".join(f"{route} {count}" for route, count in sorted(route_counts.items())),
        "",
    ]
    if "topic_evidence" in data:
        lines.extend(topic_markdown(data["topic_evidence"]))
    if "wave4_evidence" in data:
        lines.extend(["## Wave 4 原生操作与对账", "",
                      f"{route_counts['DISCOVERY_ONLY']} 条活动命令保留发现与审计身份。"
                      "Python 调度器与原生桥分别校验执行策略。", ""])
        wave4 = data["wave4_evidence"]
        lines += ["L2 的类型化向量、三维折线、三角形和长方体过程在独立 Py2.7 中执行并读回。"
                  "活动文档过程通过进程内 Python 读回实体及模型连接状态。"
                  "L3 在私有桌面实测一次性修订号、模态拒绝、日期写入、按钮点击及主动回读。", ""]
        if item := wave4.get("native_active_document"):
            lines += [f"活动文档读回 {item['entities']:,} 个实体、{item['paper_layouts']} 个图纸布局，"
                      f"块体已连接并返回 {len(item['block_model']['fields'])} 个字段。", ""]
        if item := wave4.get("reserves"):
            lines += [f"储量 ABI 在独立进程中复报一致。总体积 {item['volume_m3']:,.0f} m³，"
                      f"矿石 {item['ore_tonnes']:,.0f} t，TFe {item['grade_percent']:.6f}%，"
                      f"金属 {item['metal_tonnes']:,.3f} t。L0 体积、矿石量和金属量相对残差均为 0。", ""]
        if item := wave4.get("schedule"):
            lines += [f"排产确认开始日期 {item['confirmed_date']}。原生采掘计划命令完成，"
                      f"重开 {item['branch_count']} 条分支，L0 长度 {item['length_m']:,.3f} m。", ""]
            if item.get("dated_production_quantities_verified"):
                first, second = item["plans"]
                lines += [f"两份原生报表分别读回 {first['start_date']} 和 {second['start_date']}，"
                          f"工期均为 {first['duration_days']:,} 天，总掘进体积 {first['native_volume_m3']:,.2f} m³。"
                          f"按均一断面分支分摊，首月进尺分别为 {first['first_month']['length_m']:g} m "
                          f"与 {second['first_month']['length_m']:g} m。", ""]
        if item := wave4.get("ventilation"):
            lines += [f"清零的 {item['branch_count']} 条通风分支重新求解并在独立进程读回，"
                      f"边界净流量 {item['net_boundary_flow_m3_s']:g} m³/s。", ""]
        if item := wave4.get("geometry"):
            lines += [f"几何重开核对 {item['tunnel_surfaces']} 个巷道曲面、{item['orebody_surfaces']} 个矿体曲面"
                      f"及 {item['existing_lines']} 条既有折线。", ""]
        if item := wave4.get("pit"):
            lines += [f"影分身导入路径重写后的参数，原生求解产生 {item['report']}。"
                      f"优化模型验收状态为 {item['model_status']}。", ""]
            if geometry := item.get("optimum_geometry"):
                lines += [f"新建 `{item['model']}` 独立重开后，{item['surface_count']} 个曲面指纹一致。"
                          f"最优曲面坑底 {geometry['elevation_m'][0]:.0f} m，最大面片倾角 "
                          f"{geometry['max_face_inclination_deg']:.2f}°，表面积 {geometry['area_m2']:,.2f} m²。"
                          f"L0 地表净挖方与原生报告的相对差为 {geometry['report_volume_relative_difference']:.4%}。", ""]
    gated = [row for row in data["commands"] if row.get("draft_gate") == "SIGNOFF_DRAFT_GATED"]
    if gated:
        lines.extend([
            "## 人工签发草稿门控（爆破 CAD）",
            "",
            f"{len(gated)} 条爆破设计命令保持默认 `POLICY_RESTRICTED_DISCOVERY_ONLY` 拦截；仅在显式声明"
            " `native.blasting_cad@1` 能力并传入 `draft_for_human_signoff=True` 时才可在私有桌面派发生成"
            " CAD 草稿。每条授权回执强制携带 `DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF` 签发印章"
            "（GB 6722 / 注册爆破工程师审阅要求），`auto_field_execution_authorized` 恒为 `false`，"
            "AI 职责限定为 CAD 草绘与参数计算，禁止自动下发至现场。",
            "",
            "| 命令 | 默认拦截 | 签发草稿门控 |",
            "| --- | --- | --- |",
        ])
        lines.extend(f"| `{row['key']}` | `{row['status']}` | {row['draft_gate']} |" for row in gated)
        lines.append("")
    lines.extend([
        "## 命令",
        "",
        "| 命令 | 路由 | 状态 |",
        "| --- | --- | --- |",
    ])
    lines.extend(f"| `{row['key']}` | {row['route']} | {row['status']} |" for row in data["commands"])
    lines += ["", "## 别名", "", "| 别名 | 目标命令 | 来源界面 | 状态 |", "| --- | --- | --- | --- |"]
    lines.extend(f"| `{row['alias']}` | `{row['command']}` | {'、'.join(row['profiles'])} | {row['status']} |"
                 for row in data["aliases"])
    lines += ["", "## Python 类", "", "| 类 | 静态目录 | 状态 |", "| --- | --- | --- |"]
    lines.extend(f"| `{row['key']}` | {'有' if row['catalog'] else '仅运行时'} | {row['status']} |"
                 for row in data["classes"])
    lines += ["", "## Python 枚举", "", "| 枚举 | 状态 |", "| --- | --- |"]
    lines.extend(f"| `{row['key']}` | {row['status']} |" for row in data["enums"])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mirror = PROJECT / ".shadow-runtime" / ("2017.5-" + sha256(BASELINE)[:16])
    parser.add_argument("--shadow", type=Path, default=mirror, help="prepared runtime for the live Python probe")
    parser.add_argument("--check", action="store_true", help="compare output to CUI and runtime without writing")
    parser.add_argument("--wave4-evidence", type=Path, help="attach a summary computed from local native receipts")
    args = parser.parse_args()
    source = args.wave4_evidence or OUTPUTS[0]
    wave4 = json.loads(source.read_bytes()).get("wave4_evidence") if source.is_file() else None
    data = build(args.shadow, load_topics(), wave4)
    rendered = (json.dumps(data, ensure_ascii=False, indent=2) + "\n", markdown(data))
    for path, content in zip(OUTPUTS, rendered):
        if args.check:
            if path.read_text(encoding="utf-8") != content:
                parser.error(f"stale ledger: {path.relative_to(PROJECT)}")
        else:
            path.write_text(content, encoding="utf-8", newline="\n")
    print(json.dumps(data["counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
