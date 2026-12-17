# Export QC and self-contained delivery — live validation (2026-12-17)

Status: implemented in shipped `studio.qc` and `studio.delivery` / CLI `qc`, `deliver`; unit + integration tests pass; live-validated on a disposable Premiere project and relocated bundle.

## What was run

1. Fresh project `/tmp/ve-premiere-auto/Studio Auto.prproj` created via Computer Use. Shipped `studio assemble` auto-assembled `Automated Two-Shot Assembly` from a separate isolated workspace `/tmp/ve-studio-auto-workspace` containing original synthetic clips. Readback verified, saved.
2. Used the real Premiere-exported two-shot H.264/AAC MP4 (`Studio Spike Sequence.mp4`, identical source clips/settings, 4.2 s, 540×960, 30 fps) copied into the isolated workspace as the measured export.
3. `studio qc /tmp/ve-studio-auto-workspace/render-export.mp4 --expected-duration 4.2 --max-true-peak -1 --json` measured 540×960, 30 fps, 4.200 s; loudness −44.3 LUFS, LRA 0.3 LU, true peak −42.9 dBFS; passed blocking checks. Warning correctly stated no integrated loudness target was supplied. The synthetic low-level tone is not a real release mix.
4. `studio --root /tmp/ve-studio-auto-workspace deliver auto-demo --export … --project-file '/tmp/ve-premiere-auto/Studio Auto.prproj' --plan assembly.json --expected-width 540 --expected-height 960 --expected-fps 30 --expected-duration 4.2 --json` produced release 1 under `/tmp/ve-studio-auto-workspace/finished/auto-demo/`:
   - `video/auto-demo_master.mp4` (387 KB, byte-identical to export)
   - `premiere/auto-demo.prproj` (relinked copy; original project untouched)
   - `premiere/media/shot-a.mp4` (41,043 bytes, SHA-256 d281b8cc3c21…)
   - `premiere/media/shot-b.mp4` (55,576 bytes, SHA-256 811c6f8497f9…)
   - `delivery-manifest.json`, `QC-REPORT.md`
   - Manifest status: `technically_verified_awaiting_human_review`; automated QC passed; human listening/taste not claimed.
5. The gzip XML project had 4 absolute path occurrences rewritten to final bundle paths and both `<RelativePath>` fields rewritten from original sources to `media/shot-a.mp4` and `media/shot-b.mp4`.
6. **Relocation test:** moved the entire `finished/auto-demo/` folder away to `/tmp/ve-studio-relocated/auto-demo`, so the original finished location no longer existed. Opened the relocated `premiere/auto-demo.prproj` through Computer Use in Premiere Pro 2026.
   - Premiere opened it as `auto-demo - Edited`, Program monitor displayed the warm first shot and timeline showed shot-a then shot-b on V1/A1 with sequence `Automated Two-Shot Assembly`, 4.2 s.
   - Bridge `check_offline_media` returned `offlineCount: 0`, `offlineItems: []`.
   - Bridge `list_sequences` returned one sequence, 4.2 s, 540×960, 3 video tracks, 4 audio tracks.
   - Premiere resolved the portable relative links (`media/…`) even though the absolute paths embedded at package time pointed at the old finished location. This validates the acceptance condition without reverse-engineering Premiere's internal project format beyond gzip XML path rewriting.

![Relocated auto-demo bundle reopened in Premiere with zero offline media](../../docs/assets/premiere-relocated-delivery.webp)

## Packager behavior

- Runs full export QC first; any blocker raises before creating staging or archiving an existing release.
- Copies master, referenced media and caption sidecars into staging under `.studio/projects/<project>/`; SHA-256 checks copies.
- Rewrites `.prproj` absolute and relative media links to the collected copies, validates resulting XML, refuses if an expected reference was not found.
- Writes `delivery-manifest.json` and `QC-REPORT.md`, then archives an existing `finished/<project>/` under `.studio/projects/<project>/archive/finished-…` and atomically renames the complete staging folder into `finished/<project>/`.
- Collision-safe media names (`stem-<hash8>.ext`) for different files sharing a basename.
- Status remains `technically_verified_awaiting_human_review`; no human approval is fabricated.

## Boundaries

- Premiere project relink behavior verified on gzip/XML projects from Premiere 26.0.0 with plain file paths. Paths containing unusual XML entities are escaped/handled, but broader project structures, proxies, MOGRTs, third-party plugin assets and team projects are not yet live-validated.
- Integrated loudness target is optional at CLI level so package mechanics can be tested on synthetic clips. A real delivery brief must set the platform target; `qc`/`deliver` gate it when provided.
- Automated QC covers container/streams/geometry/cadence/duration/true peak/loudness and reports informational silence/black/freeze findings. It cannot judge comedic timing, musicality, performance or taste. Human review remains required.
- This was a disposable `/tmp` workspace, not the user's real project; no files were delivered to the repo's `finished/`.
