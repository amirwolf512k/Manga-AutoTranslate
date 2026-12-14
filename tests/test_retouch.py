"""Reader corrections without external translation services."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import cv2
import numpy as np

from manga_sections import retouch_core as rc
from scripts.sync_reader import ANDROID, sync


class ReaderTests(unittest.TestCase):
    def session(self, **cfg):
        s = rc._Session('test-session', {'platform': 'android'}, cfg)
        self.addCleanup(s.close)
        return s

    def test_android_reader_matches_web(self):
        self.assertEqual(ANDROID.read_text(encoding='utf-8'), sync())

    def test_full_page_and_last_slice_coordinates(self):
        page = np.zeros((6002, 400), np.uint8)
        live = np.zeros((3001, 200), np.uint8)
        full, _ = rc._rect_from_fractions_web(page, live, 0, .25, .5, .5, .5, False)
        self.assertEqual(full, (100, 3001, 300, 6002))
        last, _ = rc._rect_from_fractions_web(page, live, 1, .25, 0, .5, 1)
        self.assertEqual(last, (100, 4000, 300, 6002))
        with self.assertRaises(ValueError):
            rc._rect_from_fractions_web(page, live, 2, 0, 0, 1, 1)

    def test_model_change_is_ordered_with_inflight_work(self):
        s = self.session(provider='gemini', model='first', api_key='placeholder')
        start, release, done = (threading.Event() for _ in range(3))
        calls = []

        def process(batch):
            calls.append((s.cfg['model'], s.cfg['api_key'], [i['n'] for i in batch]))
            if len(calls) == 1:
                start.set()
                release.wait(5)
            if len(calls) == 3:
                done.set()

        s._process = process
        s.add({'n': 1})
        self.assertTrue(start.wait(5))
        s.add({'n': 2})
        s.add({'n': 3})
        rc._api_model(s, {'provider': 'custom', 'model': 'second'})
        s.add({'n': 4})
        release.set()
        self.assertTrue(done.wait(5))
        self.assertEqual(calls, [('first', 'placeholder', [1]), ('first', 'placeholder', [2, 3]),
                                 ('second', '', [4])])
        s.close()
        with self.assertRaises(RuntimeError):
            s.add({'n': 5})

    def test_partial_translation_does_not_erase_untranslated_text(self):
        s = self.session()
        img = np.zeros((40, 60, 3), dtype=np.uint8)
        ok = SimpleNamespace(translated_text='درود')
        failed = SimpleNamespace(translated_text='')
        inst = Mock()
        inst.clean_image.return_value = img.copy()
        inst.render_translations.return_value = np.full_like(img, 255)
        inst._write_image.side_effect = lambda data, path, **kw: cv2.imwrite(path, data)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'out.png'
            state = dict(img=img, page_path=str(path), page_i=0, entries=[
                dict(rect=(4, 6, 20, 30), rid=1, regions=[ok]),
                dict(rect=(25, 6, 48, 30), rid=2, regions=[ok, failed])])
            s._page_render_write(inst, state)
            inst.clean_image.assert_called_once_with(img, [ok])
            expected = img.copy()
            expected[6:30, 4:20] = 255
            np.testing.assert_array_equal(cv2.imread(str(path)), expected)
            events = s.events_tail(0)
            self.assertEqual(json.loads(events['data'].splitlines()[-1])['kind'], 'page')
            self.assertFalse(s.events_tail(events['off'])['data'])

    def test_no_render_after_close(self):
        s = self.session()
        s.close()
        engine = Mock()
        s._page_render_write(engine, dict(img=None, entries=[dict(
            regions=[SimpleNamespace(translated_text='درود')])]))
        engine.clean_image.assert_not_called()

    def test_native_android_session(self):
        import sys
        from unittest.mock import patch
        android_python = ANDROID.parent.parent / 'python'
        with patch.object(sys, 'path', sys.path + [str(android_python)]):
            import native_bridge
            import bridge
        job = dict(images=[], params=dict(provider='ollama', model='local', ocr_lang=['ko']),
                   done=False)
        with patch.dict(bridge.STATE, {'job': job}), patch.object(bridge, '_resolve_main_font', return_value=''):
            opened = json.loads(native_bridge.retouch_api('open', '{}'))
            self.assertTrue(opened['ok'])
            token = opened['token']
            try:
                self.assertEqual(rc._get(token).cfg['ocr_langs'], ['ko'])
                events = json.loads(native_bridge.retouch_api('events', json.dumps({'token': token})))
                self.assertEqual(json.loads(events['data'])['kind'], 'open')
            finally:
                native_bridge.retouch_api('close', json.dumps({'token': token}))
            self.assertIsNone(rc._get(token))
