from __future__ import annotations

import math
from typing import Any

from .errors import ValidationError


def _finite(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)): raise ValidationError(f"{name} must be a finite number.")
    return float(value)


def _normalize_words(words: Any) -> list[dict[str, Any]]:
    if not isinstance(words, list) or not words: raise ValidationError("Caption compiler needs a non-empty list of timed words.")
    normalized: list[dict[str, Any]] = []
    for index, item in enumerate(words):
        if not isinstance(item, dict): raise ValidationError(f"words[{index}] must be an object.")
        raw_word = item.get("word", item.get("text")); word = raw_word.strip() if isinstance(raw_word, str) else ""
        if not word: raise ValidationError(f"words[{index}].word must be non-empty text.")
        start = _finite(item.get("start_s"), f"words[{index}].start_s"); end = _finite(item.get("end_s"), f"words[{index}].end_s")
        if start < 0 or end < start: raise ValidationError(f"words[{index}] has invalid timing.")
        normalized.append({"word": word, "start_s": round(start, 3), "end_s": round(end, 3)})
    normalized.sort(key=lambda w: (w["start_s"], w["end_s"]))
    return normalized


def _balanced_chunks(words: list[dict[str, Any]], max_words: int, max_chars: int) -> list[list[dict[str, Any]]]:
    n = len(words); full = " ".join(w["word"] for w in words); k = max(1, math.ceil(n / max_words), math.ceil(len(full) / max_chars))
    if k >= n: return [[w] for w in words]
    base, rem = divmod(n, k); chunks: list[list[dict[str, Any]]] = []; offset = 0
    for index in range(k):
        size = base + (1 if index >= k - rem else 0); chunks.append(words[offset:offset + size]); offset += size
    return chunks


