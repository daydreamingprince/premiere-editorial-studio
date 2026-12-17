from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "skills" / "premiere-editorial-studio" / "scripts" / "studio" / "web"


class WebAssetTests(unittest.TestCase):
    def test_assets_exist_and_reference_only_local_resources(self) -> None:
        for name in ["index.html", "app.js", "styles.css", "favicon.svg"]:
            self.assertTrue((WEB / name).is_file(), name)
            self.assertGreater((WEB / name).stat().st_size, 30, name)
        html = (WEB / "index.html").read_text(encoding="utf-8")
        combined = html + (WEB / "app.js").read_text(encoding="utf-8") + (WEB / "styles.css").read_text(encoding="utf-8")
        without_xml_namespaces = combined.replace("http://www.w3.org/2000/svg", "")
        self.assertNotRegex(without_xml_namespaces, r"https?://")
        self.assertNotIn("@import", combined)
        self.assertIn('href="/styles.css"', html)
        self.assertIn('src="/app.js"', html)
        scripts = re.findall(r"<script[^>]*>", html)
        self.assertTrue(scripts)
        self.assertTrue(all('src="/app.js"' in tag for tag in scripts))

    def test_accessible_landmarks_controls_and_no_unsafe_html_sinks(self) -> None:
        html = (WEB / "index.html").read_text(encoding="utf-8")
        js = (WEB / "app.js").read_text(encoding="utf-8")
        for marker in ['<main', '<aside', '<video', 'id="timeline"', 'id="composer"', 'id="commentBody"', 'id="commentsList"', 'id="versionSelect"']:
            self.assertIn(marker, html)
        self.assertIn('aria-live="polite"', html)
        for forbidden in ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"]:
            self.assertNotIn(forbidden, js)
        self.assertIn("textContent", js)
        self.assertIn("requestAnimationFrame", js)
        self.assertIn("prefers-reduced-motion", (WEB / "styles.css").read_text(encoding="utf-8"))

    def test_javascript_syntax_is_valid(self) -> None:
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        proc = subprocess.run([node, "--check", str(WEB / "app.js")], capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
