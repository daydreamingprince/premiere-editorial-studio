# Draft quality standard — premium, adaptable editing

Status: research-backed proposal for discussion; not yet approved as a build specification or house rule.

## 1. What ‘MKBHD-calibre’ means here

It is the user's shorthand for the standard of a top technology creator: immediate clarity, confident restraint, immaculate image and sound, well-chosen shots, graphics that explain rather than decorate, and no visible technical sloppiness. It is a quality aspiration, not permission to imitate another creator's identity, logo, typography, set, or wording.

No specific MKBHD video was frame-analyzed in this research pass. We should not claim his current style is any single formula. If the user wants to learn a particular look from him, they should supply named reference videos just as they did for Reference 001.

The standard has two separate layers:

1. **Quality floor** — non-negotiable editorial truthfulness, legibility, sound, finishing, and delivery checks shared by every style.
2. **Style profile** — intentionally chosen storytelling structure, pacing curve, grade, typography, sound density, and motion vocabulary. A fast vertical creator ad and a calm product review score on different style criteria but must both pass the same quality floor.

## 2. Proposed review rubric (weights are a starting hypothesis, to calibrate on real projects)

Each dimension is scored 1–10 by a critic looking at the actual export, with timestamped evidence for every score below 9. A score is diagnostic, not proof of quality or predicted virality.

| Dimension | Weight | What earns a high score | Typical failure signals |
|---|---:|---|---|
| Story, clarity & intent | 20% | Viewer can state the point; each section answers the next question; claims are accurate and supported; ending pays off the opening | Clever visuals with no argument; buried lede; unresolved promise; unsupported claims |
| Hook & retention architecture | 15% | First frame is interesting; first 1–3 s gives a reason to stay; open loop is paid off; no bait-and-switch | Slow logo intro; generic establishing shot; hook only in title; promise repeated without progress |
| Rhythm & assembly | 15% | Cut lengths vary with information/emotion; J/L cuts, action cuts, inserts and silences have purpose; contrast between intensity and breathing room; ending lands cleanly | Metronomic cuts; jump-cut fatigue; dead air; abrupt music stop; weak last second |
| Visual authorship | 15% | Clear subject hierarchy; intentional lens, angle, movement and light; coverage gives wide/medium/close/detail; consistent continuity and framing | Flat snapshot b-roll; accidental eyeline jumps; cluttered backgrounds; one composition repeated; unmotivated camera shake |
| Typography, motion & 3D | 10% | Type hierarchy, grid, kerning, dwell time, safe margins and brand consistency; motion has motivation, weight and easing; 3D is integrated into the scene | Captions flash before/after speech; text crosses safe edge; too many fonts/accent colors; motion for its own sake; floating 3D looks pasted on |
| Sound & music | 15% | Speech consistently intelligible; music supports emotion and leaves room; SFX motivated and frame-accurate; clean transitions/room tone; controlled loudness and peaks | Loud music over speech; harsh sibilance; abrupt edits; clipping; one flat bed under every section; SFX on every cut |
| Finish & technical delivery | 10% | Consistent color/skin tones; clean edges; correct aspect/codec/frame rate; no unintended black/freeze/dropout; subtitles accurate; file plays everywhere | Mixed white balance; crushed skin; banding; low-bitrate mush; A/V drift; misspelled captions; wrong deliverable spec |

**Proposed release-candidate bar:** no blocker; every dimension ≥ 8.0; weighted total ≥ 8.5; trending upward after revisions. These numbers are uncalibrated hypotheses and must not be presented as objective truth or used to skip human review. The critic's concrete reasons and the final human viewing matter more than the decimal.

## 3. Blocking technical checks (evidence, not vibes)

These are proposed checks for every final export. Platform/profile-specific tolerances override defaults only when documented in the brief.