def _phrase_groups(words: list[dict[str, Any]], segments: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    boundaries: list[tuple[float, float]] = []
    for index, segment in enumerate(segments):
        if not isinstance(segment, dict): raise ValidationError(f"segments[{index}] must be an object.")
        seg_start = _finite(segment.get("start_s"), f"segments[{index}].start_s"); seg_end = _finite(segment.get("end_s"), f"segments[{index}].end_s")
        if seg_start < 0 or seg_end <= seg_start: raise ValidationError(f"segments[{index}] has invalid timing.")
        boundaries.append((seg_start, seg_end))
    boundaries.sort(); groups: list[list[dict[str, Any]]] = []; pointer = 0
    for seg_start, seg_end in boundaries:
        group: list[dict[str, Any]] = []
        while pointer < len(words) and words[pointer]["start_s"] < seg_end + 0.021:
            if words[pointer]["end_s"] >= seg_start - 0.051: group.append(words[pointer])
            pointer += 1
        if group: groups.append(group)
    if pointer < len(words): groups.append(words[pointer:])
    return groups


def build_caption_cues(words: list[dict[str, Any]], *, max_words: int = 3, max_chars: int = 24, max_duration_s: float = 2.6, pause_gap_s: float = 0.30, min_duration_s: float = 0.45, total_duration_s: float | None = None, segments: list[dict[str, Any]] | None = None, capitalize: bool = False) -> list[dict[str, Any]]:
    if not isinstance(max_words, int) or isinstance(max_words, bool) or max_words < 1: raise ValidationError("max_words must be an integer >= 1.")
    if not isinstance(max_chars, int) or isinstance(max_chars, bool) or max_chars < 3: raise ValidationError("max_chars must be an integer >= 3.")
    max_duration_s = _finite(max_duration_s, "max_duration_s"); pause_gap_s = _finite(pause_gap_s, "pause_gap_s"); min_duration_s = _finite(min_duration_s, "min_duration_s")
    if max_duration_s <= 0 or pause_gap_s < 0 or min_duration_s < 0: raise ValidationError("Caption timing limits must be non-negative with positive max duration.")
    if total_duration_s is not None:
        total_duration_s = _finite(total_duration_s, "total_duration_s")
        if total_duration_s <= 0: raise ValidationError("total_duration_s must be positive.")
    normalized = _normalize_words(words); groups: list[list[dict[str, Any]]] = []
    if segments is not None:
        if not isinstance(segments, list): raise ValidationError("segments must be a list of {start_s,end_s,text} objects.")
        for phrase in _phrase_groups(normalized, segments):
            phrase_text = " ".join(w["word"] for w in phrase); phrase_duration = phrase[-1]["end_s"] - phrase[0]["start_s"]
            if len(phrase) <= max_words and len(phrase_text) <= max_chars and phrase_duration <= max_duration_s * 1.8:
                groups.append(phrase); continue
            clauses: list[list[dict[str, Any]]] = []; current_clause: list[dict[str, Any]] = []
            for word in phrase:
                current_clause.append(word)
                if word["word"].rstrip("\"'”’)").endswith((",", ";", ":", ".", "!", "?")): clauses.append(current_clause); current_clause = []
            if current_clause: clauses.append(current_clause)
            for clause in clauses:
                full = " ".join(w["word"] for w in clause); logical_duration = clause[-1]["end_s"] - clause[0]["start_s"]
                if len(clause) <= max_words and len(full) <= max_chars and logical_duration <= max_duration_s * 1.8: groups.append(clause)
                else: groups.extend(_balanced_chunks(clause, max_words, max_chars))
    else:
        current = []
        for word in normalized:
            if current:
                prev = current[-1]; candidate = " ".join([item["word"] for item in current] + [word["word"]]); gap = word["start_s"] - prev["end_s"]
                if len(current) >= max_words or len(candidate) > max_chars or gap >= pause_gap_s or word["end_s"] - current[0]["start_s"] > max_duration_s or prev["word"].endswith((".", "!", "?", ";", ":")):
                    groups.append(current); current = []
            current.append(word)
        if current: groups.append(current)
    cues: list[dict[str, Any]] = []
    for index, group in enumerate(groups):
        start = group[0]["start_s"]; natural_end = group[-1]["end_s"]; next_start = groups[index + 1][0]["start_s"] if index + 1 < len(groups) else None
        limit: float | None = None
        if next_start is not None: limit = next_start - 0.01
        if total_duration_s is not None: limit = total_duration_s if limit is None else min(limit, total_duration_s)
        desired = start + min_duration_s
        if limit is not None: desired = min(desired, limit)
        end = max(natural_end, desired)
        if limit is not None and end > limit: end = max(start, limit)
        caption_text = " ".join(item["word"] for item in group)
        if capitalize and caption_text: caption_text = caption_text[0].upper() + caption_text[1:]
        cues.append({"text": caption_text, "start_s": round(start, 3), "end_s": round(max(start, end), 3)})
    return cues

def _validate_cues(cues: Any) -> list[dict[str, Any]]:
    if not isinstance(cues, list) or not cues: raise ValidationError("At least one caption cue is required.")
    result: list[dict[str, Any]] = []
    for index, cue in enumerate(cues):
        if not isinstance(cue, dict): raise ValidationError(f"cues[{index}] must be an object.")
        text = cue.get("text"); start = _finite(cue.get("start_s"), f"cues[{index}].start_s"); end = _finite(cue.get("end_s"), f"cues[{index}].end_s")
        if not isinstance(text, str) or not text.strip(): raise ValidationError(f"cues[{index}].text must be non-empty.")
        if start < 0 or end <= start: raise ValidationError(f"cues[{index}] has invalid timing.")
        result.append({"text": text.strip().replace("-->", "→"), "start_s": start, "end_s": end})
    result.sort(key=lambda c: c["start_s"])
    for first, second in zip(result, result[1:]):
        if second["start_s"] < first["end_s"] - 0.001: raise ValidationError("Caption cues overlap in time.")
    return result


def _timestamp(seconds: float, separator: str) -> str:
    total_ms = int(round(max(0.0, seconds) * 1000)); hours, rem = divmod(total_ms, 3_600_000); minutes, rem = divmod(rem, 60_000); secs, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{separator}{millis:03d}"


def to_srt(cues: list[dict[str, Any]]) -> str:
    clean = _validate_cues(cues); blocks = [f"{index}\n{_timestamp(cue['start_s'], ',')} --> {_timestamp(cue['end_s'], ',')}\n{cue['text']}\n" for index, cue in enumerate(clean, 1)]
    return "\n".join(blocks)


def to_vtt(cues: list[dict[str, Any]]) -> str:
    clean = _validate_cues(cues); blocks = [f"{_timestamp(cue['start_s'], '.')} --> {_timestamp(cue['end_s'], '.')}\n{cue['text']}\n" for cue in clean]
    return "WEBVTT\n\n" + "\n".join(blocks)


def cues_to_overlay_spec(cues: list[dict[str, Any]], *, name: str, width: int, height: int, fps: float, style: dict[str, Any], duration_s: float | None = None) -> dict[str, Any]:
    clean = _validate_cues(cues)
    for label, value, low in [("width", width, 32), ("height", height, 32)]:
        if isinstance(value, bool) or not isinstance(value, int) or value < low: raise ValidationError(f"{label} must be an integer >= {low}.")
    fps = _finite(fps, "fps")
    if fps <= 0: raise ValidationError("fps must be positive.")
    max_end = max(cue["end_s"] for cue in clean)
    if duration_s is None: duration_s = math.ceil((max_end + 0.05) * fps) / fps
    else:
        duration_s = _finite(duration_s, "duration_s")
        if duration_s < max_end - 0.001: raise ValidationError(f"Overlay duration_s {duration_s} is shorter than last caption cue end {max_end}.")
    if not isinstance(style, dict): raise ValidationError("Caption style must be an object.")
    return {"schema_version": 1, "name": name, "width": width, "height": height, "fps": fps, "duration_s": round(float(duration_s), 6), "elements": [], "cues": [{"text": c["text"], "start_s": c["start_s"], "end_s": c["end_s"]} for c in clean], "style": dict(style)}