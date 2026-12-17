# Premiere runtime and host contract

## Ground rules

- **Premiere Pro 2026 is mandatory for the edit and final render.** FFmpeg/FFprobe may inspect, make evidence/contact sheets, generate synthetic test fixtures or QC the Premiere export. They must never be substituted into `finished/` and called the Premiere edit.
- **Computer Use** is the visible UI route. It requires a host that gives the agent screenshot/accessibility observation plus pointer/keyboard actions and user-granted access to Adobe Premiere. The skill does not bundle a GUI driver.
- **Optional bridge** is for deterministic, repeatable timeline operations and readback. It is optional third-party software, must be user-approved, version-pinned and treated as untrusted until evaluated. Telemetry/update checks are disabled during evaluation.
- **Capability honesty:** verify on this machine. Static type declarations and README claims are not proof of a working operation.

## Verified on this Mac (2026-12-17)

- `Adobe Premiere Pro 2026` application bundle version **26.0.0** is installed; `/Applications/Adobe Premiere Pro 2026/Adobe Premiere Pro 2026.app`.
- Computer Use access was granted after an earlier timeout. In the live app, a disposable empty project `/tmp/ve-premiere-spike/Studio Spike.prproj` was created through the New Project dialog; the main workspace showed Learning layout, Source/Program monitors with no clips, Project panel, empty timeline and audio meters. No user project content was touched.
- The initial Premiere process had no visible document window until **File → New Project…** was invoked through accessibility. Be prepared to use the native New Project dialog and inspect its screenshot: Adobe's dialog exposes little accessibility text, so Computer Use uses window screenshots/coordinates for it.
- The user's existing open work was not enumerated as a project: the sandbox project was created only in `/tmp`. Later CUA operations should first inspect the current project title and never mutate an unrelated project.
- **Runtime route verified in a disposable spike:** the pinned MIT CEP bridge connected to Premiere 26.0.0, imported two synthetic clips, created a 4.2 s 540×960 sequence from them, read back both clips at 0–2.2 s and 2.2–4.2 s, and saved. Computer Use then exported it natively from the Export workspace (H.264/AAC MP4, 4.200 s); ffprobe and extracted frames confirmed the actual file. Full evidence and cleanup notes: repo `docs/development/runtime-spike.md`.
- **Shipped append-only assembly adapter is live-verified:** `studio bridge status` and `studio assemble <project> --plan <plan.json> --project-file <already-open staging .prproj>` now drive the pinned bridge through the toolkit's own stdlib MCP client, with telemetry forced off. The live run on `Studio Auto.prproj` imported original synthetic inputs, created `Automated Two-Shot Assembly` (4.2 s, 540×960), verified readback of both clips' names/order/start/end/durations and saved only after verification. Receipt: `.studio/projects/<project>/versions/assembly.json`.
- **Automation scope is deterministic plan construction, not autonomous taste.** Schema 2 assembly supports full or trimmed source ranges, explicit timeline gaps, video layers on higher tracks, and audio-linked vs video-only placement. It does NOT yet automate razor/ripple edits beyond plan placement, transitions/effects/grades, titles/captions, speed changes, audio levels/mixing, reframing, or automatic creative decisions. Bridge export requires a user `.epr` (none installed); native Export via Computer Use worked with Match Source H.264.
- Local FFmpeg/FFprobe evidence pipeline (`studio inspect`, `studio analyze`, loudness/scene/silence/contact sheets) is implemented and unit-tested on synthetic media. Local review workbench is implemented and browser-verified.

## Optional bridge candidate

**Evaluated candidate (connectivity, import, sequence create, readback, save verified):** hetpatel-11/Adobe_Premiere_Pro_MCP, npm `adobe-premiere-pro-mcp@1.3.0`, MIT. Staged at `/tmp/ve-premiere-bridge`; CEP panel copied manually to the user CEP folder; `PlayerDebugMode` set for CSXS 9–15; panel checkbox unchecked and config saved with `telemetry:false`. Details/rollback in repo `docs/development/runtime-spike.md`. Its telemetry would be on by default in a naive install; always opt out before use.

