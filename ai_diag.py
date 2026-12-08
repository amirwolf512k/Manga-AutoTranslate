# تشخیص زندهٔ AI Studio — خروجی خام برای اشکال‌زدایی
# env: AIS_COOKIE (رشتهٔ base64 یا کوکی خام) | AIS_MODELS (جدول با کاما)
import base64
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "manga_sections"))
import importlib.util

spec = importlib.util.spec_from_file_location(
    "m45", os.path.join(ROOT, "manga_sections", "45_aistudio.py"))
m45 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m45)

COOKIE = (os.environ.get("AIS_COOKIE") or "").strip()
MODELS = [m.strip() for m in (os.environ.get("AIS_MODELS")
            or "gemini-3.5-flash-lite,gemini-4-hydrogen,gemini-3.8-flash,"
               "gemini-3.7-flash,gemini-3.6-flash").split(",") if m.strip()]

PROMPT = (
    "You are a manga translator. For EVERY numbered line below, output ONE "
    "entry in a JSON array. Each entry is [number, persian_text]. "
    "Output ONLY the JSON array, no markdown, no explanation.\n"
    '1. "I will never forgive you!"\n'
    '2. "Wait... what is that?"\n'
    '3. "This power... I can feel it!"\n'
    '4. "Don\'t move!"\n'
    '5. "Hahaha! You really think you can beat me?"\n'
    '6. "Please, help me!"\n'
    '7. "The seal is breaking..."\n'
    '8. "I promised I would protect her."\n'
    '9. "To be continued..."\n'
)

def dump_raw(client, model):
    """درخواست خام — چاپِ بایت‌های پاسخ بدونِ هیچ لایهٔ تجزیه."""
    headers = client._base_headers()
    ext = client.ext_header()
    if ext:
        headers["x-goog-ext-519733851-bin"] = ext
    body = client.build_body(
        [{"role": "user", "content": PROMPT}], model,
        system="You translate manga dialogue to Persian.", temperature=0.7,
        max_output_tokens=8192)
    try:
        body[4] = client._daemon.proof(body)
    except Exception as e:
        print("[PROOF FAIL] %r" % (e,))
        return None
    payload = json.dumps(body, ensure_ascii=False)
    try:
        resp = client._post(m45._AIS_GENERATE_URL, payload, headers, 420.0)
    except m45._AisHttpError as e:
        print("[HTTP %s] ERROR BODY: %r" % (e.status, e.body[:500]))
        return None
    raw = resp.read()
    print("[HTTP %s] content-type=%r bytes=%d"
          % (resp.status, resp.headers.get("content-type"), len(raw)))
    head = raw[:2400].decode("utf-8", "replace")
    print("[RAW HEAD] %r" % head)
    if len(raw) > 2400:
        print("[RAW TAIL] %r" % raw[-600:].decode("utf-8", "replace"))
    # تجزیه با کلاسِ خودِ کلاینت — ببین چقدر فریم درمیآید
    dec = m45._AisStreamFrames()
    try:
        frames = dec.feed(raw)
    except Exception as e:
        frames = []
        print("[FRAMES FEED EXC] %r" % (e,))
    print("[FRAMES] count=%d" % len(frames))
    for i, fr in enumerate(frames[:6]):
        print("[FRAME %d] %r" % (i, json.dumps(fr, ensure_ascii=False)[:400]))
    text = ""
    thought = ""
    for fr in frames:
        t, th = m45._ais_frame_text(fr)
        text += t
        thought += th
    print("[EXTRACTED text len=%d] %r" % (len(text), text[:1200]))
    if thought:
        print("[EXTRACTED thoughts len=%d] %r" % (len(thought), thought[:400]))
    resp.close()
    return text

REAL_DIALOGUES = [
    "What the hell did you just say?",
    "I've been waiting for this moment my entire life...",
    "Don't tell me what to do, old man!",
    "Hahaha! Is that all you've got?",
    "This can't be happening... it just can't...",
    "Please... someone... help me...",
    "The seal is breaking — we don't have much time!",
    "I promised him I would protect her, no matter what.",
    "To be continued...",
]

