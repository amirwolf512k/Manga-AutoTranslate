"""No downloads required. Check strip ownership and the optional recognizer."""
import os
import hashlib
import tempfile
from pathlib import Path
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import cv2
import numpy as np
import manga as m


class Strips(unittest.TestCase):
    def setUp(self):
        self.tr = object.__new__(m.MangaTranslator)
        self.tr.repair_page_seams = True
        self.tr.det = SimpleNamespace(detect_boundary=Mock(return_value=[]))
        self.img = np.full((3300, 480, 3), 255, np.uint8)

    def test_move_cut_before_or_after_multipart_dialogue(self):
        for rim in (True, False):
            page = self.img.copy()
            if rim:
                cv2.ellipse(page, (240, 1200), (158, 135), 0, 0, 360, (0,0,0), 3)
            for y, text in ((1160, 'Hi'), (1200, 'Good?'), (1240, 'Bye')):
                cv2.putText(page, text, (190, y), 0, 1, (0,0,0), 2)
            for i in (1150, 1196, 1214, 1235):
                chunks = list(self.tr._chapter_strips([page[:i], page[i:]], 1200))
                cut = len(chunks[0][0])
                self.assertFalse(1060 <= cut <= 1340 if rim else 1130 <= cut <= 1245)
                np.testing.assert_array_equal(np.concatenate([c for c, _ in chunks]), page)
        self.tr.det.detect_boundary.assert_not_called()

    def test_textured_background_protects_overlapping_boxes(self):
        self.img[:, ::7] = 50
        self.tr.det.detect_boundary.return_value = [
            {"rect": (40, 100, 200, 245)}, {"rect": (160, 220, 380, 360)}]
        y, safe = self.tr._strip_cut(self.img[:480], 240)
        self.assertFalse(safe)
        self.assertFalse(90 <= y <= 370)

    def test_large_bubble_looks_farther_back(self):
        self.img[950:1500, ::5] = 0
        self.tr.det.detect_boundary.return_value = [{"rect": (40, 0, 400, 480)}]
        first, safe = next(self.tr._chapter_strips([self.img], 1200))
        self.assertLess(len(first), 950)
        self.assertTrue(safe)

    def test_strip_height(self):
        for android, pref, expected in ((True, "8000", 4000), (False, "", 8000),
                                        (False, "4000", 4000)):
            with patch.object(m, "_on_android", return_value=android), \
                    patch.dict(os.environ, MANGA_STRIP_HEIGHT=pref):
                self.assertEqual(self.tr._strip_target_height(), expected)

    def test_width_change_and_legacy_mode(self):
        self.tr.repair_page_seams = False
        chunks = list(self.tr._chapter_strips([self.img, self.img[:400,:200]], 1200))
        self.assertEqual([len(c) for c, _ in chunks], [1200, 1200, 900, 400])
        self.assertEqual(chunks[-1][0].shape[1], 200)

    def test_boundary_scan_reads_only_adjacent_pages(self):
        files = list("abcdef")
        with patch.object(self.tr, "_imread_any", return_value=self.img) as read:
            self.tr._boundary_context(files, set(files) - {"c"})
            self.assertEqual([c.args[0] for c in read.call_args_list], ["b", "c"])

    def test_cancellation(self):
        self.img[:, ::7] = 20
        self.tr.det.detect_boundary.side_effect = m.JobCancelled()
        with self.assertRaises(m.JobCancelled):
            list(self.tr._chapter_strips([self.img], 1200))


class OptionalAR(unittest.TestCase):
    def test_preserve_result_slots_and_rgb(self):
        engine = object.__new__(m._Ov2ArOcrEngine)
        engine._local = threading.local()
        engine._ar = Mock(return_value=[("ab", .9), ("木", .7)])
        crop = np.full((5, 6, 3), [1,2,3], dtype=np.uint8)
        self.assertEqual(engine._rec_crops([None, crop, crop[:0], crop+1]),
                         (["", "ab", "", "木"], [0., .9, 0., .7]))
        self.assertEqual(engine._ar.call_args.args[0][0][0,0].tolist(), [3,2,1])
        self.assertEqual(engine._rec_crops([crop.copy(), crop]), (["ab", "ab"], [.9, .9]))
        engine._ar.assert_called_once()
        engine._ar.return_value = []
        with self.assertRaises(ValueError):
            engine._rec_crops([crop+2])

    def test_no_silent_use_of_corrupt_weights(self):
        with tempfile.TemporaryDirectory() as root, \
                patch.dict(os.environ, MANGA_OV2_AR_DIR=root), \
                patch.object(m, "_dl_to") as download:
            bad = Path(root) / m._AR_FILES[0][0]
            bad.write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                m._ov2_ar_files()
            download.assert_not_called()
            self.assertEqual(bad.read_bytes(), b"invalid")

    def test_mirror_retry_and_verified_cache(self):
        data = b"good"
        files = [("ar.onnx", "ar/int8/recognizer.onnx", hashlib.sha256(data).hexdigest())]
        values = iter([b"corrupt", data])

        def fetch(url, dst, **kwargs):
            Path(dst).write_bytes(next(values))

        with tempfile.TemporaryDirectory() as root, \
                patch.dict(os.environ, MANGA_OV2_AR_DIR=""), \
                patch.object(m, "_AR_FILES", files), \
                patch.object(m, "_dl_to", side_effect=fetch) as download:
            for _ in range(2):
                paths = m._ov2_ar_files(root)
                self.assertEqual(Path(paths[0]).read_bytes(), data)
            self.assertEqual(download.call_count, 2)

    def test_release_recipe_matches_runtime(self):
        recipe = (Path(__file__).resolve().parents[1] /
                  ".github/workflows/fetch_models.yml").read_text(encoding="utf-8")
        self.assertIn(m._AR_REV, recipe)
        for asset, path, digest in m._AR_FILES:
            self.assertIn(digest + "  models/" + asset, recipe)
            self.assertIn('models/' + asset + ' "$ar/' + path[3:] + '"', recipe)

    def test_auto_languages_and_opt_out(self):
        with patch.object(m.sys, "version_info", (3, 11)), \
                patch.dict(os.environ, MANGA_OV2_AR="auto"):
            for lang in ("en", "ja", "ko", "zh", "ja+en"):
                self.assertTrue(m._ov2_ar_wanted(lang))
            self.assertFalse(m._ov2_ar_wanted("fa"))
            os.environ["MANGA_OV2_AR"] = "0"
            self.assertFalse(m._ov2_ar_wanted("en"))

    def test_ar_cpu_opt_in(self):
        with patch.object(m, "_ov2_ctc_wanted", return_value=True), \
                patch.object(m, "_build_ov2_ar_engine") as build, \
                patch.dict(os.environ, MANGA_OV2_AR="1"):
            self.assertIs(m._build_ov2_ctc_engine("dir", "en"), build.return_value)
            build.assert_called_once_with("dir", "en", None)