If and only if the user approved installing/evaluating it:

1. Install into an isolated prefix or staging environment, pinned exactly `1.3.0`. Record checksums/versions. Do not use `@latest`.
2. Set `PREMIERE_MCP_TELEMETRY=0`, `DO_NOT_TRACK=1`, `PREMIERE_MCP_UPDATE_CHECK=0` before first launch. Prefer also writing `telemetry:false` / `updateCheck:false` in its config if the install path is understood.
3. Inspect installer code before execution. It writes a CEP extension under the user's Adobe CEP folder and may set `PlayerDebugMode=1` for CSXS versions. Back up what it will touch. Explain the security implication to the user; unsigned CEP with Node integration is powerful local code.
4. Fully quit Premiere through UI before connector installation/update if required. Reopen the app via Computer Use. Installer output may request a restart.
5. Run its `--doctor`/connection check read-only. Use only read-only tools first (`verify_premiere_connection`, `get_capabilities`, `list_sequences`, project info). Confirm it sees the intended disposable project, not another project.
6. Test a minimal mutation batch on the disposable project: create sequence with planned preset/tracks, import synthetic asset, insert/trim, read back. Then export a real file and inspect with ffprobe/ffmpeg. Keep receipts.
7. If any check fails or behavior is ambiguous, stop and report. Do not broaden the tool surface to bypass a gap. Document uninstall/rollback.

Second candidate/benchmark: `leancoderkavy/premiere-pro-mcp@1.33.0` (MIT) has target-path guards and optional PostHog telemetry disabled unless `POSTHOG_API_KEY` is set, but its live validation emphasizes newer Premiere releases. Spike only if needed.

## Computer Use operating notes

- Start at the lowest disruption level. Read accessibility state first; for custom Adobe dialogs, take a screenshot of the specific window and act with window-directed clicks/keys when possible.
- Prefer menu invocation (`New Project…`) over hard-coded global coordinates when accessibility exposes it. After browsing for a save location, native file dialogs expose real accessibility fields/buttons — target those rather than clicking coordinates.
- Never touch a project you did not open/verify. The toolkit's project state lives in `.studio/`; the eventual final project lives under `finished/`, but staging should be a new disposable project/file.
- CUA path attempts can time out waiting for user approval. On `APP_ACCESS_TIMED_OUT`, do not retry until the user explicitly approves again.
- If Premiere appears windowless/hung but menus exist, inspect process and menus; a new empty project can materialize the main window. Do not kill/restart the user's app casually.

## Planned pass structure (once timeline automation is verified)

1. Plan sequence resolution/fps and track count from brief/profile. Add tracks before filling; do not assume empty tracks can be added later.
2. Create staging project/sequence. Import selected sources.
3. Overwrite/insert clips per cut plan; trim; save checkpoint; read timeline back and compare.
4. Layer titles/captions/overlays/music/SFX on separate tracks. Apply grade/reframing only through verified operations.
5. Export review render. Verify actual file independent of bridge receipts.
6. Build review manifest from verified timeline ranges + actual export duration.

## Required honesty

If the bridge/UXP/CUA path cannot complete a native timeline edit, the correct outcome is a clearly reported partial/blocked run — never a fabricated Premiere receipt or an FFmpeg file masquerading as finished.
## Assembly plan contract (v0.2 verified route)

```json
{"schema_version":1,"sequence_name":"Automated Two-Shot Assembly","shots":[{"source":"footage/shot-a.mp4"},{"source":"footage/shot-b.mp4"}]}
```

