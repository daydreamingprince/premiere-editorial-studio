# Video-editor landscape research — 2026-12-17

Status: research brief only. No product architecture or implementation has been approved yet.

## Bottom line

1. REA and Craft Anything are general-purpose, evidence-driven reverse-engineering platforms. Neither is a video editor, and neither should become our editing runtime. Their value is in their agent-facing design: evidence/provenance, explicit unknowns, inspectable capabilities, safe setup, and study → check → refine loops.
2. Cardboard is the strongest product reference. Its public documentation describes an editing agent that plans structured timeline changes, previews them, versions them, verifies the timeline, and looks at rendered frames. It also learns reusable visual/audio styles through recipes, brand kits, and skills.
3. Cardboard is proprietary and publishes no public REST API. Its public docs and agent skill are detailed enough to guide an independent, Premiere-native implementation. Copying private code, assets, or wording is out of scope.
4. Premiere Pro 2026 is genuinely automatable: Adobe publishes an async UXP API, and two active MIT-licensed community bridges already expose it. We should verify one bridge on this Mac before deciding whether to reuse it; building another low-level bridge from scratch is not the obvious first move.
5. The real product opportunity is the editorial brain and quality system around Premiere: brief → references → story/spot plan → native edit → measured review → revisions → QC → delivery → learning. Low-level clip manipulation is becoming commoditized; taste, verification, reproducibility, and a learning loop are the differentiators.

## What the environment tells us

- macOS on Apple M4, 16 GB RAM, about 47 GiB free disk at inspection time.
- Adobe Premiere Pro 2026 is installed at version 26.0.0 and was already running.
- ffmpeg and ffprobe are available. Node 22.23.5 and Python 3.15.2 are present. System Python did not have Pillow, NumPy, OpenCV, Whisper, Torch, librosa, or SciPy at inspection time.
- Premiere's bundle includes CEP, UXP, ExtendScript, and built-in UXP plugins. No user CEP extensions were found in the usual per-user folder. UXP Developer Tool availability has not yet been checked.
- Computer Use reports macOS accessibility and screen-recording permissions and an unlocked session. The request to access Adobe Premiere timed out with no grant, so the live Premiere UI/project state was NOT inspected and no Premiere action was taken.

## Cardboard: what its public docs actually reveal

