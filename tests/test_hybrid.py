"""Offline smoke tests for the optional recognizer. No network or model weights."""

import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SECTIONS = ROOT / "manga_sections"


class HybridTests(unittest.TestCase):
    def test_assets_and_corrupt_cache(self):
        assets = runpy.run_path(str(SECTIONS / "32_hybrid_models.py"))
        fetch = assets["_hybrid_models"]
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "ng.npz"
            dest.write_bytes(b"partial")
            files = fetch.__globals__["_HYBRID_FILES"]
            with patch.dict(
                fetch.__globals__, _HYBRID_FILES={"ng.npz": files["ng.npz"]}
            ):
                fetch(tmp, "en")
                self.assertEqual(dest.read_bytes(), b"partial")
                fetch(tmp, "ko", source_dir=ROOT / ".github/ocr")
                self.assertEqual(
                    dest.read_bytes(), (ROOT / ".github/ocr/ng.npz").read_bytes()
                )

    def test_joined_rows(self):
        build = runpy.run_path(str(SECTIONS / "35_hybrid.py"))["_build_hybrid_ocr"]
        with patch("onnxruntime.InferenceSession"), patch.object(
            Path, "read_text", return_value="[]"
        ):
            engine = build("zh", ROOT)
        image = np.full((125, 175), 255, np.uint8)
        self.assertIsNone(engine.retry_rows(image, (0, 0, 175, 125)))
        for top in range(5, 115, 23):
            for x in range(8, 160, 14):
                image[top : top + 20, x : x + 6] = 0
        image[6:116, 10] = 0
        engine.recognize = lambda lines: [("测试", 0.94)] * len(lines)
        result = engine.retry_rows(image, (0, 0, 175, 125))
        self.assertEqual(len(result[2]), 5)
        self.assertEqual(result[0], "测试" * 5)
