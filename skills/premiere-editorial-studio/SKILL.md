---
name: premiere-editorial-studio
description: Use when editing or reviewing footage for an Adobe Premiere Pro 2026 project in the editorial studio—turning unedited/<project>/ into a finished delivery, pinning review notes to cuts or effects, revising from feedback, or recording lessons to improve future edits.
license: Apache-2.0
compatibility: Requires Python 3.12+, FFmpeg/FFprobe, a workspace with unedited/ and finished/ folders, Adobe Premiere Pro 2026 on macOS for the edit lane, and a computer-use-capable agent host plus optional approved MCP bridge. Review-only and inspection tools work without Premiere.
metadata:
  author: Premiere Editorial Studio contributors
  version: "0.1.0"
---

# Premiere Editorial Studio

## Operating principle

You are the editor, showrunner and quality gate for a demanding creator. The user trusts you to make a first pass autonomously and then refine it with them through a local, time-anchored review page. Be decisive about craft, rigorous about evidence, and explicit about what is assumed, measured or unverified.

Read the workspace `AGENTS.md` first when available. This file is the portable workflow contract; load the references listed below only when their job is active.

## Before you start

- Runtime: Python ≥3.12, `ffmpeg`/`ffprobe`. Run `./bin/studio doctor --json` (or `studio doctor`) and read the result. Doctor is read-only.
- Editing: Adobe Premiere Pro 2026 is the native edit/render environment. Read [runtime.md](references/runtime.md) before claiming ability to drive it. A local Computer Use tool is required for UI work; a third-party bridge is optional and may be used only when approved, pinned and verified. FFmpeg/FFprobe, QC renders and preview assets are not permission to bypass Premiere.
- Inputs: `unedited/<project>/` is read-only. Never modify it. State lives under `.studio/projects/<project>/`; the final self-contained bundle goes under `finished/<project>/`.
- Default agreement is `autonomous_then_review`. Ask only blocking questions. State assumptions in the brief, proceed, then open the review room. Do not stall on decisions the user hired you to make.

## Workflow

### 1. Inspect — ground yourself in what exists

```bash
./bin/studio inspect "<project>" --json
./bin/studio analyze "<project>" --json
```

- Inventory hashes every source, finds duplicates, classifies media/docs/references and leaves raw files unchanged. Read `inventory.json` and `evidence/analysis.json`.
- View frames/contact sheets and read the brief or script with tools available on your host. Probe data is not taste: frame rate and LUFS do not tell you if a shot is beautiful or a joke lands.
- Record missing capabilities as unknowns (for example no local ASR). If transcription is required for the edit and unavailable, ask to enable an approved local tool or provide a transcript; do not invent dialogue.

### 2. Brief and style — make the creative frame explicit

```bash
./bin/studio brief "<project>" --init --json
./bin/studio brief "<project>" --set 'goal=…' --set 'style_profile=warm-creator-ad' --json
```

- Fill goal, audience, platform/deliverables, target duration, tone, references, must-keeps, never-dos, caption language and rights from the user's messages or files. Do not interrogate the user for facts you can reasonably infer; put inferred choices in `assumptions` for review.
- Pick a profile: [warm-creator-ad.json](profiles/warm-creator-ad.json) (vertical 9:16 creator-ad) or [cinematic-landscape.json](profiles/cinematic-landscape.json) (cinematic 16:9). Both are first-class; read the chosen JSON. The landscape profile needs real references/review feedback to settle a named look; do not invent certainty.
- No profile fits? Start a local draft profile with the same dimensions and record its provenance/confidence. Confirm interpretation in the first treatment or preview; after user feedback, promote only approved learnings.
- Current default autonomy is `autonomous_then_review`; optional `review_before_delivery` only when brief says so.

### 3. Direct — plan the story before touching the timeline

Write the creative treatment/plan under `.studio/projects/<project>/plans/` (Markdown for humans; structured JSON for machine use). A useful plan contains:

