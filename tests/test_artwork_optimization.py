from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image


class ArtworkOptimizationTests(unittest.TestCase):
    def test_creates_verified_derivative_and_preserves_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            assets = root / "assets"
            assets.mkdir(parents=True)
            source = assets / "portrait.png"
            # Deterministic high-entropy pixels make the PNG exceed the
            # optimizer's minimum-size threshold.
            image = Image.effect_noise((640, 640), 100).convert("RGB")
            image.save(source, format="PNG")
            (root / "renderer.py").write_text(
                'ART = "assets/portrait.png"\n', encoding="utf-8"
            )
            before = hashlib.sha256(source.read_bytes()).hexdigest()
            output = Path(tmp) / "optimized"

            script = Path(__file__).resolve().parents[1] / "scripts" / "optimize_artwork.py"
            result = subprocess.run(
                [sys.executable, str(script), "--root", str(root),
                 "--output", str(output), "--max-edge", "512", "--quality", "88"],
                check=False, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["totals"]["converted"], 1)
            item = manifest["items"][0]
            self.assertEqual(item["status"], "converted")
            self.assertIn("renderer.py", item["references"])
            derivative = output / item["output"]
            with Image.open(derivative) as converted:
                self.assertEqual(converted.format, "WEBP")
                self.assertEqual(converted.size, (512, 512))
                converted.verify()
            after = hashlib.sha256(source.read_bytes()).hexdigest()
            self.assertEqual(before, after)
            self.assertTrue(source.exists())

    def test_small_images_are_skipped_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            assets = root / "assets"
            assets.mkdir(parents=True)
            source = assets / "tiny.png"
            Image.new("RGB", (16, 16), "white").save(source, format="PNG")
            output = Path(tmp) / "optimized"
            script = Path(__file__).resolve().parents[1] / "scripts" / "optimize_artwork.py"
            result = subprocess.run(
                [sys.executable, str(script), "--root", str(root), "--output", str(output)],
                check=False, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["items"][0]["status"], "skipped_small")
            self.assertEqual(manifest["totals"]["converted"], 0)


if __name__ == "__main__":
    unittest.main()
