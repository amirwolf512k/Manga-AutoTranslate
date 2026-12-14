"""Balloon shape, typography and smooth-paper regression tests."""

import os
import unittest
from unittest.mock import patch
from pathlib import Path

import cv2
import numpy as np
import manga


class BalloonFonts(unittest.TestCase):
    def setUp(self):
        self.tr = object.__new__(manga.MangaTranslator)
        self.tr.font_path = "fonts/Vazirmatn-Bold.ttf"
        self.tr.font_by_style = {
            "shout": "fonts/Vazirmatn-Black.ttf",
            "whisper": "fonts/Nahid.ttf",
        }
        self.tr.active_tones = None

    def test_burst_oval_and_disabled_tones(self):
        im = np.full((270, 540, 3), 255, np.uint8)
        angles = np.arange(24) * np.pi / 12
        radius = np.where(np.arange(24) % 2, 56, 110)
        pts = np.column_stack(
            (135 + radius * np.cos(angles), 135 + radius * np.sin(angles))
        )
        cv2.polylines(im, [pts.astype(np.int32)], True, (0, 0, 0), 3)
        cv2.ellipse(im, (405, 135), (104, 86), 0, 0, 360, (0, 0, 0), 3)
        regions = [
            manga.TextRegion(
                0, [], "WAIT!", rect=(25, 25, 220, 220), det_class="text_bubble"
            ),
            manga.TextRegion(
                1, [], "WAIT!", rect=(300, 48, 210, 174), det_class="text_bubble"
            ),
        ]
        self.tr._classify_balloon_tones(im, regions)
        self.assertEqual([r.bubble_style for r in regions], ["shout", "normal"])
        fonts = [
            Path(self.tr._load_font(25, r.bubble_style).path).name for r in regions
        ]
        self.assertEqual(fonts, ["Vazirmatn-Black.ttf", "Vazirmatn-Bold.ttf"])
        regions[1].bubble_style = "system"
        regions[1].style_locked = True
        self.tr.active_tones = {"normal"}
        self.tr._classify_balloon_tones(im, regions)
        self.assertEqual([r.bubble_style for r in regions], ["normal", "system"])

    def test_duplicate_words_do_not_copy_font(self):
        a = manga.TextRegion(
            1, [], "WAIT FOR ME", bubble_style="shout", translated_text="صبر کن!"
        )
        b = manga.TextRegion(2, [], "WAIT FOR ME", bubble_style="whisper")
        self.tr._mt_dupe_memo = {}
        self.tr._mt_dupes_record([a])
        self.assertEqual(self.tr._mt_dupes_prefill([b]), 1)
        self.assertEqual((b.translated_text, b.bubble_style), ("صبر کن!", "whisper"))

    def test_gradient_and_white_halo(self):
        h, w = 320, 540
        paper = np.repeat(np.linspace(255, 186, h)[:, None, None], w, 1)
        paper = np.repeat(paper.astype(np.uint8), 3, 2)
        cv2.ellipse(paper, (270, 160), (255, 150), 0, 0, 360, (0, 0, 0), 4)
        img = paper.copy()
        for color, thickness in [(255, 14), (0, 6)]:
            cv2.putText(
                img,
                "THE CHEST",
                (78, 183),
                0,
                2.2,
                (color,) * 3,
                thickness,
                cv2.LINE_AA,
            )
        poly = np.array([[68, 115], [489, 115], [489, 199], [68, 199]], np.int32)
        region = manga.TextRegion(
            0,
            [poly],
            "THE CHEST",
            rect=(14, 10, 510, 300),
            det_class="text_bubble",
            ocr_polys=[poly],
        )
        self.tr.use_lama = True
        self.tr.clean_method = "lama-manga"
        self.tr.debug = False
        self.tr._cc_lama_call = lambda crop, mask: np.full_like(crop, 230)
        for force in ("0", "1"):
            with patch.dict(os.environ, MANGA_LAMA_ALL=force):
                result = self.tr.clean_image(img, [region])
                diff = cv2.absdiff(paper, result)
                self.assertLessEqual(int(diff.max()), 5)
                self.assertFalse(diff[:80].any())
                self.assertFalse(diff[230:].any())
