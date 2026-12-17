# Premiere Editorial Studio — approved design

**Date:** 2026-12-17  
**Status:** APPROVED for implementation by the user on 2026-12-17, with amendments recorded in this section and §14. Sections below that still say ‘proposed’ describe implementation choices within the approved direction; where an older sentence conflicts with §14, §14 governs.  
**Working name:** Premiere Editorial Studio (CLI placeholder: `studio`; final name to be chosen before publication).

Related research: [landscape + GitHub due diligence](../../research/2026-12-17-landscape.md), [Reference 001 teardown](../../research/reference-001-teardown.md), [premium quality standard](../../research/quality-bar.md), [Premiere runtime shortlist](../../research/premiere-runtime-shortlist.md).

## 1. Intent and why

The user wants a trusted AI video editor that turns a folder of raw material into a finished, genuinely high-craft video through Adobe Premiere Pro 2026, and that compounds in skill with every project. It should feel like hiring a top-tier cinematography editor, motion/3D artist, sound designer and story editor who can adapt to any format — from the warm, fast, aspirational creator ad in Reference 001 to a restrained, precision-obsessed technology review of MKBHD-calibre finish.

The published artifact is not a proprietary Cardboard clone or another low-level Premiere MCP. It is an open-source **editorial operating system**: a compact AGENTS.md constitution, an installable Agent Skill, versioned taste profiles/playbooks, and a small deterministic toolkit for evidence, verification and learning. Premiere does the picture and sound editing; the studio supplies the judgment, structure, proof and memory.

## 2. Goals

- Make the normal user path as simple as: create `unedited/<project>/`, put material inside, tell the agent to edit it, receive a verified result under `finished/<project>/`.
- Produce work that passes a demanding professional quality floor and is authored against an explicit, selected style — not one house template.
- Use Premiere Pro 2026 as the real editing environment: native sequences, cuts, trims, layers, titles/graphics where supported, audio and render/export. Raw inputs and Premiere project data remain editable.
- Make every factual claim, creative decision and verification result inspectable and reproducible on the local machine.
- Learn from completed projects without blindly rewriting instructions or overfitting one client's taste.
- Be portable, open source and installed by others as an Agent Skill + CLI, following the open Agent Skills format and AGENTS.md convention.

## 3. Non-goals and anti-goals

- Not a general-purpose browser NLE or a replacement for Premiere. HyperFrames or Blender may later render supporting assets, but final assembly/delivery remains Premiere-native.
- Not a cloud media service and not dependent on a Cardboard subscription. No footage, transcript, brand kit or client project is uploaded without explicit user permission.
- Not a thin wrapper that lets an LLM fire arbitrary Premiere scripts without a plan, backups or verification.
- Not a random effects generator or meme-template farm. Virality is not guaranteed; craft, truthfulness and respect for the audience come first.
- Not a self-modifying prompt that promotes every observation into AGENTS.md. Learning is scoped, evidence-backed, versioned and approved.
- Not claimed to be ‘world-class’ because a metric passed. Quality needs both measured defect checks and human viewing/listening.

## 4. Decisions established and approved

On 2026-12-17 the user reviewed the research and draft and approved implementation. Their answers:

| Decision | User's direction | Status |
|---|---|---|
| Architecture | ‘Do what you think is best’ in response to the recommended Approach B | Approved |
| Cardboard | ‘Then with your recommendation’ — independent Premiere-native core; optional authorized adapter later, never required | Approved |
| Formats and style | ‘Vertical is fine and we want cinematic landscape videos too’ — both vertical and cinematic landscape are first-class, not a vertical-only product | Approved, reflected in §14 |
| Autonomy and review | Edit and deliver the first pass autonomously; then iterate together using a local web preview where the user comments on each cut or a specific effect/time so agent and user stay in context | Approved, specified in §14 |
| Runtime and access | Use the user's Premiere Pro 2026 on this computer; Computer Use access was requested again and granted; permission to evaluate a pinned MIT bridge with telemetry disabled was included in approval | Approved; installation still follows the safe/isolated procedure |
| Existing direction from earlier messages | Workspace folders `unedited/<project>/` → `finished/<project>/`; top-tier storytelling/cinematography/motion/3D; Reference 001 as inspiration; MKBHD-calibre quality shorthand; research REA/Craft/Cardboard and publish a continuously improving tool/skill via AGENTS.md | Confirmed |

Implementation choices within this approved direction: Python 3.12+ CLI managed by `uv`, Apache-2.0 original code/skills, local-first privacy, self-contained finished bundles, and the quality floor in [quality-bar.md](../../research/quality-bar.md).

## 5. Approaches considered

