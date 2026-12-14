"""Public chapter input and packaging regressions (offline)."""

import importlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

reader = importlib.import_module("manga_sections.48_chapters")


class ChapterTests(unittest.TestCase):
    def test_public_links(self):
        for url in [
            "file:///etc/hosts",
            "http://127.0.0.1/a",
            "https://[::1]",
            "https://user@example.com",
            "https://example.com:1234/x",
            "https://169.254.169.254",
            "http://10.1.1.2",
        ]:
            self.assertFalse(reader._chapter_public(url))
        self.assertTrue(
            reader._chapter_dynamic("https://comix.li/title/a/123-chapter-3")
        )
        self.assertTrue(
            reader._chapter_dynamic("https://mangafire.to/title/a/chapter/b")
        )
        self.assertFalse(reader._chapter_dynamic("https://notcomix.li/title/a/3"))

    def test_order_and_duplicates(self):
        def fake_read(link, folder):
            f = folder / "page.jpg"
            f.write_bytes(link.encode())
            return [f]

        with (
            TemporaryDirectory() as d,
            patch.object(reader, "_chapter_read", fake_read),
        ):
            out, count = reader._chapter_zip("second\nfirst\nsecond", d)
            self.assertEqual(count, 2)
            with ZipFile(out) as z:
                self.assertEqual(z.namelist(), ["001/0001.jpg", "002/0001.jpg"])
                self.assertEqual(z.read(z.namelist()[0]), b"second")

    def test_missing_page_aborts_export(self):
        with (
            TemporaryDirectory() as d,
            patch.object(reader, "_chapter_read", side_effect=ValueError),
        ):
            with self.assertRaises(ValueError):
                reader._chapter_zip("one", d)
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_adapters_are_synced(self):
        root = Path(__file__).resolve().parents[1]
        js = (root / "extract/chapters.js").read_bytes()
        for d in ["android", "cloud-apps/android"]:
            self.assertIn(
                js, (root / d / "app/src/main/assets/chapters.js").read_bytes()
            )
        self.assertIn(js, (root / "manga_app.py").read_bytes())
        with ZipFile(root / "extract/manga-autoextract.zip") as z:
            self.assertEqual(js, z.read("manga-autoextract/chapters.js"))
