# Security

## Supported versions

Security fixes land on the default branch (`master`) and are included in the next tagged release. We do not maintain separate LTS branches.

| Version | Support |
|---------|---------|
| Latest release on GitHub | Yes |
| Older tagged releases | Best-effort backport if feasible |
| Unreleased `master` | Fix forward only |

## Reporting a vulnerability

**Please do not open a public GitHub issue for security problems.**

Use [GitHub private vulnerability reporting](https://github.com/arrenkaetris/AgentDecompile/security/advisories/new) on this repository (Security → Report a vulnerability). Include:

- A description of the issue and impact
- Steps to reproduce (proof-of-concept if you have one)
- Affected versions or commits
- Your suggested fix, if any

We aim to acknowledge within a few business days and will work with you on disclosure timing. Credit reporters in the release notes when the fix ships unless you prefer to stay anonymous.

## Scope notes

AgentDecompile runs Ghidra analysis locally or against a Ghidra Server you configure. Typical risks:

- **MCP HTTP bind** — default is `127.0.0.1`. Do not bind `0.0.0.0` without `AGENT_DECOMPILE_AUTH_ENABLED` plus firewall/TLS. See [docs/MCP_CONFIGURATION_SECURITY.md](docs/MCP_CONFIGURATION_SECURITY.md).
- **Ghidra Server credentials** in env vars or headers grant access to shared repositories — treat them like production secrets. With `AGENT_DECOMPILE_AUTH_ENABLED` on, the configured `AGENT_DECOMPILE_GHIDRA_SERVER_USERNAME` / `_PASSWORD` pair is also the MCP HTTP Basic auth pair. The server refuses to start when auth is on and either is missing. Without that switch they are not MCP HTTP auth. Dynamic Ghidra-host routing is disabled. With auth on, a request whose `X-Ghidra-Server-Host` names a host other than the configured one gets HTTP 403 "dynamic Ghidra-host routing is disabled". So does a request that names any host when no host is configured. Omit the header or send the configured host. Turning routing back on needs a real login check against the target host, and that check does not exist yet.
- **Arbitrary binary analysis** — importing untrusted binaries into Ghidra can trigger parser bugs in Ghidra itself; run in an isolated VM when analyzing malware.

We treat issues in this repo's Python MCP layer as in scope. Upstream Ghidra/JVM vulnerabilities should be reported to the [Ghidra project](https://github.com/NationalSecurityAgency/ghidra/security).
