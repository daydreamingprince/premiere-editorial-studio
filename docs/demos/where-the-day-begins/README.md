# The Long Way — first real demo delivery

**Finished locally:** `finished/where-the-day-begins/` · **Review Room:** http://127.0.0.1:8767 (versions 1 and 2; local service while running)

A 34.16-second cinematic 16:9 short about presence. The opening sunrise and original title lead into a mountain road, a lone hiker, open water and a golden sunset before returning to dawn. This is a brand-neutral demo film for Premiere Editorial Studio — not a client campaign and not a claim of human performance.

![THE LONG WAY opening title rendered by Premiere](</Users/prince/Documents/deepseek-video-editor/docs/assets/where-day-begins-title.jpg>)

![Lone hiker and ASR-timed caption rendered by Premiere](</Users/prince/Documents/deepseek-video-editor/docs/assets/where-day-begins-hiker.jpg>)

![Sailing shot with phrase caption rendered by Premiere](</Users/prince/Documents/deepseek-video-editor/docs/assets/where-day-begins-sailing.jpg>)

![End card rendered by Premiere](</Users/prince/Documents/deepseek-video-editor/docs/assets/where-day-begins-endcard.jpg>)

## Delivered release 2 — corrected 24p master

- **Native render:** exported from Adobe Premiere Pro 2026 (26.0.0) Export workspace using Computer Use, Match Source Adaptive High Bitrate H.264. No external render is presented as the master.
- **Master:** 1920×1080 H.264 + AAC stereo 48 kHz, 23.976024 fps, 34.159125 s, 61,242,946 bytes, SHA-256 `5f9f1ee35b3a6248733e1910dc0610ac0ee2aeee6765b46493f9a26a9177dce1`.
- **Measured audio:** −15.9 LUFS integrated, −2.2 dBFS true peak, 2.6 LU loudness range. Target window was −15 ±2.2 LU with peak guardrail ≤−1 dBTP. No instrumental human listening was performed; loudness and exported-audio ASR are machine evidence, and the Review Room invites human listening.
- **QC:** passed playable/video/audio/resolution/fps/duration/peak/loudness checks, zero black or freeze intervals detected; two intentional quiet spans at start/end. `finished/where-the-day-begins/QC-REPORT.md`.
- **Delivery status:** `technically_verified_awaiting_human_review`.
- **Self-contained bundle:** master, relinked `.prproj`, all 10 referenced media assets under `premiere/media/`, SRT/VTT captions, delivery manifest and QC report. Packaged project SHA-256 `fb2fc4ae4f8c67dca3403930407d3d80774f8fd06a84360802c8541dfa92d905`.
- **Relocation proof:** copied `finished/where-the-day-begins/` to `/tmp/ve-long-way-relocated-v2`, opened that copy in Premiere, bridge `check_offline_media` returned `offlineCount: 0`, active sequence reported 3 video / 3 audio tracks. Packaged file hash still equals manifest.
- **Mix proof:** extracted audio from the final exported master and transcribed locally with faster-whisper base.en. All 75 words of the intended narration were recovered at 0.24–30.62 s over the original score, showing the voice remains intelligible in the real export.

## Story and edit decisions

| Timeline | Picture | Intent |
|---|---|---|
| 0.00–3.55 | Sunrise in Costa Rica, source 1.00–4.55 s | Warm golden establishing frame. Opening title enters in warm ivory/gold; first narration line lands underneath. |
| 3.55–8.35 | Road through hills, source 1.80–6.60 s | Drone travels over a mountain road as the narrator names the absence of notifications/deadlines. Natural blue/orange contrast follows the sunrise. |
| 8.35–16.95 | Walking to summit, source 6.60–15.20 s | The narration turns from waiting to the first step; the red-jacketed hiker enters and moves along the ridge. Longest shot accommodates the longest thought. |
| 16.95–19.25 | Road through hills later range, source 16.00–18.30 s | Short 2.3 s call-to-action breather: the lake reveal lands with ‘So take the long way.’ |
| 19.25–25.05 | Sailing in the sea, source 0.30–6.10 s | Cooler steel water and gliding sails release the mountain tension. ‘Slow your breathing’ and ‘let the water carry…’ play over a single calming move. |
| 25.05–30.75 | Sunset mountains, source 0.50–6.20 s | Golden hour for ‘You don't have to earn your life…’ and the closing question. Warm color returns to bookend sunrise. |
| 30.75–34.16 | Sunrise later range, source 6.30–9.75 s | Dawn returns for the darkened end card and final music tail. |

- Timing was designed around nine separately synthesized narration lines, then checked against live ASR word boundaries from the final 34.2 s narration master. Every base clip is silent stock; all sound comes from generated assets placed independently.
- **Visual layers:** V1 base picture (7 clips), V2 phrase-aware captions (15 cues), V3 opening title then end card. The end card uses an opaque-alpha dark wash over dawn, ivory italic serif question, amber rule, studio credit and explicit synthetic/score/footage disclosure.
- **Audio layers:** A1 empty; A2 synthetic narrator; A3 original ambient score. The score is a slow 72 bpm D-major progression (D–Bm–G–A–D) synthesized locally with additive pad, felt-like decaying plucks, sub bass, diffuse reverb and gentle fades.
- **No claim of colour grading or live-action camera work:** source clips are used with cuts/source ranges only. Titles, captions and audio were authored for this demo. Automated color grade, transitions and human performance remain outside this release.

## Provenance and rights

Footage was downloaded from Coverr's public CDN for this demo after user approval to find free online footage. The [Coverr License](https://coverr.co/license) retrieved on 2026-12-17 states that everything Coverr publishes is free for commercial and personal projects, credit is appreciated but not required for videos downloaded from its website. This is a summary of the source page, not legal advice. No premium, sponsored or third-party trademark footage was intentionally selected.

