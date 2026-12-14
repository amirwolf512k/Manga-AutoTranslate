"""Optional real model test. Set MANGA_FIXTURES to ci_imgs/fixtures."""
import json
import os
from pathlib import Path
from unittest import TestCase, mock, skipUnless

import cv2
import numpy as np
import manga


@skipUnless(os.getenv("MANGA_FIXTURES"), "set MANGA_FIXTURES to run real ONNX tests")
class LamaIntegration(TestCase):
    def test_fixture_recognition_and_cleanup(self):
        root = Path(os.environ["MANGA_FIXTURES"])
        cases = json.loads((root / "ground_truth.json").read_text(encoding="utf8"))["fixtures"]
        with mock.patch.dict(os.environ, {"MANGA_LAMA_ALL": "1", "MANGA_LAMA_BACKEND": "onnx"}):
            tr = manga.MangaTranslator("", provider="ollama", device_pref="cpu",
                                       fake_translate=True, clean_method="lama-manga",
                                       font_path="fonts/Vazirmatn-Regular.ttf")
            tr._ocr_img_parallel = True
            model = tr._get_lama()
            self.assertIsInstance(model, manga.LamaMangaONNX)
            self.assertEqual(model.session.get_providers(), ["CPUExecutionProvider"])
            for name, spec in cases.items():
                with self.subTest(name=name):
                    page = cv2.imread(str(root / name))
                    regions, _, context = tr.extract_regions_phase(page)
                    dialogue = [r for r in regions if r.kind == "dialogue" and not r.no_touch]
                    self.assertCountEqual([r.source_text.strip() for r in dialogue],
                                          [item["text"] for item in spec.get("items", [spec])])
                    with mock.patch.object(model, "_run_tensors", wraps=model._run_tensors) as run, \
                         mock.patch.object(cv2, "inpaint") as fallback:
                        cleaned = tr.clean_image(page, dialogue, page_boxes=context["boxes"])
                        self.assertGreater(run.call_count, 0)
                        fallback.assert_not_called()
                    self.assertEqual(cleaned.shape, page.shape)
                    # These fixtures are exclusively dark text on white.
                    self.assertEqual(np.count_nonzero(cv2.cvtColor(cleaned, cv2.COLOR_BGR2GRAY) < 220), 0)
