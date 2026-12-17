# Changelog

## Public release v0.2.0 — 2026-12-17

- Repository published publicly at https://github.com/daydreamingprince/premiere-editorial-studio (Apache-2.0, default branch main, feature branch retained).
- Pre-release audit: no private working state or credentials tracked; demo documentation uses portable relative links with zero broken Markdown targets; unpublished commit identities rewritten to GitHub noreply before first push.
- GitHub release https://github.com/daydreamingprince/premiere-editorial-studio/releases/tag/v0.2.0 attaches both actual Premiere masters; uploaded SHA-256 digests match local delivery manifests.

## Second demo: vertical creator-ad + native Motion finishing — 2026-12-17

- Delivered *Premiere Editorial Studio — Creator Ad 9:16*: vertical 1080×1920 30 fps, 32.03 s, native Premiere H.264/AAC master, QC passed (−15.6 LUFS, −3.8 dBTP), packaged relocatable, zero offline media, Review Room v1 at port 8768.
- Added explicit `--sequence-preset` assembly using installed Premiere .sqpreset and schema-2 `finishing` entries for native Motion scale/rotation/opacity/position, with applied-property verification and receipts.
- Caught incomplete procedural music tail via per-segment energy measurement before delivery; corrected generator and re-exported. Added original upbeat 100 bpm score, new synthetic female narration, 23 vertical ASR-derived captions and forged brand/end-card overlays.

## First delivered demo + live local speech — 2026-12-17

- Delivered *The Long Way*, a real licensed-footage 34.16 s cinematic 16:9 demo through the complete studio: Coverr stock intake, synthetic narration, original procedural score, local faster-whisper transcription, phrase-aware captions + SRT/VTT, forged ProRes titles/end card, 12-placement Premiere assembly with readback, native export, measured QC, release packaging and Review Room v2.
- Live-verified local ASR on approved tiny.en/base.en models (faster-whisper 1.2.1); pinned PyAV <17 for decoder compatibility. ASR recovered all 75 words from the final exported mix.
- Added generated-origin transcription support, phrase-aware segment/clause caption grouping, balanced wrapping and optional sentence-case cues.
- Extended assembly schema 2 with independent audio-only tracks, per-lane overlap checks and automatic creation of missing video/audio lanes on sparse scratch sequences.
- Delivered release 2 at native 23.976 fps after catching and correcting 59.94 fps cadence inherited from the first seed clip; prior verified draft archived locally as release1/review v1.
- Packaged final `.prproj` reopened from a relocated copy with zero offline media; packaged hash matched manifest.

## 0.1.0 — unreleased kernel preview (2026-12-17)