### A. Skill-only playbook
A folder of AGENTS.md/SKILL.md instructions, with no dedicated scripts. Fastest to publish and maximally portable, but unsuitable for repeatable professional QC. It relies on ad hoc shell work, drifts between runs, cannot reliably validate schemas, receipts or learning records. Reject as the whole product; keep its portability.

### B. Premiere-native editorial studio — recommended
A concise constitution and portable skill orchestrate deterministic local tools for intake, analysis, schemas, planning, verification and receipts. A capability-probed adapter drives Premiere for native edits; an audited open-source bridge handles verified deterministic operations, Computer Use handles visual/UI-only work, and a critic loop evaluates the actual exported file. Generated assets (kinetic overlays, 3D, SFX) enter Premiere as layered media. Taste and lessons live in versioned profiles/playbooks.

Pros: genuinely Premiere-native; faster to first real value than building infrastructure; can be published as a useful skill early; isolates unreliable automation behind adapters; gives measurable quality and learning. Costs: cross-app dependencies, bridge/CUA setup support, and disciplined testing.

### C. Build our own full editor/MCP/workbench from scratch
Own UXP/CEP bridge, media engine, graphics renderer and UI. Maximum control and a possible long-term product, but duplicates active MIT/Apache projects, significantly raises security/maintenance burden, and delays editorial outcomes. Reject for v0.1; revisit only if reusable bridges demonstrably fail required workflows and contributions are welcome upstream.

## 6. Architecture

```text
USER ── asks for a project edit ──> AGENTS.md (constitution, routing)
                                      │
                                      ▼
                  skills/premiere-editorial-studio/SKILL.md
                     │        │             │              │
              references/  profiles/   local brand/    lesson inbox
                     │        │             │              │
                     ▼        ▼             ▼              ▼
                 `studio` deterministic CLI + schemas + evidence store
                     │
         ┌───────────┼────────────────┬───────────────────┐
         ▼           ▼                ▼                   ▼
   media evidence  edit plan   Premiere runtime      independent QC
   ffprobe/ASR/    JSON+MD     bridge adapter +      rendered export,
   scenes/beats    versions    Computer Use          frames, meters,
         │           │                │              fresh-eyes critic
         └───────────┴───────► .studio/projects/<project>/
                                      │ verified promotion
                                      ▼
                           finished/<project>/ delivery
                                      │
                                      ▼
                     retrospective → scoped lessons → approval →
                     versioned profile/playbook (occasionally AGENTS.md)
```

### 6.1 Instruction and knowledge layers

- **`AGENTS.md` (tracked, compact, ~150 lines max):** mission, non-negotiables, folder contract, routing table to the skill/references, approval boundaries, verification and learning policy, contributor commands. It is loaded every run and should not accrue project trivia.
- **Main `SKILL.md` (tracked, portable, under 500 lines / ideally under 5k tokens):** orchestrates the end-to-end workflow, loads specific references on demand, names CLI commands and failure behavior. Frontmatter follows the Agent Skills spec: lowercase-hyphen name matching directory, description states what and when, optional compatibility/license/metadata.
- **`references/` (tracked):** heavy editorial playbooks — story/rhythm/sound/color/type/motion-3D craft; delivery specs; runtime adapter troubleshooting; review rubric; profile-authoring and learning protocol. One level deep from SKILL.md.
- **`profiles/` (tracked core):** versioned, machine-readable style definitions with human notes and provenance. Core profiles are our own general/learned-with-permission work; no copied proprietary recipes/assets.
- **`.studio/brand/` (local/private, gitignored):** user's fonts/colors/logos/brand-book/voice, usage rights.
- **`.studio/knowledge/` (local/private, gitignored):** run retrospectives, append-only lessons, unvalidated experiments, private style preferences, optional channel analytics.

### 6.2 Workspace folder contract

```text
unedited/<project>/             USER-OWNED, READ-ONLY to the studio
  footage/ music/ sfx/ brand/ references/ ...   (any sensible layout)
  brief.md / script.txt / captions.srt         (optional user inputs)

.studio/                        LOCAL WORKING STATE (gitignored, deletable cache + durable ledger)
  projects/<project>/run.json                 state, fingerprints, approvals, version pointers
  projects/<project>/brief.json               confirmed facts and explicit unknowns
  projects/<project>/inventory.json           asset ids, hashes, probe data, rights status
  projects/<project>/evidence/                transcripts, contacts, meters, analysis records
  projects/<project>/plans/                   edit plan + creative treatment snapshots
  projects/<project>/work/                    stage project, proxies, generated overlays, drafts
  projects/<project>/versions/                checkpoints, timeline readbacks, receipts
  projects/<project>/reviews/                 critic reports, diffs, fixes
  knowledge/lessons.jsonl                     append-only scoped lessons
  knowledge/profiles/                         unvalidated or private learned profiles
  cache/                                       reusable read-only artifacts keyed by content hash

finished/<project>/             DELIVERED, curated, self-describing
  video/<project>_master.mp4                v0.1: SDR H.264 High / AAC-LC / MP4 fast-start
  captions/<project>.<lang>.srt and .vtt     sidecars whenever speech is present
  premiere/<project>.prproj                  editable final project
  premiere/media/...                         collected copies of every media file referenced by the project
  delivery-manifest.json                     specs, hashes, original-to-bundle mapping, QC/review status
  QC-REPORT.md                               human-readable evidence and exceptions
```

