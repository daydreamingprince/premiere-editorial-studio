# Speech boundary + word-timed caption compiler (2026-12-17)

## What is implemented

### Local transcription adapter (optional, not yet live-ASR verified)

- `studio.transcribe` provides a local-only boundary around optional `faster-whisper` (`speech` extra in pyproject). It never uploads audio and never auto-installs a package or downloads model weights.
- Without the package, `studio transcribe` raises a clear capability error stating faster-whisper is not installed and model weights require explicit approval. Live check in this environment returned exit 2 with that message and created no Hugging Face/model cache.
- With a faster-whisper-compatible backend, it requests word timestamps and VAD, normalizes segments/words (`word`, `start_s`, `end_s`, probability), sorts by timing, validates positive ranges, rejects empty/untimed output, and writes `.studio/projects/<project>/evidence/transcript.json`.
- The normalizer and durable evidence boundary are tested with an injected fake backend. **The actual faster-whisper package/model was not installed or run yet** because downloading third-party model weights needs user approval. Do not claim live ASR accuracy until that approved test is performed on real speech.
- `studio analyze` now reports ASR capability from `speech_capability()`; core analysis still marks ASR unavailable when the optional package is absent.

### Caption compiler + sidecars + forged overlay (tested live)

- `studio.captions.build_caption_cues(words, max_words=3, max_chars=24, max_duration_s=2.6, pause_gap_s=0.30, min_duration_s=0.45, total_duration_s=None)` groups timed words by word/character limits, pauses, sentence/clause punctuation and max duration.
- Short cues are extended for reading time without overlapping the next cue. Invalid/empty/negative word timings and overlapping output cues are rejected.
- `to_srt` and `to_vtt` emit standard sidecar captions with millisecond timestamps and sanitize any arrow sequence inside text.
- `cues_to_overlay_spec` converts compiled cues into a forge spec, making overlay duration long enough for the last cue. `studio caption` writes cues JSON, `captions.srt`, `captions.vtt`, and with `--render` forges a ProRes 4444 alpha caption overlay using the same tested forge.
- These are authored/word-timed captions, not hallucinated transcript guesses. Once ASR or Premiere transcripts supply words, the same grouping/styles apply.

## Live compiled-caption check

Manually supplied word timings for the synthetic sentence ‘I was hesitant at first.’ were compiled via the shipped CLI:

```bash
PYTHON=.venv/bin/python ./bin/studio --root /tmp/ve-studio-auto-workspace caption auto-demo \
  --from manual-words.json --font '/System/Library/Fonts/Supplemental/Arial Bold.ttf' \
  --font-size 27 --width 540 --height 960 --fps 30 --bottom-margin-px 98 --render --json
```

Output cues: `I was hesitant` at 0.10–0.78 s; `at first.` at 0.80–1.48 s. SRT/VTT were generated under `work/captions/`. The forged 46-frame/1.533 s alpha overlay (`work/overlays/auto-demo-word-captions/overlay.mov`) shows the first dark caption pill, cream bold text and fitting typography in its poster. The forge + Premiere composition path was already live-verified on the prior forged overlay export; this run validates the automatic word-to-cue-to-SRT/VTT-to-overlay path on manual timings.

![Compiled word-timed caption overlay poster](../../docs/assets/compiled-word-captions-poster.png)

## Approval needed for live ASR

To move from tested boundary to measured live transcription, the user must approve installing `faster-whisper` and downloading a local model (e.g. tiny/base) into the local venv/cache. Then run on an original synthetic spoken clip first, inspect word timings/accuracy, and only afterwards on user footage. No audio was uploaded or sent to Cardboard/cloud in this work.
