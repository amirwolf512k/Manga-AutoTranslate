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

    def engine(self, lang):
        build = runpy.run_path(str(SECTIONS / "35_hybrid.py"))["_build_hybrid_ocr"]
        with patch("onnxruntime.InferenceSession"), patch.object(
            Path, "read_text", return_value="[]"
        ):
            return build(lang, ROOT)

    def test_japanese_tail_alignment_and_ambiguity(self):
        engine = self.engine("ja")
        head = dict(rect=[40, 30, 140, 230], class_name="text_bubble")
        tail = dict(rect=[45, 220, 110, 310], class_name="text_free")
        unrelated = dict(rect=[120, 220, 200, 310], class_name="text_free")
        boxes = [head, unrelated, tail]
        joined = engine.join_vertical_tails(boxes)
        self.assertEqual(joined, [dict(head, rect=[40, 30, 140, 310]), unrelated])
        self.assertEqual(head["rect"][-1], 230)
        for group in [
            [head, unrelated],
            [head, tail, dict(tail, rect=[55, 215, 130, 320])],
            [head, dict(tail, class_name="text_bubble")],
        ]:
            self.assertEqual(engine.join_vertical_tails(group), group)
        self.assertEqual(self.engine("zh").join_vertical_tails(boxes), boxes)

    def test_japanese_mask_is_local_to_ocr(self):
        engine = self.engine("ja")
        page = np.zeros((420, 450, 3), np.uint8)
        rects = [(100, 10, 360, 330), (50, 210, 150, 410)]
        crops = [page[y - 4 : b + 4, x - 4 : r + 4] for x, y, r, b in rects]
        large, small = engine.japanese_crops(crops, rects)
        self.assertTrue((large[210:300, 5:50] == 255).all())
        self.assertFalse(large[:190].any())
        self.assertFalse(page.any())
        self.assertFalse(small[small.shape[0] // 2, small.shape[1] // 2].any())

    def test_japanese_strong_digit_is_preserved(self):
        engine = self.engine("ja")
        crop = np.zeros((64, 64, 3), np.uint8)
        with patch.object(engine, "decode_ja", return_value=("7", 0.93)) as decode:
            self.assertEqual(engine.japanese(crop), "7")
            decode.assert_called_once()
        with patch.object(engine, "decode_ja", side_effect=[("7", 0.38), ("ワ", 0.8)]):
            self.assertEqual(engine.japanese(crop), "ワ")

    def test_ellipsis_needs_aligned_dots_and_recognizer_agreement(self):
        engine = self.engine("zh")
        line = np.full((30, 63), 255, np.uint8)
        line[4:26, 3:24] = 0
        for x in (29, 37, 45):
            line[20:23, x : x + 3] = 0
        line[4:18, 55:58] = line[21:24, 55:58] = 0
        with patch.object(engine, "chinese", return_value=("呀", 0.97)):
            self.assertEqual(engine.before_ellipsis(line), ("呀…！", 0.97))
            self.assertEqual(engine.before_ellipsis(line[:, :51]), ("呀…", 0.97))
            self.assertIsNone(engine.before_ellipsis(line[:, :44]))
            self.assertIsNone(engine.before_ellipsis(np.full_like(line, 255)))
        with patch.object(engine, "chinese", side_effect=[("呀", 0.96), ("哇", 0.98)]):
            self.assertIsNone(engine.before_ellipsis(line))

    def test_japanese_disambiguation_requires_unique_match(self):
        engine = self.engine("ja")
        chars = list("学交生活")
        engine.compounds = {"学校生活"}
        engine.check_compound(chars, 1, "校")
        self.assertEqual("".join(chars), "学校生活")
        engine.compounds = {"学校生活", "学交生"}
        engine.check_compound(chars, 1, "交")
        self.assertEqual("".join(chars), "学校生活")

    def test_korean_fragments_and_leading_dots(self):
        engine = self.engine("zh")
        line = np.full((30, 100), 255, np.uint8)
        line[5:25, 35:90] = 0
        for x in (4, 11, 18):
            line[20:23, x : x + 3] = 0
        self.assertEqual(
            engine.verify_korean(line, "1.. 안녕", 0.75, [], [])[0], "…안녕"
        )
        line[6:20, 4:7] = 0
        self.assertEqual(
            engine.verify_korean(line, "1. 안녕", 0.75, [], [])[0], "1. 안녕"
        )

    def test_latin_retry_preserves_numbers_and_requires_agreement(self):
        engine = self.engine("en")
        lines = [np.full((24, 120), 255, np.uint8)] * 3
        original = [("PA5T!", 0.85), ("ACT 5", 0.84), ("CRAFT", 0.8)]
        variants = (
            [("PAST!", 0.95)] * 2
            + [("ACT S", 0.95)] * 2
            + [("GRAFT", 0.93), ("CRAFT", 0.92)]
        )
        with patch.object(engine, "_batch", return_value=variants):
            actual = engine.verify_english(lines, original)
        self.assertEqual([x[0] for x in actual], ["PAST!", "ACT 5", "CRAFT"])

    def test_sparse_caption_needs_consensus(self):
        engine = self.engine("zh")
        a = np.full((380, 320, 3), 255, np.uint8)
        self.assertIsNone(engine.missed_column(a))
        for y in (40, 120, 200):
            a[y : y + 62, 145:157] = 0
            a[y + 20 : y + 33, 121:181] = 0
        with patch.object(engine, "chinese", return_value=("一二三", 0.96)):
            hit = engine.missed_column(a)
            self.assertEqual(hit["caption"], "一二三")
            self.assertEqual(hit["rect"], [119, 38, 183, 264])
        with patch.object(
            engine, "chinese", side_effect=[("一二三", 0.91), ("一二天", 0.99)]
        ):
            self.assertIsNone(engine.missed_column(a))

    def test_auxiliary_files_in_model_mirror(self):
        assets = runpy.run_path(str(SECTIONS / "32_hybrid_models.py"))
        fetch = assets["_hybrid_models"]
        files = assets["_HYBRID_FILES"]
        names = ("ja-compounds.txt", "Mozc-LICENSE.txt", "han.npz", "Noto-OFL.txt")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
            fetch.__globals__, _HYBRID_FILES={n: files[n] for n in names}
        ):
            for lang in ("ja", "zh"):
                fetch(tmp, lang, mirror=True, source_dir=ROOT / ".github/ocr")
            for n in names:
                self.assertEqual(
                    (Path(tmp) / (assets["_HYBRID_PREFIX"] + n)).read_bytes(),
                    (ROOT / ".github/ocr" / n).read_bytes(),
                )
