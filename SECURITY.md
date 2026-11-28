# Security

Use the server locally with a trusted client. The HTTP listener binds exclusively to `127.0.0.1`. It checks the Host and, when present, the matching HTTP Origin. These checks address browser cross-origin and DNS rebinding exposure. Any process that can reach the local listener can call the read-only tools.

Serve only data you intend to expose to that local client. The server registers physical files from its configured asset folder. Plan execution requires a scoped capability issued by that workspace, with matching generation and expiry. Catalog text and asset contents enter the data plane. Native execution routes have no Wave 1 adapter.

The shadow cache is physically separate from 3DMine. On Windows, the copied binaries have a read-only attribute and inherited NTFS write-denial entries. The configuration and working folder are separate. Owner-level changes to the copy's ACL remain possible through normal Windows administration.

Report suspected vulnerabilities privately to the project maintainer using the existing project contact channel. Include the affected version, tool or transport and a minimal reproduction with synthetic data. Keep installation files, project records and capability tokens out of public reports.
