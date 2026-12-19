"""One gesture may cover different files, or two slices of the same file."""
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np

from manga_sections import retouch_core as reader


class ReaderBoundaryTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        session = object.__new__(reader._Session)
        session.ctx = {"platform": "web", "live_dir": self.folder.name}
        session.token = "session"
        session.qcond = threading.Condition()
        session.queue = []
        session.next_id = 0
        session.closed = False
        session._engine = lambda: self
        self.events = []
        session._emit = self.events.append
        self.crops = []
        self.turns = []

        def ocr(inst, img, rect, one_balloon=False):
            self.crops.append(img.copy())
            return [SimpleNamespace(source_text="a", translated_text="")]

        def translate(inst, items):
            self.turns.append([rid for rid, _ in items])
            for _, r in items:
                r.translated_text = "متن"

        session._ocr_region = ocr
        session._translate_turn = translate
        self.session = session

    def _classify_balloon_tones(self, img, regs):
        pass

    def clean_image(self, img, regs):
        return img.copy()

    def render_translations(self, img, regs, orig):
        return np.full_like(img, 245)

    def _write_image(self, img, path, final):
        self.assertTrue(cv2.imwrite(path, img))

    def pages(self, heights):
        paths = []
        for i, h in enumerate(heights):
            path = str(Path(self.folder.name) / f"live_{i+1:04d}.jpg")
            self._write_image(np.full((h, 128, 3), 30+i*60, np.uint8), path, False)
            paths.append(path)
        return paths

    def submit(self, items):
        reply = reader._api_add(self.session, {"items":items})
        self.assertTrue(reply["ok"])
        self.session._process(self.session.queue)
        self.assertFalse([e for e in self.events if e.get("phase") == "error"])
        return reply["rids"]

    def test_one_gesture_keeps_ocr_blocks_in_one_translation(self):
        poly = np.array([[10, 10], [50, 10], [50, 20], [10, 20]])
        engine = SimpleNamespace(_ocr_crop=lambda *a, **k: (
            "Hi Good? Bye", [poly, poly+40], [], ["Hi Good?", "Bye"], [1, 2]))
        regs = reader._Session._ocr_region(
            self.session, engine, np.zeros((128,128,3), np.uint8),
            (0, 0, 128, 128), one_balloon=True)
        self.assertEqual([r.source_text for r in regs], ["Hi Good? Bye"])
        self.assertEqual(len(regs[0].ocr_polys), 2)

    def test_drag_across_two_files(self):
        paths = self.pages([128, 128])
        items = [dict(group=0, page=i, fx=.25, fw=.5, fy=y, fh=.25, sliced=False)
                 for i, y in enumerate((.75, 0))]
        self.assertEqual(self.submit(items), [1])
        self.assertEqual(self.turns, [[1]])
        self.assertEqual(self.crops[0].shape, (64, 64, 3))
        self.assertEqual(self.crops[0][31:33, 0, 0].tolist(), [30, 90])
        self.assertEqual([e["slot"] for e in self.events if e["kind"] == "page"], [1, 2])
        for path, y in zip(paths, (114, 16)):
            im = cv2.imread(path)
            self.assertEqual(im.shape, (128, 128, 3))
            self.assertGreater(im[y, 64, 0], 235)
            self.assertLess(im[64, 64, 0], 100)

    def test_two_web_slices_write_once(self):
        path, = self.pages([2200])
        items = [dict(group=0, page=0, fx=.25, fw=.5, k=i, fy=y, fh=h, sliced=True)
                 for i, (y, h) in enumerate(((.95, .05), (0, .5)))]
        self.assertEqual(self.submit(items), [1])
        self.assertEqual(self.crops[0].shape, (200, 64, 3))
        self.assertEqual(len([e for e in self.events if e["kind"] == "page"]), 1)
        self.assertTrue(np.all(cv2.imread(path)[1910:2090, 64, 0] > 230))

    def test_android_crossing_and_single_selection_share_one_turn(self):
        paths = self.pages([128, 128])
        self.session.ctx = {"platform": "android", "job": {"images": paths}}
        items = [dict(group=0, page=path, fx=.25, fw=.5, fy=y, fh=.25)
                 for path, y in zip(paths, (.75, 0))]
        items.append(dict(group=1, page=paths[0], fx=.25, fw=.5, fy=0, fh=.25))
        self.assertEqual(self.submit(items), [1, 2])
        self.assertEqual(len(self.turns), 1)
        self.assertCountEqual(self.turns[0], [1, 2])
        im = cv2.imread(paths[0])
        self.assertTrue(np.all(im[[16, 110], 64, 0] > 230))