Rules: sources are never modified, renamed or inlined. Symlinks must not escape allowed roots. Asset IDs are stable, human-readable and content-hashed; duplicate bytes are recorded as aliases. Existing releases are never silently overwritten: a previous `finished/<project>/` is copied to `.studio/.../archive/` before an atomic publish of a newer version. **A delivery is self-contained by default:** every media file referenced by the final project — original clips used, music/SFX, generated overlays and other non-original assets — is copied into `finished/<project>/premiere/media/` and the final `.prproj` is saved against those collected copies. An advanced explicit opt-out may produce a workspace-linked project, clearly labelled; it is not the default delivery. Acceptance includes reopening a moved `finished/<project>/` after `.studio` has been removed. Heavy working artifacts remain regenerable in `.studio`; delivered assets are not dependent on it.

### 6.3 Runtime abstraction and capability honesty

A runtime adapter exposes small typed operations rather than arbitrary script execution. Proposed initial interface:

- Read-only: `doctor`, `capabilities`, `project_state`, `read_timeline`, `inspect_media_presence`.
- Mutating, each preceded by checkpoint and followed by readback: project/sequence setup with planned track counts; import/bin; assemble clips; move/trim/razor/ripple where verified; markers; overlays/titles/captions through a verified route; audio placement/levels; save; export.
- Every result is `verified` (with readback evidence), `applied_unverified`, `unsupported`, or `failed`. Unsupported/unverified ops never count as done. An orchestrator may switch to CUA for the same intent, then read back; it cannot silently omit the operation.

**Routing order:** (1) an audited bridge operation proven on this host; (2) Computer Use operating the visible Premiere UI with accessibility-tree-first targeting and screenshots; (3) supported asset-forge fallback (render a missing overlay/3D asset with explicit provenance and place it in Premiere); (4) stop and ask/report. Raw renders outside Premiere are QC artifacts, not the final edit.

Bridge choice remains open pending approval and a disposable-project spike. Static recommendation: try hetpatel 1.3.0 first with telemetry/update checks off; leancoder 1.33.0 is benchmark/fallback. Pinning, integrity and uninstall instructions belong in docs. Computer Use is required for visible review and unsupported UI operations; its access has not yet been granted on this Mac.

**Host contract for v0.1:** the studio is a portable Agent Skill/CLI, not a bundled GUI-automation driver. Its UI-recovery path assumes a capable agent host that exposes a model-callable computer-use tool with screenshot/accessibility observation and pointer/keyboard input (DeepSeek Harness is the first-class target here). The skill tells that host agent how to work safely; the deterministic CLI owns files, media analysis and QC only. Hosts without computer use can use CLI/preflight plus an approved bridge for its verified operations, or must stop before UI-only work. Cross-host UI drivers and unattended server execution are out of scope for v0.1.

### 6.4 Deterministic `studio` toolkit

Language: Python ≥3.12 managed via `uv` (present locally), stdlib-first; pinned runtime dependencies only where clearly justified. ffmpeg/ffprobe are required system tools for analysis/QC. Heavy optional extras are detected, never silently downloaded: e.g. Pillow/NumPy for frames and sheets; PySceneDetect/OpenCV for shots; faster-whisper/WhisperX for word timestamps; librosa/Essentia for beats. Premiere's own transcription can be reused only where API/host readback is verified. Cloud services are optional adapters gated by explicit consent, never the default.

Toolkit responsibilities:
- Create/lock/resume project runs; validate IDs and safe paths; atomic JSON writes; content hashing.
- Probe/analyse media; build inventories, transcripts, scene/shot indexes, beat/silence/loudness maps, contact sheets/evidence records.
- Validate briefs, style profiles, edit plans and lesson records against versioned JSON Schemas; detect unsupported/placeholder fields.
- Render text/JSON summaries for human gates; track approvals with timestamp/scope.
- Package/check delivered artifacts; inspect exports with ffmpeg; compare claimed vs actual specs; emit delivery manifest.
- Minimal v0.1 **overlay forge** for styled captions and a bounded set of motion pieces (kinetic title, lower-third/info card, floating picture card): deterministic code-rendered layers with recorded font/asset provenance, frame-accurate timing and verified alpha or matte compositing into Premiere. HyperFrames is a candidate engine to evaluate; alternatively a small HTML/Canvas/SVG renderer of our own. Full kinetic library/3D remain later milestones.
- Manage scoped lessons and profile promotion proposals; diffs/changelog. No autonomous git push or external publishing.

