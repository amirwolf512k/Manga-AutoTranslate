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

    def test_catalog_age_filter(self):
        lib = importlib.import_module("manga_sections.47_library")
        safe = lib._ky_call({"op": "catalog"})["sources"]
        all_rows = lib._ky_call({"op": "catalog", "adult": True})["sources"]
        self.assertEqual(safe, [r for r in all_rows if r[4] != "NSFW"])
        self.assertGreater(len(all_rows), len(safe))
        self.assertTrue(lib._ky_mature(["Action", "18+"]))
        self.assertFalse(lib._ky_mature(["Romance"]))

    def test_chapter_batches_preserve_order_and_isolate_failures(self):
        lib = importlib.import_module("manga_sections.47_library")
        sid = lib._ky_call({"op": "catalog"})["sources"][0][3]
        links = {i: f"https://example.com/chapter/{i}" for i in range(1, 66)}
        entries = {(sid, 42, i): url for i, url in links.items() if i != 40}
        with (
            patch.dict(lib._KY_KNOWN, {(sid, 42): "https://example.com/work"}),
            patch.dict(lib._KY_CHAPTERS, entries),
            patch.object(lib, "_ky_cached", return_value=["1.jpg", "2.jpg"]),
        ):
            items = [dict(manga=42, chapter=i) for i in links]
            result = []
            for start in range(0, len(items), 3):
                result.extend(
                    lib._ky_call(
                        dict(op="batch", source=sid, items=items[start : start + 3])
                    )["items"]
                )
            self.assertIn("error", result[39])
            self.assertEqual(
                [r for r in result if "error" not in r],
                [dict(count=2, url=url) for i, url in links.items() if i != 40],
            )
            with self.assertRaises(lib._KYMessage):
                lib._ky_call(dict(op="batch", source=sid, items=items))

    def test_fallback_only_on_transport_failure(self):
        from unittest.mock import Mock

        lib = importlib.import_module("manga_sections.47_library")
        row = next(iter(lib._ky_catalog().values()))
        proxy = Mock()
        proxy.query.return_value = dict(
            mangas=[dict(id=7, title="Work", url="/title/7")], hasNextPage=False
        )
        payload = dict(type="LATEST", query=None, page=1)
        with (
            patch.object(lib, "_KY_BROWSE", {}),
            patch.object(lib, "_KY_KNOWN", {}),
            patch.object(lib, "_ky_fallback", return_value=proxy) as fallback,
            patch.object(
                lib._KY_ENGINE, "install", side_effect=lib._KYMessage("login")
            ) as install,
        ):
            with self.assertRaises(lib._KYMessage):
                lib._ky_browse(row, payload)
            fallback.assert_not_called()
            install.side_effect = lib._KYTransport("timeout")
            data = lib._ky_browse(row, payload)
            self.assertTrue(data["proxy"])
            self.assertEqual(data["cards"][0]["id"], -7)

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
