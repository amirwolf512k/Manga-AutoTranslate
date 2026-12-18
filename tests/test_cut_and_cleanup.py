"""CPU-only regression cases. No network, OCR weights or API key needed."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np

from manga import MangaTranslator, RTDetrV2ONNXDetector


def dialogue(rim=True):
    page = np.full((2600, 720, 3), 255, np.uint8)
    if rim:
        cv2.ellipse(page, (360, 900), (190, 155), 0, 0, 360, (0, 0, 0), 3)
    for text, y in (("Hi", 843), ("Good?", 900), ("Bye", 958)):
        w = cv2.getTextSize(text, 0, 1, 2)[0][0]
        cv2.putText(page, text, (360 - w // 2, y), 0, 1, (0, 0, 0), 2, cv2.LINE_AA)
    return page


class SafeCut(unittest.TestCase):
    def setUp(self):
        self.tr = object.__new__(MangaTranslator)
        self.tr.det = SimpleNamespace(detect=lambda image, fast: [])
        self.tr.ocr = None

    def test_between_second_and_last_line(self):
        for rim in (True, False):
            page = dialogue(rim)
            for image in (page, 255 - page):
                with self.subTest(outline=rim, bg=int(image[0, 0, 0])):
                    y = self.tr._find_safe_cut_y_smart(image, 920, 660, 1190)
                    self.assertGreater(y, 1058 if rim else 965)
                    self.assertLessEqual(y, 1190)

    def test_join_nearby_lines_across_columns(self):
        page = np.full((1500, 720, 3), 255, np.uint8)
        spans = [(920, 965), (810, 840), (875, 900), (979, 1050)]
        cut = self.tr._find_safe_cut_y_smart(page, 910, 600, 1170, protected_ranges=spans)
        self.assertGreater(cut, 1050)
        self.assertIsNone(self.tr._find_safe_cut_y_smart(
            page, 910, 900, 920, protected_ranges=spans))

    def test_fixed_seam_never_splits_balloon(self):
        self.assertIsNone(self.tr._find_safe_cut_y_smart(dialogue(), 920, 920, 920))

    def test_gutter_checks_every_column(self):
        page = dialogue()
        self.assertEqual(self.tr._wide_gutter(page, 300, 450, 366), 366)
        page[:, 7] = 0
        self.assertIsNone(self.tr._wide_gutter(page, 300, 450, 366))

    def test_no_inference_inside_already_protected_window(self):
        page = dialogue()
        with patch.object(self.tr, "_cut_boxes", side_effect=AssertionError):
            self.assertIsNone(self.tr._find_safe_cut_y_smart(
                page, 920, 820, 960, protected_ranges=[(710, 1050)]))

    def test_repair_joins_original_pages_split_before_last_word(self):
        self.tr.max_output_width = 0
        self.tr.img_format = "png"
        page = dialogue()
        with tempfile.TemporaryDirectory() as folder:
            files = [str(Path(folder) / name) for name in ('a.png', 'b.png')]
            for filename, image in zip(files, (page[:920], page[920:])):
                self.assertTrue(cv2.imwrite(filename, image))
            result = self.tr._repair_page_seams(files, folder)
            self.assertEqual(len(result), 1)
            np.testing.assert_array_equal(cv2.imread(result[0]), page)

    def test_detector_keeps_low_confidence_outer_rim_for_cuts_only(self):
        detector = object.__new__(RTDetrV2ONNXDetector)
        detector.iou_thresh = .5
        raw = [np.array([[0, 1]]), np.array([[[40, 20, 360, 410], [60, 40, 340, 376]]]),
               np.array([[.26, .95]])]
        normal = detector._parse_outputs(raw, 500, 400, .15)
        guard = detector._parse_outputs(raw, 500, 400, .15, for_cut=True)
        self.assertEqual([x['class_id'] for x in normal], [1])
        self.assertEqual([x['class_id'] for x in guard], [0, 1])

    def test_detector_only_guard_and_clipped_quad(self):
        page = np.full((1500, 480, 3), 255, np.uint8)
        self.tr.ocr = SimpleNamespace(det_only=lambda crop: [
            [[20, 153], [210, 170], [210, len(crop)-1], [20, len(crop)-10]]])
        self.assertIsNone(self.tr._find_safe_cut_y_smart(page, 630, 630, 740))

    def test_stream_preserves_every_row_even_when_page_boundary_is_unsafe(self):
        page = dialogue()
        t = self.tr
        t.stitch_max_height = 920
        t.stitch_keep_first = True
        t.max_output_width = 0
        t.img_format = "png"
        t._write_image = lambda *args: None
        with tempfile.TemporaryDirectory() as folder:
            files = [str(Path(folder) / name) for name in ('a.png', 'b.png')]
            for filename, image in zip(files, (page[:920], page[920:])):
                self.assertTrue(cv2.imwrite(filename, image))
            paths = t._stitch_pages_for_efficiency(files, folder)
            strips = [t._stitch_mem[path] for path in paths]
            self.assertGreater(len(strips), 1)
            self.assertGreater(len(strips[0]), 1058)
            np.testing.assert_array_equal(np.vstack(strips), page)


class Cleanup(unittest.TestCase):
    def test_mottled_prediction_on_paper_but_not_gradient(self):
        paper = np.full((120, 160, 3), (194, 208, 214), np.uint8)
        core = np.zeros(paper.shape[:2], np.uint8)
        core[20:100, 30:130] = 255
        page = paper.copy()
        page[38:83, 67:82] = 0
        tone = MangaTranslator._cc_paper_tone(page, core)
        np.testing.assert_array_equal(tone, paper[0, 0])
        page[:, 80:] += 30
        self.assertIsNone(MangaTranslator._cc_paper_tone(page, core))

    def test_whole_bubble_ocr_preserves_small_rim_on_colored_art(self):
        page = np.full((130, 170, 3), (170, 202, 221), np.uint8)
        cv2.ellipse(page, (85, 65), (36, 27), 0, 0, 360, (255, 255, 255), -1)
        cv2.ellipse(page, (85, 65), (36, 27), 0, 0, 360, (0, 0, 0), 2)
        expected = page.copy()
        cv2.putText(page, "YEP!", (65, 71), 0, .54, (0, 0, 0), 1)
        polys = [np.array([[52, 41], [118, 41], [118, 89], [52, 89]], np.float32)]
        job = dict(x1=42, y1=30, x2=128, y2=100, rx1=48, ry1=38, rx2=122, ry2=92,
                   polys=polys, has_ocr=True, det_class="text_bubble")
        t = object.__new__(MangaTranslator)
        t.clean_method = "lama-manga"
        t.use_lama = True
        with patch.dict("os.environ", {"MANGA_LAMA_ALL": "1"}), \
                patch.object(t, "_cc_lama_call", side_effect=lambda c, m: np.full_like(c, 255)):
            self.assertEqual(t._cc_clean_job(page, job), "lama")
        np.testing.assert_array_equal(page, expected)

    def test_tinted_lama_cannot_leave_dark_letters_on_solid_white(self):
        page = np.full((210, 380, 3), 255, np.uint8)
        cv2.putText(page, "HELLO", (81, 137), 0, 2, (0, 0, 0), 4)
        polys = [np.array([[80, 84], [298, 84], [298, 145], [80, 145]], np.float32)]
        job = dict(x1=42, y1=12, x2=369, y2=195, polys=polys,
                   has_ocr=True, det_class="text_bubble")
        t = object.__new__(MangaTranslator)
        t.clean_method = "lama-manga"
        t.use_lama = True
        def predict(crop, mask):
            cleaned = crop.copy()
            cleaned[mask != 0] = (193, 224, 206)
            return cleaned
        with patch.dict("os.environ", {"MANGA_LAMA_ALL": "1"}), \
                patch.object(t, "_cc_lama_call", side_effect=predict) as lama:
            self.assertEqual(t._cc_clean_job(page, job), "lama")
            lama.assert_called_once()
        self.assertGreaterEqual(page.min(), 253)

    def test_bright_top_and_dark_bottom_removed_without_erasing_rim(self):
        page = np.full((300, 420, 3), 255, np.uint8)
        cv2.ellipse(page, (210, 150), (146, 115), 0, 0, 360, (0, 0, 0), 3)
        expected = page.copy()
        cv2.putText(page, "HELLO", (81, 137), 0, 2, (240, 182, 101), 7)
        cv2.putText(page, "BYE", (125, 202), 0, 2, (26, 19, 13), 7)
        polys = [np.array([[80, 84], [298, 84], [298, 145], [80, 145]], np.float32),
                 np.array([[120, 151], [260, 151], [260, 212], [120, 212]], np.float32)]
        job = dict(x1=42, y1=12, x2=369, y2=278, polys=polys, has_ocr=True, det_class="text_bubble")
        t = object.__new__(MangaTranslator)
        t.clean_method = "lama-manga"
        t.use_lama = True
        def predict(crop, mask):
            cleaned = crop.copy()
            cleaned[mask != 0] = 255
            return cleaned
        with patch.object(t, "_cc_lama_call", side_effect=predict) as lama:
            self.assertEqual(t._cc_clean_job(page, job), "lama")
            lama.assert_called_once()
        np.testing.assert_array_equal(page, expected)


if __name__ == "__main__":
    unittest.main()