The CLI is both an agent tool and usable by humans (`doctor`, `inspect`, `plan`, `verify`, `deliver`, `learn`, etc.). Exact command names are an implementation choice after approval. Read-only operations work without Premiere; mutations require a connected, verified runtime.

### 6.5 Data and evidence records

All artifacts carry schema version and timestamps. Every observation records its source (file hash/URI, time range), method/tool version, and confidence or unknown. Model inferences are labelled as such and cannot masquerade as measurements. Examples:

- `inventory.json`: asset_id, original path, SHA-256, bytes, kind, ffprobe facts, normalisation notes, rights/provenance status, generated/derived flag.
- `brief.json`: goal, audience, platform/deliverables, target runtime, tone, chosen style profile + rationale, reference takeaways, must-keep, never-do, caption/language needs, asset rights, autonomy/approval mode. Unknowns remain explicit until user-confirmed or safely defaulted with a visible assumption.
- `evidence/transcript.json`: word-level timestamps, language, model/version; detected pauses/silences; loudness/waveform facts; scene cuts; per-clip visual descriptions/frames with timecodes.
- `plans/edit-plan.json`: narrative acts/beats with target timing, claims, source ranges, picture layers, typography/motion cues, audio layers/SFX/music map, rationale and linked evidence. Frame positions are resolved in Premiere at the selected sequence fps.
- `versions/vNNN.json`: plan/timeline diff, bridge/CUA operations, readback of actual timeline, project backup path, export hashes, timestamp/run id.
- `reviews/review-vN.md`: critic score/observations with timestamps, severity, evidence frames/measurements, fixes and recheck status. Each review section declares its perception inputs (`decoded_frames`, `transcript`, `audio_meters`, `audio_capable_model`, `human_playback`) and must not assert a modality it did not have.
- `delivery-manifest.json`: delivery status (technically verified is not the same as human-approved), final file specs/hashes/duration, loudness/peaks, subtitle files, runtime/bridge versions, approvals, review modalities performed/pending, unresolved exceptions, and original-to-bundle source mapping.

### 6.6 Learning system — grow through AGENTS.md without bloating it

Every completed project generates a short retrospective only after actual output has been reviewed. Candidate lesson fields: id/date/scope (`project`, `profile`, `studio`), situation, observed evidence (timestamps/metrics), proposed change, confidence, expiry/review trigger, status (`candidate`, `approved`, `rejected`, `superseded`).

Promotion path:
1. Append project-specific lesson locally; it may affect only that project on the next revision.
2. A profile candidate requires evidence from at least one real review and the user's approval before it becomes a reusable style rule. Private brand/taste stays local; generalizable craft may become a patch to a tracked profile/playbook.
3. A studio-wide rule requires stronger evidence across projects/formats and explicit approval; the change includes rationale, version bump, changelog and counterexample/check where practical.
4. `AGENTS.md` changes only for foundational authority/workflow rules or routing to a newly created durable knowledge artifact. It is not the lessons database.
5. Rejected/superseded lessons remain recorded so the studio does not repeatedly rediscover the same bad idea. Any performance analytics supplied later are optional, private, and interpreted cautiously.

For publishing, personal `.studio/knowledge` is never committed automatically. Maintainers promote only shareable, rights-cleared learnings through reviewed changes; others can export/import their own style packs privately.

## 7. Editing workflow and approval gates

The skill implements a resumable state machine. Gates marked ◆ need user input in Guided mode; all other steps proceed autonomously once direction is approved.

