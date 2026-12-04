
import builtins
import glob
import json
import os
import re
import sys
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("MANGA_FILES_DIR", ROOT)

import manga
from manga import MangaTranslator

PROVIDER = os.environ.get("QA_PROVIDER", "gemini")
KEYS = os.environ.get("QA_KEY", "")
BASE = os.environ.get("QA_BASE", "")
MODEL = os.environ.get("QA_MODEL", "")
LANGS = [x for x in re.split(r"[\s,]+", os.environ.get("QA_LANGS", "en")) if x]
OUT_DIR = os.environ.get("QA_OUT_DIR", "/tmp/qa_out")
OUT = os.environ.get("QA_OUT", "/tmp/qa.json")
try:
    PAGES = int(os.environ.get("QA_PAGES", "0") or 0)
except Exception:
    PAGES = 0

_IMG_COUNT = {"n": 0}


def _parse_entry(e: str):
    e = e.strip().strip('"').strip("'")
    if "|" in e:
        u, _, langs = e.rpartition("|")
        ll = [x for x in re.split(r"[+]+", langs.strip()) if x]
        if u and ll:
            return u, ll
        return e, None
    return e, None


ENTRIES = [_parse_entry(u) for u in re.split(
    r"[\s,]+", os.environ.get("QA_URLS", "")) if u.strip()]
URLS = [(u, ll) for u, ll in ENTRIES if u]

FONT = os.path.join(ROOT, "fonts", "Vazirmatn-Bold.ttf")

report = {
    "provider": PROVIDER,
    "model": MODEL or "(default)",
    "base": BASE or "(official)",
    "pages_cap": PAGES,
    "urls": [],
}

if PAGES >= 0 and hasattr(MangaTranslator, "_download_images_from_url"):
    _orig_dl = MangaTranslator._download_images_from_url

    def _capped_dl(url, dest_dir, *a, **kw):
        paths = _orig_dl(url, dest_dir, *a, **kw)
        if isinstance(paths, list):
            _IMG_COUNT["n"] = len(paths)
            if PAGES > 0 and len(paths) > PAGES:
                print(f"    [*] QA cap: {len(paths)} pages -> first {PAGES}.")
                return paths[:PAGES]
        return paths

    MangaTranslator._download_images_from_url = staticmethod(_capped_dl)

_orig_qrd = getattr(MangaTranslator, "_quota_retry_delay", None)


def _qrd_patched(err):
    try:
        m = re.search(r"retry\s+in\s+(\d+)\s*s", str(err), re.I)
        if m:
            return float(m.group(1)) + 3.0
    except Exception:
        pass
    if _orig_qrd is not None:
        try:
            return _orig_qrd(err)
        except Exception:
            return 0.0
    return 0.0


if _orig_qrd is not None:
    MangaTranslator._quota_retry_delay = staticmethod(_qrd_patched)

t_start = time.time()
ok_any = False
_SAMPLES: list = []
_orig_print = print

def _qa_print(*a, **kw):
    try:
        s = " ".join(str(x) for x in a)
        m = re.match(r"\s*← بالن\[(\d+)\](?:\s*\(([^)]*)\))?\s*:\s*(.*)$", s)
        if m and m.group(3).strip():
            _SAMPLES.append({"id": m.group(1),
                             "style": (m.group(2) or "").strip(),
                             "fa": m.group(3).strip()[:120]})
            return _orig_print(*a, **kw)
        m2 = re.match(r"\s*↺ دوبله\[(\d+)\](?:\s*\(([^)]*)\))?\s*:\s*(.*)$", s)
        if m2 and m2.group(3).strip():
            _rid = m2.group(1)
            for _smp in _SAMPLES:
                if _smp.get("id") == _rid:
                    _smp["fa"] = m2.group(3).strip()[:120]
                    _smp["rewritten"] = True
                    break
            else:
                _SAMPLES.append({"id": _rid,
                                 "style": (m2.group(2) or "").strip(),
                                 "fa": m2.group(3).strip()[:120],
                                 "rewritten": True})
        return _orig_print(*a, **kw)
    except Exception:
        return _orig_print(*a, **kw)

print = _qa_print
builtins.print = _qa_print

try:
    _BOOKISH_M = list(manga._GEMINI_BOOKISH_MARKERS)
    _CASUAL_M = list(manga._GEMINI_CASUAL_MARKERS)
