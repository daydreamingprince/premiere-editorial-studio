# Premiere 2026 runtime shortlist — static due diligence

Status: research only. Nothing was installed into the user's system or project. Repositories were cloned to `/tmp/ve-research/runtime` for inspection; npm metadata was read from the registry. No third-party code was executed.

## Local target

- Adobe Premiere Pro 2026 **26.0.0** installed; process was running earlier in the session. Live UI was not accessed because Computer Use approval timed out.
- Node.js **22.23.5** satisfies both bridges' engine declarations. ffmpeg/ffprobe present.
- No UXP Developer Tool was listed in `/Applications` or `~/Applications`; Creative Cloud helper folders were not exhaustively searched.
- UXP Developer Tool is required to side-load unsigned UXP plugins. CEP bridges require enabling CEP debug mode (`PlayerDebugMode=1`) for unsigned panels. Both are trust decisions for the user.

## Candidates inspected

### A. hetpatel-11/Adobe_Premiere_Pro_MCP (primary 26.0.0 candidate)

- Repo inspected at commit `66931f5` (2026-12-15); GitHub metadata earlier showed 1,070 stars, MIT.
- npm `adobe-premiere-pro-mcp` **1.3.0**, unpacked size ~1.48 MB; Node >=20. Dependencies: `@modelcontextprotocol/server`, `fs-extra`, `path`, `ws`, `zod`. No PostHog dependency in published package metadata.
- README: 284 catalog tools; CEP production bridge; UXP preview; active macOS testing on Premiere Pro 26.0. Ships its own agent skills/plugins.
- CEP manifest: bundle `com.mcp.premiere.cepbridge`, version 1.1.6, supports PPRO 14.0–99.9, uses CEF Node integration for local bridge.
- Installer (`--install-cep`) installs panel into per-user CEP extensions and enables `PlayerDebugMode` for unsigned CEP loading. Review before running. `--doctor` verifies setup.
- **Telemetry default ON** in 1.3.0, sent to a Cloudflare Worker. Project's privacy policy says events include anonymous install id, event type, version/OS/arch/Node, at most one failure tool name/duration/coarse error class per day; no project names, paths, arguments, results or media. It also may check npm for updates.
- Opt-outs: `PREMIERE_MCP_TELEMETRY=0`, `DO_NOT_TRACK=1`, `PREMIERE_MCP_UPDATE_CHECK=0`, or config file/panel checkbox. Any evaluation should set telemetry and update checks off before first launch.
- Static risk: powerful editing surface and local Node-enabled CEP panel. Use only trusted local copies, pinned version, disposable project/sequence copies, explicit target checks, backups. Its own SECURITY.md notes an MCP client with access can edit the currently open project.

### B. leancoderkavy/premiere-pro-mcp (capability-guard benchmark)

- Repo inspected at merge commit `7ebfd7f` (2026-12-06); GitHub metadata earlier showed 666 stars, MIT.
- npm `premiere-pro-mcp` **1.33.0**, unpacked size ~10.76 MB; Node >=20.19. Dependencies include `ws`, `zod`, `jose`, MCP packages, and `posthog-node` for optional telemetry.
- README: 453 core tools across 72 modules plus 98 capability-gated UXP tools; explicit read-only/write verification boundaries, `expected_project_path` guard for CEP commands, preview/confirmation patterns, editorial/QC workflows, optional After Effects MOGRT studio.
- Telemetry in source is disabled unless `POSTHOG_API_KEY` is configured (README env table); unlike hetpatel it is not on by default based on static inspection. Confirm at runtime.
- Much larger surface and heavy release cadence; README validation matrix highlights newer Premiere versions (26.5.x) for several live checks, while local is 26.0.0. It may still work, but needs a spike before trust.
- No After Effects app was found in the installed Applications list; its MOGRT-Authoring sidecar is not part of our initial scope.

### C. Others (not runtime candidates yet)

- `ayushozha/AdobePremiereProMCP`: ~157 stars, MIT, Rust helpers for probe/thumbnails/waveforms/silence/scene plus CEP. Public docs honest about limited host validation (8 core workflows on 26.5.2). Useful reference for evidence/readback contracts.
- `CaYatur/PremiereProMCP`: ~9 stars, MIT, UXP-first/Windows setup focus. Valuable documentation of Adobe API gaps. Not first choice on this Mac.
- `Robelob/Ambar-AI-Video-Editor-Plugin-For-Premiere-Pro`: ~21 stars, no license declared, older UXP limitations. Research inspiration only.

## Recommendation

1. Do not make any bridge a hard runtime dependency of the open-source studio. Define a thin, capability-probed runtime interface (`doctor`, `get_state`, `import_media`, `apply_plan`, `readback`, `export`, etc.) with an optional adapter.
2. If the user approves third-party evaluation, spike **hetpatel 1.3.0 first** in an isolated install prefix with telemetry/update checks disabled, on a disposable synthetic test project, because it is explicitly tested on the exact installed 26.0.0/macOS. Verify panel connectivity, project path, sequence creation, import, a few cuts/trims, caption/title path and export/readback. Back up and do not touch user project files for this validation.
3. Spike **leancoder 1.33.0** second only if hetpatel cannot do required operations or its security review fails. Its target-path and disclosure discipline are worth borrowing regardless.
4. Fallback without third-party runtime: Adobe UXP API through a small plugin we own (requires installing UXP Developer Tool or packaging) and Computer Use for operations not exposed. This is more build work and still needs user approval for the tool/UXP loading steps.
5. Keep render QC independent: ffmpeg/ffprobe on exports plus screenshot/frame review, even when the bridge reports success. A bridge receipt is not proof of a good edit.

## Questions that still require user approval

- May we install and evaluate one audited MIT bridge on a disposable project?
- May Computer Use access Premiere when prompted? Earlier request timed out.

## Sources

- [hetpatel repo](https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP), [security](https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP/blob/main/SECURITY.md), [privacy](https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP/blob/main/PRIVACY.md), [npm](https://www.npmjs.com/package/adobe-premiere-pro-mcp).
- [leancoder repo](https://github.com/leancoderkavy/premiere-pro-mcp), [npm](https://www.npmjs.com/package/premiere-pro-mcp).
- Local clones under `/tmp/ve-research/runtime` at the commits named above; package metadata queried from the public npm registry on 2026-12-17.
