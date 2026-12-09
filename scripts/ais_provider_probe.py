#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""پروبِ ارائه‌دهنده برای ais-test — اعتبارسنجیِ کلید/مدل «قبل از» اجرایِ طولانیِ مانگا.

providers:
  gemini  → GET  generativelanguage.googleapis.com/v1beta/models (کلید اول)
  custom  → POST <base>/chat/completions — پیامِ یک‌توکنیِ PONG

خروجی فقط برای لاگ است؛ شکستِ پروب، اجرایِ اصلی را متوقف نمیکند.
"""
import json
import os
import sys
import urllib.request
import urllib.error


def _http(url, headers, payload=None, timeout=60):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url, data=data,
        method="POST" if data is not None else "GET", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.getcode(), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            return e.getcode(), e.read().decode("utf-8", "replace")
        except Exception:
            return e.getcode(), ""
    except Exception as e:  # noqa: BLE001
        return 0, "network: " + str(e)


def _split_keys(raw):
    return [k.strip() for k in str(raw or "").replace(";", ",").split(",")
            if k.strip()]


def probe_gemini():
    ks = _split_keys(os.environ.get("AIS_GEMINI_KEYS", ""))
    print("[probe] gemini keys: " + str(len(ks)))
    if not ks:
        return
    code, body = _http(
        "https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
        {"x-goog-api-key": ks[0]})
    print("[probe] gemini /models HTTP " + str(code))
    try:
        d = json.loads(body)
        names = [str(m.get("name", "")).replace("models/", "")
                 for m in (d.get("models") or [])]
        flash = [n for n in names if "flash" in n.lower()]
        print("[probe] total models: " + str(len(names)))
        print("[probe] flash: " + (", ".join(flash[:30]) if flash else "NONE"))
        if d.get("error"):
            print("[probe] error: " + str(d["error"].get("message", ""))[:200])
    except Exception:
        print("[probe] raw: " + body[:300])


def probe_custom(model):
    base = str(os.environ.get("AIS_API_BASE", "")).strip().rstrip("/")
    key = str(os.environ.get("AIS_CUSTOM_KEY", "")).strip()
    if not base:
        print("[probe] custom: no AIS_API_BASE")
        return
    url = base
    if not url.endswith("/chat/completions"):
        url = url + "/chat/completions"
    code, body = _http(
        url,
        {"Authorization": "Bearer " + key,
         "Content-Type": "application/json"},
        {"model": model or "gemini-3.5-flash-lite:free",
         "messages": [{"role": "user",
                       "content": "Reply with exactly: PONG"}],
         "max_tokens": 10})
    print("[probe] custom chat HTTP " + str(code) + ": " + body[:300])


def main():
    prov = (sys.argv[1] if len(sys.argv) > 1 else "").strip().lower()
    if prov == "gemini":
        probe_gemini()
    elif prov == "custom":
        probe_custom((sys.argv[2] if len(sys.argv) > 2 else "").strip())
    else:
        print("[probe] nothing to probe for provider: " + prov)


if __name__ == "__main__":
    main()
