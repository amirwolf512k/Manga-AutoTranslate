#!/usr/bin/env python3
"""کوکیِ AI Studio → JSONِ حالتِ auto (چرخشِ خودکارِ چند-جیمیل) برای --api-key.

ورودی: argv[1] یا env AIS_COOKIE — یکی از اینها:
  - base64ٔ خروجیِ افزونهٔ کوکی (v3 با accounts)
  - JSONِ خام v3
  - JSONِ حالتِ auto (بی‌تغییر برمی‌گردد)
  - متنِ کوکیِ تک‌عاملی (همان برمی‌گردد)
خروجی: رشتهٔ JSONِ مناسبِ --api-key — حالتِ auto اگر چند حساب بود
(هر حساب → cookie رشته‌ایِ «name=value; …» + authuser + label).
همان منطقِ _ais_accounts_from_auto در موتور.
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


def _texts(s):
    yield s
    if s[:1] not in ("{", "["):
        try:
            dec = base64.b64decode(
                s + "=" * (-len(s) % 4)).decode("utf-8", "replace")
            if dec and dec.lstrip()[:1] in ("{", "["):
                yield dec
        except Exception:
            pass


def _cookie_text(item):
    cookies = item.get("cookies")
    if isinstance(cookies, list) and cookies:
        parts = []
        for c in cookies:
            if (isinstance(c, dict) and c.get("name")
                    and c.get("value") is not None):
                parts.append(f"{c['name']}={c['value']}")
        if parts:
            return "; ".join(parts)
    if isinstance(cookies, str) and "=" in cookies:
        return cookies.strip()
    c = item.get("cookie")
    if isinstance(c, str) and "=" in c:
        return c.strip()
    return ""


def _to_auto_accs(obj):
    """حسابها → ساختارِ auto (cookie رشته‌ای + authuser + label)."""
    rows = obj.get("accounts")
    if isinstance(rows, dict):
        rows = rows.get("accounts") or []
    if not isinstance(rows, list):
        return []
    out = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        cookie_text = _cookie_text(item)
        if not cookie_text:
            continue
        try:
            authuser = int(item.get("authuser", 0) or 0)
        except Exception:
            authuser = 0
        out.append({
            "label": str(item.get("email") or item.get("label") or "").strip(),
            "authuser": authuser,
            "cookie": cookie_text,
        })
    return out


def main():
    s = (sys.argv[1] if len(sys.argv) > 1
         else (os.environ.get("AIS_COOKIE") or "")).strip()
    if not s:
        sys.stderr.write("ورودی خالی است.\n")
        sys.exit(1)
    if s.startswith("base64:"):
        s = s[len("base64:"):].strip()
    for text in _texts(s):
        obj = _obj(text)
        if not isinstance(obj, dict):
            continue
        # از قبل auto است؟
        if obj.get("auto"):
            print(json.dumps(obj, ensure_ascii=False))
            return
        accs = _to_auto_accs(obj)
        if accs:
            print(json.dumps({"auto": True, "accounts": accs},
                             ensure_ascii=False))
            return
    # متنِ کوکیِ خام (تک‌حساب) — همان برمی‌گردد
    print(s)


if __name__ == "__main__":
    main()