- Added approved design, research evidence, quality bar, Reference 001 teardown and Premiere runtime due diligence.
- Added workspace safety, atomic writes, read-only doctor CLI.
- Added content-hashed inventory, FFprobe metadata, loudness/silence/scene evidence and contact-sheet generation.
- Added brief storage with explicit unknowns/assumptions, autonomous-then-review mode, two first-class style profiles (vertical creator-ad and cinematic landscape), append-only evidence-backed lessons.
- Added immutable review versions, anchored comment store with replies/resolution/outdated tracking and atomic concurrency-safe writes.
- Added loopback-only review HTTP API, video byte-range serving, browser security headers and CLI review commands.
- Added self-contained Review Room SPA with timeline cut/effect lanes, pins, filters, composer, history, editing/resolving and offline draft protection.
- Added AGENTS.md constitution, portable Agent Skill, editorial/runtime/review/learning references and publication docs.
- Live-verified the optional runtime route in a disposable project: pinned adobe-premiere-pro-mcp 1.3.0 with telemetry disabled, CUA-created/opened project, two synthetic imports, sequence creation from clips, timeline readback and save; CUA native H.264/AAC export verified independently with ffprobe/ffmpeg frames; published the real export as a review version.
- Completed no-skill and skill-guided fresh-context evaluations for six pressure scenarios; recorded honest application/retrieval results.
- Independent whole-branch review completed. Fixed all reported functional/security issues with regression tests: edit-comment UI, workspace base-directory symlink containment, unpinned review server tracking latest version, live header updates, reply status inherited from parent thread, invalid Unicode bodies, keep-alive desync after early rejections, serialized/monotonic publishing, frame-anchor validation, and doc accuracy.
- Added shipped stdlib MCP bridge adapter (`studio.bridge.PremiereBridge`) that forces telemetry/update checks off, and `studio bridge status`; tested with fake stdio bridge and live pinned v1.3.0.
- Added guarded append-only assembly executor and CLI (`studio assemble --plan`), dry-run probing, exact expected-project guard, readback comparison before save, durable receipt. Live-verified from an isolated workspace against fresh `Studio Auto.prproj`: 4.2 s, 540×960, both shots in order, saved/read back. Evidence screenshot docs/assets/premiere-auto-assembly.webp.
- Added .gitignore protection for private unedited/ and finished/ footage folders.
- Added export QC (`studio qc` / `studio.qc`): actual-file stream/geometry/fps/duration checks, measured EBU R128 integrated loudness/LRA/true peak, optional target loudness gating, informational silence/black/freeze scans and markdown QC report.
- Added self-contained delivery packager (`studio deliver` / `studio.delivery`): QC gate, staging, collision-safe media collection with hashes, gzip/XML `.prproj` absolute + relative link rewriting, captions, manifest, QC report, prior-release archive and atomic publish.
- Live-validated packaging on an isolated real auto-assembled project, moved the finished bundle, reopened it in Premiere Pro 2026 and confirmed via bridge zero offline media. Evidence docs/development/delivery-spike.md.
- Added assembly plan schema 2 for source-range trims, explicit gaps, higher-track layers and linked/video-only audio, with same-track overlap rejection and duration-bound validation.
- Added deterministic batch placement route: import unique sources, derive scratch sequence, clear template clips, add_to_timeline_batch, verify video/audio readback including source ranges and audio leakage, then save only on match.
- Live-validated schema 2 via shipped CLI on disposable Edit Lab project: trimmed A 0.3–1.4 → 0–1.1, B 0.5–1.5 with 0.2 s gap → 1.3–2.3, video-only A overlay 0–0.8 at V2 0.4–1.2; readback verified and screenshot saved. Evidence docs/development/layered-edit-spike.md.
- Added deterministic overlay forge (`studio forge` / `studio.forge`) with optional Pillow extra: RGBA text/rounded-rect elements, timed caption cues with wrapping/backing cards, fades/slide/scale, shadow/stroke, font provenance, poster and manifest; encodes ProRes 4444 alpha MOV via FFmpeg.
- Assembly schema 2 accepts `origin: generated` shots contained inside project `.studio/` state; delivery plan bundling resolves them like other referenced media.
- Live-validated forged title/caption overlay in Premiere: assembled V2 video-only overlay over base V1 with linked audio isolation verified; native H.264 export frame shows correct alpha composite. Evidence docs/development/forge-spike.md.
- Added optional local-only `studio.transcribe` boundary for faster-whisper (`speech` extra), normalized word timestamps and evidence output; missing backend gives explicit capability error. Tests inject fake backend. Real package/model not installed or live-verified; no weights downloaded.
- Added caption compiler (`studio caption` / `studio.captions`): timed-word grouping by pause/punctuation/length/duration, short-cue readability extension, SRT/VTT sidecars, cues JSON and optional forged alpha caption overlay. Live-run on authored words produced expected SRT/VTT and alpha poster.
- Analysis now reports actual optional ASR availability instead of a hardcoded reason.
- Added forge safe-area validation: computes rendered multiline text bounds including stroke/shadow and rejects any title/caption outside configurable `safe_margin_px` (default 3.5% of shorter dimension). Fitted live demo passes; oversized 96 px title that clipped would now fail before rendering. Regression tests added.
- Still in progress: approved live ASR test, per-glyph/3D/camera-tracked motion, transitions/effects/grade/audio-mix automation, automatic dependency/contrast analysis, real user-project edit, and public GitHub release.