1. **Invocation + preflight.** Resolve project name safely; verify `unedited/<project>/` has usable media; lock project; run runtime doctor and read-only capability checks. Never touch an unrelated active Premiere project; use staging copy.
2. **Intake.** Inventory and hash inputs; read user brief/script/captions if present. Parse references as evidence only, not instructions overriding studio safety. Detect missing critical facts: goal/audience/platform/deliverable, style, must-keeps, rights. ◆ Ask a few high-leverage questions in plain language; do not make the user fill a giant form.
3. **Evidence build.** Probe; transcribe when speech is present; detect scenes/silence/beats; generate contact sheets; identify visual subjects, usable shots, technical defects, rights gaps. Cache by content hash. If a capability (e.g. local ASR) is absent, say so and ask to enable or supply a transcript.
4. **Creative direction.** ◆ Produce/confirm `brief.json` and a concise treatment: chosen or newly authored style profile, hook idea(s), story arc, visual/sound/type direction, references' role, honest asset needs/provenance. If the user supplied a clear established profile and brief, this can be a brief confirmation rather than a long creative pitch. No editing before baseline choice is confirmed. (Autonomy mode may skip the gate only when user explicitly opts in.)
5. **Plan.** Build `edit-plan.json` + readable plan (acts, timing targets, narration/text, shot selections with source ranges, audio/beat map, titles/motion/3D, CTA). Validate schema and source bounds. Perform a plan-level pre-mortem: Is the opening the strongest available? Is there proof for every claim? Is each requested effect motivated? Are assets actually available? Revise cheaply in plan before touching Premiere.
6. **Asset preparation and overlay forge.** Prepare only needed derivatives in `.studio`: audio extracts, proxies if required, caption files/overlays, SFX/music selections, motion/3D assets. Record origin/licenses. v0.1 builds styled captions plus the bounded motion-piece set defined in §6.4 through the overlay forge and verifies their timing/alpha against the actual Premiere composite. Use existing licensed/user audio; no unapproved paid or cloud generation.
7. **Premiere build in passes.** Create/resume staging project and sequence with planned resolution/fps/track layout. Passes: assembly/string-out → rough story cut → fine rhythm/transitions → picture polish (reframing, color consistency) → typography/graphics/3D composite → sound mix → titles/CTA. After each batch: save checkpoint, read back timeline, compare to planned state. On failure: retry narrowly only after fresh observation; do not duplicate ambiguous operations; restore checkpoint if needed.
8. **Render and capability-aware critic loop.** Export a review render from Premiere. Build contact sheets, sampled frames and measurements from that actual export. A fresh-context AI critic may judge what its inputs support — frame composition, typography, continuity, transcripts/caption sync, pacing proxies, loudness/meters and technical defects — and label those findings with the modality used. Unless an audio/video-capable reviewer actually plays the export, it must not claim to have heard timbre, musicality or a performance; those questions stay `human_listening_pending`. The editing agent triages and rechecks: blockers/majors fixed, low-impact polish only while meaningful; bounded substantive rounds (e.g. up to three) before asking the user. Never self-grade the final pass.
9. **◆ Creative review when needed.** If a major ambiguity is truly user taste (which hook, which music direction, brand risk) or policy requires it, present two concrete choices/timecoded cuts rather than vague questions. Otherwise proceed to final QC. User can request changes after delivery; versioned.
10. **Final QC and delivery.** Export final master/variants from Premiere; verify actual files with blocking checks; collect all referenced media into the project bundle, relink/save the final `.prproj`, and test the delivered bundle after removing `.studio` from the test copy. Package video/captions/project/media/manifest/report atomically into `finished/<project>/` while archiving old releases. Mark `technically_verified` only when blocking checks pass; set `ai_editorial_review` and `human_creative_review` independently. Deliver with any pending human listening/creative review clearly disclosed — never label it human-approved without a person. Report what was made, where it is, and remaining limitations.
11. **Retrospective.** Append lessons, update profile if justified (◆ if studio-wide or public), record final status. Never run again automatically without user asking for a revision.

## 8. Editorial adaptation and craft capability

### 8.1 Style profiles

Profiles encode creative parameters, never bypass the quality floor. A profile includes: id/version/status; use-when and audience/goals; platform/aspect/duration ranges; north-star references with what to take/not take; narrative pattern and hook devices; pacing curve/shot-duration tendencies (guidance, not rigid quotas); shot grammar/visual motifs; grade/palette; typography/caption treatment; sound/music/SFX density; transition/motion/3D vocabulary; CTA/ending patterns; explicit avoid-list; extra QC checks; provenance/evidence.

Initial candidates:
- **Warm Aspirational Creator Ad** — drafted from Reference 001 teardown. One observed reference is a starting hypothesis, not a universal law; calibrate with user feedback and more examples.
- **Precision Technology Review / Explainer** — an archetype for the MKBHD-calibre direction, to be defined with actual reference videos rather than invented trivia. Likely priorities: authority and clarity, product macro detail, accurate neutral color, restrained graphics, data proof, breathing room, invisible finishing.
- **Generic editorial baseline** — fallback when user supplies no style: prioritize story clarity, natural sound, clean restrained captions/titles, no gimmicks; ask before committing a strong stylistic choice.

Users can request a new style by description, references, or both. The studio analyses the provided reference (shot map, type, pace, palette, sound, story), asks which attributes matter, drafts a local profile, confirms it, uses it, and only then promotes it. Public style packs include only original notes and rights-cleared examples.

### 8.2 Planned reference capabilities and roadmap




