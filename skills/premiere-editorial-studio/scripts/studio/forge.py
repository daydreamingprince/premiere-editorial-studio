from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from .errors import CapabilityError, ValidationError
from .util import atomic_write_json, slugify, utc_now

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ImportError:  # optional forge extra
    Image = None; ImageDraw = None; ImageFilter = None; ImageFont = None

TOP_KEYS = {"schema_version", "name", "width", "height", "fps", "duration_s", "elements", "cues", "style", "safe_margin_px"}
TEXT_KEYS = {"type", "text", "font", "font_size", "color", "x", "y", "anchor", "stroke_width", "stroke_fill", "shadow", "shadow_color", "shadow_blur", "shadow_offset_y", "max_width_px"}
RECT_KEYS = {"type", "x", "y", "width", "height", "radius", "fill", "outline", "outline_width"}
COMMON_KEYS = {"type", "start_s", "end_s", "fade_in_s", "fade_out_s", "slide_from_x", "slide_from_y", "scale_from", "opacity"}
STYLE_KEYS = {"font", "font_size", "color", "background", "background_radius", "padding_x", "padding_y", "bottom_margin_px", "max_width_px", "x", "fade_in_s", "fade_out_s", "opacity", "scale_from", "shadow", "shadow_color", "shadow_blur", "shadow_offset_y"}
ANCHORS = {"la", "ma", "ra", "lt", "mt", "rt", "lm", "mm", "rm", "lb", "mb", "rb"}
HEX_RE = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


def forge_available() -> bool:
    return Image is not None


def _require_pillow() -> None:
    if Image is None:
        raise CapabilityError("Overlay forge requires the optional Pillow dependency. Install with `uv pip install Pillow` or `uv sync --extra forge`.")


def _num(value: Any, name: str, *, low: float | None = None, high: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)): raise ValidationError(f"{name} must be a finite number.")
    number = float(value)
    if low is not None and number < low: raise ValidationError(f"{name} must be >= {low}.")
    if high is not None and number > high: raise ValidationError(f"{name} must be <= {high}.")
    return number


