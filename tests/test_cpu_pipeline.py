"""Run with python -m unittest discover -s tests after installing dependencies."""
from types import SimpleNamespace
from unittest import TestCase, mock

import cv2
import numpy as np

import manga


def quad(x1, y1, x2, y2):
    return np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]], np.float32)


class CpuPipelineTests(TestCase):
    def setUp(self):
        self.tr = object.__new__(manga.MangaTranslator)
        self.tr.ocr_langs = ["en"]
        self.tr.debug = False
        self.tr.clean_method = "opencv"
        self.tr.use_lama = False
        self.tr.min_confidence = 0.12
        self.tr.two_pass_ocr = True

    def test_budget_obeys_container_limit(self):
        with mock.patch.object(manga, "_physical_core_count", return_value=16), \
             mock.patch.object(manga.os, "sched_getaffinity", return_value=range(8), create=True), \
             mock.patch("builtins.open", mock.mock_open(read_data="200000 100000")), \
             mock.patch.dict(manga.os.environ, {"MANGA_EXT_WORKERS": "0"}):
            self.assertEqual(manga._cpu_ocr_budget(), (1, 2))

    def test_small_model_only_auto_selected_for_english_cpu(self):
        with mock.patch.dict(manga.os.environ, {"MANGA_OCR_SMALL": "", "MANGA_OCR_DET_MEDIUM": ""}), \
             mock.patch.object(manga, "_on_android", return_value=False):
            self.assertTrue(manga._pc_ocr_small("en", False))
            self.assertFalse(manga._pc_ocr_small("en", True))
            self.assertFalse(manga._pc_ocr_small("japan", False))
            manga.os.environ["MANGA_OCR_SMALL"] = "0"
            self.assertFalse(manga._pc_ocr_small("en", False))

    def test_sparse_page_margin(self):
        im = np.full((6000, 600, 3), 255, np.uint8)
        self.assertTrue(self.tr._is_mostly_blank(im))
        cv2.putText(im, "HELLO", (15, 54), 0, 1.0, (0, 0, 0), 2)
        self.assertFalse(self.tr._is_mostly_blank(im))

    def test_empty_page_result_does_not_block_recovery(self):
        im = np.full((450, 600, 3), 255, np.uint8)
        cv2.putText(im, "HELLO", (30, 60), 0, 1.0, (0, 0, 0), 3)
        self.tr.ocr = SimpleNamespace(det_only=lambda img: [quad(25, 20, 170, 70)],
                                      rec_only=lambda img: ("HELLO", 0.99))
        with mock.patch.dict(manga.os.environ, {"MANGA_PAGE_DET_RESCUE": "auto"}):
            regs = self.tr._page_det_gap_pass(im, [], [(0, 0, 500, 400)])
            self.assertEqual([r.source_text for r in regs], ["HELLO"])
            self.assertEqual(self.tr._page_det_gap_pass(im, regs, []), [])
            manga.os.environ["MANGA_PAGE_DET_RESCUE"] = "off"
            self.assertEqual(self.tr._page_det_gap_pass(im, [], []), [])

    def test_merged_lines(self):
        im = np.full((110, 250, 3), 255, np.uint8)
        box = quad(0, 0, 249, 109)
        for y in (37, 84):
            cv2.putText(im, "TEST", (20, y), 0, 1, (0, 0, 0), 2)
        lines = self.tr._split_merged_lines(im, box)
        self.assertEqual(len(lines), 2)
        self.assertLess(lines[0][:, 1].max(), lines[1][:, 1].min())
        self.assertEqual(len(self.tr._split_merged_lines(im, lines[0])), 1)

    def test_short_first_line_recognized_once(self):
        im = np.full((180, 260, 3), 255, np.uint8)
        for text, y in [("GO", 65), ("FASTER", 105)]:
            cv2.putText(im, text, (65, y), 0, 1, (0, 0, 0), 2)
        self.tr.ocr = SimpleNamespace(
            lang="en", det_only=lambda img, **kw: [quad(85, 100, 218, 138)],
            rec_batch=mock.Mock(side_effect=[[("FASTER", .99)], [("GO", .98)]]),
            rec_only=mock.Mock())
        cand = [(0, {"class_name": "text_bubble"}, 0, 0, 260, 180, 260, 180)]
        result = self.tr._extract_page_3stage_batched(im, cand, [])
        self.assertEqual(result[0][0], "GO FASTER")
        self.assertEqual(len(result[0][1]), 2)

    def test_cleanup_preserves_outline_and_untouched_regions(self):
        for bg in (0, 255):
            im = np.full((200, 320, 3), bg, np.uint8)
            ink = (255 - bg,) * 3
            cv2.rectangle(im, (38, 30), (279, 165), ink, 3)
            expected = im.copy()
            cv2.putText(im, "HELLO", (66, 120), 0, 1.4, ink, 3, cv2.LINE_AA)
            region = manga.TextRegion(0, [], "HELLO", rect=(38, 30, 242, 136),
                                      det_class="text_bubble", ocr_polys=[quad(37, 78, 246, 125)])
            out = self.tr.clean_image(im, [region])
            np.testing.assert_array_equal(out, expected)
            region.no_touch = True
            np.testing.assert_array_equal(self.tr.clean_image(im, [region]), im)

    def test_lama_all_calls_model_on_plain_bubble_and_keeps_border(self):
        im = np.full((200, 320, 3), 255, np.uint8)
        cv2.rectangle(im, (38, 30), (279, 165), (0, 0, 0), 3)
        original = im.copy()
        cv2.putText(im, "HELLO", (66, 120), 0, 1.4, (0, 0, 0), 3, cv2.LINE_AA)
        region = manga.TextRegion(0, [], "HELLO", rect=(38, 30, 242, 136),
                                  det_class="text_bubble", ocr_polys=[quad(37, 78, 246, 125)])
        self.tr.use_lama = True
        self.tr.clean_method = "lama-manga"
        self.tr._cc_lama_call = mock.Mock(side_effect=lambda im, mask: np.full_like(im, 255))
        with mock.patch.dict(manga.os.environ, {"MANGA_LAMA_ALL": "1"}):
            result = self.tr.clean_image(im, [region])
            self.tr._cc_lama_call.assert_called_once()
            np.testing.assert_array_equal(result, original)
            signature = self.tr._clean_model_signature()
            manga.os.environ["MANGA_LAMA_ALL"] = "0"
            self.assertNotEqual(signature, self.tr._clean_model_signature())
            np.testing.assert_array_equal(self.tr.clean_image(im, [region]), original)
            self.tr._cc_lama_call.assert_called_once()

    def test_cpu_dynamic_input_cap_and_output_mask(self):
        model = object.__new__(manga.LamaMangaONNX)
        model._fixed_size = False
        model._input_cap = 192
        for height, width in [(84, 141), (220, 579)]:
            image = np.full((height, width, 3), (22, 50, 140), np.uint8)
            mask = np.zeros(image.shape[:2], np.uint8)
            mask[12:22, 30:45] = 255
            with mock.patch.dict(manga.os.environ, {"MANGA_LAMA_MIN_SIDE": "256"}):
                sample = model._prep_sample(image, mask)
            dims = sample["img_in"].shape[-2:]
            self.assertTrue(all(size <= 192 and size % 8 == 0 for size in dims))
            self.assertTrue(sample["mask_in"].any())
            filled = np.asarray(model._finish_sample(sample, np.zeros_like(sample["img_in"][0])))
            np.testing.assert_array_equal(filled[mask == 0], image[mask == 0][:, ::-1])
            self.assertFalse(filled[mask != 0].any())

    def test_light_letters_leave_colored_rule_intact(self):
        gray = np.full((140, 400), 140, np.uint8)
        core = np.zeros_like(gray)
        core[40:105, 40:340] = 255
        cv2.putText(gray, "CURVED", (55, 84), 0, 1.7, 255, 3)
        cv2.putText(gray, "HI", (130, 36), 0, 1.25, 255, 3)
        cv2.line(gray, (20, 102), (340, 102), 95, 3)
        mask = self.tr._cc_light_letter_mask(gray, core, (0, 0, 400, 140))
        self.assertIsNotNone(mask)
        self.assertTrue(np.all(mask[gray == 255]))
        self.assertFalse(mask[gray == 95].any())

    def test_straight_text_does_not_trigger_arc_rescue(self):
        im = np.full((700, 1000, 3), 255, np.uint8)
        cv2.putText(im, "STRAIGHT LINE", (110, 340), 0, 2.0, (0, 0, 0), 3)
        self.tr.ocr = SimpleNamespace(rec_only=mock.Mock())
        self.assertIsNone(self.tr._isolated_arc(im))
        self.tr.ocr.rec_only.assert_not_called()

    def test_last_letter_connected_by_compression_noise(self):
        img = np.full((80, 220, 3), 255, np.uint8)
        for x in range(20, 170, 20):
            cv2.rectangle(img, (x, 25), (x + 5, 45), (0, 0, 0), -1)
        cv2.line(img, (165, 34), (195, 34), (130, 130, 130), 1)
        cv2.line(img, (195, 0), (195, 79), (0, 0, 0), 4)
        core = np.zeros(img.shape[:2], np.uint8)
        core[20:51, 14:172] = 255
        strokes, _ = self.tr._cc_plain_ink(img, img[:, :, 0], core)
        self.assertTrue(np.all(strokes[25:46, 160:166]))
        self.assertFalse(np.any(strokes[:, 191:]))
