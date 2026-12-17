# Premiere Pro 2026 live runtime spike — 2026-12-17

Status: **live-verified on this Mac**, in disposable projects and with original synthetic media only. This is validation of the runtime route, not a claim that the `studio` CLI automatically builds edits end-to-end yet.

## Approvals and scope

User approved Approach B, use of their Premiere Pro 2026 via Computer Use, and evaluation of a pinned MIT bridge with telemetry disabled. Only `/tmp/ve-premiere-spike/Studio Spike.prproj`, derived files in `/tmp`, and synthetic gradients/sine clips were used. The user's unrelated projects were not opened or modified.

## Computer Use — verified

1. Computer Use access was granted after the earlier timeout. Premiere 2026 v26.0.0 had no visible document window after launch; invoking **File → New Project…** produced the native dialog.
2. Created `/tmp/ve-premiere-spike/Studio Spike.prproj` through the New Project window (typing name, browsing to the temp folder, enabling Skip import mode, Create). Observed a blank Edit workspace with empty Project/Timeline/Program monitor.
3. Native dialogs expose useful accessibility text/buttons; Adobe's custom top-level panels are best inspected via window screenshots.

## Bridge — pinned, telemetry disabled, live-verified

- Package: `adobe-premiere-pro-mcp@1.3.0` (MIT), staged under `/tmp/ve-premiere-bridge` using `npm install --ignore-scripts --no-audit --no-fund`. No global npm install. Its bundled server reports name `adobe-premiere-pro-mcp`, version `1.3.0`.
- Did **not** run its `--install-cep` script because it also rewrites Claude Desktop's unrelated config. Performed the equivalent CEP-only steps manually: copied `cep-plugin/` into `~/Library/Application Support/Adobe/CEP/extensions/MCPBridgeCEP`, created `/tmp/premiere-mcp-bridge`, and enabled `PlayerDebugMode=1` for `com.adobe.CSXS.9`…`15` (all were unset beforehand; backup notes in `/tmp/ve-premiere-bridge/backup/prefs.txt`).
- Launched Premiere once after cleanly quitting the earlier process. Opened the spike project, then invoked **Window → Extensions → Premiere Pro MCP**. The panel (window screenshot) showed **Bridge: Connected**, **Premiere Pro: Ready**, shared folder `/tmp/premiere-mcp-bridge`, and a telemetry checkbox initially on. Clicked the checkbox off and clicked Save. `~/.premiere-mcp-bridge/config.json` now contains `"telemetry": false` and the temp directory. MCP server/client runs additionally set `PREMIERE_MCP_TELEMETRY=0`, `DO_NOT_TRACK=1`, `PREMIERE_MCP_UPDATE_CHECK=0`, `PREMIERE_TEMP_DIR=/tmp/premiere-mcp-bridge`.
- MCP initialize handshake succeeded over stdio; default `tools/list` advertised only `search_tools`, `get_tool_schema`, `invoke_tool`, `verify_premiere_connection`, `list_sequences` (catalog size 284). Discovered remaining tools through search/get_tool_schema and called them via `invoke_tool`.

### Live calls and readback evidence

| Call | Observed result |
|---|---|
| `verify_premiere_connection` | success, status connected, bridge responsive, Premiere 26.0.0 build 72, project `/private/tmp/ve-premiere-spike/Studio Spike.prproj`, sequenceCount 0, readOnly false |
| `import_media` shot-a.mp4 | success, project item id `000f4241`, root bin |
| `import_media` shot-b.mp4 | success, project item id `000f4242`, root bin |
| `get_project_info` after imports | itemCount 2, sequenceCount 0 |
| `create_sequence_from_clips` with ids `000f4241`,`000f4242`, name `Studio Spike Sequence` | success, created true, sequenceId `50d49b5a-5b40-4238-90f1-5bfddfefb3a5`, itemCount 2 |
| `list_sequences` | one sequence, duration 4.2 s, 540×960, 3 video tracks, 4 audio tracks |
| `get_sequence_structure` readback | Video 1: shot-a from 0→2.2 s, shot-b from 2.2→4.2 s. Screenshot visibly shows both clips on V1 with linked audio on A1, Program monitor displaying first clip, duration 00:00:04:06. |
| `save_project` | success, project saved |

![Live Premiere spike project with two synthetic clips assembled on V1/A1](../../docs/assets/premiere-live-spike.webp)

## Native export — verified through Premiere UI

