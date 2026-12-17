from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.cli import main  # noqa: E402


class CliTests(unittest.TestCase):
    def invoke(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_doctor_json_is_machine_readable(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            code, out, err = self.invoke(["doctor", "--json"])
            self.assertEqual(code, 0, err)
            data = json.loads(out)
            self.assertIn("tools", data)
            self.assertIn("premiere", data)
            self.assertEqual(err, "")

    def test_unknown_command_returns_nonzero_and_helpful_error(self) -> None:
        code, out, err = self.invoke(["not-a-command"])
        self.assertNotEqual(code, 0)
        self.assertIn("invalid choice", err.lower())

    def test_version_flag(self) -> None:
        code, out, err = self.invoke(["--version"])
        self.assertEqual(code, 0, err)
        self.assertIn("0.1.0", out)


if __name__ == "__main__":
    unittest.main()