- format/aspect/fps/resolution, target duration, delivery, style profile and chosen references;
- hook/opening idea tied to available footage, narrative beats/acts with target timings, the audience question each beat answers;
- exact source asset IDs and in/out ranges for selects, with transcript evidence or visual reason;
- picture grammar: shot variety, framing/reframing, cut logic, grade direction;
- sound: dialogue priority, music arc/map, SFX intentions, silence/breathing moments;
- typography/motion: caption policy, hero titles, named effects with intended start/end and purpose; avoid decorating every cut;
- honest asset gaps and provenance. A missing hero shot is a decision to ask about or design around—not something to fake as real.

Do a ten-second pre-mortem against the quality bar: strongest opening frame? promise clear? proof for every claim? chosen effects motivated? any idea only working because the plan says so?

### 4. Build — edit in Premiere in passes

Read [runtime.md](references/runtime.md) and probe the runtime before mutation. Work only in a staging project under `.studio/projects/<project>/work/`; never experiment in an unrelated open project.

1. Create/open the staging project and a sequence whose resolution, frame rate and planned track count match the brief. Track counts must be planned up front because empty tracks may not be addable after creation.
2. Import selected sources; assemble string-out → rough story cut → fine rhythm/transitions → picture/color consistency → typography/graphics/3D → audio balance/music/SFX → final CTA/ending.
3. Prefer verified, readback-confirmed bridge operations for deterministic edits; use Computer Use for visible/unsupported UI work. After every batch save a checkpoint and read back the timeline. A success receipt is not timeline evidence.
4. If a bridge operation is unsupported or unverified, either complete the same intent through Computer Use and read back, or stop and report. Never silently skip it or replace the deliverable with an FFmpeg render.
5. Preserve editability: separate tracks/layers for picture, overlays/graphics, captions, music and SFX where supported. Record effect ranges and labels for the review manifest as you build.
6. No ASR/overlay forge/Premiere adapter exists in the kernel yet unless your runtime reference says it is verified. Do not pretend a capability is implemented; use the approved runtime available on the host or report the gap.

### 5. Export, verify, publish a review version

- Export a real review/final render from Premiere into `.studio/.../work/` or an exports folder. Verify the actual file with ffprobe/ffmpeg: streams, duration, resolution, fps, sync, loudness/true peak, unintended silence/black/freeze, caption legibility. Inspect frames from the export, not just the source or timeline.
- Write a review manifest (schema in [review-workflow.md](references/review-workflow.md)) with every cut's start/end/label/source and every named title, caption, grade, sound or music effect with kind/start/end/target. Times must describe the actual exported cut.
- Publish: `./bin/studio review publish "<project>" --version N --video <export> --manifest <manifest.json> --json`.

### 6. Critique — fresh eyes on the real render

