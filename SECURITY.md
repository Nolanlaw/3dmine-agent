# Security Policy

## Supported Versions

| Version | Supported | Notes |
| :--- | :---: | :--- |
| `1.2.x` | Yes | Current release (L0–L3 runtime, 134-task bench, sign-off-gated blasting CAD) |
| `1.1.x` / `1.0.x` | Security fixes only | Upgrade to `1.2.x` recommended |

## Security Architecture & Trust Boundaries

1. **Local-Only Transport**:
   - `stdio` mode isolates raw file descriptor `1` (stdout) for pure JSON-RPC framing so native or Python diagnostics never corrupt protocol messages.
   - `Streamable HTTP` binds exclusively to loopback (`127.0.0.1`) and validates both `Host` and `Origin` headers to mitigate browser cross-origin and DNS rebinding attacks.
2. **CaMeL Control/Data Separation & Scoped Capabilities**:
   - External files (MDB notes, DXF layer names, CSV headers, CHM documentation) enter the read-only data plane and cannot bind control-plane operations, file references, or route selectors.
   - Every `MinePlan` execution requires a server-issued capability token bound to workspace identity, monotonic generation, operation scope, and TTL.
3. **Read-Only Vendor Isolation**:
   - Native sessions launch inside NTFS write-denied shadow mirrors (`CreateDesktopW` private desktops) physically separated from the vendor installation (`E:\3DMine`), whose file integrity is verified against a 3,582-entry SHA-256 baseline.
   - License files (`lisense.ini`, `remotefile.lic`) are treated as strictly opaque and are never read, parsed, printed, or bypassed.
4. **Two-Tier Blasting CAD Sign-Off Gate (GB 6722)**:
   - All 37 blasting CAD commands (`AppServerM10Ext::*` and `AppServerM18::*`) remain fail-closed (`POLICY_RESTRICTED_DISCOVERY_ONLY`) on default `bridge.command@1` and `Action::RunCommand` paths.
   - Dispatching CAD drafts requires both explicit `native.blasting_cad@1` capability authorization and `draft_for_human_signoff=True`. Every receipt carries the immutable stamp `DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF` (`auto_field_execution_authorized: false`).

## Reporting a Vulnerability

Please report suspected security vulnerabilities privately to the repository maintainer via GitHub Security Advisories (or direct maintainer contact) rather than opening a public issue.

Include:
- Affected version (`1.2.0`), transport (`stdio` / `streamable-http` / `cli` / `sdk`), or native component (`Module_99_AgentBridge` / `DmineUiaProbe`)
- Minimal reproduction steps using synthetic data only
- Observed vs. expected security boundary behavior

Do **not** include vendor binaries, license files, proprietary mine datasets, or live capability tokens in reports.
