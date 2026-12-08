#!/usr/bin/env bash
set -u

REPO="amirwolf5122/Manga-AutoTranslate"
SELF_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$SELF_DIR/manga_app.py" ]; then
    APP="$SELF_DIR"
else
    APP="$HOME/.manga-translator"
fi
MODE="auto"
for a in "$@"; do
    case "$a" in
        --web|--desktop|--cli) MODE="${a#--}" ;;
    esac
done
PY=python3

echo "[i] Manga Translator — $APP"

if ! command -v python3 >/dev/null 2>&1; then
    echo "[X] python3 پیدا نشد. نصب: sudo apt install python3 python3-pip python3-tk"
    exit 1
fi

if [ ! -f "$APP/manga_update.py" ]; then
    echo "[*] نصبِ اولیه — دانلودِ فایلهای لازم از $REPO …"
    mkdir -p "$APP"
    python3 - "$APP" "$REPO" <<'PYEOF'
import os, sys, io, zipfile, urllib.request, shutil
app, repo = sys.argv[1], sys.argv[2]
urls = ["https://codeload.github.com/%s/zip/refs/heads/main" % repo,
        "https://gh-proxy.com/https://github.com/%s/archive/refs/heads/main.zip" % repo]
blob = None
for u in urls:
    try:
        r = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        blob = urllib.request.urlopen(r, timeout=300).read()
        if blob:
            break
    except Exception:
        continue
if not blob:
    sys.exit("[X] دانلود ناموفق بود — بعداً دوباره اجرا کن.")
import tempfile
tmp = tempfile.mkdtemp(prefix="manga_ins_")
try:
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        z.extractall(tmp)
    src = os.path.join(tmp, sorted(os.listdir(tmp))[0])
    for item in ("manga.py", "manga_app.py", "manga_sections", "fonts",
                 "extract", "requirements.txt", "VERSION",
                 "manga_update.py", "manga.sh", "Manga.bat"):
        s = os.path.join(src, item)
        if not os.path.exists(s):
            continue
        d = os.path.join(app, item)
        if os.path.isdir(s):
            if os.path.isdir(d):
                shutil.rmtree(d, ignore_errors=True)
            shutil.copytree(s, d)
        else:
            shutil.copy2(s, d)
    print("[OK] فایلها نصب شد.")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
PYEOF
    if [ ! -f "$APP/manga_app.py" ]; then
        echo "[X] نصب کامل نشد."
        exit 1
    fi
fi

if [ -f "$APP/manga_update.py" ]; then
    (cd "$APP" && "$PY" manga_update.py) || true
fi

if [ "$(uname)" != "Darwin" ]; then
    if ! python3 -c "import ctypes.util,sys; sys.exit(0 if ctypes.util.find_library('GL') else 1)" 2>/dev/null \
       && ! ldconfig -p 2>/dev/null | grep -q "libGL.so.1"; then
        echo "[i] libGL.so.1 نیست — نصب میکنم (لازمِ OpenCV)…"
        if command -v apt-get >/dev/null 2>&1; then
            (sudo apt-get install -y -qq libgl1 libglib2.0-0 || apt-get install -y -qq libgl1 libglib2.0-0) 2>/dev/null \
                || echo "[!] دستی نصب کن: sudo apt install libgl1 libglib2.0-0"
        fi
    fi
fi

cd "$APP"

if ! "$PY" -c "import gradio" >/dev/null 2>&1; then
    echo "[i] نصبِ بستههای لازم — بارِ اول کمی طول میکشد…"
    "$PY" -m pip install -q gradio || echo "[!] gradio نصب نشد"
fi
if ! "$PY" -c "import cv2" >/dev/null 2>&1; then
    "$PY" -m pip install -q opencv-python-headless pillow numpy || true
fi
if ! "$PY" -c "import cv2" >/dev/null 2>&1; then
    echo "[X] cv2 بالا نیامد (کتابخانهٔ سیستم؟) — sudo apt install libgl1 libglib2.0-0"
    exit 1
fi

has_display() {
    [ "$(uname)" = "Darwin" ] && return 0
    [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ] \
        || [ "${XDG_SESSION_TYPE:-}" = "x11" ] || [ "${XDG_SESSION_TYPE:-}" = "wayland" ]
}

if [ "$MODE" = "auto" ] && has_display && "$PY" -c "import tkinter" >/dev/null 2>&1; then
    MODE="desktop"
elif [ "$MODE" = "auto" ]; then
    MODE="web"
fi

case "$MODE" in
    desktop)
        echo "[i] حالتِ دسکتاپ (پنجرهٔ اپ)…"
        exec "$PY" manga_app.py --desktop
        ;;
    cli)
        exec "$PY" manga_app.py --cli
        ;;
    web)
        echo "[i] رابطِ وب: http://127.0.0.1:7860 — Ctrl+C برای توقف."
        while true; do
            "$PY" -u manga_app.py --web
            echo "[!] سرور بسته شد — ۳ ثانیه دیگر بالا میآید…"
            sleep 3
        done
        ;;
esac
