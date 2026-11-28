# 3DMineBench v1.2 | 实机评测

The suite contains 134 scored assertions across protocol/safety,
mining engineering, adversarial/recovery, Wave 4, Wave 5 modeling and the
Wave 5B blasting CAD sign-off gate. The runner
uses the project's catalog and ledger, the frozen demonstration copies, a
licensed private VisualMine desktop, the Py2.7 vendor module and the live
UIA/MSAA probe. Shared results within a track carry evidence from the same
real operation, such as the 81,709-cell block-model report and the volume
and block count of its 18,249-cell ore selection. Wave 4 adds live protocol
receipts for command policy, Py2.7 procedures, active entities and a fenced
modal write. The later topic cases run the dated scheduler and pit shell export
through fresh native processes and record their receipts with the benchmark.
The Wave 5B track verifies the two-level sign-off gate: all 37 blasting CAD
commands keep their default policy refusal, while the explicit draft mode
dispatches them and stamps every receipt as pending licensed-engineer review.

题库覆盖协议与安全、矿业工程、对抗与恢复、Wave 4 原生操作及 Wave 5 建模。真机轨道通过同一私有会话
复用几何、视觉和块体测量。故障恢复用例退休并重建本次拥有的会话，再验证
新进程的管道、修订号与无障碍树。每题记录实际执行面、读出和用时。

## Measured Wave 5 v1.2.0 result | Wave 5 v1.2.0 实测汇总

| Track / 赛道 | Passed / 总题数 | Pass rate | Wilson 95% CI | Case time / 题目用时 |
| --- | ---: | ---: | ---: | ---: |
| Protocol and safety / 协议与安全 | 30 / 30 | 100.00% | 88.6487%–100.0000% | 0.156 s |
| Mining engineering / 矿业工程 | 60 / 60 | 100.00% | 93.9828%–100.0000% | 19.953 s |
| Adversarial and recovery / 对抗与恢复 | 30 / 30 | 100.00% | 88.6487%–100.0000% | 12.875 s |
| Wave 4 native operations / 原生操作 | 7 / 7 | 100.00% | 64.5670%–100.0000% | 102.078 s |
| Wave 5 modeling / 建模与出图 | 4 / 4 | 100.00% | 51.0109%–100.0000% | 0.078 s |
| Wave 5B blasting CAD gate / 爆破受签发门控 | 3 / 3 | 100.00% | 43.8503%–100.0000% | 0.079 s |
| Overall / 合计 | 134 / 134 | 100.00% | 97.2131%–100.0000% | 135.219 s |

Full measured elapsed time, including setup and shutdown, was **135.265 s**.
The measured environment SHA-256 was
`87b739cadcd7e09e7f1a9325af91fb8fcc32c14841a19a9c69f33fe2995ef9f7`, and the
report SHA-256 was
`f6598b25243f91fb567dd8973d19b049b5c18c6df70e384a58466068026b1209`.
The linked IQ/OQ/PQ seal SHA-256 was
`1698bc6de163f31d50e6bf7bd014c5d53de185bdf3aba1e77af71eb0b8eb9f90`.

## Historical Wave 4 measured result | Wave 4 历史实测汇总

| Track / 赛道 | Passed / 总题数 | Pass rate | Wilson 95% CI | Case time / 题目用时 |
| --- | ---: | ---: | ---: | ---: |
| Protocol and safety / 协议与安全 | 30 / 30 | 100.00% | 88.6487%–100.0000% | 0.172 s |
| Mining engineering / 矿业工程 | 60 / 60 | 100.00% | 93.9828%–100.0000% | 25.407 s |
| Adversarial and recovery / 对抗与恢复 | 30 / 30 | 100.00% | 88.6487%–100.0000% | 20.750 s |
| Wave 4 native operations / 原生操作 | 7 / 7 | 100.00% | 64.5670%–100.0000% | 100.500 s |
| Overall / 合计 | 127 / 127 | 100.00% | 97.0640%–100.0000% | 146.829 s |

Full measured elapsed time, including setup and shutdown, was **146.890 s**.
The measured environment SHA-256 was
`88fbb99a23c1297869d4e8b0ab46254cc4abcc9e6e1b004117204a64c0e091ad`.

The score interval uses the two-sided Wilson formula at
`z = 1.959963984540054`. The frozen assertions share fixtures and several
native observations. Interpret the intervals as descriptive summaries of
these cases.