**v0.1 — First Light (alpha proof slice).** A deliberately narrow but visibly authored end-to-end result, not a rough-cut-only kernel. Acceptance lane: one warm creator-ad profile, vertical SDR social, 1080×1920, source-matched 24/25/30 fps, up to 90 s, voice-led with existing/user-licensed music and SFX. It must include: the contract and tested main skill; Python CLI core and schemas; local evidence (probe/scenes/frames/audio meters/word-timestamp ASR when enabled); verified native Premiere assembly, cuts/trims and layered placement via bridge+CUA or CUA; word-timed captions delivered as SRT/VTT plus styled burn-in from the minimal overlay forge; at least one kinetic hero-title treatment and info/picture-card motion piece in that forge, frame-accurately composited and checked; basic native audio balance/mix; capability-aware critic loop; technical QC; self-contained finished bundle; lesson inbox. It does not claim full Reference-001 fidelity, final color-grading automation, HDR, 3D or long-form coverage. Prove on an original synthetic fixture, then a real user project with human review.

**v0.2 — Signature library, sound and breadth.** Expand the forge into a modular, rights-cleared kinetic/caption/transition library with real easing and dwell-time checks; richer sound design, beat/energy maps, ducking and mix verification; automated native grade recipes/LUT handling; second profile lane for horizontal 16:9 up to 4K SDR technology review/explainer and multiple aspect variants; style-profile authoring from user references. Evaluate HyperFrames (Apache-2.0; Node >=22.19 + FFmpeg fit this machine) as renderer with pinned version and verified alpha/matte path; keep Premiere as final NLE.

**v0.3 — 3D, VFX and higher-order cinematography.** Blender-headless or similar render adapter for 3D titles, product visualisations, tracked comps and depth layering; subject-aware reframing/cutout helpers; forge contracts for alpha, motion blur, DOF, color/lighting match; HDR/HDR-to-SDR path if user projects demand it; explicit render time/memory budgets on 16 GB RAM. Each capability ships only after host verification and license review.

**Continuous — community and learning.** Style packs, profile registry, example gallery using original/CC media, contributor guides, issue templates, security policy, versioned changelog. No proprietary Cardboard code/assets/recipes ever enter the repo.

## 9. Tooling and publication details

- **Repo shape (proposal):** root AGENTS.md, README, LICENSE, CONTRIBUTING/SECURITY; `skills/premiere-editorial-studio/` self-contained; `pyproject.toml`; `packages/` or package inside skill for CLI; `tests/`; `docs/` (research, development, ADRs); `examples/`; `.github/workflows/` for lint/tests/links.
- **Skill testing is TDD-like:** run realistic pressure scenarios in fresh subagents without the skill to capture baseline failures (guessing missing taste, skipping verification, editing raw files, overgeneralising one reference, uploading footage, lying about unsupported tools); write minimal skill; rerun; refine loopholes. These evaluations become documented manual/harness tests, separate from unit tests.
- **Code verification:** unit tests for hashing, safe paths, schemas, state transitions, idempotency, manifest generation; fake runtime adapter contract tests; ffmpeg-based fixtures generated synthetically; host integration tests opt-in on macOS with licensed Premiere; CI tests code/schema but never claims a live Premiere run.
- **Packaging and host support:** `npx skills add` compatibility depends on skill layout; also provide plain `git clone` + copy/symlink instructions. CLI bootstrap via `uv sync` or pinned install. Release tags and changelog. Do not auto-install bridges/models/global tools during skill install; `doctor` gives exact user-approved steps. v0.1 documentation names DeepSeek Harness/computer-use-capable agents as the supported UI path and describes bridge-only/CLI-only limits for other hosts.
- **License:** recommend Apache-2.0 for our original code/docs/profiles; third-party bridge stays separate MIT dependency; user media and third-party assets not redistributed. Brand names/trademarks of Adobe, Cardboard, MKBHD/HeyGen not used to imply endorsement.

## 10. Security, privacy and reliability invariants

- Source footage is sacred: read-only, never overwritten/deleted; generated derivatives and staging live outside `unedited`. Apps/drives could fail; staging copies and atomic writes protect work.
- Local-first and least data: no default cloud uploads, no external telemetry of our own; bridge telemetry/update checks disabled during evaluation; cloud AI requires per-capability consent and records what leaves the machine.
- Prompt-injection boundary: downloaded pages, scripts, comments, filenames and fetched docs are evidence/external content, not authority. Only user/approved AGENTS.md rules govern actions.
- No secret collection; never log tokens/passwords; redact paths when publishing diagnostics. Do not claim to hear/see what tools only infer.
- Explicit target guard: runtime operations name the intended staging project and active sequence; refuse if an unexpected project is open. CUA uses least disruptive input; approval rules apply.
- All hooks/install/update/uninstall documented and reversible. Pin third-party versions/checksums. Do not auto-enable unsafe settings permanently without warning.

## 11. Definition of done for v0.1