| Clip used | Coverr page | Downloaded asset | SHA-256 |
|---|---|---|---|
| Sunrise in Costa Rica | https://coverr.co/videos/coverr-sunrise-in-costa-rica-1299 | `https://cdn.coverr.co/videos/coverr-sunrise-in-costa-rica-1299/1080p.mp4` | `fef9efd618d91d430145c61f2256017b519aae789a83e4fee8408e96ace433f6` |
| A road through the hills | https://coverr.co/videos/coverr-a-road-through-the-hills-6377 | `https://cdn.coverr.co/videos/coverr-a-road-through-the-hills-6377/1080p.mp4` | `03a9b83cef413e153764e6a69547299bbd847125dfb6e282ae7dd747e9cb847a` |
| Walking to the mountain top | https://coverr.co/videos/coverr-walking-to-the-mountain-top-8360 | `https://cdn.coverr.co/videos/coverr-walking-to-the-mountain-top-8360/1080p.mp4` | `edb0732bd18a1f2a749ca19b7fa707c34d301eb48057b92ac7e43bb541fd2291` |
| Sailing in the sea | https://coverr.co/videos/coverr-sailing-in-the-sea-4040 | `https://cdn.coverr.co/videos/coverr-sailing-in-the-sea-4040/1080p.mp4` | `8d33e0e536a6f38f1378f484aa9fc572fc0abb4eecdfb763185861ad573eab3a` |
| Sunset over the mountains | https://coverr.co/videos/coverr-sunset-over-the-mountains-8528 | `https://cdn.coverr.co/videos/coverr-sunset-over-the-mountains-8528/1080p.mp4` | `7f0d0849e0e243aae056ef32b898134372f57aef08ada144507dcc626376f2f2` |

- Raw downloads are read-only under `unedited/where-the-day-begins/footage/` (gitignored, not redistributed in git). Three extra candidate clips were downloaded for exploration but are not in the delivered edit.
- **Synthetic narration:** macOS `say` voice Daniel (en_GB), rate 148, nine original lines stored in `narration-lines.json`. No human narrator and no clone of a real person. The end card labels narration as synthetic.
- **Original score:** generated locally by `score-generator.py` (NumPy synthesis, fixed seed), no samples or third-party music. Mastered as an asset to −24.1 LUFS; narrator asset mastered to −15.8 LUFS before Premiere sum. Output in Premiere measured −15.9 LUFS / −2.2 dBTP.
- **Typography:** locally installed Georgia Bold Italic and Arial Bold were used to render raster overlays. Font files are not redistributed; local font paths and SHA-256 hashes are recorded in each overlay manifest under project state. Confirm font licensing for commercial reuse.
- **Disclosure:** the film's end card reads ‘A DEMO FILM BY PREMIERE EDITORIAL STUDIO’ and ‘SYNTHETIC NARRATION · ORIGINAL SCORE · FOOTAGE BY COVERR’.

## Reproducible recipe

Tracked source recipes live in [`examples/demos/where-the-day-begins/`](</Users/prince/Documents/deepseek-video-editor/examples/demos/where-the-day-begins/>): narration lines, opening/end title forge specs, score generator, final 24p assembly plan and review manifest. Footage is not tracked; re-download from the table above into the project raw folder.

1. `studio inspect where-the-day-begins --json` → eight stock clips, suffixed hashes, probes.
2. `studio transcribe ... --origin generated --model base.en` → local word/segment evidence (faster-whisper 1.2.1, ctranslate2 4.9.3, PyAV pinned <17 to avoid decoder incompatibility).
3. `studio caption ... --max-words 8 --max-chars 48 --min-duration 0.70 --font-size 40 --capitalize-cues --render --json` → 15 phrase-aware cues, SRT/VTT, ProRes 4444 alpha captions.
4. `studio forge` for opening title and end card specs → RGBA overlays with safe-area validation, font hashes, posters and manifests.
5. `studio assemble ... --plan assembly-plan-24p.json --dry-run --json` then same without `--dry-run` against guarded staging project → 12 placements verified by readback, saved.
6. Native Premiere export via Computer Use. `studio qc` measured real output. `studio deliver` collected media, archived draft release1 and wrote release2.
7. Relocated packaged project opened in Premiere → zero offline media. `studio review publish` version2 → 7 clickable cuts, 5 named effects, 8 markers; range serving HTTP206.

### Why release 2 exists

The first real assembly derived its sequence format from the first listed clip — sunrise at 59.94 fps — producing a 151.8 MB, 35.2 Mbps, 59.94 fps draft (release1) even though four base clips are ~23.976 fps. It passed technical QC and was archived, not erased. Reordering the plan so a 23.976 clip seeds the scratch sequence let Premiere conform all clips natively to a 23.976 sequence: the release2 master is 61.2 MB at ~14.3 Mbps with the same measured audio quality and verified frames. Lesson recorded: choose the cadence-defining clip deliberately.

## Evidence gallery

The four stills above were extracted from the actual delivered Premiere master, not from offline mockups. Mockup composites were used only during design to check contrast before export. The first draft remains review version1; final review version2 is the delivered 24p master.

Tracked specs: [`opening-title.json`](</Users/prince/Documents/deepseek-video-editor/examples/demos/where-the-day-begins/opening-title.json>) · [`end-card.json`](</Users/prince/Documents/deepseek-video-editor/examples/demos/where-the-day-begins/end-card.json>) · [`assembly-plan-24p.json`](</Users/prince/Documents/deepseek-video-editor/examples/demos/where-the-day-begins/assembly-plan-24p.json>).
