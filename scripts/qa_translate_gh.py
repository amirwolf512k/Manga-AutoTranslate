# -*- coding: utf-8 -*-
"""Real translation QA on GH runner (uses MangaTranslator.run()).
Env:
  QA_PROVIDER   gemini | custom
  QA_KEY        API key(s), comma separated
  QA_BASE       custom api base (custom only)
  QA_MODEL      model id (custom: gpt-6-luna:free)
  QA_URLS       comma/space separated chapter URLs
  QA_LANGS      ocr langs (default en)
  QA_OUT_DIR    output dir (default /tmp/qa_out)
  QA_OUT        report json (default /tmp/qa.json)
"""
import builtins  # noqa: E402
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

import manga  # noqa: E402
from manga import MangaTranslator  # noqa: E402

PROVIDER = os.environ.get("QA_PROVIDER", "gemini")
KEYS = os.environ.get("QA_KEY", "")
BASE = os.environ.get("QA_BASE", "")
MODEL = os.environ.get("QA_MODEL", "")
URLS = [u for u in re.split(r"[\s,]+", os.environ.get("QA_URLS", "")) if u]
LANGS = [x for x in re.split(r"[\s,]+", os.environ.get("QA_LANGS", "en")) if x]
OUT_DIR = os.environ.get("QA_OUT_DIR", "/tmp/qa_out")
OUT = os.environ.get("QA_OUT", "/tmp/qa.json")

FONT = os.path.join(ROOT, "fonts", "Vazirmatn-Bold.ttf")

report = {
    "provider": PROVIDER,
    "model": MODEL or "(default)",
    "base": BASE or "(official)",
    "urls": [],
}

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
    except Exception:
        return _orig_print(*a, **kw)

print = _qa_print
builtins.print = _qa_print
for i, url in enumerate(URLS, 1):
    u_rec = {"url": url, "ok": False, "error": "", "n_dialogues": 0,
             "n_translated": 0, "samples": [], "out_files": 0}
    report["urls"].append(u_rec)
    out_path = os.path.join(OUT_DIR, f"u{i}")
    os.makedirs(out_path, exist_ok=True)
    _SAMPLES.clear()
    try:
        tr = MangaTranslator(
            api_key=KEYS,
            provider=PROVIDER,
            ocr_langs=LANGS,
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
    try:
        u_rec["out_files"] = len(glob.glob(os.path.join(out_path, "**", "*.*"),
                                           recursive=True))
    except Exception:
        pass
    u_rec["ok"] = (u_rec["n_translated"] > 0) and (u_rec["n_dialogues"] > 0)

report["total_minutes"] = round((time.time() - t_start) / 60.0, 2)
report["ok_any"] = ok_any

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

print("=== QA REPORT ===")
print(json.dumps(report, ensure_ascii=False, indent=1)[:8000])
