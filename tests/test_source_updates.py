import gzip
import importlib
import unittest
from unittest.mock import patch

lib = importlib.import_module("manga_sections.47_library")


def varint(n):
    return bytes([n]) if n < 128 else bytes([128 | (n & 127)]) + varint(n >> 7)


def field(tag, data):
    if isinstance(data, int):
        return varint(tag << 3) + varint(data)
    return varint(tag << 3 | 2) + varint(len(data)) + data


class SourceUpdates(unittest.TestCase):
    def test_compressed_multilingual_directory_preserves_large_ids_and_ratings(self):
        sid = 7654321098765432101
        entry = field(2, b"eu.kanade.tachiyomi.extension.all.test") + field(3, b"") + field(7, 3)
        for i, lang in enumerate((b"en", b"ja", b"ko")):
            url = b"https://test.example" if i < 2 else b"http://127.0.0.1"
            entry += field(8, field(1, sid + i) + field(2, b"Test") + field(3, lang) + field(4, url))
        data = field(1, b"Keiyoushi") + field(101, field(1, entry))
        rows = lib._ky_parse_directory(gzip.compress(data))
        self.assertEqual(list(rows), [str(sid), str(sid + 1)])
        self.assertEqual(rows[str(sid + 1)][2], "ja")
        self.assertEqual(rows[str(sid)][5], "NSFW")
        with self.assertRaises(ValueError):
            lib._ky_parse_directory(data[:-1])

    def test_offline_keeps_catalog_and_retries_later(self):
        original = lib._ky_catalog()
        with patch.object(lib, "_ky_next_directory", 0), patch.object(lib, "_ky_fetch_directory", side_effect=OSError) as get:
            lib._ky_refresh_directory()
            lib._ky_refresh_directory()
            get.assert_called_once()
            self.assertIs(lib._ky_catalog(), original)

    def test_only_requested_package_is_updated_and_rechecked(self):
        row = next(iter(lib._ky_catalog().values()))
        engine = lib._KYEngine()
        engine.start = lambda: None
        actions = []

        def query(text, **params):
            if "extensionStores" in text:
                return {"nodes": [{"indexUrl": lib._KY_STORE}]}
            if "fetchExtensions" in text:
                return {"extensions": [{"pkgName": row[4], "isInstalled": bool(actions), "hasUpdate": bool(actions)}]}
            self.assertEqual(params["p"], row[4])
            actions.append("update" if "update:true" in text else "install")
            return {"extension": {"isInstalled": True}}

        engine.query = query
        engine.install(row[3])
        engine.install(row[3])
        engine.next_check = 0
        engine.install(row[3])
        engine.install(row[3])
        self.assertEqual(actions, ["install", "update"])

    def test_manual_check_revalidates_older_memory_and_disk_results(self):
        row = next(iter(lib._ky_catalog().values()))
        old = {"chapters": [{"number": 8}]}
        fresh = {"chapters": [{"number": n, "name": str(n)} for n in range(1, 10)]}
        with patch.object(lib, "_KY_INFO", {(row[3], 12): (lib._ky_time.time()-60, old)}), \
                patch.object(lib, "_ky_disk_cache_get", return_value=None) as disk, \
                patch.object(lib, "_ky_disk_cache_set"), \
                patch.object(lib, "_ky_details_once", return_value=fresh):
            self.assertIs(lib._ky_details(row, 12), old)
            result = lib._ky_details(row, 12, fresh=True)
            self.assertEqual(disk.call_args.kwargs["ttl"], 15)
            self.assertEqual(result["latest"]["number"], 9)