def _int(value: Any, name: str, *, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < low or value > high: raise ValidationError(f"{name} must be an integer from {low} to {high}.")
    return value


def _color(value: Any, name: str) -> tuple[int, int, int, int]:
    if not isinstance(value, str) or not HEX_RE.fullmatch(value): raise ValidationError(f"{name} must be hex colour #RGB, #RRGGBB or #RRGGBBAA.")
    digits = value[1:]
    if len(digits) == 3: digits = "".join(ch * 2 for ch in digits)
    if len(digits) == 6: digits += "ff"
    return tuple(int(digits[i:i + 2], 16) for i in (0, 2, 4, 6))  # type: ignore[return-value]


@lru_cache(maxsize=64)
def _load_font(path: str, size: int):
    if not Path(path).is_file(): raise ValidationError(f"Font file not found: {path}")
    try: return ImageFont.truetype(path, size)
    except Exception as exc: raise ValidationError(f"Could not load font '{path}': {exc}") from exc


def _unknown(name: str, allowed: set[str], actual: dict[str, Any]) -> None:
    extra = set(actual) - allowed
    if extra: raise ValidationError(f"{name} has unsupported fields: {', '.join(sorted(extra))}")


def _wrap(text: str, font: Any, max_width: float) -> str:
    output: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split(); lines: list[str] = []; current = ""
        for word in words:
            trial = f"{current} {word}".strip()
            if current and font.getlength(trial) > max_width:
                lines.append(current); current = word
            else: current = trial
        if current or not lines: lines.append(current)
        output.extend(lines)
    return "\n".join(output)


def _common(raw: dict[str, Any], prefix: str, duration: float) -> dict[str, Any]:
    start = _num(raw.get("start_s", 0.0), f"{prefix}.start_s", low=0.0)
    end = _num(raw.get("end_s", duration), f"{prefix}.end_s", low=0.0)
    if end <= start: raise ValidationError(f"{prefix}.end_s must be greater than start_s.")
    if end > duration + 0.001: raise ValidationError(f"{prefix}.end_s exceeds overlay duration.")
    fade_in = _num(raw.get("fade_in_s", 0.0), f"{prefix}.fade_in_s", low=0.0); fade_out = _num(raw.get("fade_out_s", 0.0), f"{prefix}.fade_out_s", low=0.0)
    scale = _num(raw.get("scale_from", 1.0), f"{prefix}.scale_from", low=0.1, high=1.0)
    return {"start_s": start, "end_s": end, "fade_in_s": fade_in, "fade_out_s": fade_out, "slide_from_x": _num(raw.get("slide_from_x", 0.0), f"{prefix}.slide_from_x", low=-200.0, high=200.0), "slide_from_y": _num(raw.get("slide_from_y", 0.0), f"{prefix}.slide_from_y", low=-200.0, high=200.0), "scale_from": scale, "opacity": _num(raw.get("opacity", 1.0), f"{prefix}.opacity", low=0.0, high=1.0)}


def validate_overlay_spec(spec: dict[str, Any]) -> dict[str, Any]:
    _require_pillow()
    if not isinstance(spec, dict): raise ValidationError("Overlay spec must be a JSON object.")
    _unknown("spec", TOP_KEYS, spec)
    if spec.get("schema_version") != 1: raise ValidationError("Overlay spec schema_version must be 1.")
    name = spec.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120 or any(ord(ch) < 32 for ch in name): raise ValidationError("Overlay name must be non-empty text up to 120 characters.")
    width = _int(spec.get("width"), "width", low=32, high=7680); height = _int(spec.get("height"), "height", low=32, high=7680)
    if width % 2 or height % 2: raise ValidationError("Overlay width and height must be even for ProRes 4:4:4 alpha encoding.")
    fps = _num(spec.get("fps"), "fps", low=1.0, high=120.0); duration = _num(spec.get("duration_s"), "duration_s", low=0.04, high=600.0)
    frames = round(duration * fps)
    if frames < 1 or frames > 18000: raise ValidationError("Overlay frame count is outside supported bounds.")
    safe_margin = spec.get("safe_margin_px", round(min(width, height) * 0.035))
    if isinstance(safe_margin, bool) or not isinstance(safe_margin, int) or safe_margin < 0 or safe_margin > min(width, height) // 3: raise ValidationError("safe_margin_px must be an integer from 0 to one third of the shorter frame dimension.")
    probe_draw = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    elements_raw = spec.get("elements") or []; cues = spec.get("cues") or []
    if not isinstance(elements_raw, list) or not isinstance(cues, list): raise ValidationError("elements and cues must be lists.")
    if len(elements_raw) + len(cues) == 0: raise ValidationError("Overlay needs at least one element or caption cue.")
    normalized: list[dict[str, Any]] = []; font_paths: set[str] = set()
    for index, raw in enumerate(elements_raw):
        prefix = f"elements[{index}]"; _common(raw, prefix, duration)
        if not isinstance(raw, dict): raise ValidationError(f"{prefix} must be an object.")
        kind = raw.get("type")
        if kind == "text":
            _unknown(prefix, COMMON_KEYS | TEXT_KEYS, raw)
            text = raw.get("text"); font_path = raw.get("font")
            if not isinstance(text, str) or not text.strip(): raise ValidationError(f"{prefix}.text must be non-empty.")
            if not isinstance(font_path, str) or not font_path or not Path(font_path).is_file(): raise ValidationError(f"{prefix}.font file not found: {font_path}")
            size = _int(raw.get("font_size"), f"{prefix}.font_size", low=4, high=800); font = _load_font(font_path, size)
            x = _num(raw.get("x", 0.5), f"{prefix}.x", low=0.0, high=1.0); y = _num(raw.get("y", 0.5), f"{prefix}.y", low=0.0, high=1.0)
            anchor = raw.get("anchor", "mm")
            if anchor not in ANCHORS: raise ValidationError(f"{prefix}.anchor is not a supported Pillow anchor.")
            max_width = raw.get("max_width_px"); wrapped = _wrap(text.strip(), font, _num(max_width, f"{prefix}.max_width_px", low=1.0)) if max_width is not None else text.strip()
            stroke = _int(raw.get("stroke_width", 0), f"{prefix}.stroke_width", low=0, high=20)
            spacing = max(2, round(size * 0.14)); shadow_enabled = bool(raw.get("shadow", False)); shadow_blur = _num(raw.get("shadow_blur", 3), f"{prefix}.shadow_blur", low=0.0, high=40.0); shadow_off_y = _num(raw.get("shadow_offset_y", 3), f"{prefix}.shadow_offset_y", low=-100.0, high=100.0)
            bbox = probe_draw.multiline_textbbox((x * width, y * height), wrapped, font=font, anchor=anchor, stroke_width=stroke, align="center", spacing=spacing)
            pad_l = shadow_blur if shadow_enabled else 0.0; pad_t = shadow_blur if shadow_enabled else 0.0; pad_r = pad_l; pad_b = shadow_blur + max(0.0, shadow_off_y) if shadow_enabled else 0.0
            bounds = (bbox[0] - pad_l, bbox[1] - pad_t, bbox[2] + pad_r, bbox[3] + pad_b)
            if bounds[0] < safe_margin - 0.5 or bounds[1] < safe_margin - 0.5 or bounds[2] > width - safe_margin + 0.5 or bounds[3] > height - safe_margin + 0.5: raise ValidationError(f"{prefix}.text '{text.strip()[:32]}' renders outside the {safe_margin}px safe area of {width}x{height} (bounds {round(bounds[0],1)},{round(bounds[1],1)}–{round(bounds[2],1)},{round(bounds[3],1)}). Reduce font_size, reposition, wrap, or explicitly set safe_margin_px.")
            item = {"type": "text", "text": wrapped, "font_path": font_path, "font": font, "color": _color(raw.get("color", "#ffffffff"), f"{prefix}.color"), "x": x, "y": y, "anchor": anchor, "stroke_width": stroke, "stroke_fill": _color(raw["stroke_fill"], f"{prefix}.stroke_fill") if raw.get("stroke_fill") is not None else None, "shadow": bool(raw.get("shadow", False)), "shadow_color": _color(raw.get("shadow_color", "#000000b3"), f"{prefix}.shadow_color"), "shadow_blur": shadow_blur, "shadow_offset_y": shadow_off_y}
            item.update(_common(raw, prefix, duration)); normalized.append(item); font_paths.add(font_path)
        elif kind == "rect":
            _unknown(prefix, COMMON_KEYS | RECT_KEYS, raw)
            item = {"type": "rect", "x": _num(raw.get("x"), f"{prefix}.x", low=0.0, high=1.0), "y": _num(raw.get("y"), f"{prefix}.y", low=0.0, high=1.0), "w": _num(raw.get("width"), f"{prefix}.width", low=0.0001, high=1.0), "h": _num(raw.get("height"), f"{prefix}.height", low=0.0001, high=1.0), "radius": _num(raw.get("radius", 0.0), f"{prefix}.radius", low=0.0, high=1000.0), "fill": _color(raw.get("fill"), f"{prefix}.fill"), "outline": _color(raw["outline"], f"{prefix}.outline") if raw.get("outline") is not None else None, "outline_width": _int(raw.get("outline_width", 0), f"{prefix}.outline_width", low=0, high=50)}
            item.update(_common(raw, prefix, duration)); normalized.append(item)
        else: raise ValidationError(f"{prefix}.type must be 'text' or 'rect'.")
    if cues:
        style = spec.get("style") or {}
        if not isinstance(style, dict): raise ValidationError("style must be an object.")
        _unknown("style", STYLE_KEYS, style)
        font_path = style.get("font");
        if not isinstance(font_path, str) or not font_path or not Path(font_path).is_file(): raise ValidationError(f"style.font file not found: {font_path}")
        size = _int(style.get("font_size"), "style.font_size", low=4, high=400); font = _load_font(font_path, size)
        color = _color(style.get("color", "#f4eadbff"), "style.color"); bg = _color(style["background"], "style.background") if style.get("background") is not None else None
        pad_x = _num(style.get("padding_x", 12), "style.padding_x", low=0.0, high=400.0); pad_y = _num(style.get("padding_y", 8), "style.padding_y", low=0.0, high=400.0)
        radius = _num(style.get("background_radius", 8), "style.background_radius", low=0.0, high=500.0); bottom = _num(style.get("bottom_margin_px", height * 0.1), "style.bottom_margin_px", low=0.0, high=height * 0.8)
        max_w = _num(style.get("max_width_px", width * 0.82), "style.max_width_px", low=10.0, high=width * 0.98); cx_norm = _num(style.get("x", 0.5), "style.x", low=0.05, high=0.95)
        fade_in = _num(style.get("fade_in_s", 0.04), "style.fade_in_s", low=0.0, high=1.0); fade_out = _num(style.get("fade_out_s", 0.04), "style.fade_out_s", low=0.0, high=1.0); opacity = _num(style.get("opacity", 1.0), "style.opacity", low=0.0, high=1.0); scale = _num(style.get("scale_from", 0.98), "style.scale_from", low=0.1, high=1.0)
        shadow = bool(style.get("shadow", True)); shadow_color = _color(style.get("shadow_color", "#000000b3"), "style.shadow_color"); shadow_blur = _num(style.get("shadow_blur", 3), "style.shadow_blur", low=0.0, high=40.0); shadow_offset = _num(style.get("shadow_offset_y", 3), "style.shadow_offset_y", low=-100.0, high=100.0)
        for index, cue in enumerate(cues):
            if not isinstance(cue, dict): raise ValidationError(f"cues[{index}] must be an object.")
            _unknown(f"cues[{index}]", {"text", "start_s", "end_s"}, cue); text = cue.get("text")
            if not isinstance(text, str) or not text.strip(): raise ValidationError(f"cues[{index}].text must be non-empty.")
            wrapped = _wrap(text.strip(), font, max_w); cue_spacing = max(2, round(size * 0.14)); bbox = probe_draw.multiline_textbbox((0, 0), wrapped, font=font, anchor="mm", align="center", spacing=cue_spacing)
            text_w = bbox[2] - bbox[0]; text_h = bbox[3] - bbox[1]; box_w = text_w + 2 * pad_x; box_h = text_h + 2 * pad_y; center_x = cx_norm * width; bottom_px = height - bottom; center_y = bottom_px - box_h / 2
            shape_pad = shadow_blur + abs(shadow_offset) if shadow else 0.0; shape_x0 = center_x - box_w / 2 - shape_pad; shape_y0 = center_y - box_h / 2 - shape_pad; shape_x1 = center_x + box_w / 2 + shape_pad; shape_y1 = center_y + box_h / 2 + shape_pad
            if shape_x0 < safe_margin - 0.5 or shape_y0 < safe_margin - 0.5 or shape_x1 > width - safe_margin + 0.5 or shape_y1 > height - safe_margin + 0.5: raise ValidationError(f"cues[{index}] '{text.strip()[:32]}' renders outside the {safe_margin}px safe area of {width}x{height}. Shorten/re-wrap text, reduce font/padding, raise bottom margin, or set safe_margin_px intentionally.")
            timing = {"start_s": _num(cue.get("start_s"), f"cues[{index}].start_s", low=0.0), "end_s": _num(cue.get("end_s"), f"cues[{index}].end_s", low=0.0)}
            if timing["end_s"] <= timing["start_s"]: raise ValidationError(f"cues[{index}].end_s must be greater than start_s.")
            if timing["end_s"] > duration + 0.001: raise ValidationError(f"cues[{index}].end_s exceeds overlay duration.")
            anim = {"fade_in_s": fade_in, "fade_out_s": fade_out, "slide_from_x": 0.0, "slide_from_y": 0.0, "scale_from": scale, "opacity": opacity, **timing}
            if bg is not None:
                normalized.append({"type": "rect", "x": center_x / width, "y": center_y / height, "w": box_w / width, "h": box_h / height, "radius": radius, "fill": bg, "outline": None, "outline_width": 0, **anim})
            normalized.append({"type": "text", "text": wrapped, "font_path": font_path, "font": font, "color": color, "x": center_x / width, "y": center_y / height, "anchor": "mm", "stroke_width": 0, "stroke_fill": None, "shadow": shadow, "shadow_color": shadow_color, "shadow_blur": shadow_blur, "shadow_offset_y": shadow_offset, "line_spacing": max(2, round(size * 0.14)), **anim})
        font_paths.add(font_path)
    fonts = [{"path": path, "sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest()} for path in sorted(font_paths)]
    return {"name": name.strip(), "slug": slugify(name.strip(), "overlay"), "width": width, "height": height, "fps": fps, "duration_s": duration, "frame_count": frames, "safe_margin_px": safe_margin, "elements": normalized, "fonts": fonts}


def _ease_out_cubic(value: float) -> float:
    return 1.0 - (1.0 - max(0.0, min(1.0, value))) ** 3


def _element_layer(norm: dict[str, Any], width: int, height: int, t: float):
    item = norm; start = item["start_s"]; end = item["end_s"]
    if t < start - 1e-9 or t >= end - 1e-9: return None
    p_in = 1.0 if item["fade_in_s"] <= 0 else max(0.0, min(1.0, (t - start) / item["fade_in_s"])); p_out = 1.0 if item["fade_out_s"] <= 0 else max(0.0, min(1.0, (end - t) / item["fade_out_s"]))
    eased = _ease_out_cubic(p_in); alpha_factor = item["opacity"] * _ease_out_cubic(p_in) * _ease_out_cubic(p_out)
    if alpha_factor <= 0.0001: return None
    dx = (1 - eased) * item["slide_from_x"]; dy = (1 - eased) * item["slide_from_y"]; ax = item["x"] * width; ay = item["y"] * height; layer = Image.new("RGBA", (width, height), (0, 0, 0, 0)); draw = ImageDraw.Draw(layer)
    if item["type"] == "rect":
        w = item["w"] * width; h = item["h"] * height; x0 = ax + dx - w / 2; y0 = ay + dy - h / 2; box = (round(x0), round(y0), round(x0 + w), round(y0 + h))
        draw.rounded_rectangle(box, radius=round(item["radius"]), fill=item["fill"], outline=item["outline"], width=item["outline_width"])
    else:
        pos = (round(ax + dx), round(ay + dy)); text = item["text"]; font = item["font"]; spacing = item.get("line_spacing", 4); kwargs = {"font": font, "anchor": item["anchor"], "align": "center", "spacing": spacing}
        if item["shadow"]:
            shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0)); ImageDraw.Draw(shadow).multiline_text((pos[0], pos[1] + item["shadow_offset_y"]), text, fill=item["shadow_color"], stroke_width=item["stroke_width"], stroke_fill=item["shadow_color"], **kwargs)
            if item["shadow_blur"] > 0: shadow = shadow.filter(ImageFilter.GaussianBlur(item["shadow_blur"]))
            layer = Image.alpha_composite(shadow, layer); draw = ImageDraw.Draw(layer)
        draw.multiline_text(pos, text, fill=item["color"], stroke_width=item["stroke_width"], stroke_fill=item["stroke_fill"], **kwargs)
    scale = item["scale_from"] + (1.0 - item["scale_from"]) * eased
    if abs(scale - 1.0) > 0.0001:
        nw = max(1, round(width * scale)); nh = max(1, round(height * scale)); layer = layer.resize((nw, nh), Image.Resampling.LANCZOS); canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0)); px = ax + dx; py = ay + dy; canvas.alpha_composite(layer, (round(px - px * scale), round(py - py * scale))); layer = canvas
    if alpha_factor < 0.9999:
        r, g, b, a = layer.split(); a = a.point(lambda value: int(value * alpha_factor)); layer = Image.merge("RGBA", (r, g, b, a))
    return layer