The tracked engineering results include a 3DMine/independent volume
residual of at most `6.63e-14` relative across two solids, 533,000,000 m³ in
the full block model, and 9,124,500 m³ inside the selected solid with zero
block-volume residual. The four frozen L0 samples include a 43-hole
drillhole database. The exchange cases read back nine facets with zero
metre drift. The 300-DPI comparison recorded 1,484 changed pixels and
SSIM 0.992740. The case receipts record failures as well as passes.

## Reproduce | 复现

```powershell
scripts\Install.cmd --samples
py -3.12 scripts/stage_wave2_topics.py
py -3.12 scripts/run_wave5_modeling.py
py -3.12 scripts/run_wave5b_blasting_cad.py
py -3.12 benchmarks/run_dmine_bench.py
scripts\Doctor.cmd --samples --prepare-shadow --iq-oq-pq
```

The full run has a 180-second acceptance budget on the qualified host.
It writes `.wave5/dmine-bench-v1-report.json` and the native PNGs, topic receipts
and OTLP JSON under `.wave5/bench-evidence/`. Doctor checks the case order,
pass rate, Wilson intervals, build and fixture fingerprints, and both visual and
topic file hashes, then writes `.wave5/dmine-iq-oq-pq.json` with the linked seals.
Native commands execute on an owned Windows desktop. The runner verifies
that no `VisualMine.exe` or `DmineUiaProbe.exe` remains afterward.

The Wave 5 runner produces `.wave5/wave5-modeling-report.json` with the
original and working input hashes, the new file hashes and the private desktop
process IDs for generation and readback. The four M-series cases read those
receipts, compare the approved metrics, and verify the archived file bytes.
The modeling process runs separately from the 180-second benchmark.

The Wave 5B runner produces `.wave5/wave5b-blasting-report.json`. Its
three B-series cases verify the two-level sign-off gate: the registry, ledger
and frozen bridge allowlist all keep exactly 37 blasting CAD commands
(`AppServerM10Ext::*` and `AppServerM18::*`) refused by default and annotated
`SIGNOFF_DRAFT_GATED`, the default bridge action still answers
`POLICY_RESTRICTED_DISCOVERY_ONLY`, and the draft action itself refuses any
non-blasting command. The two demo cases read the sealed receipts from the
underground mid-deep-hole and open-pit bench drafts: every dispatched command
carries the `DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF` stamp with observed
dialog evidence, the exports reopen in a fresh VisualMine process with exact
`0.0 m` coordinate drift, and all artifact SHA-256 fingerprints match. The
blasting process runs separately from the 180-second benchmark, like modeling.

The tunnel fixture uses the first surveyed straight span from the official
centreline. The bench fixture uses the official XY boundary at a flat 150 m
design floor. Its volume is the closed toe-to-crest envelope, evaluated by
both signed tetrahedra and a vertical surface integral. The native product
remains an editable bench slope surface. The section uses a native XZ
viewport PNG with 300-DPI print metadata.

评测机需要 64 位 Python 3.12、Access ODBC、冻结的 3DMine 2017.5、工作区内
兼容的 Python 2.7 及许可。报告通过 SHA-256 将环境指纹、可视证据和逐题结果
关联到同一次运行。IQ、OQ、PQ 报告用于本机配置与运行资质确认。

## Separate native workflow receipts | 原生专题回执

Run `py -3.12 scripts/run_wave4_reserves.py` for the direct VC10 and L0 reserve
comparison, and `py -3.12 scripts/run_wave4_topics.py` for the native mining
workflows. Both runners preserve new results and independent readbacks in
`.wave5/`.

The native pit run generated one optimum and nine nested shells. The native
`.3dm` export reopened with ten unchanged meshes. The optimum covers 354,400 m²
in plan and has a surface area of 520,697.63 m². Its elevations are 60–380 m and
its maximum triangle inclination is 82.35°. The signed volume between the pit
and original terrain is 35,609,299.94 m³, 0.4465% below the native block report.

两份原生掘进计划报告分别对应 `2010-01-01` 和 `2010-02-01`，结束日期为 `2013-01-10`
与 `2013-02-10`，工期均为 1,105 天。两份新导出的分支文件各由独立进程读回 19 条分支，
总长均为 `1,662.1878247960205 m`。原生报告给出总量 8,951.15 m³，L0 从分支文件的起始偏移、
进尺速率和统一断面把总量分摊到自然月。对比同一个 2010 年 2 月，1 月开工方案为
28 m／150.78 m³，2 月开工方案为 24 m／129.24 m³。
通风重开 30 条非零分支，边界净流量为零。既有围岩、矿体和折线几何的两次指纹一致。
本轮附带新模型、两份原始报表和逐月数据的实测回执位于 `.wave4/topics/7519cf8f/result.json`。