- **Playable and complete:** ffprobe parses file; expected streams exist; duration matches timeline; starts/ends correctly; no corruption.
- **Correct geometry and cadence:** intended resolution/aspect/frame rate; progressive scan unless interlaced delivery is explicitly requested; no accidental letterbox/pillarbox or stretched faces.
- **Audio integrity:** integrated loudness on the intended target; true peak at or below −1 dBTP by default; no unintended silence; dialogue intelligible; no clipping/distortion reported by meters. Reference 001 at −14.3 LUFS/−0.3 dBTP is acceptable as a style observation, not as our headroom policy.
- **AV sync:** sync checked at first speech, mid-point and final speech; clap/transient tests where available.
- **Picture defects:** no unintended black frames beyond design, freezes, dropped/duplicated frames, flash-frame artifacts, missing offline media, or decode errors.
- **Legibility:** captions and key text inside platform-safe areas; readable at phone size; sufficient contrast/dwell time; no overlapping captions, UI or faces; spelling verified against transcript and brief.
- **Color management:** correct SDR/HDR path and tags; no accidental washed-out or double-gamma output; skin tones plausible; no illegal clipping on scopes.
- **Rights and provenance:** every external clip, music track, SFX, font, logo and generated asset has usage rights/attribution recorded; AI-generated or materially altered footage flagged in project record; never present generated shots as documentary reality.
- **Deliverable manifest:** output file hashes, duration, codec, specs, project/version link, captions, credits, QC result, and unresolved exceptions.

## 4. Delivery baseline for YouTube-style SDR uploads

YouTube's official help page recommends uploads encoded at the source frame rate, progressive, and provides a concrete SDR baseline ([YouTube Help: recommended upload encoding settings](https://support.google.com/youtube/answer/1722171?hl=en), accessed 2026-12-17):

- Container MP4, Fast Start/moov at front; H.264 High Profile, progressive, 4:2:0, closed GOP, CABAC.
- Common frame rates 24/25/30/48/50/60; encode at the rate content was recorded rather than inventing smoothness.
- Recommended SDR video bitrate: 2160p 35–45 Mbps at 24–30 fps and 53–68 Mbps at 48–60 fps; 1080p 8–12 Mbps; 720p 5–7.5 Mbps.
- Audio: AAC-LC (or Opus/Eclipsa), 48 kHz, stereo; YouTube lists 384 kbps as its stereo recommendation.
- SDR color: BT.709. HDR is a separate path with its own requirements; do not convert or tone-map casually.

**Studio policy proposal:** do not call a 720p/25 fps upscale or a recompressed download a 4K master. Export native high-quality masters from Premiere (ProRes/H.264 high-bitrate as appropriate) and create platform files from those. If source footage cannot support 4K, say so and optimize within the real source quality. Final audio target/loudness is set per platform in the project brief; −1 dBTP is our headroom guard.

## 5. What separates premium restraint from generic template editing

- **Every shot earns its duration.** Fast is not automatically good; slow is not automatically cinematic. Cuts land when the viewer has received the shot's information or feeling.
- **Contrast creates rhythm.** Reference 001 pairs a dense kinetic opening with longer explanatory A-roll and scenic breathing room. A review may open on the hero product, hold on detail, insert a comparison graphic only when the claim needs it.
- **One idea owns the frame.** If a giant kinetic title is present, the underlying shot is composed around it. If the face is the story, floating prompt cards use negative space. Competing focal points look amateur.
- **Typography is a designed system.** Choose a constrained family/pairing and a small color logic. Word captions should appear with the spoken word and hold long enough to read; hero titles need a clear entrance, readable hold and deliberate exit. Accent color is for hierarchy, never the sole signal.
- **Motion has physics and purpose.** Kinetic type has anticipation, acceleration/deceleration and overlap rather than linear default easing. 3D elements need matched perspective, light direction, color temperature, depth of field, motion blur, grain, contact shadows and occlusion. They should feel like part of the shot or clearly stylized as a deliberate graphic layer.
- **Sound is designed in acts.** Establish a sonic world, keep speech primary, use motivated whooshes/impact/room tone to bridge edits, let the music breathe at an emotional turn, and resolve the ending. Loudness consistency is not the same as dynamics/emotion.
- **Color serves meaning.** Warm practical interiors, neutral daylight and golden payoff each have separate jobs in Reference 001. Match shots to each other, protect skin tones, and avoid one heavy LUT over mismatched cameras.
- **A strong ending is written, not added.** Final five seconds should complete the promise, land the emotional note or deliver one unmistakable action. No accidental trailing audio or lingering editor transition.

