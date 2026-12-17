from __future__ import annotations
import json, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))
from studio.assembly import assemble_in_premiere, load_assembly_plan, plan_summary  # noqa: E402
from studio.bridge import BridgeError, PremiereBridge  # noqa: E402
from studio.errors import ValidationError  # noqa: E402
from studio.workspace import Workspace  # noqa: E402
from tests.support import have_ffmpeg, make_audio, make_video  # noqa: E402

FAKE = [sys.executable, str(ROOT / "tests" / "fixtures" / "fake_bridge.py")]


@unittest.skipUnless(have_ffmpeg(), "ffmpeg/ffprobe required")
class LayeredAssemblyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name).resolve(); self.ws = Workspace(self.root); self.project = "edit-lab"; src = self.ws.source_dir(self.project) / "footage"; src.mkdir(parents=True)
        self.a = make_video(src / "shot-a.mp4", duration=2.2, fps=10, width=160, height=90, with_audio=True, color="0x225566")
        self.b = make_video(src / "shot-b.mp4", duration=2.0, fps=10, width=160, height=90, with_audio=True, color="0x664422")
        self.project_file = self.root / "staging" / "EditLab.prproj"; self.log = self.root / "calls.jsonl"
        self.plan = {"schema_version": 2, "sequence_name": "Trimmed Layered Cut", "shots": [
            {"source": "footage/shot-a.mp4", "source_in_s": 0.3, "source_out_s": 1.4},
            {"source": "footage/shot-b.mp4", "source_in_s": 0.5, "source_out_s": 1.5, "timeline_start_s": 1.3},
            {"source": "footage/shot-a.mp4", "source_in_s": 0.0, "source_out_s": 0.8, "track": 1, "timeline_start_s": 0.4, "link_audio": False},
        ]}
        self.tracks_initial = {"success": True, "videoTracks": [{"index": 0, "clips": [{"id": "scratch-v", "name": "shot-a.mp4", "startTime": 0, "endTime": 2.2}]}, {"index": 1, "clips": []}], "audioTracks": [{"index": 0, "clips": [{"id": "scratch-a", "name": "shot-a.mp4", "startTime": 0, "endTime": 2.2}]}]}
        self.tracks_empty = {"success": True, "videoTracks": [{"index": 0, "clips": []}, {"index": 1, "clips": []}], "audioTracks": [{"index": 0, "clips": []}]}
        self.structure = {"success": True, "data": {"name": "Trimmed Layered Cut", "id": "seq-fake-1", "durationSeconds": 2.3, "width": 160, "height": 90, "videoTracks": [
            {"index": 0, "clips": [{"name": "shot-a.mp4", "start": 0.0, "end": 1.1, "duration": 1.1, "inPoint": 0.3, "outPoint": 1.4}, {"name": "shot-b.mp4", "start": 1.3, "end": 2.3, "duration": 1.0, "inPoint": 0.5, "outPoint": 1.5}]},
            {"index": 1, "clips": [{"name": "shot-a.mp4", "start": 0.4, "end": 1.2, "duration": 0.8, "inPoint": 0.0, "outPoint": 0.8}]}, {"index": 2, "clips": []}],
            "audioTracks": [{"index": 0, "clips": [{"name": "shot-a.mp4", "start": 0.0, "end": 1.1, "duration": 1.1, "inPoint": 0.3, "outPoint": 1.4}, {"name": "shot-b.mp4", "start": 1.3, "end": 2.3, "duration": 1.0, "inPoint": 0.5, "outPoint": 1.5}]}, {"index": 1, "clips": []}]}}

    def tearDown(self) -> None: self.tmp.cleanup()

    def bridge_env(self, structure=None):
        return {"FAKE_OPEN_PROJECT": str(self.project_file), "FAKE_BRIDGE_CALL_LOG": str(self.log), "FAKE_STRUCTURE_JSON": json.dumps(structure or self.structure), "FAKE_TRACKS_JSON": json.dumps(self.tracks_initial), "FAKE_TRACKS_AFTER_REMOVE_JSON": json.dumps(self.tracks_empty), "FAKE_REMOVE_COUNT": "2"}

    def calls(self): return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()] if self.log.exists() else []

    def test_schema2_validation_ranges_tracks_overlap_and_negative_values(self) -> None:
        loaded = load_assembly_plan(self.ws, self.project, self.plan)
        self.assertEqual(loaded["schema_version"], 2)
        summary = plan_summary(self.ws, self.project, self.plan)
        self.assertEqual([(s["track"], round(s["timeline_start_s"], 2), round(s["timeline_end_s"], 2), round(s["source_in_s"], 2), round(s["source_out_s"], 2)) for s in summary["shots"]], [(0, 0.0, 1.1, 0.3, 1.4), (0, 1.3, 2.3, 0.5, 1.5), (1, 0.4, 1.2, 0.0, 0.8)])
        self.assertAlmostEqual(summary["total_duration_s"], 2.3, delta=0.08)
        self.assertTrue(summary["requires_batch_route"])
        self.assertEqual([s["link_audio"] for s in summary["shots"]], [True, True, False])
        base = self.plan["shots"]
        bad_shots = [
            [dict(base[0], source_in_s=-0.1)], [dict(base[0], source_in_s=1.5, source_out_s=1.0)],
            [dict(base[0], source_out_s=9.0)], [dict(base[0], source_in_s="x")], [dict(base[0], track=-1)], [dict(base[0], track=1.5)],
            [dict(base[0], link_audio="no")], [dict(base[0], timeline_start_s=-1)],
            [dict(base[0]), dict(base[1], timeline_start_s=1.0)],
        ]
        for shots in bad_shots:
            with self.subTest(shots=str(shots)[:110]):
                with self.assertRaises(ValidationError):
                    plan_summary(self.ws, self.project, {"schema_version": 2, "sequence_name": "Bad", "shots": shots})

    def test_generated_overlay_origin_resolves_only_inside_project_state_and_requires_batch(self) -> None:
        overlay_dir = self.ws.state_dir(self.project) / "work" / "overlays" / "title" / "overlay.mov"
        make_video(overlay_dir, duration=0.8, fps=10, width=160, height=90, with_audio=False, color="0x223344")
        plan = {"schema_version": 2, "sequence_name": "With Forge", "shots": [
            {"source": "footage/shot-a.mp4"},
            {"source": "work/overlays/title/overlay.mov", "origin": "generated", "track": 1, "timeline_start_s": 0.3, "link_audio": False},
        ]}
        summary = plan_summary(self.ws, self.project, plan)
        self.assertTrue(summary["requires_batch_route"])
        self.assertEqual(summary["shots"][1]["origin"], "generated")
        self.assertEqual(Path(summary["shots"][1]["resolved_source"]), overlay_dir.resolve())
        self.assertEqual(len(summary["shots"]), 2)
        for bad in [
            {"source": "work/overlays/title/../outside.mov", "origin": "generated", "track": 1},
            {"source": "/etc/passwd", "origin": "generated", "track": 1},
            {"source": "footage/shot-a.mp4", "origin": "generated", "track": 1},
            {"source": "footage/shot-a.mp4", "origin": "somewhere", "track": 1},
        ]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValidationError):
                    plan_summary(self.ws, self.project, {"schema_version": 2, "sequence_name": "Bad", "shots": [{"source": "footage/shot-a.mp4"}, bad]})

    def test_independent_audio_tracks_are_batched_on_separate_lanes_and_verified(self) -> None:
        voice = make_audio(self.ws.state_dir(self.project) / "work" / "audio" / "voice.wav", duration=1.2); score = make_audio(self.ws.state_dir(self.project) / "work" / "audio" / "score.wav", duration=1.3)
        plan = {"schema_version": 2, "sequence_name": "Film With Sound", "shots": [
            {"source": "footage/shot-a.mp4", "link_audio": False}, {"source": "footage/shot-b.mp4", "timeline_start_s": 2.2, "link_audio": False},
            {"source": "work/audio/voice.wav", "origin": "generated", "media_type": "audio", "track": 1, "timeline_start_s": 0.25},
            {"source": "work/audio/score.wav", "origin": "generated", "media_type": "audio", "track": 2, "timeline_start_s": 0.0},
        ]}
        summary = plan_summary(self.ws, self.project, plan); self.assertTrue(summary["requires_batch_route"]); self.assertAlmostEqual(summary["total_duration_s"], 4.2, delta=0.08)
        self.assertEqual([(s["media_type"], s["track"], s["timeline_start_s"], s["link_audio"]) for s in summary["shots"]], [("video", 0, 0.0, False), ("video", 0, 2.2, False), ("audio", 1, 0.25, False), ("audio", 2, 0.0, False)])
        structure = json.loads(json.dumps(self.structure)); data = structure["data"]; data["name"] = "Film With Sound"; data["durationSeconds"] = 4.2
        data["videoTracks"][0]["clips"] = [{"name": "shot-a.mp4", "start": 0.0, "end": 2.2, "duration": 2.2, "inPoint": 0.0, "outPoint": 2.2}, {"name": "shot-b.mp4", "start": 2.2, "end": 4.2, "duration": 2.0, "inPoint": 0.0, "outPoint": 2.0}]
        data["videoTracks"][1]["clips"] = []
        data["audioTracks"] = [{"index": 0, "clips": []}, {"index": 1, "clips": [{"name": "voice.wav", "start": 0.25, "end": 1.45, "duration": 1.2, "inPoint": 0.0, "outPoint": 1.2}]}, {"index": 2, "clips": [{"name": "score.wav", "start": 0.0, "end": 1.3, "duration": 1.3, "inPoint": 0.0, "outPoint": 1.3}]}]
        with PremiereBridge(FAKE, temp_dir=self.root, env=self.bridge_env(structure=structure), request_timeout=5) as bridge:
            result = assemble_in_premiere(self.ws, self.project, plan, bridge=bridge, expected_project=self.project_file)
        self.assertTrue(result["success"]); self.assertTrue(result["readback_verified"]); self.assertTrue(result["saved"]); self.assertEqual([s["media_type"] for s in result["shots"]], ["video", "video", "audio", "audio"])
        calls = self.calls(); batch = next(c["arguments"] for c in calls if c["tool"] == "add_to_timeline_batch")["clips"]
        self.assertEqual([(c["trackIndex"], c["time"], c["linkAudio"], c["sourceInPoint"], c["sourceOutPoint"]) for c in batch], [(0, 0.0, False, 0.0, 2.2), (0, 2.2, False, 0.0, 2.0), (1, 0.25, False, 0.0, 1.2), (2, 0.0, False, 0.0, 1.3)])
        imports = [Path(c["arguments"]["filePath"]).name for c in calls if c["tool"] == "import_media"]; self.assertEqual(imports, ["shot-a.mp4", "shot-b.mp4", "voice.wav", "score.wav"])
        self.assertEqual(len(result["readback"]["audioTracks"]), 3)
        added = [c for c in calls if c["tool"] == "add_track"]
        self.assertEqual([c["arguments"]["trackType"] for c in added], ["audio", "audio"]); self.assertTrue(all(c["arguments"]["position"] == "above" for c in added))

    def test_audio_only_preconditions_reject_video_files_linked_flag_and_bad_media_type(self) -> None:
        base = {"schema_version": 2, "sequence_name": "Bad Audio", "shots": [{"source": "footage/shot-a.mp4"}]}
        with self.assertRaises(ValidationError): plan_summary(self.ws, self.project, {**base, "shots": [{"source": "footage/shot-a.mp4", "media_type": "audio"}]})
        with self.assertRaises(ValidationError): plan_summary(self.ws, self.project, {**base, "shots": [{"source": "work/voice.wav", "origin": "generated", "media_type": "audio", "link_audio": True}]})
        with self.assertRaises(ValidationError): plan_summary(self.ws, self.project, {**base, "shots": [{"source": "footage/shot-a.mp4", "media_type": "picture"}]})
        audio = make_audio(self.ws.state_dir(self.project) / "work" / "voice.wav", duration=0.5)
        with self.assertRaises(ValidationError): plan_summary(self.ws, self.project, {**base, "shots": [{"source": "work/voice.wav", "origin": "generated", "media_type": "video"}]})
        good = plan_summary(self.ws, self.project, {**base, "shots": [{"source": "footage/shot-a.mp4", "link_audio": False}, {"source": "work/voice.wav", "origin": "generated", "media_type": "audio", "track": 1}]})
        self.assertEqual(good["shots"][1]["media_type"], "audio"); self.assertEqual(good["shots"][1]["track"], 1)

    def test_schema2_full_length_clean_sequence_keeps_fast_append_route(self) -> None:
        summary = plan_summary(self.ws, self.project, {"schema_version": 2, "sequence_name": "Simple", "shots": [{"source": "footage/shot-a.mp4"}, {"source": "footage/shot-b.mp4"}]})
        self.assertFalse(summary["requires_batch_route"])
        self.assertAlmostEqual(summary["total_duration_s"], 4.2, delta=0.1)

    def test_advanced_route_clears_template_places_trimmed_gapped_layers_and_verifies(self) -> None:
        env = self.bridge_env()
        with PremiereBridge(FAKE, temp_dir=self.root, env=env, request_timeout=5) as bridge:
            result = assemble_in_premiere(self.ws, self.project, self.plan, bridge=bridge, expected_project=self.project_file)
        self.assertTrue(result["success"]); self.assertTrue(result["readback_verified"]); self.assertTrue(result["saved"])
        self.assertAlmostEqual(result["sequence"]["duration_s"], 2.3, delta=0.08)
        self.assertIn("add_to_timeline_batch", result["route"])
        calls = self.calls(); tools = [c["tool"] for c in calls]
        self.assertEqual(tools[:6], ["import_media", "import_media", "create_sequence_from_clips", "list_sequence_tracks", "remove_from_timeline", "remove_from_timeline"])
        self.assertEqual(tools[6:], ["list_sequence_tracks", "add_to_timeline_batch", "get_sequence_structure", "save_project"])
        imports = [c["arguments"]["filePath"] for c in calls if c["tool"] == "import_media"]
        self.assertEqual([Path(p).name for p in imports], ["shot-a.mp4", "shot-b.mp4"])
        batch = next(c["arguments"] for c in calls if c["tool"] == "add_to_timeline_batch")["clips"]
        self.assertEqual(len(batch), 3)
        self.assertEqual([(c["trackIndex"], c["time"], c["linkAudio"], c["sourceInPoint"], c["sourceOutPoint"]) for c in batch], [(0, 0.0, True, 0.3, 1.4), (0, 1.3, True, 0.5, 1.5), (1, 0.4, False, 0.0, 0.8)])
        self.assertEqual(batch[0]["projectItemId"], batch[2]["projectItemId"])
        self.assertEqual(sorted([(s["track"], s["name"]) for s in result["shots"]]), [(0, "shot-a.mp4"), (0, "shot-b.mp4"), (1, "shot-a.mp4")])

    def test_advanced_readback_mismatch_never_saves(self) -> None:
        bad = json.loads(json.dumps(self.structure)); bad["data"]["videoTracks"][0]["clips"][0]["inPoint"] = 0.0
        env = self.bridge_env(structure=bad)
        with PremiereBridge(FAKE, temp_dir=self.root, env=env, request_timeout=5) as bridge:
            with self.assertRaises(BridgeError) as ctx:
                assemble_in_premiere(self.ws, self.project, self.plan, bridge=bridge, expected_project=self.project_file)
        self.assertIn("readback", str(ctx.exception).lower())
        self.assertNotIn("save_project", [c["tool"] for c in self.calls()])
        self.assertFalse((self.ws.state_dir(self.project) / "versions" / "assembly.json").exists())

    def test_audio_link_mismatch_fails_readback(self) -> None:
        bad = json.loads(json.dumps(self.structure)); bad["data"]["audioTracks"][1]["clips"] = [{"name": "shot-a.mp4", "start": 0.4, "end": 1.2, "duration": 0.8, "inPoint": 0.0, "outPoint": 0.8}]
        env = self.bridge_env(structure=bad)
        with PremiereBridge(FAKE, temp_dir=self.root, env=env, request_timeout=5) as bridge:
            with self.assertRaises(BridgeError): assemble_in_premiere(self.ws, self.project, self.plan, bridge=bridge, expected_project=self.project_file)
        self.assertNotIn("save_project", [c["tool"] for c in self.calls()])


if __name__ == "__main__":
    unittest.main()