except Exception:
    _BOOKISH_M = []
    _CASUAL_M = []

def _fa_style_verdict(text: str) -> str:
    try:
        t = str(text or "").replace("\u200c", "").replace("\u200f", "")
        _b = sum(1 for m in _BOOKISH_M
                 if str(m).replace("\u200c", "") in t)
        _c = sum(1 for m in _CASUAL_M
                 if str(m).replace("\u200c", "") in t)
        if _b >= 2 or (_b and not _c):
            return "bookish"
        if _c:
            return "casual"
        return "neutral"
    except Exception:
        return "?"

def _annotate_style(samples: list) -> None:
    n_b = 0
    n_c = 0
    for s in (samples or []):
        v = _fa_style_verdict(s.get("fa"))
        s["style_verdict"] = v
        if v == "bookish":
            n_b += 1
        elif v == "casual":
            n_c += 1
    if samples:
        try:
            samples[0]["_style_counts"] = {
                "bookish": n_b, "casual": n_c,
                "total": len(samples)}
        except Exception:
            pass

for i, (url, per_langs) in enumerate(URLS, 1):
    langs = per_langs or LANGS
    u_rec = {"url": url, "langs": langs, "ok": False, "error": "",
             "n_images": 0, "n_dialogues": 0, "n_translated": 0,
             "samples": [], "out_files": 0}
    report["urls"].append(u_rec)
    out_path = os.path.join(OUT_DIR, f"u{i}")
    os.makedirs(out_path, exist_ok=True)
    _SAMPLES.clear()
    _IMG_COUNT["n"] = 0
    print(f"\n=== QA URL {i}/{len(URLS)}: {url} | langs={langs} ===")
    try:
        tr = MangaTranslator(
            api_key=KEYS,
            provider=PROVIDER,
            ocr_langs=langs,
            api_base=BASE or None,
            model_name=MODEL or None,
            font_path=FONT,
            reading_order="rtl",
            gpu=False,
            fake_translate=False,
            clean_only=False,
            debug=False,
            max_workers=1,
        )
        t0 = time.time()
        tr.run(url, out_path, resume=False)
        u_rec["minutes"] = round((time.time() - t0) / 60.0, 2)
        ok_any = True
    except SystemExit:
        ok_any = True
    except Exception as e:
        u_rec["error"] = f"{e}"[:300]
        traceback.print_exc()
    u_rec["samples"] = _SAMPLES[:12]
    _annotate_style(_SAMPLES[:12])
    cache = out_path + ".cache"
    trans_path = os.path.join(cache, "trans.json")
    try:
        with open(trans_path, encoding="utf-8") as f:
            items = (json.load(f) or {}).get("items") or {}
        for k, v in (items or {}).items():
            fa = str(v.get("t") or "").strip()
            if fa:
                u_rec["n_translated"] += 1
            else:
                u_rec["n_dialogues"] += 1
        u_rec["n_dialogues"] += u_rec["n_translated"]
    except Exception as e:
        if not u_rec["error"]:
            u_rec["error"] = f"trans.json: {e}"[:200]
    u_rec["n_images"] = _IMG_COUNT["n"]
    try:
        u_rec["out_files"] = len(glob.glob(os.path.join(
            out_path + ".cache", "out*", "**", "*.*"), recursive=True))
    except Exception:
        pass
    try:
        _prev_dir = os.path.join(OUT_DIR, f"u{i}_preview")
        os.makedirs(_prev_dir, exist_ok=True)
        _imgs = sorted(glob.glob(os.path.join(
            out_path + ".cache", "out*", "**", "*.*"), recursive=True))
        for _im in _imgs[:3]:
            try:
                import shutil as _sh
                _sh.copy(_im, os.path.join(
                    _prev_dir, os.path.basename(_im)))
            except Exception:
                pass
    except Exception:
        pass
    u_rec["ok"] = (u_rec["n_translated"] > 0) and (u_rec["n_dialogues"] > 0)

report["total_minutes"] = round((time.time() - t_start) / 60.0, 2)
report["ok_any"] = ok_any
report["n_ok"] = sum(1 for u in report["urls"] if u.get("ok"))

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

print("=== QA REPORT ===")
print(json.dumps(report, ensure_ascii=False, indent=1)[:8000])