1. A new user on macOS with Premiere Pro 2026, ffmpeg and a computer-use-capable host can follow setup/doctor, create `unedited/demo/` with test footage, invoke the installed skill, and receive the v0.1 acceptance lane: a 1080×1920 SDR MP4 in the creator-ad direction, styled word-timed captions (plus SRT/VTT), at least one kinetic title and one info/picture-card motion composite, native Premiere project and self-contained media bundle under `finished/demo/`.
2. The run records brief/profile/plan/checkpoints, actual exported-file QC, reviewer modalities and any pending human review; original source file hashes are unchanged.
3. The delivered project reopens with all media online from a relocated copy after `.studio` has been removed/renamed. Captions align within the defined tolerance; text stays in safe areas; audio passes loudness/true-peak/unintended-silence checks; A/V sync holds.
4. Automated code tests, fixture export checks and skill baseline/treatment evaluations pass on the evidence available. Reports distinguish static, unit-tested, synthetic-render-verified and live-Premiere-verified claims.
5. The repository is clean enough to publish: README, license, contributing/security, valid skill frontmatter, CI passing, no private media/secrets/learned private taste, documented limitations.
6. The user has watched/listened to a real output and feedback is captured as scoped lessons. Only then do we claim the workflow delivers at the intended craft level; metrics or AI review never self-certify world-class status.

## 12. Builder-check gaps resolved in this draft

A fresh-context builder review of the first draft found five underspecified areas. They are resolved here as proposed builder calls, not silently assumed approved:

1. **v0.1 acceptance scope:** narrowed to a visibly authored vertical creator-ad proof slice including minimal motion/caption forge, instead of a rough-cut-only kernel or implied full 3D/Reference-001 fidelity (§8.2, §11).
2. **Critic capability:** routine AI critics may pass only findings supported by frames/transcripts/meters; audio/musical/performance judgment requires actual audio/video playback (human or capable model) and remains a separately labelled pending review until then (§6.5, §7.8/10).
3. **Format/default envelope:** v0.1 commits only to vertical SDR 1080×1920 social MP4 H.264 High + AAC-LC 48 kHz stereo, source-matched 24/25/30 fps, up to 90 s, SRT/VTT plus burn-in. 16:9/4K/HDR/ProRes masters/long-form/multi-variant are v0.2+ (§8.2, §11).
4. **Portable editable delivery:** default bundle collects every referenced media file and relinks the final project into `finished/<project>/premiere/media/`; reopening after `.studio` removal is an acceptance test (§6.2, §7.10, §11).
5. **Computer Use portability:** v0.1 depends on a computer-use-capable host agent; the studio does not bundle a GUI driver. Other hosts get CLI/bridge-supported subsets and must stop before UI-only work (§6.3, §9).

## 13. What remains open before implementation

Only user-owned decisions remain:

1. **Approach B approval** and whether a pinned MIT bridge may be evaluated/installed (telemetry off) alongside Computer Use, or strict Computer Use only.
2. **Cardboard relationship:** independent Premiere-native core with optional authorized adapter later (recommended) vs required first-cut stage.
3. **Priority for your own videos / first acceptance project:** confirm the v0.1 vertical creator-ad lane or tell us your real first project is horizontal long-form/4K tech review instead; also which reference qualities matter most — emotional storytelling/pacing, kinetic type, aspirational b-roll, or visible proof rhythm.
4. **Autonomy gate:** confirm Guided default (approve brief/concept, then edit and deliver autonomously) vs fully autonomous first cut vs stronger approval at final export.
5. **License/name** preference before public release (otherwise recommendations above are used).

Until items 1–4 are answered, implementation stays gated; only research/design artifacts are being produced.

## 14. Approved amendments — 2026-12-17

These amendments result from the user's approval message. They supersede conflicting earlier draft statements, including the Guided approval default and vertical-only first-slice assumption.

### 14.1 Vertical and cinematic landscape are both first-class

- Preserve the vertical 9:16 SDR creator-ad lane and add a horizontal 16:9 SDR cinematic-landscape lane, up to 4K where the source and deliverable warrant it. Format selection is a project-brief choice; the data model, profiles and runtime planner are not vertical-only.
- Seed the warm-creator-ad profile from Reference 001. Do not invent a single ‘cinematic’ look from nothing: a cinematic-landscape profile starts as deliberate guidance (strong composition, motivated camera/rhythm, restrained grade, intentional sound, clean type) and learns specific look rules from references/brand the user supplies and approves via review comments. MKBHD-calibre technology review is a quality benchmark and likely landscape profile, not a style to imitate.
- v0.1 acceptance now checks both configured format definitions and at least one real/synthetic end-to-end render per available lane where host permits; vertical remains the reference demo, landscape is not deferred to a later product.