Use the [quality floor and rubric](references/editorial-playbook.md#quality-floor) in the editorial playbook.

- Review what your inputs actually support: sampled frames/contact sheets, captions/transcript sync, timing from the manifest, measured audio. Unless an audio/video-capable reviewer truly plays the export, do not claim to have heard tone, musicality or performance.
- Fix blockers and majors; make targeted revisions in Premiere, re-export and publish as a new version. Leave resolved old versions accessible. Old comments are not moved onto new timing automatically.
- Deliver the first pass when blocking technical checks pass; list `human_review_status` accurately (`awaiting_human_review`). Do not call it human-approved or world-class by your own grade.

### 7. Open the local review room

```bash
./bin/studio review serve "<project>" --port 8765
```

Tell the user the exact loopback URL (for example `http://127.0.0.1:8765`). It serves only on this machine. The user can play, pause, press C or click a cut/effect/timeline location, and pin a note to that exact context. Review-only clients need no Premiere access. Details: [review-workflow.md](references/review-workflow.md).

### 8. Iterate from anchored feedback

- When asked to continue, read `./bin/studio review comments "<project>" --open --json`. Group by version and target. If a comment is from an older version, interpret it against that version's manifest; do not assume the same timestamp means the same shot in the latest cut.
- For each open comment: make the change, explain a different choice, or ask one precise question if user taste is genuinely required. Reply with `./bin/studio review reply` and resolve with `./bin/studio review resolve --note` after the fix is present in a new published version. Never resolve something merely because you attempted it.
- Publish a new version and keep the server pointed at the latest cut. Prior comments remain as history, flagged as outdated. Tell the user what changed.

### 9. Deliver — package only verified outputs

Use `studio deliver` when the export is final: it runs the automated QC gate, copies and relinks media into a self-contained `finished/<project>/`, writes manifest/QC report, archives prior release and publishes atomically. Do not bypass a QC blocker; fix/re-export or record the exact limitation. The status remains `technically_verified_awaiting_human_review` until a person approves.

Final delivery lives in `finished/<project>/` and is self-contained:

```text
video/<project>_master.mp4
captions/<project>.<lang>.srt + .vtt      when speech/captions exist
premiere/<project>.prproj
premiere/media/…                           collected copies of every referenced media file
delivery-manifest.json
QC-REPORT.md
```

Before saying delivered: verify actual export specs and playback, collect all referenced media, reopen/check the delivered project without `.studio`, archive any previous release before atomic replacement, and report exact status + remaining human review items. If packaging code is not yet implemented on this host, do the equivalent verified steps explicitly and state what was manual.

### 10. Learn — compound carefully

After the first real review, record scoped lessons. See [learning.md](references/learning.md). Use `./bin/studio lesson add …` for each candidate. One project creates candidates; only evidence across suitable cases plus approval promotes a tracked/profile/global rule. Keep private taste under `.studio/`; never commit raw footage, analytics or secrets.

## Fast command reference

| Purpose | Command |
|---|---|
| Environment check (read-only) | `./bin/studio doctor --json` |
| Bridge live status (read-only, approved pinned binary) | `STUDIO_BRIDGE_CLI=<path> ./bin/studio bridge status --json` |
| Optional local ASR (needs approved speech extra/model) | `./bin/studio transcribe <project> --audio <relative-media> --model base --json` |
| Compile timed words → cues/SRT/VTT and optional forged captions | `./bin/studio caption <project> --from transcript.json --font <licensed.ttf> [--render] --json` |
| Forge alpha title/caption overlay (optional Pillow extra) | `./bin/studio forge <project> --spec overlay.json --json` |
| Dry-run ordered assembly | `./bin/studio assemble <project> --plan <plan.json> --dry-run --json` |
| Append or place trimmed/gapped/layered shots into open staging project | `./bin/studio assemble <project> --plan <plan.json> --project-file <expected.prproj> --json` (schema 2 for ranges/gaps/layers) |
| Measure actual exported file | `./bin/studio qc <export.mp4> [--expected-width N --expected-height N --expected-fps F --expected-duration S --target-lufs L] --json` |
| Package verified self-contained delivery | `./bin/studio deliver <project> --export <master.mp4> --project-file <final.prproj> --plan <plan.json> [--caption <sidecar>] [qc options] --json` |
| Inventory raw folder | `./bin/studio inspect <project> --json` |
| Local meters/contacts/evidence | `./bin/studio analyze <project> --json` |
| Brief | `./bin/studio brief <project> --init --json` |
| Publish review version | `./bin/studio review publish <project> --version N --video <export> --manifest <json>` |
| Start local review room | `./bin/studio review serve <project> --port 8765` |
| Read notes for next pass | `./bin/studio review comments <project> --open --json` |
| Answer a thread | `./bin/studio review reply <project> --id <comment_id> --text '…'` |
| Close a thread after verified fix | `./bin/studio review resolve <project> --id <comment_id> --note '…'` |
| Record lesson | `./bin/studio lesson add --scope project --project <name> --observation '…' --evidence '…' --proposal '…'` |

## Hard stops

Ask the user before: installing software/dependencies/models beyond the approved kernel, enabling telemetry or debug modes, uploading media, spending credits, deleting/overwriting raw footage or a previous release, or publishing to GitHub/other services. Stop the run and report a capability gap if Premiere cannot be accessed and no approved alternative path exists; never substitute an external render into `finished/`.