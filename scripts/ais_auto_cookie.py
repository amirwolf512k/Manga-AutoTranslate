#!/usr/bin/env python3
"""کوکیِ AI Studio → JSONِ حالتِ auto (چرخشِ خودکارِ چند-جیمیل) برای --api-key.

ورودی: argv[1] یا env AIS_COOKIE — base64ٔ خروجیِ افزونهٔ کوکی (v3 با accounts)
یا JSONِ خام یا متنِ کوکیِ تک‌عاملی.
خروجی: رشتهٔ JSONِ مناسبِ --api-key (حالتِ auto اگر چند حساب بود).
"""
import base64
import json
import os
import sys


def _obj(txt):
    try:
        return json.loads(txt)
    except Exception:
        return None


def main():
    s = (sys.argv[1] if len(sys.argv) > 1
         else (os.environ.get("AIS_COOKIE") or "")).strip()
    if s.startswith("base64:"):
        s = s[len("base64:"):].strip()
    obj = _obj(s)
    if obj is None:
        try:
            dec = base64.b64decode(
                s + "=" * (-len(s) % 4)).decode("utf-8", "replace")
            obj = _obj(dec)
        except Exception:
            obj = None
    accs = obj.get("accounts") if isinstance(obj, dict) else None
    if isinstance(accs, dict):
        accs = accs.get("accounts") or []
    if isinstance(accs, list) and accs:
        out = json.dumps({"auto": True, "accounts": accs},
                         ensure_ascii=False)
    else:
        out = s if obj is None else json.dumps(obj, ensure_ascii=False)
    print(out)


if __name__ == "__main__":
    main()
