# Changelog

All notable changes to **3DMine Agent** are documented in this file.

The format follows [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).

## [1.2.0] - 2026-11-28

### Added
- **Sign-Off-Gated Blasting CAD Workflows (`Wave 5B`)**:
  - Added `Action::RunDraftCommand` (`20`) to `Module_99_AgentBridge.dll` and exposed `native.blasting_cad@1` and `workflow.blasting_cad@1` across the Python SDK, CLI, and `--native` MCP runtime.
  - Enabled controlled CAD drafting across all **37** previously blocked `AppServerM10Ext::*` (underground mid-deep-hole design) and `AppServerM18::*` (open-pit bench blasting) commands, raising live command reachability to **753 / 753 (100%)**.
  - Enforced dual-gate authorization (`native.blasting_cad@1` capability + `draft_for_human_signoff=True`) and stamped every authorized receipt with `DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF` (`auto_field_execution_authorized: false`, GB 6722 reference).
  - Verified live private-desktop execution, UIA/MSAA modal dialog capture, fresh `.3dm` / `.3ds` / 300-DPI PNG exports, and independent new-process reopen (`0.0 m` drift) on official underground mid-deep-hole (`686` entities) and open-pit bench blasting demos.
- **Native 3D Modeling & Plotting Workflows (`Wave 5A`)**:
  - Added four end-to-end native recipes (`workflow.dtm_contour@1`, `workflow.section_plot@1`, `workflow.tunnel_solid@1`, `workflow.pit_bench_road@1`) with independent private-desktop reopen and L0 cross-verification (`0.0 m` drift, `SSIM=1.0` section reopen, `3.84e-15` watertight tunnel volume residual).
  - Unblocked **14** non-blasting mining geometry, stope, and grade-control commands (`AppServerM8::PitBlast*` & `AppServerM10Ext` non-blasting geometry/scheduling) that were over-broadly filtered by substring matching.
- **Surpac 2020 `.dtm` Live Compatibility**:
  - Implemented exact Surpac XY columnar mod-10 checksum (`surpac_xy_checksum`) and triangle adjacency topology (`dtm_neighbours`) in `geo-icd/v2`, validated against 4 real Surpac fixtures (`0` discrepancies) and live Surpac 2020 `v7.2.0` MCP import (`COMMITTED`, `native_reopen_verified: true`, `0.0 m` drift).
- **Expanded Qualification Benchmark (`3DMineBench v1.2`)**:
  - Extended `3DMineBench` from 127 to **134** scored cases (`M01–M04` modeling, `B01–B03` blasting sign-off gate), achieving **134 / 134 (100.00%, Wilson 95% CI `[97.21%, 100.00%]`)** in `135.265 s` with linked GMP **IQ / OQ / PQ** seals and **139 / 139** passing pytest tests.
- **Repository & Distribution Polish**:
  - Added synthetic 4-panel showcase (`docs/assets/v1.2-showcase.png`), Keep-a-Changelog release notes, `CONTRIBUTING.md`, `NOTICE.md`, GitHub Actions headless CI, and `.mcpb` / wheel / SPDX 2.3 SBOM release artifacts.

### Changed
- Updated `SECURITY.md` to accurately reflect the v1.2.0 L0–L3 native runtime, capability boundaries, and blasting sign-off controls.
- Standardized `.gitattributes` line endings across Python, C++, C#, JSON, and Markdown sources.

### Security
- Kept all 37 blasting commands fail-closed (`POLICY_RESTRICTED_DISCOVERY_ONLY`) on default `bridge.command@1` and `Action::RunCommand` paths; `Action::RunDraftCommand` rejects non-blasting commands at the C++ bridge boundary.

## [1.1.0] - 2026-11-28

### Added
- **Generalized L1 / L2 / L3 Native Control (`Wave 4`)**:
  - Added live native operations `bridge.command@1`, `bridge.inventory@1`, `bridge.export@1`, `bridge.block_reserves@1`, `py27.exec@1`, `ui.observe@1`, and `ui.act@1` across CLI (`--native`), MCP (`--native`), and Python SDK (`Workspace.native()`).
  - Implemented direct VC10 ABI invocation of `AppClient::BlockReportInsideSolid` inside `Module_99_AgentBridge.dll`, reconciling 81,709 total cells / 18,249 ore blocks against independent L0 arithmetic with `0.0` relative residual.
  - Completed live private-desktop E2E verification with independent process reopen for open-pit optimization (`PitOptimise`, 10 nested shells, `35,609,299.94 m³` net cut within `0.4465%` of native report) and underground development scheduling (`UgSchedular`, 19 branches, `8,951.15 m³`).
  - Extended `3DMineBench` to 127 tasks (`Wave 4` 7-case native track).

## [1.0.0] - 2026-11-28

### Added
- **Control Plane & Formal Verification (`Wave 1–3`)**:
  - Formalized the commit/reconciliation protocol (`130` states, `212` transitions, `0` invariant violations) alongside ARIES-inspired SQLite WAL `OperationLedger` and CAS generation fencing.
  - Built local SQLite FTS5 catalog indexing `753` live commands, `27` comment-only identifiers, `37` alias bindings, `96` static classes, `59` enums, and `231` official CHM pages (`100%` Top-5 recall on 25 domain queries).
  - Shipped 3-tier MCP surfaces (`compact` 15, `hybrid` 22 `< 22 KB`, `code_mode` 4), `stdio` (with raw fd-1 isolation) and loopback `Streamable HTTP` (Host/Origin validation), CLI (`dmine-cli --json` & REPL), and Python SDK.
  - Delivered Tier L0 headless firewall (MDB drillhole SPE-84246 & compositing, 2-manifold mesh repair/self-intersection guard, `.blk`/`.3dm`/`.3ds` inspection, variogram/OK/IDW/QKNA/Swath, CGCS2000 & DXF guards, MR1–MR6 metamorphic suite).
  - Delivered Tier L1 VC10 C++ in-process bridge (`Module_99_AgentBridge.dll`), Tier L2 isolated Python 2.7.18 `mine.pyd` sandbox (`98` live classes), and Tier L3 same-desktop UIA + MSAA probe (`DmineUiaProbe.exe`) on private Windows desktops (`CreateDesktopW`).
  - Shipped CaMeL control/data isolation (`MinePlan IR`), Session Digital Twin, 300-DPI visual diff heatmap, `geo-icd/v2` 9-facet interchange, OpenTelemetry 6-span traces, half-open circuit breaker, 120-task `3DMineBench v1.0`, `Doctor` IQ/OQ/PQ qualification, SPDX 2.3 SBOM (`0 NOASSERTION`), Agent Skill, and `.mcpb` packaging.