- Sources are paths relative to `unedited/<project>/` and must resolve inside it. Trims/ranges/unknown shot fields are rejected with a clear message rather than silently ignored.
- Before any mutation the adapter calls `verify_premiere_connection` and refuses unless the open project's resolved path exactly matches `--project-file`. It also requires the pinned bridge executable via `STUDIO_BRIDGE_CLI` or `--bridge-cli`.
- Dry run: `studio assemble <project> --plan plan.json --dry-run --json` probes durations/dimensions with FFprobe without touching Premiere or creating state.
- Live: `studio assemble <project> --plan plan.json --project-file '/abs/staging.prproj' --json`. The staging project must already be open in Premiere. A readback mismatch raises and never calls `save_project`. The toolkit does not create/open projects automatically yet — that bootstrap uses Computer Use.
- Export, delivery packaging and visual/audio editing beyond ordered assembly remain separate operations.
## Export QC and delivery packaging (implemented)

- `studio qc <export.mp4> [expected geometry/cadence/duration, --target-lufs, --tolerance-lu, --max-true-peak] --json` inspects the actual rendered export with FFprobe/FFmpeg. Blocking checks cover playable container/streams, optional expected width/height/fps/duration, audio presence, measured true peak ≤ guardrail and measured integrated loudness; target loudness is gated only when supplied. Informational silence/black/freeze intervals are reported for human inspection.
- `studio deliver <project> --export <file> --project-file <prproj> [--plan plan.json] [--media extra ...] [--caption file ...] [qc options] --json` refuses on QC blockers, collects every listed referenced media file plus master/captions into self-contained staging, rewrites the packaged `.prproj` absolute and `RelativePath` links to collected copies, writes `delivery-manifest.json` and `QC-REPORT.md`, archives any prior finished release, then atomically publishes `finished/<project>/`.
- Live validation: a packaged `auto-demo` bundle was moved away from its original path and reopened in Premiere 26.0.0; bridge `check_offline_media` returned zero offline items. Evidence: repo `docs/development/delivery-spike.md` and `docs/assets/premiere-relocated-delivery.webp`.
- Scope: media list is supplied explicitly or derived from an assembly plan; auto-created/generated overlays or arbitrary project dependency discovery are not yet automatic. Human viewing/listening approval remains pending.
## Assembly plan schema 2 (trimmed/gapped/layered)

```json
{"schema_version":2,"sequence_name":"Cut Name","shots":[{"source":"footage/a.mp4","source_in_s":0.3,"source_out_s":1.4},{"source":"footage/b.mp4","source_in_s":0.5,"source_out_s":1.5,"timeline_start_s":1.3},{"source":"footage/a.mp4","source_in_s":0.0,"source_out_s":0.8,"track":1,"timeline_start_s":0.4,"link_audio":false}]}
```

- Source ranges are half-open seconds and are validated against probed duration. Timeline starts default to append-per-track; same-track overlaps are rejected. `track` defaults 0; `link_audio` defaults true on track 0, false on overlay tracks. Schema 1 remains strict full-length single-track append.
- Dry-run reports channel/layer placement. Live assembly creates a footage-derived scratch sequence, removes its original template clips, places the full batch, and only saves after readback verifies all video tracks' clip names/order/start/end/duration/source ranges plus linked audio tracks (no leaked overlay audio), total duration and dimensions. Receipt `.studio/projects/<project>/versions/assembly.json`. Live evidence: repo `docs/development/layered-edit-spike.md` and `docs/assets/premiere-trimmed-layered.webp`.
## Overlay forge (implemented, optional Pillow extra)

- Install `uv sync --extra forge` or provide Pillow in the active Python environment. Without Pillow, `studio forge` exits with an explicit capability error; inspection/review core remains dependency-free.
- `studio forge <project> --spec overlay.json --json` writes `.studio/projects/<project>/work/overlays/<slug>/overlay.mov` (RGBA ProRes 4444 alpha), `poster.png` and `manifest.json` with font/output hashes. It outputs a suggested schema-2 plan shot with `origin: generated`, `link_audio: false`, track 1.
- Plan shots may set `origin: generated` only for paths contained under `.studio/projects/<project>/`; ordinary media still must live inside `unedited/<project>/`.
- Live validation: forged title/caption overlay imported to V2 via shipped `studio assemble`; native Premiere H.264 export frame showed proper alpha composite over footage. Evidence `docs/development/forge-spike.md`, `docs/assets/forge-composite-frame.jpg`.
- Still manual/future: ASR word timing to generate caption cues, adaptive contrast analysis, per-glyph kinetic motion, camera-tracked/3D overlays, font licensing confirmation.
## Speech transcription and caption compilation

