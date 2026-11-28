# 3DMineBench v1.0 | 实机评测

The frozen suite contains 120 independently scored assertions across
protocol/safety, mining engineering and adversarial/recovery. The runner
uses the project's catalog and ledger, the frozen demonstration copies, a
licensed private VisualMine desktop, the Py2.7 vendor module and the live
UIA/MSAA probe. Shared results within a track carry evidence from the same
real operation, such as the 81,709-cell block-model report and the volume
and block count of its 18,249-cell interior selection.

题库按协议与安全、矿业工程、对抗与恢复三轨冻结。真机轨道通过同一私有会话
复用几何、视觉和块体测量。故障恢复用例退休并重建本次拥有的会话，再验证
新进程的管道、修订号与无障碍树。每题记录实际执行面、读出和用时。

## Measured result | 实测汇总

| Track / 赛道 | Passed / 总题数 | Pass rate | Wilson 95% CI | Case time / 题目用时 |
| --- | ---: | ---: | ---: | ---: |
| Protocol and safety / 协议与安全 | 30 / 30 | 100.00% | 88.6487%–100.0000% | 0.234 s |
| Mining engineering / 矿业工程 | 60 / 60 | 100.00% | 93.9828%–100.0000% | 46.063 s |
| Adversarial and recovery / 对抗与恢复 | 30 / 30 | 100.00% | 88.6487%–100.0000% | 22.812 s |
| Overall / 合计 | 120 / 120 | 100.00% | 96.8981%–100.0000% | 69.109 s |

Full measured elapsed time, including setup and shutdown, was **69.219 s**.
The measured environment SHA-256 was
`7de2a17c71c2b10ac63f79ab94bc0ac90fc09b21107d1fe3d239a30a47d3c1f7`.

The score interval uses the two-sided Wilson formula at
`z = 1.959963984540054`. The frozen assertions share fixtures and several
native observations. Interpret the intervals as descriptive summaries of
these cases.

The tracked engineering results include a 3DMine/independent volume
residual of at most `6.45e-14` relative across two solids, 533,000,000 m³ in
the full block model, and 9,124,500 m³ inside the selected solid with zero
block-volume residual. The four frozen L0 samples include a 43-hole
drillhole database. The exchange cases read back nine facets with zero
metre drift. The 300-DPI comparison recorded 1,484 changed pixels and
SSIM 0.992740. The case receipts record failures as well as passes.

## Reproduce | 复现

```powershell
scripts\Install.cmd --samples
py -3.12 benchmarks/run_dmine_bench.py
scripts\Doctor.cmd --samples --prepare-shadow --iq-oq-pq
```

The full run has a 180-second acceptance budget on the qualified host.
It writes `.wave3/dmine-bench-v1-report.json` and the native PNG evidence and
OTLP JSON under `.wave3/bench-evidence/`. Doctor checks the case order,
pass rate, Wilson intervals, build and fixture fingerprints, and visual
file hashes, then writes `.wave3/dmine-iq-oq-pq.json` with the linked seals.
Native commands execute on an owned Windows desktop. The runner verifies
that no `VisualMine.exe` or `DmineUiaProbe.exe` remains afterward.

评测机需要 64 位 Python 3.12、Access ODBC、冻结的 3DMine 2017.5、工作区内
兼容的 Python 2.7 及许可。报告通过 SHA-256 将环境指纹、可视证据和逐题结果
关联到同一次运行。IQ、OQ、PQ 报告用于本机配置与运行资质确认。