def render_overlay(spec: dict[str, Any], out_dir: Path | str) -> dict[str, Any]:
    _require_pillow(); normalized = validate_overlay_spec(spec)
    from .media import require_binary
    ffmpeg = require_binary("ffmpeg"); out = Path(out_dir); out.mkdir(parents=True, exist_ok=True); mov = out / "overlay.mov"; poster = out / "poster.png"
    width, height, fps, count = normalized["width"], normalized["height"], normalized["fps"], normalized["frame_count"]
    cmd = [ffmpeg, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{width}x{height}", "-r", str(fps), "-i", "-", "-an", "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-qscale:v", "9", "-vendor", "apl0", "-movflags", "+faststart", str(mov)]
    errfile = tempfile.TemporaryFile(mode="w+t", encoding="utf-8"); proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errfile)
    poster_index = min(count // 2, count - 1)
    try:
        for index in range(count):
            t = index / fps; frame = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            for element in normalized["elements"]:
                layer = _element_layer(element, width, height, t)
                if layer is not None: frame = Image.alpha_composite(frame, layer)
            if index == poster_index: frame.save(poster)
            assert proc.stdin is not None; proc.stdin.write(frame.tobytes())
        proc.stdin.close(); code = proc.wait(timeout=120)
    except Exception:
        proc.kill(); proc.wait(); errfile.close(); raise
    errfile.flush(); errfile.seek(0); stderr = errfile.read(); errfile.close()
    if code != 0:
        if mov.exists(): mov.unlink()
        raise ValidationError(f"Overlay encoding failed (ffmpeg exit {code}): {stderr.strip()[:500]}")
    from .util import sha256_file
    manifest = {"schema_version": 1, "name": normalized["name"], "slug": normalized["slug"], "generated_at": utc_now(), "file": "overlay.mov", "poster": "poster.png", "width": width, "height": height, "fps": fps, "duration_s": normalized["duration_s"], "frame_count": count, "safe_margin_px": normalized["safe_margin_px"], "codec": "prores_ks", "profile": "4444", "pix_fmt": "yuva444p10le", "sha256": sha256_file(mov), "bytes": mov.stat().st_size, "fonts": normalized["fonts"], "spec_sha256": hashlib.sha256(json.dumps(spec, sort_keys=True, ensure_ascii=True).encode()).hexdigest(), "premiere": {"suggested_plan_shot": {"source": "overlay.mov", "origin": "generated", "track": 1, "timeline_start_s": 0.0, "link_audio": False}, "note": "Alpha ProRes 4444 overlay. Import/place on a higher video track over base picture; do not link audio. Adjust track/time to taste."}, "notes": ["Rendered locally from deterministic spec. Font files are not bundled in the repo; their local paths/hashes are recorded for provenance and licensing review."]}
    atomic_write_json(out / "manifest.json", manifest); return manifest
