from __future__ import annotations

import importlib.util
import math
from pathlib import Path
from typing import Any

from .errors import CapabilityError, ValidationError
from .util import atomic_write_json, utc_now
from .workspace import Workspace


def speech_capability() -> dict[str, Any]:
    try: available = importlib.util.find_spec("faster_whisper") is not None
    except (ImportError, ValueError): available = False
    return {"available": available, "engine": "faster-whisper", "installed_optional_extra": "speech", "model_downloaded_by_studio": False, "note": "Local ASR is an optional extra. Model weights download on first use and require user approval; the studio never uploads audio for transcription."}


def _load_backend(model_name: str, device: str, compute_type: str):
    try:
        from faster_whisper import WhisperModel  # type: ignore[import-not-found]
    except ImportError as exc:
        raise CapabilityError("Local speech transcription requires the optional faster-whisper package, which is not installed. Install the 'speech' extra in an approved local environment and explicitly approve any model weights download on first use. No audio was uploaded or transcribed.") from exc
    try: return WhisperModel(model_name, device=device, compute_type=compute_type)
    except Exception as exc:
        raise CapabilityError(f"Could not initialize local faster-whisper model '{model_name}': {exc}") from exc


def _num(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)): raise ValidationError(f"Transcription backend returned invalid {name}.")
    return float(value)


def transcribe_media(audio_path: Path | str, *, backend: Any = None, model_name: str = "base", language: str | None = None, device: str = "cpu", compute_type: str = "int8", vad_filter: bool = True) -> dict[str, Any]:
    """Local-only transcription boundary. Backend must be faster-whisper compatible; tests inject a fake."""
    audio = Path(audio_path).expanduser().resolve()
    if not audio.is_file(): raise ValidationError(f"Audio file not found: {audio}")
    injected = backend is not None; model = backend if injected else _load_backend(model_name, device, compute_type)
    try:
        raw_segments, info = model.transcribe(str(audio), language=language, word_timestamps=True, vad_filter=vad_filter, beam_size=5)
        segments_iter = list(raw_segments)
    except Exception as exc:
        raise CapabilityError(f"Local transcription failed: {exc}") from exc
    words: list[dict[str, Any]] = []; segments: list[dict[str, Any]] = []
    for seg in segments_iter:
        seg_start = _num(getattr(seg, "start", None), "segment start"); seg_end = _num(getattr(seg, "end", None), "segment end")
        if seg_start < 0 or seg_end < seg_start: raise ValidationError("Transcription backend returned a segment with invalid timing.")
        text = str(getattr(seg, "text", "") or "").strip()
        if text: segments.append({"text": text, "start_s": round(seg_start, 3), "end_s": round(seg_end, 3)})
        for raw_word in getattr(seg, "words", None) or []:
            word = str(getattr(raw_word, "word", "") or "").strip()
            if not word: continue
            start = _num(getattr(raw_word, "start", None), "word start"); end = _num(getattr(raw_word, "end", None), "word end")
            if start < 0 or end < start: raise ValidationError("Transcription backend returned a word with invalid timing.")
            raw_prob = getattr(raw_word, "probability", None); probability = None
            if isinstance(raw_prob, (int, float)) and not isinstance(raw_prob, bool) and math.isfinite(float(raw_prob)): probability = round(max(0.0, min(1.0, float(raw_prob))), 4)
            words.append({"word": word, "start_s": round(start, 3), "end_s": round(end, 3), "probability": probability})
    if not words: raise ValidationError("No timed words were produced by the transcription backend; cannot create word-aligned captions.")
    words.sort(key=lambda item: (item["start_s"], item["end_s"]))
    lang = str(getattr(info, "language", None) or language or "und")
    raw_lang_prob = getattr(info, "language_probability", None); lang_prob = float(raw_lang_prob) if isinstance(raw_lang_prob, (int, float)) else None
    return {"schema_version": 1, "generated_at": utc_now(), "backend": "injected:faster-whisper-compatible" if injected else "faster-whisper", "model": model_name, "language": lang, "language_probability": lang_prob, "duration_s": float(getattr(info, "duration", 0.0) or 0.0), "words": words, "segments": segments, "notes": ["Word timings are model output, not ground truth. Review names, jargon and punctuation before publishing captions."]}


def transcribe_project(ws: Workspace, project: str, audio_rel: str | Path, *, generated: bool = False, **options: Any) -> dict[str, Any]:
    audio_rel_path = Path(audio_rel)
    root = ws.state_dir(project) if generated else ws.source_dir(project); label = f"project generated-assets folder (.studio/projects/{project}/)" if generated else f"unedited/{project}/"
    if audio_rel_path.is_absolute() or ".." in audio_rel_path.parts: raise ValidationError(f"Audio path must be relative to {label}.")
    root = root.resolve(strict=False); candidate = (root / audio_rel_path).resolve(strict=False)
    if not candidate.is_relative_to(root) or not candidate.is_file(): raise ValidationError(f"Audio file is missing or escapes {label}: {audio_rel}")
    evidence = transcribe_media(candidate, **options)
    evidence.update({"project": project, "source_audio": audio_rel_path.as_posix(), "origin": "generated" if generated else "source"})
    path = ws.state_dir(project) / "evidence" / "transcript.json"; atomic_write_json(path, evidence)
    return evidence
