# Premiere Editorial Studio

**A local-first, continuously learning editorial workflow for Adobe Premiere Pro 2026.**  

**Public repository:** [github.com/daydreamingprince/premiere-editorial-studio](https://github.com/daydreamingprince/premiere-editorial-studio) · **First public release:** [v0.2.0 with both finished demo masters attached](https://github.com/daydreamingprince/premiere-editorial-studio/releases/tag/v0.2.0)
Drop raw material in `unedited/<project>/`, let an AI editor make a real first pass in Premiere, deliver a self-contained bundle under `finished/<project>/`, then review and refine the cut together through anchored comments on a private local web page.

## First real demo delivery — *The Long Way*

A 34.16-second cinematic 16:9 short assembled from licensed Coverr footage, original forged typography, local ASR-timed captions, synthetic narration and an original procedural score — edited and exported in real Premiere Pro 2026, QC'd, packaged relocatable and published to the local Review Room.

![THE LONG WAY — opening title rendered by Premiere](docs/assets/where-day-begins-title.jpg)

[Watch frames, read the full creative/technical evidence](docs/demos/where-the-day-begins/README.md) · [local Review Room v2](http://127.0.0.1:8767) (while running)

![Review Room — anchored notes on cuts, effects and exact moments](docs/assets/review-room.png)


> **Status: v0.2 local demo milestone.** The studio now takes a real licensed-footage project through evidence, local speech transcription, word-timed captions, alpha title/caption forge, trimmed/gapped/layered picture + independent audio tracks in Premiere Pro 2026, native export, measured QC, self-contained delivery and anchored review. *The Long Way* release 2 is delivered locally as `technically_verified_awaiting_human_review`; automated technical checks and exported-audio ASR pass, but human watching/listening and a vertical creator-ad demo are still pending. No external FFmpeg render is ever presented as the Premiere master. See [demo evidence](docs/demos/where-the-day-begins/README.md) and [What works today](#what-works-today).

## Second delivered demo — vertical creator-ad

![Premiere Editorial Studio — vertical brand lockup rendered by Premiere](docs/assets/creator-ad-brand.jpg)

A 32.03-second **1080×1920 30 fps** concept commercial for the studio itself: real licensed footage reframed inside Premiere with native Motion scale/position, 23 ASR-timed short caption cards, frosted brand lockup, end-card payoff, synthetic female narrator and original upbeat procedural score. Native H.264/AAC export, QC passed, packaged relocatable with zero offline media, published to [local review room](http://127.0.0.1:8768). [Full evidence and review prompts](docs/demos/creator-ad-demo/README.md).

## Why this exists

AI video tooling often produces a disposable first draft or locks creators into one template. This project treats editing as a craft with an **operating system**:

- **`AGENTS.md` is the constitution** — short, stable authority and routing, not an ever-growing prompt dump.
- **A portable Agent Skill** carries the editorial workflow, from intake to delivery to lessons.
- **Versioned style profiles** let the studio look like a warm, kinetic creator ad for one project and a restrained, cinematic landscape film for another. Both vertical 9:16 and cinematic 16:9 are first-class.
- **Deterministic tools** handle the things models should not improvise: hashing, safe paths, probing, audio/scene evidence, versioning, anchored feedback, validation, append-only lessons, and guarded readback-verified assembly into an expected open Premiere staging project.
- **Premiere stays the NLE.** Computer Use handles visible UI work and final native export; the optional, user-approved, pinned open-source bridge powers bounded, readback-verified picture, graphics and independent audio assembly. Exports are measured from the actual rendered file and packaged into a relocatable bundle.
- **Review is contextual.** After an autonomous first pass, the user comments on a specific cut, a named effect or the exact playhead time on the same render the editor sees. Old notes stay with their original version.

Research behind the design: [landscape and GitHub due diligence](docs/research/2026-12-17-landscape.md), [Reference 001 teardown](docs/research/reference-001-teardown.md), [premium quality bar](docs/research/quality-bar.md), [runtime shortlist](docs/research/premiere-runtime-shortlist.md), [approved design](docs/superpowers/specs/2026-12-17-premiere-editorial-studio-design.md), [implementation plan](docs/superpowers/plans/2026-12-17-studio-v0.1.md).

## The workflow

```text
unedited/<project>/            raw clips, music, briefs, references — never modified
        │
        ▼
  inspect ─ analyze ─ brief/style profile ─ direct/plan
        │
        ▼
  Adobe Premiere Pro 2026: staging project → verified edit passes → real export
        │
        ▼
  QC actual export ─ publish versioned manifest + render
        │
        ├──> finished/<project>/  (verified delivery when complete)
        │
        └──> studio review serve → local Review Room
                    user pins notes to cuts / effects / moments
                    editor reads notes → revises in Premiere → publishes v2 → replies/resolves
                    feedback → scoped lessons → approved profile/playbook improvements
```

Default agreement: **`autonomous_then_review`**. For a clear request, proceed without a pre-edit interrogation; record assumptions in the brief. After the first pass, iterate together from anchored comments. Ask only blocking questions (missing media, rights/brand/legal decisions, or facts without which no responsible edit can exist).

## What works today

| Area | Status |
|---|---|
| Workspace safety, project-name validation, symlink containment, atomic writes, read-only `doctor` | Implemented, unit-tested |
| `inspect` content-hashed inventory, duplicates, media/doc/reference classification | Implemented, tested on synthetic MP4/WAV |
| `analyze` FFprobe facts, EBU R128 loudness/true peak, silence spans, scene candidates, contact sheets, capability honesty (no fake ASR) | Implemented, tested on synthetic media |
| Briefs with explicit unknowns/assumptions and `autonomous_then_review` default | Implemented, tested |
| Style profiles: `warm-creator-ad` (9:16 seeded from Reference 001) and `cinematic-landscape` (16:9 starter) | Seeded/valid JSON; landscape look needs user references and feedback to calibrate |
| Append-only lesson ledger with required evidence, scopes/statuses | Implemented, tested |
| Review manifests/version immutability, anchored comments, replies/resolutions, outdated flags, concurrent-write safety | Implemented, unit-tested |
| Loopback HTTP API, JSON write protections, byte-range media streaming, static-asset CSP/security headers | Implemented and hardened after fresh review: live unpinned version tracking, keep-alive safe rejections, invalid-Unicode rejection, atomic/monotonic publishes. |
| Review Room SPA: video, custom timeline, cut/effect lanes, collision-offset pins, filters, composer, polling, history/read-only state, edit/resolve, offline draft protection | Implemented; headless Chrome desktop/mobile + real UI submit/edit/version-refresh verified |
| `AGENTS.md`, Agent Skill, editorial/runtime/review/learning references | Written; six-scenario fresh-context treatment evaluation completed (5/6 explicit skill/reference retrieval; 1 used AGENTS only). No measured behavioural improvement over baseline claimed; see [treatment eval](docs/research/skill-treatment-evals.md). |
| Premiere Pro 2026 + pinned bridge | **Live-verified in disposable spikes:** CUA created/opened projects; bridge 1.3.0 connected (telemetry disabled), auto-assembled two original synthetic shots via shipped `studio assemble`, read back exact timing and saved. Native Export workspace produced H.264/AAC MP4 540×960 30 fps 4.200 s; ffprobe + frames confirmed; published to loopback review server. Evidence: [runtime spike](docs/development/runtime-spike.md) |
| Append-only Premiere assembly through shipped toolkit | **Implemented + live-verified:** `studio bridge status`, `studio assemble --plan` import workspace-contained shots, create ordered sequence, verify timeline readback, save only after match. Telemetry forced off; exact expected-project guard. Evidence: [automated assembly screenshot](docs/assets/premiere-auto-assembly.webp) and [runtime spike](docs/development/runtime-spike.md). |
| Export QC + self-contained delivery packaging | **Implemented + live-verified:** `studio qc` measures actual export streams, geometry, cadence, duration, true peak and loudness against requested targets. `studio deliver` refuses QC failures, bundles master + relinked `.prproj` + copied media + captions + manifest/QC report, archives previous releases, and atomically publishes `finished/<project>/`. A packaged bundle was moved and reopened in Premiere 26.0.0 with **zero offline media**. Evidence: [delivery validation](docs/development/delivery-spike.md) · [relocated Premiere screenshot](docs/assets/premiere-relocated-delivery.webp). |
| Trimmed/gapped/layered timeline construction | **Implemented + live-verified (schema 2):** per-shot source in/out ranges, explicit timeline gaps, video-only overlays on higher tracks or linked audio. Shipped `studio assemble` clears a footage-derived scratch sequence, places the batch with `add_to_timeline_batch`, then verifies every video/audio clip's timing, source ranges and link state before saving. Live Premiere screenshot: [trimmed layered sequence](docs/assets/premiere-trimmed-layered.webp) · [evidence](docs/development/layered-edit-spike.md). |
| Deterministic title/caption overlay forge + Premiere alpha compositing | **Implemented + live-verified:** optional Pillow extra renders RGBA ProRes 4444 overlay MOVs with font provenance, timed captions/title elements, fades/slide/scale, contrast scrim and a deterministic safe-area gate (rejects clipped text/captions before rendering). `studio forge` output is placed as a generated asset on V2 and video-only audio. Native Premiere export frame visibly shows the title/caption composite over footage. [Composite frame](docs/assets/forge-composite-frame.jpg) · [forge evidence](docs/development/forge-spike.md). |
| Word-timed caption compiler + SRT/VTT + forged overlay | **Implemented + live-used in the demo:** pauses/punctuation/length grouping, phrase-aware mode using ASR sentence segments, balanced clause wrapping, safe short-cue extension, optional sentence-case, SRT/VTT and forged RGBA captions. The demo's 15 cues came from real ASR words; [delivered film evidence](docs/demos/where-the-day-begins/README.md). |
| Local ASR backend (`faster-whisper`) | **Installed with user approval + live-verified.** Local faster-whisper 1.2.1, tiny.en/base.en models. On original synthetic speech and the generated demo narration it recovered the intended words with timings; final exported mix recovered all 75 words. No audio uploaded. [live ASR and caption evidence](docs/development/speech-caption-boundary.md). |
| Independent audio lanes + real multi-layer editorial delivery | **Implemented + live demo:** schema 2 audio-only placements on separate A tracks, automatic addition of missing scratch lanes, audio/video/overlay readback, native 24p master, SRT/VTT sidecars, QC, release archive and zero-offline relocation. [The Long Way](docs/demos/where-the-day-begins/README.md). |
| Vertical 9:16 creator-ad real-footage demo, automated colour grade/transitions/effects, automatic creative decisions, automatic project creation, automatic dependency discovery, per-glyph/3D motion | **Not yet implemented or not yet demonstrated** — use Computer Use or author specs manually for unsupported operations; next milestones, do not claim otherwise |
| Native Motion finishing + explicit format presets | **Implemented + live-verified:** schema-2 `finishing` applies Premiere Motion scale/rotation/opacity/position to placed clip IDs, verifies requested properties applied, records receipt; `--sequence-preset` uses installed `.sqpreset`. Delivered vertical 9:16 ad used native 178% scale and per-shot x positions on five clips. |
| Independent GitHub publication | Git repository initialised on feature branch with local commits only; no remote/push yet |

## Quick start (this workspace)

Requirements: macOS for Premiere lane, Python ≥3.12 (stdlib only for kernel), FFmpeg + FFprobe on `PATH`, Node ≥22 only if checking JS syntax. Optional `uv` for the local `.venv` and extras: `forge` (Pillow) and `speech` (faster-whisper with PyAV <17). Core inspection/review works without extras; forge/ASR tests skip cleanly when extras are absent.

```bash
# 1 — read-only environment report
./bin/studio doctor

# 2 — raw material goes under a project folder you choose; originals stay untouched
mkdir -p "unedited/my-project"
# copy your footage/brief into unedited/my-project/ then:
./bin/studio inspect "my-project" --json
./bin/studio analyze "my-project" --json
./bin/studio brief "my-project" --init --json

# 3 — publish a real exported render + verified manifest as review version 1
./bin/studio review publish "my-project" --version 1 \
  --video /path/to/premiere-review.mp4 --manifest /path/to/manifest.json --json

# 4 — open the private local Review Room (do not expose to the network)
./bin/studio review serve "my-project" --port 8765
# → http://127.0.0.1:8765

# 5 — agent reads open anchored notes for the next pass
./bin/studio review comments "my-project" --open --json
```

Use `./bin/studio --help`, `./bin/studio review --help`, or see the [review workflow reference](skills/premiere-editorial-studio/references/review-workflow.md) and [runtime guide](skills/premiere-editorial-studio/references/runtime.md).

### Review Room at a glance

- Play/pause with `Space`; step frames with `←`/`→`; previous/next cut with `[`/`]`; `M` mute; `C` pin a note at the playhead.
- Click a **cut** or an **effect/sound block** in the timeline (or a ledger row) to anchor your note to that exact object; click empty ruler/track space to comment at any moment.
- Notes are saved only after the loopback server confirms; a failed request keeps your draft and shows the error. The page polls locally, so editor replies appear live.
- When a new version is published, notes from the old cut remain visible as history with an outdated badge. They are not re-pointed automatically.
- The page has no external fonts/CDNs/analytics. It is self-contained in the skill package and serves only on `127.0.0.1` by default.
- Hardened after independent review: workspace state/source symlink escapes rejected, edit-own-note flow works, unpinned server follows the latest published version, open pages update CURRENT/ARCHIVE labels, invalid Unicode comments return 400, early rejected writes close the connection safely, and publishing is serialized/monotonic.

## Repository map

```text
AGENTS.md                                  constitution for agents (editorial + contributor routing)
skills/premiere-editorial-studio/
  SKILL.md                                 portable Agent Skill workflow
  references/                              editorial playbook, runtime, review workflow, learning protocol
  profiles/                                versioned style parameters
  scripts/studio/                          stdlib-first Python toolkit + web/ SPA
bin/studio                                 zero-install launcher
tests/                                     unittest suite, synthetic fixtures, contracts
docs/research/                             evidence briefs and baseline evaluations
docs/superpowers/specs/ and plans/         approved design + implementation plan
examples/demos/where-the-day-begins/       tracked specs, narration, score generator and plans for first delivered demo
```

## Publisher / contributor notes

- License: **Apache-2.0** for original code/docs/profiles. Third-party dependencies/bridges remain under their own licenses; no Cardboard code, private media, brand assets or user footage is redistributed.
- The repo is intentionally local-first. Do not add telemetry, remote fonts/CDNs, auto-uploading or silent installation.
- Contributions: read [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Run the full tests before committing. Push/create remote only with explicit human approval.
- Continuous learning: see [learning protocol](skills/premiere-editorial-studio/references/learning.md). `AGENTS.md` stays compact; craft grows in versioned playbooks/profiles and private `.studio/` lessons.

Built with respect for the craft — and for the people whose stories the cut carries.