# 3DMine Agent

Wave 1 为 3DMine 2017.5 提供离线命令检索与无头矿业审计。可从 Python SDK、CLI 或 MCP 调用。[English](README.md)

## 安装与自检

Windows 使用 64 位 Python 3.12 或更高版本。读取 MDB 需安装 64 位 Microsoft Access ODBC 驱动。

```powershell
py -3.12 -m pip install -e '.[test]'
py -3.12 scripts/build_catalog_fts.py
scripts\Doctor.cmd --samples --prepare-shadow
py -3.12 -m pytest -q
```

- 索引以 `E:\3DMine` 下四套中文 CUI 为依据。目录有 753 条实时命令、35 个命名空间、27 条仅注释命令、34 个别名和 37 组界面绑定。另含静态识别的 96 个 `mine.pyd` 类、59 个 `mine_enum.py` 类、231 篇帮助正文。
- CHM 来源为 `E:\3DMine\common\help_chn\3dmine_help.chm`。可用 `hh.exe -decompile <输出目录> <本地帮助副本.chm>` 展开。构建脚本默认读取 `.wave1\chm-probe\extract`，也支持 `--help-root`。
- 把 `E:\3DMine\demo\金属矿山示例` 下的 `00_数据库.mdb`、`02_块体模型.blk`、`07_矿体.3dm` 和 `08_矿体线.3ds` 复制到 `.wave1\demo`。样本复制、CHM 正文、运行时副本和 SQLite 留在本机。

## 调用

```powershell
dmine-cli --json discover '组合样'
dmine-cli --json call dmine_workspace_assets
dmine-cli --json repl
dmine-mcp --transport stdio --profile hybrid
dmine-mcp --transport streamable-http --port 8765
```

REPL 每行接收一个含 `tool` 和 `arguments` 的 JSON 对象，输入 `exit` 结束。MCP HTTP 地址为 `http://127.0.0.1:8765/mcp`。工具配置有 `compact`（15 项）、`hybrid`（22 项）和 `code_mode`（4 项）。Code Mode 运行经过类型检查和能力校验的声明式计划。

## 审计口径

- MDB 用只读 ODBC 连接读取临时物理副本。测斜按北向顺时针方位角、向下为负倾角。等长组合样按有效样长加权，分别报告缺品位和空档。
- BLK 解析已观测头部与属性目录，3DM 解析签名和首实体类别。两者均报告剩余未解析字节。3DS 读取已辨识的样式记录和 XYZ 点。网格防火墙接收显式顶点及三角面数组。
- 地质统计模块返回 X/Y/Z 三轴条带数据。安装 `plot` 可选依赖后，可通过 `swath_figure` 绘制 Matplotlib 图。
- 体重以 t/m³ 输入。资源量与储量都要求全部输入块具备有效 SG。专业签署及最终分类需按适用规范审查。 [GB/T 17766-2020](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=3F98C03DE9AB232432B3732A491983E7) · [JORC 2012](https://jorc.org/docs/JORC_code_2012.pdf)
- 影分身准备器在 `.shadow-runtime` 生成独立物理只读二进制副本和 GB18030 配置。本阶段提供配置准备、读回和写保护检查。

本机验收回执存于 `.wave1/doctor.json`、`.wave1/tlc.log` 和 `.wave1/pytest.log`。离线索引位于 `.wave1/catalog.sqlite`。
