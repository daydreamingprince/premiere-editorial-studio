# Premiere Editorial Studio — vertical creator-ad demo

**Finished locally:** `finished/creator-ad-demo/` · **Review Room:** http://127.0.0.1:8768 (version 1)

A 32.03-second vertical 9:16 concept commercial for Premiere Editorial Studio. Warm, tactile scenes of writing and focused creative work give way to a confident hero walking toward camera, then a darkened payoff: **Your story, finished.** It is a disclosed concept demo, not a claim of a shipped commercial campaign or a human performance.

![Hook frame rendered by Premiere](</Users/prince/Documents/deepseek-video-editor/docs/assets/creator-ad-hook.jpg>)
![Brand reveal rendered by Premiere](</Users/prince/Documents/deepseek-video-editor/docs/assets/creator-ad-brand.jpg>)
![Payoff end card rendered by Premiere](</Users/prince/Documents/deepseek-video-editor/docs/assets/creator-ad-endcard.jpg>)

## Delivered release 1

- **Native Premiere export:** H.264 + AAC stereo, **1080×1920, 30 fps**, 32.033333 s, **73,460,707 bytes**, SHA-256 `7433d9eab67cb6f53eda8866b1b75a29c392a81845f9f37fa1f130c53bb80537`. Exported with Computer Use from Premiere Pro 2026 after the bridge assembled and reframed the timeline.
- **Measured audio:** −15.6 LUFS integrated, −3.8 dBFS true peak, 2.9 LU range. Target −15 ±2.2 LU, guardrail ≤−1 dBTP. Only detected quiet span is the final 0.354 s fade tail. No human listening was performed; this needs review on real speakers/phones.
- **QC:** passed playable/video/audio/geometry/cadence/duration/peak/loudness checks; zero black intervals and zero freeze intervals detected.
- **Delivery status:** `technically_verified_awaiting_human_review`. Self-contained bundle: master, `.prproj`, eight collected media files, SRT/VTT, manifest and QC report.
- **Packaged project SHA-256:** `0d954a02404defa49477846f1489631875ffe6bc140c43adf920ae0221235b64`.
- **Relocation verified:** copied finished folder to `/tmp/ve-ad-relocated`; opened its project in Premiere; `check_offline_media` returned `offlineCount: 0`; active sequence reported 1080×1920-class 3 video / 4 audio tracks; packaged hash matched manifest.

![Premiere vertical timeline and reframed opening](</Users/prince/Documents/deepseek-video-editor/docs/assets/creator-ad-premiere.webp>)
![Relocated packaged project open in Premiere](</Users/prince/Documents/deepseek-video-editor/docs/assets/creator-ad-relocated.webp>)

## Creative structure

| Timeline | Picture | Sound / graphics |
|---|---|---|
| 0.00–4.27 | Warm overhead hand writing in a ruled notebook | Hook line begins 0.45 s: did not become a creator to manage a thousand steps |
| 4.27–9.90 | Creator typing at a lamp-lit desk with plant and notes | “You became one to say something that matters.” / “Imagine an editor that learns how you think.” |
| 9.90–16.77 | Confident hero walking toward camera, blue-green daylight | Brand lockup enters 9.90–12.77 over hero; product promise: footage stays local, first cut inside Premiere |
| 16.77–25.60 | Second writing close-up with pencil moving across page | Pause anywhere. Pin the note. Review → lesson → sharper next cut. |
| 25.60–32.03 | Hero faces camera; end card enters 29.07 | Local first. Craft first. Your story, finished. Original bed carries outro after narration ends 28.63 s. |