## 6. Review protocol — five passes

1. **Evidence pass (before editing):** inventory media, transcribe, detect scenes/silence/beats, inspect footage quality/framing, note rights/provenance and anything missing. Never plan a shot that the footage cannot deliver without flagging a new asset need.
2. **Blue-sky review (opening):** before detail, ask whether the first three seconds make a promise worth staying for and whether the opening clip is truly the strongest available entry point.
3. **Fresh-eyes critic on rendered output:** (a) watch with sound for comprehension and emotion; (b) rewatch muted for visual storytelling, caption legibility and text collision; (c) inspect at near-full-screen for edge artifacts, cadence and contrast; (d) check audio meters and suspect spots. Record timestamp, severity, what is seen/heard, viewer impact, and a specific suggested fix. No reviewer grades their own pass as final.
4. **Iterate by risk:** fix blockers first, then major story/rhythm issues, then polish. Re-render and re-review changed sections plus global checks. Log what changed; preserve prior version. Do not endlessly polish low-impact details while a structural flaw remains.
5. **Final QC and human viewing:** verify the actual delivered files, not only the Premiere timeline. A human must approve creative fit and final release until we have evidence that an automated review loop is reliable enough. If no human has listened, label audio as metered/measured, not fully auditioned.

## 7. Limitations of automated criticism

- Contact sheets and sampled frames expose composition and typography but hide timing, motion smoothness and rhythm. Frame-by-frame review or video watching is still needed.
- Loudness, silence, waveform and spectral measures expose technical audio defects but cannot fully judge whether a joke lands, music feels emotionally right, or a performance is convincing.
- Scores can be gamed or inflated. We require timestamped observations and compare versions against the same rubric; a rising score with weaker evidence is not progress.
- Viewer reaction cannot be guaranteed. We will learn from real post-publication analytics when the user provides them, but small samples and confounded variables limit causal claims. Choose sound craft principles first, then test taste hypotheses.

## 8. Feedback loop for continuous growth

Each project produces a short retrospective. Candidate lessons move through: **Observation → evidence → scope → experiment → decision → versioned rule → re-check**. Scope is project-only, style-profile, or studio-wide. Only the user (or a maintainer following documented authority) promotes a studio-wide rule. AGENTS.md stays a concise constitution; learned details belong in versioned playbooks/taste profiles with a changelog and tests or review examples.

For published videos, the user may optionally record first-3-second hold, average view duration/percentage, rewatch/swipe data, saves/shares/comments and which edit variant was used. Treat this as sensitive channel data and keep it local/private by default. Do not promise virality; use performance data to refine hooks, pacing and style profiles cautiously.

## 9. References

- User-provided Reference 001 and [its teardown](reference-001-teardown.md).
- [YouTube Help — recommended upload encoding settings](https://support.google.com/youtube/answer/1722171?hl=en) (SDR codecs, bitrates, audio, frame rate, BT.709 guidance).
- [Cardboard refine guide](https://www.cardboard.ai/learn/how-to-refine-your-edit.md) and [agent tool reference](https://docs.cardboard.ai/mcp/tools.md) for evidence-led iteration patterns.
- [Craft Anything AGENTS.md](https://github.com/storytold/craft-anything/blob/main/AGENTS.md) and [REA AGENTS.md](https://github.com/morluto/rea/blob/main/AGENTS.md) for verification-first, explicit-unknowns agent design.
- Measurement performed locally with ffmpeg/ffprobe; no claim here has been validated against a user-approved project or human critic panel yet.
