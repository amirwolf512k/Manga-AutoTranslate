import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import cv2
import numpy as np
from PIL import Image, ImageDraw

import manga
from manga_sections import reader_review as review


class HybridReader(unittest.TestCase):
    def setUp(self):
        self.image = np.full((300, 240, 3), 255, np.uint8)
        self.rects = [(10, 10, 210, 110), (10, 160, 210, 260)]
        for y in (10, 160):
            cv2.putText(self.image, "HELLO", (25, y+37), 0, 1, (0,0,0), 2)
            cv2.putText(self.image, "THERE", (25, y+79), 0, 1, (0,0,0), 2)

    def test_selective_fallback(self):
        tiles, _ = next(manga._mlkit_sheets(self.image, self.rects))
        def lines(tile, text, confidence=.99):
            _, x, y, *_ = tile
            return [[text, confidence, x+12, y+dy, x+140, y+dy,
                     x+140, y+dy+31, x+12, y+dy+31] for dy in (14, 56)]
        for script, text in [('latin', 'HELLO'), ('ja', 'こんにちは'),
                             ('ko', '안녕하세요'), ('zh', '你好')]:
            for missed in ([], lines(tiles[1], text)[:1], lines(tiles[1], text, .36)):
                bridge = Mock(spec=["recognize"])
                bridge.recognize.return_value = json.dumps(lines(tiles[0], text) + missed)
                hits = manga._mlkit_read(bridge, self.image, self.rects, script)
                self.assertEqual(list(hits), [0])
                self.assertEqual(hits[0][3], [text, text])
                self.assertEqual(hits[0][1][0][0].tolist(), [18,20])
                bridge.recognize.assert_called_once()

    def test_openocr_reuses_only_uncertain_line_when_geometry_is_complete(self):
        # Emulate one uncertain ML Kit line and verify the raw Android transport.
        bridge = Mock(spec=["recognizeGray"])
        bridge.recognizeGray.return_value = json.dumps([
            ["HELLO", .99, 26, 28, 154, 28, 154, 59, 26, 59],
            ["THRE", .62, 26, 70, 154, 70, 154, 101, 26, 101]])
        rec = Mock()
        rec.recognize.return_value = ("THERE", .99)
        metrics = {"lines": 0}
        with patch.object(cv2, "imencode", side_effect=AssertionError):
            hits = manga._mlkit_read(bridge, self.image, self.rects, "latin", rec, metrics)
        self.assertEqual(list(hits), [0])
        self.assertEqual(hits[0][0], "HELLO THERE")
        rec.recognize.assert_called_once()
        self.assertEqual(rec.recognize.call_args.args[0].shape, (31, 128, 3))
        raw, width, height, script = bridge.recognizeGray.call_args.args
        self.assertEqual((len(raw), script, metrics["lines"]), (width*height, "latin", 1))
        rec.recognize.return_value = ("THRE", .4)
        self.assertFalse(manga._mlkit_read(bridge, self.image, self.rects, "latin", rec))

    def test_partial_word_retries_only_the_affected_bubble(self):
        # Both lines were found, but a short final character fell outside
        # the second line box. Overall ink coverage is still over 90%.
        cv2.putText(self.image, "I", (175, 239), 0, .8, (0, 0, 0), 2)
        tiles, _ = next(manga._mlkit_sheets(self.image, self.rects))
        lines = [["HELLO", .96, x+12, y+dy, x+140, y+dy, x+140, y+dy+31, x+12, y+dy+31]
                 for _, x, y, *_ in tiles for dy in (14, 56)]
        bridge = Mock(spec=["recognize"])
        bridge.recognize.return_value = json.dumps(lines)
        translator = object.__new__(manga.MangaTranslator)
        translator.det = object()
        translator.debug = False
        translator.max_workers = 1
        translator.ocr = SimpleNamespace(_mobile=SimpleNamespace(mlkit=bridge, mlkit_script='latin'))
        translator._ocr_crop = Mock(return_value=("", [], [], [], []))
        boxes = [dict(rect=r, class_name="text") for r in self.rects]
        translator._extract_regions_from_bubbles(self.image, pre_boxes=boxes)
        bridge.recognize.assert_called_once()
        translator._ocr_crop.assert_called_once()
        self.assertEqual(tuple(translator._ocr_crop.call_args.args[1]), self.rects[1])

    def test_failed_sheet_keeps_previous_and_subsequent_results(self):
        bridge = Mock(spec=["recognize"])
        tile = lambda i: ([(i, 14, 14, 208, 108, 6, 6)], (136, 236))
        lines = [["HELLO", .96, 26, y, 154, y, 154, y+31, 26, y+31] for y in (28, 70)]
        bridge.recognize.side_effect = [json.dumps(lines), TimeoutError(), json.dumps(lines)]
        with patch.dict(manga._mlkit_read.__globals__, {"_mlkit_sheets": lambda *_: map(tile, range(3))}):
            hits = manga._mlkit_read(bridge, self.image, self.rects[:1]*3, "latin")
        self.assertEqual(list(hits), [0, 2])

    def test_script_and_sheet_limits(self):
        self.assertEqual(manga._mlkit_script('ja+en'), 'ja')
        self.assertEqual(manga._mlkit_script('zh'), 'zh')
        self.assertEqual(manga._mlkit_script('fr+en'), 'latin')
        self.assertEqual(manga._mlkit_script('zh-CN'), 'zh')
        self.assertEqual(manga._mlkit_script('jp'), 'ja')
        self.assertIsNone(manga._mlkit_script('ko+ja'))
        self.assertIsNone(manga._mlkit_script('ar'))
        tiles = list(manga._mlkit_sheets(self.image, self.rects*100))
        self.assertTrue(all(max(size)<=1024 for _, size in tiles))
        self.assertEqual([t[0] for group,_ in tiles for t in group], list(range(200)))

    def test_memory_is_local_and_forward_only(self):
        with tempfile.TemporaryDirectory() as root:
            def chapter(n, target='fa', title='story'):
                return review.series_chapter(f'https://example.org/comics/{title}/chapter/{n}?key=secret',
                                             target, Path(root)/'out.zip')
            review.remember_dialogue(chapter(5), [[SimpleNamespace(
                kind='dialogue', source_text='Wait!', translated_text='صبر کن!')]])
            self.assertIn('صبر کن!', review.previous_dialogue(chapter(6)))
            self.assertNotIn('secret', chapter(5)[0].read_text())
            for key in (chapter(5), chapter(3), chapter(6,'en'), chapter(6,title='other')):
                self.assertEqual(review.previous_dialogue(key), '')
            self.assertIsNone(review.series_chapter('https://mangadex.org/chapter/123', 'fa', 'out.zip'))

    def test_lettering_only(self):
        img = Image.new("RGB",(200,100), "white")
        draw = ImageDraw.Draw(img)
        draw.rectangle((0,0,199,99),outline='black')
        snapshot = review.review_bounds(img,(20,20,140,60))
        draw.rectangle((30,30,150,70),fill="black")
        self.assertFalse(review.lettering_overflow(img,snapshot))
        draw.rectangle((150,40,170,50),fill="black")
        self.assertTrue(review.lettering_overflow(img,snapshot))