- **Caption system:** 23 short vertical word-group cards, warm cream Arial Bold 50 px on dark warm rounded pills, bottom margin 250 px for social-interface clearance, sentence-cased. Forged as RGBA ProRes 4444 alpha from live local faster-whisper `base.en` words/segments. SRT/VTT delivered.
- **Title system:** frosted warm-dark rounded brand card (amber eyebrow, large ivory Georgia italic serif, gold second line, rule and support line) and darkened end card with explicit `CONCEPT DEMO · SYNTHETIC NARRATION · ORIGINAL SCORE` disclosure.
- **Narration:** macOS `say` voice Samantha (en_US), rate 176, eight newly written lines. Not a human or cloned voice. Mastered narration asset −15.8 LUFS; local ASR on the actual exported mix recovered the complete intended message. Proper noun spelling differed slightly (`Premier`), flagged as a machine-transcription artifact rather than a script error.
- **Original score:** procedural NumPy synthesis at **100 bpm, D major**, brighter arpeggiated palette than the cinematic film: additive pads/plucks, moving bass and reverb. Asset mastered −24.0 LUFS / −13.5 dBFS peak beneath voice. No third-party music or samples.
- **No human visual actors generated:** footage is licensed stock of real people; synthetic narration is separate from those pictured and does not imply their endorsement.

## New native finishing capability

Assembly plans (schema 2) may include a `finishing` list. Each entry targets a 1-based placed video shot and may set Premiere Motion `scale`, `rotation`, `opacity` and pixel `position`. The assembler resolves the actual placed clip IDs from timeline readback, applies properties through the pinned bridge, requires each *requested* property to report applied, records the receipt and saves.

`studio assemble --sequence-preset <installed .sqpreset>` now creates an explicit format instead of deriving it from the first clip. For this ad a real installed `Social Media Portrait 9x16 30 fps.sqpreset` created the native 1080×1920 30 fps scratch sequence. Five landscape source placements were then reframed inside Premiere with Motion scale 178% and per-shot horizontal positions (469, 249, 540, 469, 540 px; y 960 px), checkout by actual exported frames. No pre-cropped or externally rendered footage was used; the master is Premiere's native export.

### Failure found and fixed before delivery

The first passing export revealed on audio energy inspection that the outro had only narration silence: the procedural score generator's loop stopped after a few chords, leaving the last ~13 s and pauses without music. It was archived only under `/tmp`, never delivered. Fixing chord iteration and guarding late notes produced a full 32.0 s bed; the final export was measured again in the outro: mean −25.1 dB over 29.1–31.6 s versus the earlier near-silent tail. Final QC then showed only the intended 0.354 s fade as quiet. This is logged as a project-scoped lesson: generated music needs energy assertions on every planned section and export-tail checks.

## Provenance and rights

Coverr clips downloaded from public CDN after approval to source free online footage. [Coverr License](https://coverr.co/license), retrieved 2026-12-17, describes stock video as free for commercial and personal projects, attribution appreciated but not required for direct website downloads. Summary only, not legal advice. Raw downloads remain read-only under `unedited/creator-ad-demo/footage/` and are not tracked in git.

| Used clip | Source page | SHA-256 of raw download |
|---|---|---|
| Writing in a diary | https://coverr.co/videos/coverr-writing-in-a-diary-2746 | `575cc4175401c6d188b86a5ee6d874218281aa26119a151a783f4c6500c0a387` |
| Student studying at her home office | https://coverr.co/videos/coverr-student-studying-at-her-home-office-6133 | `f5b8634d2be00c70b14ececfcf446f4414ef3656b67a497ee5da6379dfd83f56` |
| A man walks into a street and looks around confidently | https://coverr.co/videos/coverr-a-man-walks-into-a-street-and-looks-around-confidently-492 | `711766c9add6…` (full digest in project inventory) |

Additional downloaded exploration clips (trader laptop, conference room, and the cinematic film's unused candidates) are not in this delivered edit. Local Georgia Bold Italic and Arial Bold raster fonts are recorded by path/hash in overlay manifests and are not redistributed. Tracked recipes: [`examples/demos/creator-ad-demo`](</Users/prince/Documents/deepseek-video-editor/examples/demos/creator-ad-demo/>).

## Review focus

1. Does the hook land in the first second on a phone?
2. Is the frosted brand card over the walking hero the right moment, or should it move to the desk shot?
3. Are 50 px vertical captions readable without covering the subject's face or hands?
4. Does the faster original bed feel warm/confident rather than distracting, and is synthetic voiceover acceptable for a concept demo?
5. Any changes to copy, pacing or end-card disclosure before this becomes a public launch asset?