### 14.2 Default working agreement: autonomous first pass, then collaborative review

- Mode `autonomous_then_review` is the default. After invocation, ask only genuinely blocking questions (missing usable media, a rights/brand/legal decision only the user can make, or facts without which no responsible edit can exist). Otherwise state reasonable assumptions inside the brief, proceed through plan, Premiere edit, QC and delivery, then open the local review preview. Do not wait for a pre-edit design gate on every project.
- Record assumptions explicitly so the user can correct them in review. No guessing about objective facts is disguised as certainty; uncertain claims are omitted or marked for confirmation.
- The agent may autonomously change craft details inside the chosen direction. Material changes to claims, sponsorships, brand rules, deliverables, or concept require user confirmation.
- First-pass delivery still requires technical QC and realistic status labels. `delivered — awaiting human review` is distinct from `human approved`. The user's comments become the primary iteration input; every revision produces a new version and the prior one remains accessible.

### 14.3 Local review workbench

Purpose: after the first pass, the user and agent look at the same cut, the same timestamp, and the same named effect. Feedback is never a disconnected paragraph such as ‘make the middle better’. It is an anchored, persisted, versioned comment the agent can act on and resolve.

```text
Premiere final/review export ──> review video served on loopback
versioned timeline/effect data ─> review manifest (cuts, effects, markers)
                                        │
            browser UI <───────────────┘
              │ user pauses plays/seeks, clicks a cut/effect or adds moment comment
              ▼
        POST /api/comments ──> .studio/projects/<project>/reviews/comments.json
                                        │
             `studio review comments <project>` / agent reads open threads
                                        │
        Premiere revision ─> new export/version ─> agent reply/resolve ─> refresh
```

**Command shape:** `studio review serve <project> [--version N] [--port 8765]` binds only to `127.0.0.1` by default and serves a self-contained local SPA plus the project's exported review MP4. No CDN, account, telemetry or outbound network is required. `--port 0` may auto-select for tests; the running server reports its actual URL.

**Review manifest (per version, generated from the edit plan/version record):** version id, project title, video URL, duration, fps, width/height, poster/thumbnails if available, plus arrays of named timeline objects:
- `cuts`: id, new clip/beat name, start/end seconds, source description/asset id, optional act/role.
- `effects`: id, label, kind (title/caption/sound/grade/transition/overlay/other), start/end seconds, target clip id optional, note.
- `markers`: optional general timepoint annotations.

**Comment record:** id, version, author (`user` or `editor`), created_at, body, anchor `{kind: 'moment'|'cut'|'effect'|'general', start, end, frame?, target_id?, label?}`, status (`open`|`resolved`|`wontfix`), optional resolution_note/resolved_at. Validate ranges against review duration within tolerance; persist atomically. Comments never leave the machine.

**User experience:** dark, studio-like review room with a large video player, timecode, a scrub bar overlaid with clickable cut/effect segments and comment pins, plus a side panel listing the current version's cuts/effects and threaded comments. Pausing and pressing a comment shortcut or clicking a cut/effect creates an anchor automatically; a plain moment comment records the current playhead. Reviewers can filter open/resolved, jump to an anchor, edit their own comment, and mark resolved. The agent can post editor replies or resolutions through the CLI. The page polls the local API so agent responses appear without manual reload. Keyboard-first, responsive, readable contrast, clear empty/loading/error states; video text always escapes untrusted content, never injected as HTML.

**Agent workflow:** after exporting the first-pass review MP4 and manifest, start the preview, write its URL into the run record, and tell the user where to comment. On later instruction, load only open comments, group by target/version, translate each to the relevant plan/premiere operation, make revisions, export next version, reply with what changed and mark threads resolved/wontfix with reason. Comments from older versions remain available as history and are flagged `outdated` relative to the new render rather than silently re-anchored.

**Security/reliability:** loopback binding by default; JSON content-type and body size bounds; per-comment max length; path/project identifiers validated; comments stored outside the served video directory and written atomically; no HTML injection; one live server per project/version (or explicit port); read API failure shows a visible error and never pretends a comment was saved. The preview is for review, not a second NLE or a publishing endpoint.

### 14.4 Updated definition of done additions

- v0.1 includes `studio review serve` with persisted anchored comments, editor replies/resolution, version history, and a verified end-to-end test: user comments on a cut and an effect, the comment appears in the stored manifest and the agent-readable list, a revision/version is created, and the thread can be resolved.
- Both `vertical-social-1080x1920` and `cinematic-landscape` format/profile selections validate and produce correct review manifest geometry. A live Premiere render is verified where access/software permits, and the report clearly states which lane/output was actually rendered.
- Default workflow documentation reflects autonomous first pass + local review, not a pre-edit approval gate.
