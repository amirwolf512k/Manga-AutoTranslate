import unittest
import manga as m


class EffectFilter(unittest.TestCase):
    def effect(self, text, cls="text_free", angle=0):
        region = m.TextRegion(0, [], text, angle=angle, det_class=cls)
        return m.MangaTranslator._is_free_sound_effect(region)

    def test_unicode_repetition_in_free_lettering(self):
        for text in ("NOOOOOO!", "ＢＲＲＲＲＲ", "轰轰轰", "咚 咚 咚", "ドキドキ",
                     "ゴゴゴゴ", "ザーーッ！", "쿠쿠쿠쿵", "쿵 쿵 쿵"):
            with self.subTest(text=text):
                self.assertTrue(self.effect(text))
                self.assertFalse(self.effect(text, "text_bubble"))

    def test_caps_dialogue_numbers_names_and_reduplication_survive(self):
        for text in ("I'M BACK!", "NO WAY!", "WE ARE HERE", "NOOOOO, WAIT!",
                     "人人", "我想了想", "大丈夫？", "コーヒー", "가자", "하하", "10000"):
            with self.subTest(text=text):
                self.assertFalse(self.effect(text))

    def test_large_illustrated_scream_can_have_a_bubble_detection(self):
        import numpy as np
        image = np.zeros((800, 900, 3), dtype=np.uint8)
        r = m.TextRegion(0, [], "AAAARGH", rect=(90, 20, 620, 370), det_class="text_bubble")
        self.assertTrue(m.MangaTranslator._is_free_sound_effect(r, image))
        r.source_text = "WAIT FOR ME!"
        self.assertFalse(m.MangaTranslator._is_free_sound_effect(r, image))
