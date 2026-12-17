#!/usr/bin/env python3
"""Build the original synthetic Review Room demo in a workspace (creates .studio state only)."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.review import ReviewStore  # noqa: E402
from studio.workspace import Workspace  # noqa: E402

PROJECT = "review-room-demo"


def build_video(out: Path) -> None:
    gradients = [
        "gradients=s=540x960:r=30:d=3.1:c0=0x1a100b:c1=0x8d4f25:c2=0xe6a15c:c3=0x34241c:n=4:speed=0.018:type=radial",
        "gradients=s=540x960:r=30:d=3.2:c0=0x08191c:c1=0x174850:c2=0x6aa8b3:c3=0xd4a36c:n=4:speed=0.016:type=linear",
        "gradients=s=540x960:r=30:d=3.4:c0=0x1d1112:c1=0x6c3230:c2=0xd27b6d:c3=0x2d1d2a:n=4:speed=0.012:type=spiral",
        "gradients=s=540x960:r=30:d=2.3:c0=0x15101c:c1=0x5b4076:c2=0xf1b66b:c3=0x1b2a35:n=4:speed=0.02:type=circular",
    ]
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for expression in gradients:
        cmd += ["-f", "lavfi", "-i", expression]
    cmd += ["-f", "lavfi", "-i", "sine=frequency=261.63:sample_rate=48000:duration=12.0"]
    cmd += [
        "-filter_complex", "[0:v][1:v][2:v][3:v]concat=n=4:v=1:a=0[v];[v]format=yuv420p[vout];[4:a]volume=0.08,afade=t=in:d=0.3,afade=t=out:st=11.3:d=0.7[a]",
        "-map", "[vout]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", "-shortest", str(out),
    ]
    subprocess.run(cmd, check=True)


def manifest() -> dict:
    return {
        "title": "Review Room — Demo Cut", "duration": 12.0, "fps": 30, "width": 540, "height": 960,
        "cuts": [
            {"id": "cut_01", "label": "Confession", "start": 0.0, "end": 3.1, "role": "hook", "source": "Presenter · warm practical-lit desk"},
            {"id": "cut_02", "label": "The Turn", "start": 3.1, "end": 6.3, "role": "turn", "source": "Macro insert · hands on keyboard"},
            {"id": "cut_03", "label": "Visible Proof", "start": 6.3, "end": 9.7, "role": "proof", "source": "Screen recording · timeline in motion"},
            {"id": "cut_04", "label": "Payoff", "start": 9.7, "end": 12.0, "role": "payoff", "source": "Cinematic location · release beat"},
        ],
        "effects": [
            {"id": "fx_title", "label": "‘hesitant’ kinetic title", "kind": "title", "start": 0.25, "end": 1.45, "target_id": "cut_01"},
            {"id": "fx_caption", "label": "Word-timed hook captions", "kind": "caption", "start": 0.5, "end": 3.0, "target_id": "cut_01"},
            {"id": "fx_key", "label": "Keyboard click accent", "kind": "sound", "start": 3.3, "end": 3.7, "target_id": "cut_02"},
            {"id": "fx_grade", "label": "Warm film grade", "kind": "grade", "start": 0.0, "end": 12.0},
            {"id": "fx_card", "label": "Floating proof card", "kind": "overlay", "start": 6.6, "end": 9.2, "target_id": "cut_03"},
            {"id": "fx_music", "label": "Music breath before CTA", "kind": "music", "start": 9.7, "end": 10.5, "target_id": "cut_04"},
        ],
        "markers": [{"time": 9.7, "label": "Emotional release"}],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Workspace where .studio/projects/review-room-demo will be created")
    args = parser.parse_args()
    ws = Workspace(Path(args.root))
    store = ReviewStore(ws, PROJECT)
    if store.current_version() is not None:
        print(f"Demo already exists in {store.reviews_dir}. Run `./bin/studio review serve {PROJECT} --port 8765`.")
        return 0
    if not shutil.which("ffmpeg"):
        print("ffmpeg is required to generate the synthetic demo.", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        video = Path(tmp) / "demo.mp4"
        build_video(video)
        published = store.publish_version(1, video, manifest())
    store.add_comment(1, "editor", "Demo note · The proof card enters before the UI action it explains. Land it on the first visible drag, not on the previous breath.", {"kind": "effect", "target_id": "fx_card"})
    store.add_comment(1, "editor", "Pinned here so you can see how feedback stays tied to an exact cut and effect. Try adding your own note in the preview →", {"kind": "cut", "target_id": "cut_02"})
    print(f"Created {published['title']} with {len(published['cuts'])} cuts and {len(published['effects'])} effects.")
    print(f"Run: ./bin/studio review serve {PROJECT} --port 8765")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