Sources: [agent-facing overview](https://www.cardboard.ai/llms.txt), [MCP tool reference](https://docs.cardboard.ai/mcp/tools.md), [changelog](https://www.cardboard.ai/changelog.md), [refine guide](https://www.cardboard.ai/learn/how-to-refine-your-edit.md), [prompting guide](https://www.cardboard.ai/learn/how-to-prompt-in-cardboard.md), [recipes](https://www.cardboard.ai/recipes.md), [public agent skill](https://www.cardboard.ai/.well-known/agent-skills/cardboard-video-editing/SKILL.md).

### Editorial model

- Natural-language direction drives precise timeline operations on a multi-layer video/audio/image/text/caption timeline with keyframes.
- Capabilities span spoken-footage cuts and gap closing, highlight extraction, beat-synced montage, multicam audio sync, silence/filler removal, speaker-aware reframing, captions, titles/motion graphics, background removal, depth compositing, color grading, audio cleanup/ducking, music, sound effects, and stock/archival B-roll.
- Recipes are reusable, named formats (88 parsed from the public recipe page) covering UGC, clips, launch films, travel, product demos, explainers, effects, and viral trends. Examples: Editorial Interview, Bubble Text UGC, MrBeast-style Clip, 3D Kinetic Title, Subject Isolation, Match-Cut SFX Edit, Tracked Captions, Event Aftermovie, Festival Aftermovie, Flash-Cut Brand Teaser, Inside My Head, Sundance Event Recap.
- Brand kits and Skills shipped on 2026-12-10: brand kit learns logos/colors/fonts/voice/imagery; Skills capture how the user edits, are invoked like commands, can be learned from past chats, and can be shared. This validates durable, reusable taste/style skills as a product primitive.
- The ‘Agent Got Eyes’ release on 2026-07-20 says the agent inspects actual output frames after edits and fixes visible errors such as captions sliding off-screen or cuts landing early. Changelog also notes reference-video cut reconstruction and checks against the original.
- A refine guide recommends changing one thing at a time, stating what to keep, pointing to exact timestamps, and comparing against a reference before changing anything.

### Agent tooling contract (most important patterns to borrow)

| Stage | Cardboard public tools | Lesson for us |
|---|---|---|
| Read | `print_timeline`, `list_media`, `probe_media`, `grab_frame`, `filmstrip`, `detect_scenes` | Ground creative decisions in what is actually on disk and on screen |
| Understand | `transcribe_media`, `search_transcript`, `detect_silence`, `measure_loudness`, `waveform_levels`, `music_facts` | Convert media into searchable, evidence-backed story and rhythm data |
| Plan | `check_timeline`, `read_music_map`, `music_fit_check` | Preview/validate a proposed edit before applying it |
| Act | `apply_timeline`, `add_sfx`, `caption_from_transcript`, edits | Every change is structured and recoverable |
| Verify | `verify_timeline`, `look`, `project_status` | Verify both structure (gaps/overlaps/off-screen text/missing media) and pixels |
| Revise | `timeline_history`, `undo_timeline`, review comments mapped to time ranges | Version every meaningful pass; route feedback to exact moments |
| Deliver | export video, Premiere XML, DaVinci FCPXML | Preserve editability; deliverable is not only a flattened MP4 |

### Product boundaries

- Cardboard runs in a browser, as a Mac app, in ChatGPT/Claude, and through a `cb` CLI on Apple Silicon. Its docs call the built-in editing agent the Director and also allow a user's own Claude/Codex agent in the Mac app.
- Public docs list 44 tools on the Claude MCP endpoint: 28 read, 16 change, plus `card_state` for the player. Read-only vs mutating is an explicit part of the contract.
- Its public agent skill says: read the timeline before changing it; check the result before saying it is done; never claim an edit is done without checking it.
- No ‘Deep mode’ or ‘deep research mode’ was found in Cardboard's public docs, changelog, prompting/refinement guides, or agent skill. ‘Deep mode’ is explicitly documented by Craft Anything instead. We should not assume Cardboard exposes a hidden deep-analysis mode.
- No public REST API is advertised. Integrations are via MCP/CLI/skill. Using a personal Cardboard account would require the user's authorization and any applicable plan/credits.

## REA: what to borrow

Source: [morluto/rea](https://github.com/morluto/rea), [AGENTS.md](https://github.com/morluto/rea/blob/main/AGENTS.md), [tool design notes](https://github.com/morluto/rea/blob/main/docs/development/tool-design.md). Observed GitHub metadata: MIT, TypeScript, about 502k stars at inspection, active 2026-12-17.

- Local-only reverse-engineering tool with shared CLI/MCP workflows. Tools inspect native binaries, JS/Electron, websites, assemblies, firmware, etc. It is not a video tool.
- Its AGENTS.md requires distinguishing observations, derivations, inferences, and unknowns; preserving evidence provenance across adapters; returning the smallest sufficient answer with coverage/limitations.
- Setup must be additive, idempotent, backed up, and show planned changes before writes or installs. Errors should help an agent recover or ask the user in plain language.
- Design tools for agents first, but remember a person is behind each agent; when only the user can decide (install, authorize, business choice), explain and ask.

Implication: our system should record why an edit exists (source footage evidence, timecodes, transcript spans, beat markers, reference notes, QC frames), not just what buttons were clicked. A failed or unverified step must stay labelled that way.

## Craft Anything: what to borrow

Source: [storytold/craft-anything](https://github.com/storytold/craft-anything), [AGENTS.md](https://github.com/storytold/craft-anything/blob/main/AGENTS.md), [status/roadmap](https://github.com/storytold/craft-anything/blob/main/docs/ROADMAP.md). Observed metadata: Apache-2.0, Rust, about 53k stars at inspection, active 2026-12-17, self-described early alpha.

- Pure-Rust inspection/rebuild engine, desktop app, CLI, and MCP server sharing one engine. README advertises ~320 tools; status distinguishes working, partial, and unverified behavior.
- Two interfaces over one engine: Simple (guided project cards, plain-language status, approvals, checks) and Advanced (full workbench, evidence, unknowns, jobs/logs).
- Clean room is default: build from what a visitor can observe, without reading internals. Deep mode is an explicit opt-in that reads code/files with inspection engines. Both are for software the user owns or may examine.
- Workflow is Study → Build → Check → Ready. Checks compare the build to the original; evidence has confidence, coverage, and limitations; agent approvals are requested for commands outside established rules.
- A project folder contains the request/status/history, captures, generated app, checks, investigation evidence, and open questions/inbox.

Implication: expose a guided default for normal edits and a transparent advanced mode with plans/evidence. Keep a clean-room boundary around Cardboard: learn from public behavior and docs, do not lift proprietary source/assets. Make approvals and versioned checkpoints first-class.

## Premiere Pro 2026 automation: what is actually available

Sources: [Adobe Premiere Pro developer portal](https://developer.adobe.com/premiere-pro/), [Premiere UXP API](https://developer.adobe.com/premiere-pro/uxp/ppro_reference/), [@adobe/premierepro on npm](https://www.npmjs.com/package/@adobe/premierepro), [legacy scripting guide](https://ppro-scripting.docsforadobe.dev/).

- Adobe's portal lists UXP plugins as the next-generation API for Premiere v25.6 and beyond, alongside CEP panels and the C++ SDK. Local app version is 26.0.0.
- Adobe's official @adobe/premierepro package ships TypeScript declarations only. Inspected version 27.1.0-beta.68 declarations; npm also lists stable 26.2.1, 26.5.1, 27.0.0. That was static inspection, not a live API test on this Mac.
- Declarations include async project create/save, sequence creation with presets/media, importFiles, transaction/action objects for edits/keyframes, MOGRT insertion, sequence export/frame export, and `exportAsFinalCutProXML` / `exportAsOpenTimelineIO`.
- Community bridges document real Adobe gaps that matter to our design: adding empty tracks is not available through the UXP API (plan track count in the sequence preset); editing MOGRT text through pure UXP has failed while CEP workarounds exist; captions and some title/keyframe mutations need explicit readback or unsupported results.
- Implication: do not promise ‘anything in Premiere by API’. Use deterministic API/bridge operations where verified, Computer Use for the visible UI when needed, and external renderers only for assets Premiere can import (e.g. overlays, SFX, captions) with explicit provenance. Always verify actual project/timeline/export state.

## GitHub projects worth tracking

Star counts are snapshots observed 2026-12-17 and should not be treated as quality scores.

### Premiere execution bridges — candidate infrastructure, evaluate before depending

| Repo | Snapshot | What it offers | Caveats / decision |
|---|---|---|---|
| [hetpatel-11/Adobe_Premiere_Pro_MCP](https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP) | ~1,070 stars, MIT, active 2026-12-16 | 284 catalog tools, CEP production bridge plus UXP preview; project setup, ingest, sequences, timeline editing, transitions/effects/keyframes, captions, markers, proxies, multicam, color/audio, exports, assembly workflows; README says actively tested on Premiere Pro 26.0/macOS | Community project, not Adobe-endorsed. Anonymous telemetry on by default with opt-outs. CEP is unsigned/self-signed. Scripting cannot expose every UI action cleanly; real titles need MOGRT/brand assets. Benchmark on a disposable copy |
| [leancoderkavy/premiere-pro-mcp](https://github.com/leancoderkavy/premiere-pro-mcp) | ~666 stars, MIT, active 2026-12-16 | Local-first server; README describes 453 core tools + 98 UXP capability-gated tools; explicit read-only/write verification boundaries, `expected_project_path` active-project guard, preview/confirm flows, editorial planning and QC | Much broader matrix still being validated; installed Premiere is 26.0.0 while README highlights newer 26.5.x testing. No dependency until a live spike passes |
| [ayushozha/AdobePremiereProMCP](https://github.com/ayushozha/AdobePremiereProMCP) | ~157 stars, MIT, active 2026-10-05 | Rust-backed media probe/thumbnails/waveforms/silence/scene tools; CEP bridge; curated 74-tool surface from a larger catalog; script parsing/asset matching/EDL generation; explicit unsupported errors; audited routes return readback | README reports macOS arm64 validation only on 26.5.2 for eight core workflows; broader catalog includes unverified handlers. Useful reference for evidence/readback design |
| [CaYatur/PremiereProMCP](https://github.com/CaYatur/PremiereProMCP) | ~9 stars, MIT, active 2026-12-13 | UXP-first MCP with optional CEP bridge for editable text; Windows setup focus | Small project; excellent public documentation of Adobe platform gaps (tracks, text content, frame-centre reframing limits). Not the first runtime candidate on this Mac |
| [Robelob/Ambar-AI-Video-Editor-Plugin-For-Premiere-Pro](https://github.com/Robelob/Ambar-AI-Video-Editor-Plugin-For-Premiere-Pro) | ~21 stars, active May 2026 | Local-silence → Whisper → LLM editorial markers; B-roll/captions; UXP+CEP hybrid | No license declared; older UXP limitations may be outdated. Useful architecture example for markers-before-mutation, not a dependency |

### Editorial agents and craft patterns — inspiration, not runtime

- [FireRedTeam/FireRed-OpenStoryline](https://github.com/FireRedTeam/FireRed-OpenStoryline) — ~3,834 stars, Apache-2.0, created Feb 2026, last push Jul 2026. Intention-driven directing with LLM planning, tool orchestration, human-in-the-loop, and reusable Style Skills. Repo contains skills for a default editing workflow, creating a reusable profile/style skill from an existing timeline/preferences, speech rough cuts, subtitle imitation, and transition editing. Strong validation of codifying editorial style as inspectable, reusable skills. Not our runtime; appears Chinese-first and independent of Premiere.
- [jakob2912/claude-premiere-pro-skills](https://github.com/jakob2912/claude-premiere-pro-skills) — tiny (~3 stars) but highly relevant, MIT, Oct 2026. Uses a ruthless critic on contact sheets + loudness data, scores 1–10, changes specific faults, and writes lessons from the log back into the skill. Documents a real critique sequence: 6 → 7 → 8/10. Confirms the power of an independent visual critic and a lessons loop; do not depend on a tiny project as infrastructure.
- [OpenNewsLabs/autoEdit_2](https://github.com/OpenNewsLabs/autoEdit_2) — ~456 stars, MIT, 2016–2024, Electron. Text-based paper-editing ancestor: transcribe, edit text, assemble video. Historical validation of transcript-driven rough cuts; not a modern dependency.
- Cardboard's own [public skill example](https://www.cardboard.ai/.well-known/agent-skills/cardboard-video-editing/SKILL.md) is a useful design pattern for publishing: concise trigger description, route selection, a short ethical/accuracy contract, and links to heavier docs.

## Additional open-source tools to evaluate for supporting capabilities

Not yet selected or tested. Candidates only:
- Speech/transcript intelligence: whisper.cpp / faster-whisper / WhisperX (word timestamps, diarization) — weigh model size and RAM on a 16 GB M4.
- Shot detection and image analysis: PySceneDetect, ffmpeg filters, OpenCV/MediaPipe for framing, motion and face/subject tracking.
- Beat/rhythm analysis: librosa, essentia, madmom or an audio model for beats/downbeats/energy sections; verify license and practical installability on Python 3.15.
- Procedural graphics/3D: Blender (if obtainable), HeyGen HyperFrames, Remotion or other HTML/code-to-video renderers for alpha overlays, titles and 3D textures imported into Premiere. Need to verify what is installed and keep final assembly/edit in Premiere.
- QC: ffmpeg loudness/black/freeze detection, contact-sheet generation, subtitle timing checks, OCR/vision review. Every metric has limits; final quality still needs a human viewing on mute and with sound.

## Implications for the proposed product (not yet approved)

- Build an owned, portable, open-source **Premiere-native editorial studio** rather than a Cardboard clone or a new UI.
- Keep AGENTS.md as a compact constitution and entry point; let it route to versioned skills, taste profiles, and references loaded on demand.
- Treat factual evidence, the user's creative choices, and the agent's proposed ideas as separate kinds of information. Never silently promote a guess into a house rule.
- Standardize a project record: brief, reference notes, media inventory, transcript/scene analysis, story/edit plan, timeline versions, change log, QC reports, final deliverables, and a post-edit lesson inbox.
- Separate deterministic plumbing (preflight, probing, hashes, contact sheets, captions, loudness/black/freeze checks, file manifests, schema validation) from creative direction (story, rhythm, look, sound, 3D idea).
- Use a fresh-eyes critic pass before delivery, backed by the actual exported frames/audio, not the editing agent's self-assessment.
- Continuously improve via an append-only lessons ledger: capture project-specific lesson → validate with evidence → propose promotion to a taste profile/skill → bump version + changelog with user approval. AGENTS.md stays short and stable; learning compounds in versioned playbooks and tests.
- Publishing: root AGENTS.md + installable skill(s) + CLI helper(s) + docs + deterministic checks. The skill must be tested against baseline agent behavior and revised from observed failures, not just written as advice.

## Decisions that belong to the user

1. Primary format and first real project to anchor v0.1 (e.g., vertical social reel, YouTube long-form, cinematic product film); at least one reference the user genuinely loves and why.
2. Relationship to Cardboard: independent Premiere-native equivalent, optional use of user's authorized Cardboard as a first-cut step, or both.
3. Automation approach: strict Computer Use, or hybrid where an audited open-source Premiere bridge handles deterministic operations and Computer Use handles visual/UI work. Reusing a bridge requires installing/approving third-party software.
4. How much creative autonomy: approval of a brief/plan before editing vs autonomous first cut. Recommended default: brief + concept approval, autonomous craft iterations inside approved direction, approval before final export if anything material changed.
5. Computer Use access to Premiere has not been granted yet. The user needs to respond to the approval prompt before we can inspect or drive the live app.

## Research limitations

- Cardboard internals were not inspected or reverse-engineered; findings come from public docs, agent skill, recipes and changelog. Public claims were not independently benchmarked.
- Third-party repository capabilities are taken from current READMEs; their code was not executed on this Mac and no bridge was installed.
- Adobe API findings come from official docs and npm type declarations; no UXP/CEP call has been executed against the running Premiere.
- No creative reference videos were watched in this research pass. Inspo selection must happen with the user's first brief.

## Addendum — HyperFrames found in follow-up research (2026-12-17, round 2)

- [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) is a much larger adjacent open-source project than the initial shortlist captured: Apache-2.0, ~109k stars at inspection, actively updated 2026-12-17. README positions it as an agent-oriented AI video editor/framework that turns HTML/CSS/JS and seekable animations into deterministic MP4s, with a CLI, agent skills, a large catalog of reusable motion blocks, and Studio apps. Node >=22.19 and FFmpeg are listed requirements; this Mac has Node 22.23.5 and FFmpeg.
- Relevant published skills include `/hyperframes` (render contract/work loop), `/hyperframes-registry` (roughly 450 editable blocks/components: transitions, overlays, titles, kinetic type, captions, charts, maps, 3D, camera moves), `/reverse-any-video` (reconstruct a video as editable HyperFrames project, checked frame-by-frame), and `/style-sampling` (five named series styles including 3D explainers).
- Implication: HyperFrames is a strong candidate **asset forge** for generated kinetic typography, overlays, 3D/code-driven motion and animatics that we then place/edit in Premiere. It is not a replacement for the user's Premiere-native final edit. Its PR/README may overstate production proof; we would pin a version, inspect licenses of catalog blocks, and verify actual transparent/alpha export or a matte workflow before promising overlays. It also validates the publishing approach: concise skill + references + CLI + registry/examples. No HyperFrames package was installed or executed in this pass.
