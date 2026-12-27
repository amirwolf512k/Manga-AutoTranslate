"""Language switching must not change source OCR, model protocol or other users."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image, ImageDraw

import manga as m
from manga_sections import languages as lang, locales, reader_review


class Languages(unittest.TestCase):
    def test_selectors(self):
        codes = {code for _, code in lang.choices()}
        self.assertTrue({"ar", "fa", "en", "ja", "zh-Hant", "ur", "hi", "fr", "ko"} <= codes)
        self.assertGreater(len(codes), 200)
        for label, code in lang.choices(True):
            self.assertTrue(label)
            if code != "fa":
                self.assertEqual(len(locales.LABELS[code]), len(locales.KEYS))
                self.assertTrue(all(locales.LABELS[code]))
        self.assertEqual(lang.normalize("العربية"), "ar")
        self.assertEqual(lang.normalize("Japanese"), "ja")
        self.assertEqual(lang.normalize(""), "fa")
        self.assertEqual(lang.normalize("  Tunisian   Arabic "), "Tunisian Arabic")
        with self.assertRaises(ValueError):
            lang.normalize("../test")

    def test_prompt_and_schema_are_isolated(self):
        original = str(m.MT_JSON_SCHEMA)
        for code in ("ar", "ru", "ja", "Tunisian Arabic"):
            target = lang.target_name(code)
            self.assertIn(target, m.mt_plain_system_instruction(target_lang=code))
            self.assertIn(target, m.mt_system_instruction(target_lang=code))
            self.assertIn(target, str(lang.schema(m.MT_JSON_SCHEMA, code)))
            prompt = m.mt_user_prompt(m.PROMPT_PRESETS["professional"], [], target_lang=code)
            self.assertIn(target, prompt)
            self.assertNotIn("فارسی", prompt)
            self.assertIn("Use formal dialogue", m.mt_user_prompt("Use formal dialogue", [], target_lang=code))
        self.assertEqual(str(m.MT_JSON_SCHEMA), original)

    def test_translation_keeps_script(self):
        for code, text in [("ja", "今日は？"), ("en", "All good?"), ("ko", "네!"), ("zh", "你好吗？"),
                           ("fr", "Déjà vu ?"), ("ar", "أهلاً بك؟")]:
            self.assertEqual(m.MangaTranslator._cleanup_translation(text, code), text)
            self.assertFalse(reader_review.issues("Hello", text, target=code))

    def test_glossary_and_cache(self):
        tr = object.__new__(m.MangaTranslator)
        tr.glossary_path = None
        with TemporaryDirectory() as d:
            dirs = set()
            for code in ("fa", "fr", "ar", "Tunisian Arabic"):
                tr.target_lang = code
                tr.set_glossary_output_dir(d)
                dirs.add(tr._glossary_out_dir)
            self.assertEqual(len(dirs), 4)

    def test_bubble_bounds(self):
        font = str(Path(__file__).resolve().parents[1] / "fonts" / "Amiri-Regular.ttf")
        for code, text in [("ar", "كيف حالك اليوم؟"), ("en", "Really? All of them?")]:
            img = Image.new("RGB", (240, 150))
            size = lang.draw_text(ImageDraw.Draw(img), (20, 20, 200, 110), text, code, font, 46,
                                  "white", "white")
            x, y, r, b = img.getbbox()
            self.assertGreater(size, 10)
            self.assertTrue(20 <= x < r <= 220 and 20 <= y < b <= 130, img.getbbox())

    def test_non_spaced_clusters(self):
        self.assertEqual(lang._clusters("किताब"), ["कि", "ता", "ब"])
        self.assertEqual(lang._clusters("雨です"), ["雨", "で", "す"])