def real_prompt():
    """همان پرامپتِ واقعی اپ — system + user مثل موتور ترجمه."""
    spec2 = importlib.util.spec_from_file_location(
        "mb", os.path.join(ROOT, "manga_sections", "00_base.py"))
    mb = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(mb)
    if not hasattr(mb, "re"):
        mb.re = __import__("re")  # 00_base از re در سطحِ ماژول استفاده میکند
    system = mb.mt_system_instruction(japanese=False, uncensored=True)
    pages = [{"filename": "01.jpg",
              "dialogues": [[i + 1, t] for i, t in enumerate(REAL_DIALOGUES)]}]
    user = mb.mt_user_prompt(mb.FLASH_PROMPT, pages, japanese=False,
                             style_ref=None, context="")
    return system, user

def main():
    if not COOKIE:
        print("[FATAL] AIS_COOKIE خالی است.")
        return 2
    print("cookie chars:", len(COOKIE), "| models:", MODELS)
    client = m45.aistudio_client_for(COOKIE, log=print)
    print("client:", type(client).__name__)
    try:
        models = client.models(timeout=60.0)
        print("[MODELS OK] %d عدد: %s" % (len(models), ", ".join(models[:20])))
    except Exception as e:
        print("[MODELS FAIL] %s: %r" % (type(e).__name__, str(e)[:400]))
    for model in MODELS:
        print("=" * 60)
        print("[TEST]", model)
        t0 = time.time()
        try:
            dump_raw(client, model)
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("[TEST EXC] %s: %r" % (type(e).__name__, str(e)[:300]))
        try:
            text = client.chat_text(
                [{"role": "user", "content": PROMPT}], model=model,
                system="You translate manga dialogue to Persian.",
                temperature=0.7, max_output_tokens=8192, timeout=420.0)
            print("[CHAT_TEXT len=%d] %r" % (len(text), text[:1200]))
            try:
                parsed = json.loads(text)
                print("[CHAT_TEXT JSON OK] type=%s" % type(parsed).__name__)
            except Exception as je:
                print("[CHAT_TEXT JSON FAIL] %s at pos %s"
                      % (je.__class__.__name__, getattr(je, "pos", "?")))
        except Exception as e:
            print("[CHAT_TEXT FAIL] %s: %r" % (type(e).__name__, str(e)[:300]))
        print("[TIME] %.1fs" % (time.time() - t0))
    return 0

def real_mode():
    """حالت REAL — پرامپت و پارامترهای همان موتورِ ترجمه."""
    if not COOKIE:
        print("[FATAL] AIS_COOKIE خالی است.")
        return 2
    system, user = real_prompt()
    print("[REAL] system len=%d | user len=%d" % (len(system), len(user)))
    print("[REAL USER HEAD] %r" % user[:700])
    client = m45.aistudio_client_for(COOKIE, log=print)
    for model in MODELS:
        print("=" * 60)
        print("[REAL TEST]", model)
        t0 = time.time()
        try:
            text = client.chat_text(
                [{"role": "user", "content": user}], model=model,
                system=system, temperature=0.7, top_p=0.9, top_k=64,
                max_output_tokens=65536, timeout=420.0)
            print("[REAL RESPONSE len=%d] %r" % (len(text), text[:2000]))
            try:
                parsed = json.loads(text)
                print("[REAL JSON OK] %s" % type(parsed).__name__)
                if isinstance(parsed, list):
                    print("[REAL ITEM0] %r"
                          % json.dumps(parsed[0], ensure_ascii=False)[:400]
                          if parsed else "[]")
                    n_dict = sum(1 for it in parsed
                                 if isinstance(it, dict)
                                 and isinstance(it.get("translations"), list))
                    print("[REAL MT-PAGES (dict/filename/translations)=%d"
                          "/%d]" % (n_dict, len(parsed)))
            except Exception as je:
                print("[REAL JSON FAIL] %s at pos %s"
                      % (je.__class__.__name__, getattr(je, "pos", "?")))
        except Exception as e:
            print("[REAL FAIL] %s: %r" % (type(e).__name__, str(e)[:300]))
        print("[REAL TIME] %.1fs" % (time.time() - t0))
    return 0

if __name__ == "__main__":
    if os.environ.get("AIS_MODE_REAL", "0") not in ("0", "", "false"):
        sys.exit(real_mode())
    sys.exit(main())
