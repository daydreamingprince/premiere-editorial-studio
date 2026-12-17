# Security & privacy

## Reporting

Report a vulnerability privately to the maintainer of the repository where you obtained this code. Do not include private footage, channel data, tokens or exploit details in public issues. No security email is assumed until a maintainer publishes one.

## Model

- **Local by default.** The kernel has no analytics/telemetry. Review comments, evidence and lessons stay in `.studio/` on this machine.
- **Review server is loopback-only.** `create_server` rejects non-loopback bind hosts. It serves only whitelisted static assets, the generated state API and range requests for published review videos. Do not put it behind a public tunnel/reverse proxy; it has no accounts/authentication because it is designed for one local user.
- **Writes** require JSON content type, bounded body/comment length, same-origin header when a browser sends `Origin`, validated authors/anchors/IDs. User content is inserted as text nodes; the SPA has no HTML injection sinks. HTML/JS/CSS static responses send a self-only CSP; all API and static responses send `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` and `Cache-Control: no-store`. Early rejected unsafe requests force connection close so an unread body cannot corrupt a reused keep-alive request.
- **Sources are read-only.** Inventory ignores nested symlinks and workspace helpers reject symlinked base/state/knowledge directories that resolve outside the workspace root; it never writes into `unedited/`. Review manifests are validated for safe IDs/ranges and comment frame anchors for integral in-range consistency. Video serving uses published copies under the project state, not arbitrary paths.
- **Uploads/external services** require explicit per-use user approval. Cloud ASR, generation or a Cardboard account adapter is never silently enabled.

## Third-party bridge warning

A Premiere MCP/CEP bridge is powerful local code, typically an unsigned CEP panel with Node integration. Install only after explicit approval; pin version, inspect scripts, disable telemetry/update checks, back up existing CEP settings and understand how to uninstall/revert `PlayerDebugMode`. CUA access and file system access follow the host's permission model.

## Limitations

This is v0.1 preview software, not audited for hostile multi-user networks. A malicious local process running as your user can read `.studio/`. Back up important native project files. Do not use generated media contrary to third-party terms or present synthetic footage as real capture.