from __future__ import annotations
import importlib, json, sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))
from studio.errors import CapabilityError, ValidationError  # noqa: E402
from studio.transcribe import speech_capability, transcribe_media, transcribe_project  # noqa: E402
from studio.workspace import Workspace  # noqa: E402


class FakeWhisper:
    def __init__(self, *args, **kwargs): self.init_args = args; self.init_kwargs = kwargs
    def transcribe(self, path, **kwargs):
        self.call = {"path": path, **kwargs}
        info = SimpleNamespace(language="en", language_probability=0.987, duration=2.4)
        segs = [SimpleNamespace(start=0.2, end=1.15, text=" I was hesitant.", words=[SimpleNamespace(start=0.2, end=0.36, word=" I", probability=0.99), SimpleNamespace(start=0.36, end=0.58, word=" was", probability=0.98), SimpleNamespace(start=0.6, end=1.15, word=" hesitant.", probability=0.95)]), SimpleNamespace(start=1.5, end=2.1, text=" At first.", words=[SimpleNamespace(start=1.5, end=1.68, word=" At", probability=0.97), SimpleNamespace(start=1.7, end=2.1, word=" first.", probability=0.94)])]
        return iter(segs), info


class TranscriptionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name).resolve(); self.ws = Workspace(self.root); self.project = "speech-demo"
        self.audio = self.ws.source_dir(self.project) / "voice.wav"; self.audio.parent.mkdir(parents=True); self.audio.write_bytes(b"fake-wav-for-injected-backend")
        self.backend = FakeWhisper("fake", device="cpu")

    def tearDown(self) -> None: self.tmp.cleanup()

    def test_injected_local_backend_normalizes_words_and_writes_durable_transcript(self) -> None:
        result = transcribe_project(self.ws, self.project, "voice.wav", backend=self.backend, model_name="fake-tiny", language="en")
        evidence = self.ws.state_dir(self.project) / "evidence" / "transcript.json"
        self.assertTrue(evidence.is_file()); saved = json.loads(evidence.read_text(encoding="utf-8"))
        self.assertEqual(saved["schema_version"], 1); self.assertEqual(saved["language"], "en"); self.assertAlmostEqual(saved["language_probability"], 0.987)
        self.assertEqual([w["word"] for w in saved["words"]], ["I", "was", "hesitant.", "At", "first."])
        self.assertEqual(saved["words"][0]["start_s"], 0.2); self.assertEqual(saved["words"][0]["end_s"], 0.36); self.assertEqual(saved["words"][0]["probability"], 0.99)
        self.assertEqual(len(saved["segments"]), 2); self.assertEqual(saved["segments"][0]["text"], "I was hesitant.")
        self.assertEqual(saved["backend"], "injected:faster-whisper-compatible"); self.assertEqual(saved["model"], "fake-tiny"); self.assertEqual(saved["source_audio"], "voice.wav")
        self.assertEqual(result["words"][-1]["word"], "first.")
        self.assertEqual(self.backend.call["word_timestamps"], True); self.assertEqual(self.backend.call["language"], "en"); self.assertTrue(self.backend.call["vad_filter"])
        raw_before = self.audio.read_bytes(); self.assertEqual(raw_before, b"fake-wav-for-injected-backend")

    def test_generated_audio_inside_project_state_is_allowed_with_explicit_origin(self) -> None:
        generated = self.ws.state_dir(self.project) / "work" / "audio" / "narration.wav"; generated.parent.mkdir(parents=True); generated.write_bytes(b"generated")
        result = transcribe_project(self.ws, self.project, "work/audio/narration.wav", generated=True, backend=self.backend, model_name="fake-tiny")
        self.assertEqual(result["origin"], "generated"); self.assertEqual(result["source_audio"], "work/audio/narration.wav")
        with self.assertRaises(ValidationError): transcribe_project(self.ws, self.project, "work/audio/missing.wav", generated=True, backend=self.backend)

    def test_missing_optional_backend_is_explicit_and_never_installs_or_downloads(self) -> None:
        with mock.patch.dict(sys.modules, {"faster_whisper": None}):
            with self.assertRaises(CapabilityError) as ctx: transcribe_media(self.audio)
        message = str(ctx.exception).lower(); self.assertIn("faster-whisper", message); self.assertIn("not installed", message); self.assertIn("model weights", message)
        self.assertEqual(speech_capability()["available"], bool(importlib.util.find_spec("faster_whisper")))

    def test_audio_path_must_be_contained_and_backend_output_validated(self) -> None:
        outside = self.root / "outside.wav"; outside.write_bytes(b"x")
        with self.assertRaises(ValidationError): transcribe_project(self.ws, self.project, outside, backend=self.backend)
        with self.assertRaises(ValidationError): transcribe_project(self.ws, self.project, "../outside.wav", backend=self.backend)
        class BadWhisper(FakeWhisper):
            def transcribe(self, path, **kwargs): return iter([SimpleNamespace(start=0.5,end=0.2,text="bad",words=[])]), SimpleNamespace(language="en",language_probability=1.0,duration=0.3)
        with self.assertRaises(ValidationError): transcribe_media(self.audio, backend=BadWhisper())
        class EmptyWhisper(FakeWhisper):
            def transcribe(self, path, **kwargs): return iter([]), SimpleNamespace(language="en",language_probability=1.0,duration=0.3)
        with self.assertRaises(ValidationError): transcribe_media(self.audio, backend=EmptyWhisper())


if __name__ == "__main__":
    unittest.main()
