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
## Live validation update after user approval (2026-12-17)

- The user approved installing the optional local speech stack and sourcing free footage. Installed in ignored `.venv`: faster-whisper 1.2.1, ctranslate2 4.9.3, onnxruntime, NumPy and AV 16.1.0. Dependency issue found and fixed: faster-whisper's audio decoder called an AV option removed in AV 19; `speech` extra now pins `av<17`. The local audio decode was verified before retrying.
- Approved weights cached locally: `tiny.en` (about 75 MB) first, then `base.en` for the narration/demo. No audio was uploaded; weights came from Hugging Face. HF printed its standard unauthenticated-download rate-limit notice.
- **Live ASR on original synthetic speech:** macOS `say` generated the test sentence ‘I was hesitant at first. But then I found a better way to edit.’ `studio transcribe --model tiny.en` returned that sentence with 14 timed words over 3.77 s, no missing words. This satisfies live validation before using generated demo narration.
- **Live ASR on generated demo narration:** `studio transcribe where-the-day-begins --audio work/audio/narration.wav --origin generated --model base.en` produced 75 words and nine sentence-like segments covering 0.30–30.60 s of the 34.2 s master. Punctuation differed slightly from typed script (comma vs period) but all intended words were recovered. Evidence `.studio/projects/where-the-day-begins/evidence/transcript.json`.
- **Real export proof:** extracted audio from the final native Premiere master and transcribed it again with base.en. All 75 words were recovered at 0.24–30.62 s, showing synthetic voiceover remains intelligible above the original score. This is machine speech-recognition evidence, not a claim of human listening or performance quality.
- **Phrase-aware captions:** new `segments=` mode uses ASR segment/clause boundaries, keeps a complete short sentence segment as one line, balances long clauses, and optional `--capitalize-cues` sentence-cases each line. The live demo produced 15 cues, e.g. `Somewhere, the morning is already beginning.`, balanced `But the mountain never / Asks you to be ready,`, and `It only asks for your first step.` plus SRT/VTT and forged captions.
- Status: real local ASR inference is now live-verified on tiny.en and base.en. It uses CPU int8 (CTranslate2 printed an informational note about experimental MPS); performance timing was not benchmarked.