- `get_encoder_presets` returned zero user presets and does not enumerate factory presets fully. Instead of guessing an `.epr`, used Computer Use: clicked **Export** workspace in Premiere. Screenshot showed source `Studio Spike Sequence`, Media File destination, preset **Match Source - Adaptive High Bitrate**, format **H.264**, output 540×960 30fps progressive Rec.709, H.264 hardware encoding VBR, AAC 320 kbps stereo 48 kHz, 4.2 s duration. Clicked **Export**.
- Output: `/tmp/ve-premiere-spike/Studio Spike Sequence.mp4` (396,749 bytes).
- Independent ffprobe: container MP4, H.264 video 540×960 at 30 fps, AAC stereo 48 kHz, duration **4.200000 s**, bit_rate ~755.7 kbps.
- ffmpeg extracted frames at 1.0 s (warm amber gradient = shot-a) and 3.0 s (cool teal/gold gradient = shot-b): both shots present in the actual export, not only the timeline.
- Audio check of this deliberately minimal synthetic clip: integrated −44.3 LUFS, true peak −42.9 dBFS, LRA 0.3 LU. That is a very quiet test tone and would fail a real delivery loudness target; it is **not** a mastering benchmark. It proves the audio path is present and measurable, not that a final mix was done.
- Saved to the project; main window title no longer has dirty marker. Disposable project remains in `/tmp` and was not placed in `finished/` as a real client delivery.

### Review integration with the real export

- Published `/tmp/ve-premiere-spike/Studio Spike Sequence.mp4` as review version 1 for project `premiere-live-spike` using `./bin/studio review publish` with a two-cut manifest derived from timeline readback. The review copy SHA-256 equals the Premiere export (396,749 bytes).
- Served on loopback port 8766. `GET /api/state` returned version 1; byte-range GET of bytes 0–19 returned HTTP 206 and matched the Premiere export bytes. The UI can therefore display and annotate the real native export.

## Honest capability boundary

- **Verified:** CUA can launch/create/open a blank disposable project and operate Premiere's Export workspace; pinned bridge can connect, read project, import files, create a sequence from clips, read back timeline structure and save.
- **Not yet shipped as toolkit code:** `studio` does not yet contain a general Premiere plan executor covering arbitrary trim/cut/title/caption/color/audio operations. The live spike invoked the bridge through a temporary local MCP probe, not a production adapter. Broader operations (razor/trim, captions, titles, grades, transitions, audio mix) remain unverified until tested.
- **Not yet built:** self-contained finished-bundle collection, overlay forge, ASR adapter, automatic native grade/caption pipelines, broad long-form/4K/HDR validation.

## Cleanup / rollback

The bridge was installed for evaluation; it remains available for the next approved editing session. To fully roll back: remove `~/Library/Application Support/Adobe/CEP/extensions/MCPBridgeCEP`; delete `PlayerDebugMode` from the `com.adobe.CSXS.9`…`.15` domains (they were unset before); remove `~/.premiere-mcp-bridge`; remove `/tmp/ve-premiere-bridge`, `/tmp/premiere-mcp-bridge`, `/tmp/ve-premiere-spike`. Restart Premiere after removing the panel. No Claude Desktop configuration was touched.
## Shipped CLI automation validation (same day, follow-up)

After implementing `studio.bridge.PremiereBridge` and `studio.assembly`, the toolkit itself was validated against a fresh disposable project `/tmp/ve-premiere-auto/Studio Auto.prproj` created via Computer Use, with telemetry still disabled.

- Isolated workspace `/tmp/ve-studio-auto-workspace`, project `auto-demo`, two copied original synthetic clips under `unedited/auto-demo/footage/`. Plan `assembly.json` lists both full-length shots in order. `.gitignore` now excludes `unedited/` and `finished/` from this product repository.
- `studio assemble auto-demo --plan assembly.json --dry-run --json` probed 2.2 s + 2.0 s = 4.2 s and wrote no state.
- `STUDIO_BRIDGE_CLI=/tmp/ve-premiere-bridge/node_modules/.bin/premiere-pro-mcp ./bin/studio bridge status --json` reported bridge `adobe-premiere-pro-mcp` 1.3.0, connected, open project `Studio Auto.prproj`.
- `./bin/studio --root /tmp/ve-studio-auto-workspace assemble auto-demo --plan /tmp/ve-studio-auto-workspace/assembly.json --project-file '/tmp/ve-premiere-auto/Studio Auto.prproj' --json` returned success true, saved true, readback_verified true, sequence id `37266697-751a-438e-ac68-5f909f5b1083`, 4.2 s, 540×960, shots shot-a (2.2 s) then shot-b (2.0 s). Project window screenshot in repo `docs/assets/premiere-auto-assembly.webp` visibly shows the clips on V1/A1 and Program monitor displaying shot-a.
- Receipt written at `/tmp/ve-studio-auto-workspace/.studio/projects/auto-demo/versions/assembly.json`.
- This validates shipped **append-only full-length ordered assembly** only. Source in/out trims, razor/ripple, overlays/titles/captions, color, audio mix and automatically opening/creating the staging project remain future work/Computer Use operations.
