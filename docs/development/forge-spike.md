# Overlay forge + Premiere composite — live validation (2026-12-17)

Status: deterministic alpha overlay renderer implemented (`studio.forge`, CLI `studio forge`) with optional Pillow dependency. Unit tests verified transparent ProRes 4444 output, frame count, durations, font provenance, alpha channel, invalid-spec rejection. Live-tested through shipped assembler and native Premiere export.

## What it does

- Accepts a versioned JSON overlay spec: canvas width/height/fps/duration, text elements, rounded-rectangle elements and timed caption cues with a shared style.
- Text supports licensed local font files, pixel size, colour hex including alpha, anchor/grid position, optional wrapping, stroke, soft shadow, fade in/out, slide and scale-from animation.
- Rectangles support rounded corners, RGBA fill/outline and the same entrance/exit motion. Captions expand into an optional rounded backing card plus centred text using measured line wrapping.
- Renders RGBA frames locally with Pillow, pipes raw frames to FFmpeg ProRes 4444 with alpha (`prores_ks`, `yuva444p10le`, .mov), writes an RGBA `poster.png` and provenance `manifest.json` with output hash, spec hash and font paths/SHA-256.
- Does not download fonts or use cloud generation. Installed system fonts were used only for local demo output and are not redistributed in the repo; real client deliveries must confirm font licensing.

## Demo asset

- Spec name `Hesitant Hook Overlay`; output `.studio/projects/auto-demo/work/overlays/hesitant-hook-overlay/overlay.mov` in isolated temp workspace.
- 540×960, 30 fps, 48 frames/1.6 s, ProRes 4444 alpha, 4,357,121 bytes, SHA-256 starting `c0d0e43ac2e1aba2`.
- Typography: cream bold sans support words, warm gold italic serif hero word, short accent rule, dark translucent rounded title scrim for contrast over bright footage, cream word-group captions in a dark translucent pill near the bottom.
- Poster: docs/assets/forged-overlay-poster.png. The scrim and title were deliberately fitted after an initial export revealed weak contrast on the bright synthetic gradient.

## Live Premiere assembly and render

Plan (`schema_version: 2`) placed original synthetic base shots on V1 and the forged overlay as a generated asset:

```json
{"source":"work/overlays/hesitant-hook-overlay/overlay.mov","origin":"generated","track":1,"timeline_start_s":0.15,"link_audio":false}
```

- `origin: generated` resolves only inside `.studio/projects/<project>/`; media inputs remain confined to `unedited/<project>/`.
- Shipped `studio assemble` imported base shots plus alpha MOV, created scratch sequence, cleared template clips, batch-placed base V1/A1 linked audio and overlay V2 video-only, verified timing/source ranges/audio isolation and saved.
- Sequence `Forged Hook Demo`, id `fc4d19d6-1c27-4a20-9d62-b09c33f206b0`, duration 4.2 s. Premiere screenshot shows `overlay.mov` on V2 above shot-a on V1, A1 linked audio, A2 empty.
- Native Premiere Export workspace rendered Forged Hook Demo at 540×960 30 fps H.264/AAC. Extracted frame at 0.8 s visibly shows the gold title, support text, scrim, accent rule and dark caption pill composited over the footage. ProRes alpha import and compositing therefore work on this installed Premiere 26.0.0.

![Native Premiere export frame with forged title/caption overlay](../../docs/assets/forge-composite-frame.jpg)

![Premiere timeline with forged overlay on V2 above base footage](../../docs/assets/premiere-forge-overlay.webp)

## Boundaries

- Captions/cues are currently authored from known text and timings. Local ASR/word alignment to generate cues from raw speech is not yet implemented; a person/agent must not invent transcript text.
- Motion vocabulary is deliberate but bounded: fade, slide, scale, layered text/rounded rectangles. 3D/camera tracking, masks, kinetic per-glyph physics and automatic style learning are future work.
- Background scrim is a rounded translucent rectangle, not an adaptive gradient. Every title must be reviewed on real frames for contrast, safe areas and readability at phone size.
- Automated forge does not guarantee good taste; editorial playbook and actual review comments govern whether a title earns its place.
## Safe-area regression gate (added after live forge evidence)

- The first oversized hero-title test (96 px Georgia on 540 px width) clipped both frame edges. The forge now computes rendered multiline text bounds (including stroke/shadow extents) before encoding and rejects any rest-position text or caption card outside a configurable `safe_margin_px` area.
- Default safe margin is 3.5% of the shorter frame dimension (19 px at 540×960); it can be explicitly set per spec. Invalid negative/oversized margins are rejected. The known-good 70 px hero/title/caption demo spec still passes and renders the same bytes.
- Regression tests reject oversized titles, off-edge titles, unbreakable captions wider than the safe frame and invalid margins; they confirm a tighter explicit safe margin still renders. This is a deterministic craft guard, not a substitute for human visual review of each shot.
