"""Public chapter input and library regressions (offline)."""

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

    def test_catalog_offline(self):
        lib = importlib.import_module("manga_sections.47_library")
        with patch.object(lib._KY_ENGINE, "start", side_effect=AssertionError):
            data = lib._ky_call({"op": "catalog"})["sources"]
            self.assertGreater(len(data), 2000)
            self.assertTrue(
                all(
                    item[5].startswith("https://cdn.jsdelivr.net/gh/keiyoushi/")
                    for item in data
                )
            )
            self.assertTrue(all(lib._ky_public_home(item[1]) for item in data))
            self.assertIn("MangaFire", [item[0] for item in data])
            with self.assertRaises(lib._KYMessage):
                lib._ky_call({"op": "browse", "source": "invalid"})
            with self.assertRaises(lib._KYMessage):
                lib._ky_call(
                    {"op": "browse", "source": data[0][3], "q": "http://localhost"}
                )

    def test_cached_chapter_and_individual_downloads(self):
        import os, hashlib
        from urllib.parse import unquote

        lib = importlib.import_module("manga_sections.47_library")
        url = "https://example.com/chapters/1"
        with TemporaryDirectory() as d, patch.dict(os.environ, MANGA_CHAPTER_CACHE=d):
            folder = Path(d) / hashlib.sha256(url.encode()).hexdigest()
            folder.mkdir()
            for index in (2, 1):
                (folder / f"p{index:04d}.jpg").write_bytes(str(index).encode())
            with patch.object(lib._KY_ENGINE, "query", side_effect=AssertionError):
                paths = lib._ky_pages(1, url)
                self.assertEqual([x.read_bytes() for x in paths], [b"1", b"2"])
                links = lib._ky_publish(paths, d)
                self.assertEqual(
                    [Path(unquote(x.split("=", 1)[1])).read_bytes() for x in links],
                    [b"1", b"2"],
                )
            os.utime(folder, (1, 1))
            self.assertEqual(lib._ky_cached(url), [])
            lib._ky_prune(Path(d), r"[0-9a-f]{64}")
            self.assertFalse(folder.exists())

    def test_web_library(self):
        app = (Path(__file__).resolve().parents[1] / "manga_app.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('api_name="mt_library"', app)
        self.assertNotIn("mt_zip_chapters", app)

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
