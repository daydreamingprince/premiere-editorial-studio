from __future__ import annotations

import gzip
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.delivery import package_delivery  # noqa: E402
from studio.errors import ValidationError  # noqa: E402
from studio.media import probe_media  # noqa: E402
from studio.util import sha256_file  # noqa: E402
from studio.workspace import Workspace  # noqa: E402
from tests.support import have_ffmpeg, make_video  # noqa: E402


@unittest.skipUnless(have_ffmpeg(), "ffmpeg/ffprobe required")
class DeliveryPackagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name).resolve(); self.ws = Workspace(self.root)
        self.project = "demo-film"; src = self.ws.source_dir(self.project)
        self.a = make_video(src / "footage" / "a.mp4", duration=1.2, fps=10, width=160, height=90, color="0x224466")
        self.b = make_video(src / "footage" / "b.mp4", duration=0.8, fps=10, width=160, height=90, color="0x664422")
        self.export = make_video(self.root / "exports" / "render.mp4", duration=1.2, fps=10, width=160, height=90, with_audio=True, color="0x334455")
        self.caption = self.root / "demo.en.srt"
        self.caption.write_text("1\n00:00:00,000 --> 00:00:01,000\nSynthetic caption for packaging test.\n", encoding="utf-8")
        staging = self.root / "staging"; staging.mkdir()
        self.project_file = staging / "demo-film.prproj"
        def rel(p): return Path(os.path.relpath(p.resolve(), staging.resolve())).as_posix()
        xml = ("<?xml version=\"1.0\" encoding=\"UTF-8\" ?>\n<PremiereData Version=\"3\">\n"
               f"<Media><ActualMediaFilePath>{self.a.resolve()}</ActualMediaFilePath><FilePath>{self.a.resolve()}</FilePath><RelativePath>{rel(self.a)}</RelativePath></Media>\n"
               f"<Media><ActualMediaFilePath>{self.b.resolve()}</ActualMediaFilePath><FilePath>{self.b.resolve()}</FilePath><RelativePath>{rel(self.b)}</RelativePath></Media>\n"
               "</PremiereData>\n")
        self.original_xml = xml
        self.project_file.write_bytes(gzip.compress(xml.encode("utf-8"), mtime=0))

    def tearDown(self) -> None: self.tmp.cleanup()

    def package(self, **overrides):
        kwargs = dict(export_path=self.export, project_file=self.project_file, media_files=[self.a, self.b], caption_files=[self.caption])
        kwargs.update(overrides)
        return package_delivery(self.ws, self.project, **kwargs)

    def test_packages_self_contained_relinked_bundle_with_manifest_and_qc(self) -> None:
        result = self.package()
        finished = self.ws.finished_dir(self.project)
        master = finished / "video" / "demo-film_master.mp4"
        project = finished / "premiere" / "demo-film.prproj"
        self.assertTrue(master.is_file()); self.assertEqual(sha256_file(master), sha256_file(self.export))
        self.assertTrue(project.is_file())
        self.assertTrue((finished / "premiere" / "media" / "a.mp4").is_file())
        self.assertTrue((finished / "premiere" / "media" / "b.mp4").is_file())
        self.assertEqual(sha256_file(finished / "premiere" / "media" / "a.mp4"), sha256_file(self.a))
        self.assertTrue((finished / "captions" / "demo.en.srt").is_file())
        manifest = json.loads((finished / "delivery-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema_version"], 1)
        self.assertEqual(manifest["project"], self.project)
        self.assertEqual(manifest["status"], "technically_verified_awaiting_human_review")
        self.assertTrue(manifest["qc"]["passed"])
        self.assertEqual(manifest["files"]["video"], "video/demo-film_master.mp4")
        self.assertEqual(manifest["files"]["premiere_project"], "premiere/demo-film.prproj")
        self.assertEqual(len(manifest["files"]["media"]), 2)
        self.assertEqual(len(manifest["files"]["captions"]), 1)
        self.assertTrue((finished / "QC-REPORT.md").is_file())
        qc = (finished / "QC-REPORT.md").read_text(encoding="utf-8")
        self.assertIn("PASS", qc); self.assertIn("human review", qc.lower())
        # Original project and source are untouched.
        self.assertEqual(sha256_file(self.project_file), __import__("hashlib").sha256(gzip.compress(self.original_xml.encode("utf-8"), mtime=0)).hexdigest())
        # Premiere project now points only inside the final bundle; relative links are portable.
        xml = gzip.decompress(project.read_bytes()).decode("utf-8")
        self.assertNotIn(str(self.a.resolve()), xml); self.assertNotIn(str(self.b.resolve()), xml)
        self.assertIn(str((finished / "premiere" / "media" / "a.mp4").resolve()), xml)
        self.assertIn("<RelativePath>media/a.mp4</RelativePath>", xml)
        self.assertIn("<RelativePath>media/b.mp4</RelativePath>", xml)
        # Moving the finished folder keeps every manifest target and relative project link intact.
        moved = self.root / "somewhere-else" / self.project
        shutil.move(str(finished), str(moved))
        self.assertFalse(finished.exists())
        manifest2 = json.loads((moved / "delivery-manifest.json").read_text(encoding="utf-8"))
        for rel_path in [manifest2["files"]["video"], manifest2["files"]["premiere_project"], manifest2["files"]["captions"]["demo.en.srt"]["bundled"]]:
            self.assertTrue((moved / rel_path).is_file(), rel_path)
        for media in manifest2["files"]["media"]:
            self.assertEqual(sha256_file(moved / media["bundled"]), media["sha256"])
        xml_moved = gzip.decompress((moved / "premiere" / "demo-film.prproj").read_bytes()).decode("utf-8")
        self.assertIn("<RelativePath>media/a.mp4</RelativePath>", xml_moved)

    def test_previous_release_is_archived_not_silently_overwritten(self) -> None:
        first = self.package(); finished = self.ws.finished_dir(self.project)
        old_hash = sha256_file(finished / "video" / "demo-film_master.mp4")
        export2 = make_video(self.root / "exports" / "render2.mp4", duration=1.2, fps=10, width=160, height=90, with_audio=True, color="0x445566")
        second = self.package(export_path=export2)
        new_hash = sha256_file(finished / "video" / "demo-film_master.mp4")
        self.assertNotEqual(old_hash, new_hash); self.assertEqual(new_hash, sha256_file(export2))
        archives = list((self.ws.state_dir(self.project) / "archive").glob("finished-*"))
        self.assertEqual(len(archives), 1)
        self.assertEqual(sha256_file(archives[0] / "video" / "demo-film_master.mp4"), old_hash)
        self.assertEqual(second["release"], 2)

    def test_failed_qc_blocks_packaging_and_preserves_existing_release(self) -> None:
        self.package(); finished = self.ws.finished_dir(self.project)
        before = {p.relative_to(finished).as_posix(): sha256_file(p) for p in finished.rglob("*") if p.is_file()}
        bad_export = make_video(self.root / "exports" / "quiet.mp4", duration=1.2, fps=10, width=160, height=90, with_audio=True, color="0x112233")
        with self.assertRaises(ValidationError) as ctx:
            self.package(export_path=bad_export, target_lufs=-14.0)
        self.assertIn("qc", str(ctx.exception).lower())
        after = {p.relative_to(finished).as_posix(): sha256_file(p) for p in finished.rglob("*") if p.is_file()}
        self.assertEqual(before, after)
        self.assertEqual(list((self.ws.state_dir(self.project) / "archive").glob("finished-*")), [])

    def test_missing_media_or_malformed_project_is_rejected_before_publish(self) -> None:
        with self.assertRaises(ValidationError):
            self.package(media_files=[self.a, self.root / "missing.mp4"])
        bad = self.root / "bad.prproj"; bad.write_bytes(b"not gzip or xml")
        with self.assertRaises(ValidationError):
            self.package(project_file=bad)
        self.assertFalse(self.ws.finished_dir(self.project).exists())

    def test_same_basename_media_get_distinct_bundle_names(self) -> None:
        d1 = self.ws.source_dir(self.project) / "cam-a"; d2 = self.ws.source_dir(self.project) / "cam-b"; d1.mkdir(); d2.mkdir()
        c = make_video(d1 / "clip.mp4", duration=0.4, fps=10, width=160, height=90, color="0x102030")
        d = make_video(d2 / "clip.mp4", duration=0.5, fps=10, width=160, height=90, color="0x302010")
        xml = "<PremiereData>" + "".join(f"<FilePath>{p.resolve()}</FilePath><RelativePath>{Path(os.path.relpath(p, self.project_file.parent)).as_posix()}</RelativePath>" for p in [c, d]) + "</PremiereData>"
        self.project_file.write_bytes(gzip.compress(xml.encode(), mtime=0))
        manifest = self.package(media_files=[c, d])
        names = sorted(Path(m["bundled"]).name for m in manifest["files"]["media"])
        self.assertEqual(len(set(names)), 2); self.assertTrue(any(n.startswith("clip-") and n.endswith(".mp4") for n in names))
        packaged_xml = gzip.decompress((self.ws.finished_dir(self.project) / "premiere" / "demo-film.prproj").read_bytes()).decode()
        self.assertNotIn(str(c.resolve()), packaged_xml); self.assertNotIn(str(d.resolve()), packaged_xml)


if __name__ == "__main__":
    unittest.main()