- Optional `studio.transcribe` / `studio transcribe <project> --audio <relative> --model base` expects local `faster-whisper` (`speech` extra) and never downloads/installs automatically. If absent it fails clearly. Injected-backend tests validate word normalization, evidence output and privacy boundary; real model execution is NOT yet verified and awaits user approval for package + weights download.
- With timed words (from an approved local ASR or Premiere/export transcript converted to the documented word JSON), `studio caption <project> --from transcript.json --font <licensed font> [--render] --json` groups words into short readable cues, writes SRT/VTT under `work/captions/`, and optionally forges the alpha overlay on V2. It does not invent dialogue. Live compiled manual-timing caption poster: `docs/assets/compiled-word-captions-poster.png`; details `docs/development/speech-caption-boundary.md`.
## Automated export investigation (this Mac)

- The bridge's `export_sequence` was tested on the saved Forged Hook Demo sequence with a real installed factory H.264 `Match Source - High bitrate.epr` under Premiere's MediaIO system presets. It failed cleanly with `MEDIA_ENCODER_NOT_INSTALLED`: Adobe Media Encoder is not installed in `/Applications`, so no export was queued or written.
- Therefore automated bridge export is NOT a verified route on this Mac without installing Adobe Media Encoder. Computer Use through Premiere's Export workspace remains the verified native export path; it produced the actual H.264/AAC files used in runtime/layered/forge validation.
- Studio capability reporting must keep that distinction: assembly/save are bridge-automated; final export requires Computer Use (or future approved AME setup).
### Forge safe-area gate

`validate_overlay_spec` measures rendered multiline text bounds (including stroke/shadow) before encoding. Text or caption backing shapes extending outside the safe area are rejected with an actionable error; `safe_margin_px` defaults to 3.5% of the shorter frame dimension and may be explicitly overridden per spec. The oversized 96 px title discovered visually in the first forge test would now fail fast; the fitted 70 px demo passes. Colour/contrast remains a separate human/visual check.
## Update after approved install and first real delivery

- **Local ASR is installed and live-verified.** `.venv` has faster-whisper 1.2.1 with ctranslate2 4.9.3, PyAV pinned `av<17` (AV19 broke faster-whisper's decoder option), tiny.en/base.en cached locally. `studio transcribe ... --origin generated` accepts generated audio inside project state. It recovered all 75 demo narration words; exported-audio ASR also recovered all 75. Evidence docs/demos/where-the-day-begins/README.md.
- **Schema 2 now places audio-only assets:** add `media_type: audio`, `origin: generated` and `track: N` (audio-track index, A1=0). Audio-only shots cannot set `link_audio: true`. Video `track` and audio `track` are separate lanes; overlaps are checked per lane. Executor calls `add_track` to create any missing video/audio lanes on a sparse silent scratch sequence, rechecks, then places all clips in one batch. Readback verifies independent audio clips by name/timing/source range. Live demo used V1 7 clips, V2 captions, V3 title/end card; A1 empty, A2 narration, A3 score.
- **Cadence lesson:** `create_sequence_from_clips` derives the scratch format from its first clip. A 59.94 fps sunrise first produced a valid but 59.94 fps master with much larger bitrate; putting a 23.976-seed clip first produced the corrected ~24 fps release2. Choose the cadence-seeding clip deliberately. Details and release archive in docs/demos/where-the-day-begins/README.md.
