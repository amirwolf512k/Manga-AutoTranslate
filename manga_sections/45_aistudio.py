import base64
import hashlib
import json
import os
import platform
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

_AIS_ORIGIN = "https://aistudio.google.com"
_AIS_RPC_BASE = ("https://alkalimakersuite-pa.clients6.google.com/$rpc/"
                 "google.internal.alkali.applications.makersuite.v1."
                 "MakerSuiteService/")
_AIS_GENERATE_URL = _AIS_RPC_BASE + "GenerateContent"
_AIS_LOGGING_URL = _AIS_RPC_BASE + "GetLoggingContext"
_AIS_MODELS_URL = _AIS_RPC_BASE + "ListModels"
_AIS_PUBLIC_KEY = "AIzaSyDdP816MREB3SkjZO04QXbjsigfcI0GWOs"
_AIS_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:158.0) "
            "Gecko/20100101 Firefox/158.0")
_AIS_SAFETY = [[None, None, 7, 5], [None, None, 8, 5],
               [None, None, 9, 5], [None, None, 10, 5]]
_AIS_COOKIE_REQUIRED = ("SAPISID", "__Secure-1PSID", "__Secure-3PSID")

_WAA_ASSET_MIRRORS = (
    "https://github.com/amirwolf512k/Manga-AutoTranslate/releases/download/models/",
    "https://github.com/amirwolf5122/Manga-AutoTranslate/releases/download/models/",
    "https://gh-proxy.com/https://github.com/amirwolf512k/Manga-AutoTranslate/releases/download/models/",
    "https://gh-proxy.com/https://github.com/amirwolf5122/Manga-AutoTranslate/releases/download/models/",
)
_WAA_MIN_BYTES = 2_000_000
_WAA_READY_TIMEOUT = 420.0

_AIS_DAEMONS = {}
_AIS_DAEMON_LOCK = threading.Lock()
_AIS_CLIENTS = {}
_AIS_CLIENT_LOCK = threading.Lock()


def _ais_is_android() -> bool:
    try:
        import java
        return True
    except Exception:
        return False


def _ais_bundled_binary() -> str:
    """مسیرِ باینریِ همراهشدهٔ اپ (libwaasolver.so از nativeLibraryDir)."""
    p = str(os.environ.get("MANGA_WAASOLVER_BIN", "") or "").strip()
    if p and os.path.isfile(p):
        return p
    return ""


def aistudio_supported() -> bool:
    v = str(os.environ.get("MANGA_AISTUDIO", "") or "").strip().lower()
    if v in ("0", "off", "no", "false", "disabled"):
        return False
    if v in ("1", "on", "yes", "true", "force"):
        return True
    # اپِ اندروید: فقط با باینریِ همراهشدهٔ ۶۴بیتی (jniLibs/arm64-v8a)
    if _ais_is_android():
        return bool(_ais_bundled_binary())
    if _ais_bundled_binary():
        return True
    try:
        if sys.maxsize <= 2 ** 32:
            return False
        system = (platform.system() or "").lower()
        machine = (platform.machine() or "").lower()
        if system == "windows":
            return machine in ("amd64", "x86_64", "x64")
        if system == "linux" or not system:
            return machine in ("x86_64", "amd64", "aarch64", "arm64")
        return False
    except Exception:
        return False


def _ais_parse_cookie_text(text: str) -> dict:
    s = str(text or "").strip()
    if not s:
        return {}
    if s.startswith("[") or s.startswith("{"):
        try:
            data = json.loads(s)
        except Exception:
            return {}
        if isinstance(data, dict):
            data = data.get("cookies") or []
        out = {}
        if isinstance(data, list):
            for item in data:
                if (isinstance(item, dict) and item.get("name")
                        and item.get("value") is not None):
                    out[str(item["name"])] = str(item["value"])
        return out
    rows = []
    for line in s.splitlines():
        t = line.strip()
        if not t or (t.startswith("#") and not t.startswith("#HttpOnly_")):
            continue
        if t.startswith("#HttpOnly_"):
            t = t[len("#HttpOnly_"):]
        fields = t.split("\t")
        if len(fields) >= 7:
            rows.append(fields)
    if rows:
        google = [f for f in rows if "google" in str(f[0]).lower()]
        out = {}
        for f in (google or rows):
            name, value = f[5].strip(), f[6].strip()
            if name:
                out[name] = value
        return out
    out = {}
    for part in s.replace("\n", ";").split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        name, _, value = part.partition("=")
        out[name.strip()] = value.strip()
    return out


def _ais_int(value, default=0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def _ais_accounts_from_payload(value: str) -> list:
    s = str(value or "").strip()
    if not s:
        return []
    if s.startswith("base64:"):
        s = s[len("base64:"):].strip()
    texts = [s]
    if s[:1] not in ("{", "["):
        try:
            dec = base64.b64decode(s + "=" * (-len(s) % 4)).decode("utf-8", "replace")
            if dec and dec.lstrip()[:1] in ("{", "["):
                texts.append(dec)
        except Exception:
            pass
    for text in texts:
        try:
            obj = json.loads(text)
        except Exception:
            continue
        if isinstance(obj, dict) and "cookie" in obj:
            inner = str(obj.get("cookie") or "").strip()
            if inner:
                label = str(obj.get("label") or "").strip()
                return [{"label": label, "authuser": _ais_int(obj.get("authuser")),
                         "cookie": inner}]
            continue
        if not isinstance(obj, dict):
            continue
        rows = obj.get("accounts")
        if isinstance(rows, dict):
            rows = rows.get("accounts") or []
        if not isinstance(rows, list) or not rows:
            continue
        out = []
        for item in rows:
            if not isinstance(item, dict):
                continue
            cookie_text = ""
            cookies = item.get("cookies")
            if isinstance(cookies, list) and cookies:
                parts = []
                for c in cookies:
                    if (isinstance(c, dict) and c.get("name")
                            and c.get("value") is not None):
                        parts.append(f"{c['name']}={c['value']}")
                if parts:
                    cookie_text = "; ".join(parts)
            elif isinstance(cookies, str) and "=" in cookies:
                cookie_text = cookies.strip()
            elif isinstance(item.get("cookie"), str) and "=" in item.get("cookie"):
                cookie_text = str(item["cookie"]).strip()
            if not cookie_text:
                continue
            label = str(item.get("email") or item.get("label") or "").strip()
            out.append({"label": label,
                        "authuser": _ais_int(item.get("authuser")),
                        "cookie": cookie_text})
        if out:
            return out
    return []


def _ais_accounts_from_auto(raw: str) -> list:
    """حسابهای داخلِ بارِ حالتِ auto — یا [] اگر auto نباشد."""
    s = str(raw or "").strip()
    if not s:
        return []
    if s.startswith("base64:"):
        s = s[len("base64:"):].strip()
    texts = [s]
    if s[:1] not in ("{", "["):
        try:
            dec = base64.b64decode(s + "=" * (-len(s) % 4)).decode("utf-8", "replace")
            if dec and dec.lstrip()[:1] in ("{", "["):
                texts.append(dec)
        except Exception:
            pass
    for text in texts:
        try:
            obj = json.loads(text)
        except Exception:
            continue
        if not isinstance(obj, dict) or not obj.get("auto"):
            continue
        rows = obj.get("accounts")
        if isinstance(rows, dict):
            rows = rows.get("accounts") or []
        if not isinstance(rows, list):
            continue
        out = []
        for item in rows:
            if not isinstance(item, dict):
                continue
            cookie_text = ""
            cookies = item.get("cookies")
            if isinstance(cookies, list) and cookies:
                parts = []
                for c in cookies:
                    if (isinstance(c, dict) and c.get("name")
                            and c.get("value") is not None):
                        parts.append(f"{c['name']}={c['value']}")
                if parts:
                    cookie_text = "; ".join(parts)
            elif isinstance(cookies, str) and "=" in cookies:
                cookie_text = cookies.strip()
            elif isinstance(item.get("cookie"), str) and "=" in item.get("cookie"):
                cookie_text = str(item["cookie"]).strip()
            if not cookie_text:
                continue
            out.append({
                "label": str(item.get("email") or item.get("label") or "").strip(),
                "authuser": _ais_int(item.get("authuser")),
                "cookie": cookie_text,
            })
        if out:
            return out
    return []


def aistudio_normalize_cookie(value: str) -> str:
    s = str(value or "").strip()
    if not s:
        return ""
    if s.startswith("base64:"):
        s = s[len("base64:"):].strip()
    auto_accs = _ais_accounts_from_auto(s)
    if auto_accs:
        return json.dumps({"auto": True, "accounts": auto_accs},
                          ensure_ascii=False)
    accs = _ais_accounts_from_payload(s)
    if accs:
        a = accs[0]
        obj = {"authuser": a["authuser"], "cookie": a["cookie"]}
        if a.get("label"):
            obj["label"] = a["label"]
        return json.dumps(obj, ensure_ascii=False)
    direct = ("=" in s and (";" in s or s.startswith("{") or s.startswith("[")
                            or "\t" in s or "\n" in s))
    if direct:
        return s
    try:
        raw = base64.b64decode(s + "=" * (-len(s) % 4)).decode("utf-8", "replace")
    except Exception:
        raw = ""
    if raw and "=" in raw:
        return raw
    return s


def aistudio_cookie_status(value: str):
    auto_accs = _ais_accounts_from_auto(aistudio_normalize_cookie(value))
    if auto_accs:
        names = [a["label"] or ("حساب " + str(a["authuser"] + 1))
                 for a in auto_accs]
        bad = []
        for a in auto_accs:
            cookies = _ais_parse_cookie_text(a["cookie"])
            if [n for n in _AIS_COOKIE_REQUIRED if not cookies.get(n)]:
                bad.append(a["label"] or str(a["authuser"]))
        if bad:
            return False, ("کوکی این حسابها ناقص است: " + "، ".join(bad))
        if not aistudio_supported():
            return False, ("این سیستم waasolver را پشتیبانی نمی‌کند "
                           "(arm ۳۲بیتی / ۳۲بیتی / مک) — از گزینهٔ Gemini یا custom استفاده کنید.")
        return True, ("حالت auto فعال است — %d حساب: %s — در صورتِ خطا/سهمیه،"
                      " خودکار به جیمیلِ بعدی میرود."
                      % (len(auto_accs), "، ".join(names[:6])))
    accs = _ais_accounts_from_payload(str(value or ""))
    if accs:
        names = []
        for a in accs:
            names.append(a["label"] or ("حساب " + str(a["authuser"] + 1)))
        cookies = _ais_parse_cookie_text(accs[0]["cookie"])
        missing = [n for n in _AIS_COOKIE_REQUIRED if not cookies.get(n)]
        if missing:
            return False, ("کوکی حساب «%s» ناقص است — این موارد پیدا نشد: " % names[0]
                           + ", ".join(missing))
        if not aistudio_supported():
            return False, ("این سیستم waasolver را پشتیبانی نمی‌کند "
                           "(arm ۳۲بیتی / ۳۲بیتی / مک) — از گزینهٔ Gemini یا custom استفاده کنید.")
        return True, ("کوکی معتبر است — %d حساب: %s — waasolver هنگام شروعِ ترجمه "
                      "خودکار دانلود و اجرا می‌شود."
                      % (len(accs), "، ".join(names[:6])))
    raw = aistudio_normalize_cookie(value)
    if not raw:
        return False, "کوکی AI Studio خالی است."
    cookies = _ais_parse_cookie_text(raw)
    missing = [n for n in _AIS_COOKIE_REQUIRED if not cookies.get(n)]
    if missing:
        return False, ("کوکی ناقص است — این موارد پیدا نشد: "
                       + ", ".join(missing))
    if not aistudio_supported():
        return False, ("این سیستم waasolver را پشتیبانی نمی‌کند "
                       "(arm ۳۲بیتی / ۳۲بیتی / مک) — از گزینهٔ Gemini یا custom استفاده کنید.")
    return True, ("کوکی معتبر است (%d مورد) — waasolver هنگام شروعِ ترجمه خودکار "
                  "دانلود و اجرا می‌شود." % len(cookies))


def _ais_cache_dir() -> str:
    base = (os.environ.get("MANGA_AISTUDIO_HOME")
            or os.path.join(os.path.expanduser("~"), ".cache", "manga_waasolver"))
    try:
        os.makedirs(base, exist_ok=True)
    except Exception:
        pass
    return base


def _ais_free_port() -> int:
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])
    finally:
        s.close()


def _ais_binary_name() -> str:
    system = (platform.system() or "").lower()
    machine = (platform.machine() or "").lower()
    if system == "windows":
        return "waasolver-windows-amd64.exe"
    if machine in ("aarch64", "arm64"):
        return "waasolver-linux-arm64"
    return "waasolver-linux-amd64"


def _ais_download_binary(log=print) -> str:
    bundled = _ais_bundled_binary()
    if bundled:
        return bundled
    name = _ais_binary_name()
    path = os.path.join(_ais_cache_dir(), name)
    if os.path.isfile(path) and os.path.getsize(path) >= _WAA_MIN_BYTES:
        return path
    last = None
    for base in _WAA_ASSET_MIRRORS:
        url = base + name
        try:
            log(f"[aistudio] دانلودِ waasolver ({name}) …")
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=300) as r:
                blob = r.read()
            if len(blob) < _WAA_MIN_BYTES:
                raise RuntimeError("فایل ناقص (%d بایت)" % len(blob))
            tmp = path + ".part"
            with open(tmp, "wb") as f:
                f.write(blob)
            os.replace(tmp, path)
            if os.name != "nt":
                os.chmod(path, 0o755)
            log(f"[aistudio] waasolver آماده شد "
                f"({len(blob) // 1024 // 1024} MB).")
            return path
        except Exception as e:
            last = e
    raise RuntimeError(
        f"دانلودِ waasolver ناموفق بود: {last}. "
        f"آدرس دستی: {_WAA_ASSET_MIRRORS[0] + name}")


class _AisHttpError(RuntimeError):
    def __init__(self, code: int, body: str):
        self.status = int(code)
        self.body = str(body or "")
        super().__init__(f"HTTP {self.status}: {self.body[:300]}")


class _AisDaemon:
    def __init__(self):
        self.proc = None
        self.port = 0
        self.cookie = ""
        self.log_path = os.path.join(_ais_cache_dir(), "waasolver.log")

    def _http(self, method, path, payload=None, timeout=60.0):
        url = f"http://127.0.0.1:{self.port}{path}"
        data = None
        headers = {}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers,
                                     method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", "replace")
            except Exception:
                pass
            raise _AisHttpError(e.code, body)
        try:
            return json.loads(raw or "{}")
        except Exception:
            return {}

    def health(self):
        try:
            return self._http("GET", "/health", timeout=5.0)
        except Exception:
            return {}

    def _log_tail(self) -> str:
        try:
            with open(self.log_path, "rb") as f:
                return f.read()[-1500:].decode("utf-8", "replace")
        except Exception:
            return ""

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def start(self, cookie: str, authuser: int = 0, log=print):
        binary = _ais_download_binary(log=log)
        self.port = _ais_free_port()
        self.authuser = _ais_int(authuser)
        suffix = "" if self.authuser == 0 else str(self.authuser)
        cookie_path = os.path.join(_ais_cache_dir(), "cookies%s.txt" % suffix)
        with open(cookie_path, "w", encoding="utf-8") as f:
            f.write(cookie)
        data_dir = os.path.join(_ais_cache_dir(), "data%s" % suffix)
        try:
            os.makedirs(data_dir, exist_ok=True)
        except Exception:
            pass
        cmd = [binary, "-cookie-file", cookie_path,
               "-listen", f"127.0.0.1:{self.port}",
               "-data", data_dir, "-authuser", str(self.authuser), "-lang", "en"]
        popen_kw = {}
        if os.name == "nt":
            try:
                popen_kw["creationflags"] = subprocess.CREATE_NO_WINDOW
            except Exception:
                popen_kw = {}
        log("[aistudio] راه‌اندازیِ waasolver — ساختِ VM (تا ~۱ دقیقه) …")
        with open(self.log_path, "ab") as lf:
            self.proc = subprocess.Popen(
                cmd, stdout=lf, stderr=lf, **popen_kw)
        self.cookie = cookie
        deadline = time.time() + _WAA_READY_TIMEOUT
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(
                    "waasolver بسته شد: " + self._log_tail())
            h = self.health()
            if h.get("ok") and h.get("ready"):
                log("[aistudio] VM آماده است — ترجمه شروع می‌شود.")
                return
            time.sleep(0.5)
        raise RuntimeError(
            "waasolver در زمانِ معقول آماده نشد: " + self._log_tail())

    def swap_cookie(self, cookie: str, log=print):
        if cookie == self.cookie:
            return
        log("[aistudio] کوکی جدید → تعویضِ زندهٔ VM (تا ~۱ دقیقه) …")
        self._http("POST", "/cookie", {"cookie": cookie}, timeout=420.0)
        self.cookie = cookie

    def proof(self, body, timeout=300.0):
        r = self._http("POST", "/proof", {"body": body}, timeout=timeout)
        if isinstance(r, dict) and r.get("error"):
            raise RuntimeError(f"خطای waasolver: {str(r['error'])[:300]}")
        proof = str((r or {}).get("proof") or "")
        if not proof.startswith("!"):
            raise RuntimeError("waasolver پاسخِ proof معتبر نداد.")
        return proof


def _ais_ensure_daemon(cookie: str, authuser: int = 0, log=print) -> _AisDaemon:
    authuser = _ais_int(authuser)
    with _AIS_DAEMON_LOCK:
        d = _AIS_DAEMONS.get(authuser)
        if d is None or not d.alive():
            d = _AisDaemon()
            d.start(cookie, authuser=authuser, log=log)
            _AIS_DAEMONS[authuser] = d
        else:
            d.swap_cookie(cookie, log=log)
        return d


def _ais_varint(value: int) -> bytes:
    out = b""
    while True:
        bits = value & 0x7F
        value >>= 7
        out += bytes([bits | (0x80 if value else 0)])
        if not value:
            return out


def _ais_encode_fields(fields) -> bytes:
    out = b""
    for index, field in enumerate(fields or []):
        number = index + 1
        if field is None:
            continue
        if isinstance(field, str):
            payload = field.encode("utf-8")
            out += _ais_varint(number << 3 | 2) + _ais_varint(len(payload)) + payload
        elif isinstance(field, bool):
            out += _ais_varint(number << 3) + _ais_varint(1 if field else 0)
        elif isinstance(field, int):
            out += _ais_varint(number << 3) + _ais_varint(field)
    return out


class _AisStreamFrames:
    """استخراجِ تجزیه‌ایِ فریمها از استریمِ AI Studio.

    پاسخِ RPC یکی از دو شکل دارد: یک آرایهٔ در حال رشد یا چند سندِ
    JSON پشت‌سرهم — و در هر دو، فریمها آرایههایِ بستهٔ درونِ آرایهٔ
    فرزندِ اولِ سندند. این کلاس فریمها را بهمحضِ بستهشدنِ براکتشان
    بیرون میکشد (بدونِ منتظرِ کاملشدنِ سند) تا ترجمه استریم/زنده شود.
    """

    def __init__(self):
        self._buf = ""
        self._pos = 0
        self._depth = 0        # عمقِ براکت (بیرونِ رشتهها)
        self._in_str = False
        self._esc = False
        self._doc_child_seen = False   # اولینِ فرزندِ سند دیده شد؟
        self._frames_open = False      # داخلِ آرایهٔ فریمها هستیم؟
        self._frame_start = -1

    def feed(self, chunk: bytes) -> list:
        try:
            self._buf += chunk.decode("utf-8", "replace")
        except Exception:
            self._buf += str(chunk)
        out = []
        i = self._pos
        n = len(self._buf)
        while i < n:
            c = self._buf[i]
            if self._in_str:
                if self._esc:
                    self._esc = False
                elif c == "\\":
                    self._esc = True
                elif c == '"':
                    self._in_str = False
                i += 1
                continue
            if c == '"':
                self._in_str = True
            elif c == "[":
                if self._depth == 0:
                    # شروعِ سندِ تازه (پشتیبانیِ سندهای پشت‌سرهم)
                    self._doc_child_seen = False
                    self._frames_open = False
                elif self._depth == 1 and not self._doc_child_seen:
                    # آرایهٔ فریمها = فرزندِ اولِ سند (root[0])
                    self._doc_child_seen = True
                    self._frames_open = True
                elif self._depth == 2 and self._frames_open:
                    self._frame_start = i
                self._depth += 1
            elif c == "]":
                self._depth -= 1
                if self._depth == 2 and self._frame_start >= 0 \
                        and self._frames_open:
                    frame_text = self._buf[self._frame_start:i + 1]
                    self._frame_start = -1
                    frame = None
                    try:
                        frame = json.loads(frame_text)
                    except Exception:
                        frame = None
                    if frame is not None:
                        out.append(frame)
                elif self._depth == 1:
                    self._frames_open = False
                elif self._depth == 0:
                    self._doc_child_seen = False
                    self._frames_open = False
            i += 1
        self._pos = i
        # رشدِ بی‌پایانِ بافر را مهار میکنیم
        if self._pos > 262144 and self._frame_start < 0:
            self._buf = ""
            self._pos = 0
        return out


_AIS_MODEL_BAN = (
    "computer-use", "computer_use", "antigravity", "veo", "lyria",
    "image", "tts", "audio", "embedding", "robotics", "omni",
    "imagen", "nano-banana", "chirp", "aqa", "dream", "transcribe",
    "decision", "dialog", "gecko", "vision", "native-audio",
    "bidirectional", "workspace", "guard", "shield", "music",
    "live", "sora", "video", "screen", "3d",
)


def _ais_model_ok(name: str, methods) -> bool:
    low = str(name or "").lower()
    if not low:
        return False
    if any(b in low for b in _AIS_MODEL_BAN):
        return False
    if methods is not None:
        ok = any("generatecontent" in str(m or "").lower()
                 for m in methods)
        if not ok:
            return False
    return True


def _ais_model_sort_key(name):
    n = str(name or "").lower().replace("models/", "")
    m = re.search(r"gemini-(\d+(?:\.\d+)*)", n)
    ver = 0.0
    try:
        if m:
            ver = float(m.group(1))
    except Exception:
        ver = 0.0
    is_flash = "flash" in n
    is_lite = "lite" in n
    is_pro = "pro" in n and not is_flash
    if is_flash:
        rank = 0
    elif is_lite:
        rank = 1
    elif is_pro:
        rank = 2
    else:
        rank = 3
    return (-ver, rank, n)


def _ais_filter_models(rows):
    """فیلترِ فهرستِ مدلها مثل روشِ Gemini — فقط مدلهایِ متنیِ قابلِ
    GenerateContent؛ مدلهای ویدیو/عکس/صوت/امبدینگ و زامبیها حذف میشوند."""
    out = []
    for row in rows:
        if isinstance(row, list) and row and isinstance(row[0], str):
            name = row[0].replace("models/", "")
            methods = row[7] if (len(row) > 7 and isinstance(row[7], list)) else None
            if _ais_model_ok(name, methods):
                out.append(name)
    out = sorted(set(out), key=_ais_model_sort_key)
    if out:
        return out
    for row in rows:
        if isinstance(row, list) and row and isinstance(row[0], str):
            out.append(row[0].replace("models/", ""))
    return sorted(set(out), key=_ais_model_sort_key)


class AIStudioClient:
    def __init__(self, cookie_text: str, log=print):
        authuser = 0
        raw = aistudio_normalize_cookie(cookie_text)
        try:
            obj = json.loads(raw)
        except Exception:
            obj = None
        if isinstance(obj, dict) and "cookie" in obj:
            authuser = _ais_int(obj.get("authuser"))
            raw = str(obj.get("cookie") or "").strip()
        cookies = _ais_parse_cookie_text(raw)
        missing = [n for n in _AIS_COOKIE_REQUIRED if not cookies.get(n)]
        if missing:
            raise RuntimeError(
                "کوکی AI Studio ناقص است — این موارد پیدا نشد: "
                + ", ".join(missing))
        self._lock = threading.Lock()
        self._authuser = authuser
        self._cookies = dict(cookies)
        self._session_file = os.path.join(
            _ais_cache_dir(),
            "session%s.json" % ("" if authuser == 0 else str(authuser)))
        self._load_session()
        self._daemon = _ais_ensure_daemon(raw, authuser, log=log)
        self._ext = None

    def _load_session(self):
        try:
            if os.path.isfile(self._session_file):
                with open(self._session_file, encoding="utf-8") as f:
                    saved = json.load(f)
                if isinstance(saved, dict):
                    self._cookies.update(saved)
        except Exception:
            pass

    def _save_session(self):
        try:
            with open(self._session_file, "w", encoding="utf-8") as f:
                json.dump(self._cookies, f, ensure_ascii=False)
        except Exception:
            pass

    def cookie_header(self) -> str:
        with self._lock:
            return "; ".join(f"{k}={v}" for k, v in self._cookies.items())

    def _merge_set_cookies(self, headers):
        try:
            items = headers.get_all("Set-Cookie") or []
        except Exception:
            items = []
        if not items:
            return
        with self._lock:
            for header in items:
                first = header.split(";", 1)[0]
                name, sep, value = first.partition("=")
                if sep and name.strip():
                    self._cookies[name.strip()] = value.strip()
            self._save_session()

    def auth_header(self) -> str:
        ts = int(time.time())
        with self._lock:
            parts = []
            for label, name in (("SAPISIDHASH", "SAPISID"),
                                ("SAPISID1PHASH", "__Secure-1PAPISID"),
                                ("SAPISID3PHASH", "__Secure-3PAPISID")):
                value = (self._cookies.get(name)
                         or self._cookies.get("SAPISID") or "")
                digest = hashlib.sha1(
                    f"{ts} {value} {_AIS_ORIGIN}".encode()).hexdigest()
                parts.append(f"{label} {ts}_{digest}")
        return " ".join(parts)

    @staticmethod
    def visit_id() -> str:
        return "v1_" + base64.b64encode(str(uuid.uuid4()).encode()).decode()

    def _base_headers(self) -> dict:
        return {
            "accept": "*/*",
            "accept-language": "en-US,en;q=0.5",
            "authorization": self.auth_header(),
            "content-type": "application/json+protobuf",
            "cookie": self.cookie_header(),
            "origin": _AIS_ORIGIN,
            "referer": _AIS_ORIGIN + "/",
            "user-agent": _AIS_UA,
            "x-goog-api-key": _AIS_PUBLIC_KEY,
            "x-goog-authuser": str(self._authuser),
            "x-user-agent": "grpc-web-javascript/0.1",
            "x-aistudio-visit-id": self.visit_id(),
        }

    def _post(self, url, body_text, headers, timeout):
        req = urllib.request.Request(
            url, data=body_text.encode("utf-8"), headers=headers,
            method="POST")
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", "replace")[:600]
            except Exception:
                pass
            raise _AisHttpError(e.code, body)

    def ext_header(self, force=False) -> str:
        if self._ext is not None and not force:
            return self._ext
        try:
            resp = self._post(_AIS_LOGGING_URL, "[]",
                              self._base_headers(), 30.0)
            raw = resp.read()
            resp.close()
            self._merge_set_cookies(resp.headers)
            data = json.loads(raw.decode("utf-8", "replace"))
            encoded = _ais_encode_fields(
                data if isinstance(data, list) else [])
            self._ext = base64.b64encode(encoded).decode()
        except Exception:
            self._ext = ""
        return self._ext

    def build_body(self, messages, model, system=None, temperature=1.0,
                   max_output_tokens=32768, top_p=0.95, top_k=64):
        contents = []
        for message in messages:
            role = ("model" if message.get("role") in ("model", "assistant")
                    else "user")
            contents.append([[[None, str(message.get("content", ""))]], role])
        config = [None, None, None, max_output_tokens, temperature,
                  top_p, top_k, None, None, None, None, None, None, 1]
        body = [f"models/{model}", contents, _AIS_SAFETY, config, None]
        if system and str(system).strip():
            body.append([[[None, str(system)]], "user"])
        else:
            body.append(None)
        while len(body) < 11:
            body.append(None)
        body[10] = 1
        return body

    @staticmethod
    def _explain_http(err: _AisHttpError) -> str:
        s = str(err.body or "")
        low = s.lower()
        if (err.status == 401 or "CREDENTIALS_MISSING" in s
                or "accounts.google.com" in s
                or "Isolated sign-in" in s
                or "unauthenticated" in low):
            return ("کوکی AI Studio باطل شده — با افزونهٔ مرورگر کوکی تازه "
                    "بگیر و در اپ جایگزین کن.")
        if "Region not supported" in s or "region not supported" in low:
            return ("IP شما در منطقهٔ پشتیبانی‌نشدهٔ AI Studio است — "
                    "با VPN/پروکسیِ منطقهٔ مجاز اجرا کن.")
        if err.status == 403 and ('"code":7' in s or "code 7" in low):
            return ("proof از سمت گوگل رد شد — دوباره تلاش می‌کنم؛ اگر تکرار شد "
                    "کوکی تازه بده.")
        if err.status == 404 or "requested entity was not found" in low:
            return ("خطای HTTP 404 از AI Studio — مدل پیدا نشد؛ "
                    f"نامِ مدل را چک کن: {s[:160]}")
        return f"خطای HTTP {err.status} از AI Studio: {s[:220]}"

    def chat_stream(self, messages, model="gemini-2.5-flash", system=None,
                    temperature=1.0, max_output_tokens=32768,
                    top_p=0.95, top_k=64, timeout=420.0):
        headers = self._base_headers()
        ext = self.ext_header()
        if ext:
            headers["x-goog-ext-519733851-bin"] = ext
        body = self.build_body(
            messages, model, system=system, temperature=temperature,
            max_output_tokens=max_output_tokens, top_p=top_p, top_k=top_k)
        proof_err = None
        for _try in range(2):
            try:
                body[4] = self._daemon.proof(body)
                proof_err = None
                break
            except Exception as e:
                proof_err = e
                time.sleep(1.0)
        if proof_err is not None:
            raise RuntimeError(f"waasolver: {proof_err}")
        last_err = None
        for _try in range(2):
            try:
                yield from self._stream_generate(body, headers, timeout)
                return
            except _AisHttpError as e:
                last_err = e
                body[4] = self._daemon.proof(body)
        err = RuntimeError(self._explain_http(last_err))
        err.http = last_err  # برایِ چرخشِ حساب در حالتِ auto
        raise err

    def _stream_generate(self, body, headers, timeout):
        payload = json.dumps(body, ensure_ascii=False)
        resp = self._post(_AIS_GENERATE_URL, payload, headers, timeout)
        texts = ""
        thoughts = ""
        dec = _AisStreamFrames()
        try:
            while True:
                chunk = resp.read(8192)
                if not chunk:
                    break
                try:
                    new_frames = dec.feed(chunk)
                except Exception:
                    new_frames = []
                for frame in new_frames:
                    text, thought = _ais_frame_text(frame)
                    if not (text or thought):
                        continue
                    texts += text
                    thoughts += thought
                    yield {"text": texts, "thoughts": thoughts}
        finally:
            try:
                resp.close()
            except Exception:
                pass

    def chat_text(self, messages, model="gemini-2.5-flash", system=None,
                  temperature=1.0, max_output_tokens=32768,
                  top_p=0.95, top_k=64, timeout=420.0):
        last = {}
        for last in self.chat_stream(
                messages, model=model, system=system,
                temperature=temperature,
                max_output_tokens=max_output_tokens, top_p=top_p,
                top_k=top_k, timeout=timeout):
            pass
        if not (last or {}).get("text", "").strip():
            raise RuntimeError("پاسخ خالی از AI Studio دریافت شد.")
        return last["text"]

    def models(self, timeout=60.0):
        headers = self._base_headers()
        resp = self._post(_AIS_MODELS_URL, "[]", headers, timeout)
        raw = resp.read()
        resp.close()
        self._merge_set_cookies(resp.headers)
        root = json.loads(raw.decode("utf-8", "replace"))
        rows = root[0] if root and isinstance(root[0], list) else []
        return _ais_filter_models(rows)


def _ais_frame_text(frame):
    text = ""
    thought = ""
    if isinstance(frame, list) and frame and isinstance(frame[0], list):
        for candidate in frame[0]:
            if not isinstance(candidate, list) or not candidate:
                continue
            content = candidate[0]
            if isinstance(content, list) and content and isinstance(content[0], list):
                for part in content[0]:
                    if (isinstance(part, list) and len(part) > 1
                            and isinstance(part[1], str)):
                        is_thought = len(part) > 11 and part[11] == 1
                        if is_thought:
                            thought += part[1]
                        else:
                            text += part[1]
    return text, thought


class AIStudioAutoClient:
    """حالتِ auto — همهٔ جیمیلهایِ ثبتشده با چرخشِ خودکار.

    اگر یک حساب با خطای کوکی/سهمیه (۴۰۱/۴۰۳/۴۲۹ و مشابه) بیفتد،
    درخواست با جیمیلِ بعدی از نو شروع میشود؛ متنِ استریمشده تا آن
    لحظه از بین نمیرود (موتورِ ترجمه صفحاتِ پرشده را نگه میدارد).
    """

    def __init__(self, cookie_text: str, log=print):
        raw = aistudio_normalize_cookie(cookie_text)
        accs = _ais_accounts_from_auto(raw)
        if not accs:
            raise RuntimeError("هیچ جیمیلِ ثبتشده‌ای برای حالتِ auto پیدا نشد.")
        self._accounts = accs
        self._clients = [None] * len(accs)
        self._index = 0
        self._log = log
        self._lock = threading.Lock()

    def _client(self, idx: int) -> AIStudioClient:
        c = self._clients[idx]
        if c is None:
            acc = self._accounts[idx]
            payload = json.dumps(
                {"authuser": acc.get("authuser", 0),
                 "cookie": acc.get("cookie", ""),
                 "label": acc.get("label") or ""},
                ensure_ascii=False)
            c = AIStudioClient(payload, log=self._log)
            self._clients[idx] = c
        return c

    @staticmethod
    def _switchable(err) -> bool:
        http = getattr(err, "http", None)
        if http is None and isinstance(err, _AisHttpError):
            http = err
        if http is not None:
            try:
                if int(http.status) in (401, 403, 429):
                    return True
            except Exception:
                pass
            body = str(getattr(http, "body", "") or "")
        else:
            body = str(err or "")
        low = body.lower()
        return ("credential" in low or "unauthenticated" in low
                or "accounts.google.com" in body
                or "quota" in low or "rate" in low
                or "resource_exhausted" in low
                or "کوکی ai studio باطل" in low
                or "باطل شده" in low)

    def chat_stream(self, messages, model="gemini-2.5-flash", system=None,
                    temperature=1.0, max_output_tokens=32768,
                    top_p=0.95, top_k=64, timeout=420.0):
        n = len(self._accounts)
        last_err = None
        for _attempt in range(n):
            with self._lock:
                idx = self._index
            try:
                for chunk in self._client(idx).chat_stream(
                        messages, model=model, system=system,
                        temperature=temperature,
                        max_output_tokens=max_output_tokens,
                        top_p=top_p, top_k=top_k, timeout=timeout):
                    yield chunk
                return
            except (_AisHttpError, RuntimeError) as e:
                last_err = e
                if not self._switchable(e):
                    raise
                with self._lock:
                    self._index = (idx + 1) % n
                if n > 1:
                    try:
                        self._log("[aistudio:auto] حسابِ «%s» خطا داد "
                                  "(%s) → جیمیلِ بعدی…"
                                  % (self._accounts[idx].get("label")
                                     or str(idx),
                                     str(getattr(e, "status", ""))
                                     or type(e).__name__))
                    except Exception:
                        pass
        raise RuntimeError(
            "همهٔ %d جیمیلِ حالتِ auto خطا دادند — آخرین خطا: %s"
            % (n, str(last_err or "نامشخص")[:300]))

    def chat_text(self, messages, model="gemini-2.5-flash", system=None,
                  temperature=1.0, max_output_tokens=32768,
                  top_p=0.95, top_k=64, timeout=420.0):
        last = {}
        for last in self.chat_stream(
                messages, model=model, system=system,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                top_p=top_p, top_k=top_k, timeout=timeout):
            pass
        if not (last or {}).get("text", "").strip():
            raise RuntimeError("پاسخ خالی از AI Studio دریافت شد.")
        return last["text"]

    def models(self, timeout=60.0):
        n = len(self._accounts)
        last_err = None
        for _attempt in range(n):
            with self._lock:
                idx = self._index
            try:
                return self._client(idx).models(timeout=timeout)
            except (_AisHttpError, RuntimeError) as e:
                last_err = e
                if not self._switchable(e):
                    raise
                with self._lock:
                    self._index = (idx + 1) % n
        raise RuntimeError(
            "گرفتنِ فهرستِ مدلها از هیچ‌کدام از %d جیمیل ممکن نشد — %s"
            % (n, str(last_err or "خطای نامشخص")[:300]))


def aistudio_client_for(cookie_value: str, log=print):
    raw = aistudio_normalize_cookie(cookie_value)
    if not raw:
        raise RuntimeError("کوکی AI Studio خالی است.")
    if not aistudio_supported():
        raise RuntimeError(
            "این سیستم waasolver/AI Studio را پشتیبانی نمی‌کند "
            "(فقط ۶۴بیتیِ ویندوز/لینوکس).")
    if _ais_accounts_from_auto(raw):
        key = hashlib.sha256(
            ("auto|" + raw).encode("utf-8", "ignore")).hexdigest()[:16]
        with _AIS_CLIENT_LOCK:
            c = _AIS_CLIENTS.get(key)
            if c is None:
                c = AIStudioAutoClient(raw, log=log)
                _AIS_CLIENTS[key] = c
            return c
    authuser = 0
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict) and "cookie" in obj:
            authuser = _ais_int(obj.get("authuser"))
    except Exception:
        pass
    key = hashlib.sha256(
        (str(authuser) + "|" + raw).encode("utf-8", "ignore")).hexdigest()[:16]
    with _AIS_CLIENT_LOCK:
        c = _AIS_CLIENTS.get(key)
        if c is None:
            c = AIStudioClient(raw, log=log)
            _AIS_CLIENTS[key] = c
        return c


def aistudio_list_models(cookie_value: str, log=print):
    client = aistudio_client_for(cookie_value, log=log)
    return client.models()


def _ais_win_dpapi(blob: bytes) -> bytes:
    import ctypes
    from ctypes import wintypes

    class _BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD),
                    ("pbData", ctypes.POINTER(ctypes.c_char))]

    def _mk(data):
        buf = ctypes.create_string_buffer(data, len(data))
        return _BLOB(len(data),
                     ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))

    src = _mk(blob)
    dst = _BLOB()
    if not ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(src), None, None, None, None, 0,
            ctypes.byref(dst)):
        raise OSError("DPAPI/CryptUnprotectData ناموفق")
    try:
        return ctypes.string_at(dst.pbData, dst.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(dst.pbData)


# --- App-Bound Encryption (کروم ۱۲۷+) — روشِ xaitax: سرویسِ Elevation
# مرورگر از طریقِ COM کلید را DecryptData میکند؛ DecryptData در
# اسلاتِ ۵ (کروم/بریو) یا ۸ (اج — زنجیرهٔ IElevatorEdgeBase).
_AIS_ELEVATORS = {
    "Chrome": ("{708860E0-F641-4611-8895-7D86-7DD3675B}",
               ("{1BF5208B-295F-4992-B5F4-3A9BB6494838}", 5),
               ("{463ABECF-410D-407F-8AF5-0DF35A005CC8}", 5)),
    "Brave": ("{576B31AF-6369-4B6B-8560-E4B203A97A8B}",
              ("{1BF5208B-295F-4992-B5F4-3A9BB6494838}", 5),
              ("{F396861E-0C8E-4C71-8256-2FAE6D759CE9}", 5)),
    "Edge": ("{1FCBE96C-1697-43AF-9140-2897C7C69767}",
             ("{8F7B6792-784D-4047-845D-1782EFBEF205}", 8),
             ("{C9C2B807-7731-4F34-81B7-44FF7779522B}", 8)),
}


def _ais_win_com_elevator(clsid_str, iid_str, slot, cipher):
    """APPB ciphertext → بایتها، با فراخوانیِ COM به سرویسِ Elevation."""
    import ctypes
    import uuid as _uuid

    class _GUID(ctypes.Structure):
        _fields_ = [("Data1", ctypes.c_ulong),
                    ("Data2", ctypes.c_ushort),
                    ("Data3", ctypes.c_ushort),
                    ("Data4", ctypes.c_ubyte * 8)]

    def _guid(s):
        return _GUID.from_buffer_copy(_uuid.UUID(s).bytes_le)

    ole32 = ctypes.WinDLL("ole32")
    oleaut32 = ctypes.WinDLL("oleaut32")
    try:
        ole32.CoInitializeEx(None, 2)
    except Exception:
        pass
    clsid = _guid(clsid_str)
    iid = _guid(iid_str)
    ptr = ctypes.c_void_p()
    ole32.CoCreateInstance.argtypes = [
        ctypes.POINTER(_GUID), ctypes.c_void_p, ctypes.c_ulong,
        ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)]
    ole32.CoCreateInstance.restype = ctypes.c_long
    hr = ole32.CoCreateInstance(
        ctypes.byref(clsid), None, 4, ctypes.byref(iid), ctypes.byref(ptr))
    if hr != 0 or not ptr.value:
        raise OSError("سرویسِ Elevation در دسترس نیست (0x%08X)"
                      % (hr & 0xFFFFFFFF))
    try:
        ole32.CoSetProxyBlanket.argtypes = [
            ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong,
            ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong,
            ctypes.c_void_p, ctypes.c_ulong]
        ole32.CoSetProxyBlanket(ptr, 0xFFFFFFFF, 0, None, 4, 3, None, 0x40)
        oleaut32.SysAllocStringByteLen.argtypes = [
            ctypes.c_char_p, ctypes.c_uint]
        oleaut32.SysAllocStringByteLen.restype = ctypes.c_void_p
        oleaut32.SysStringByteLen.argtypes = [ctypes.c_void_p]
        oleaut32.SysStringByteLen.restype = ctypes.c_uint
        oleaut32.SysFreeString.argtypes = [ctypes.c_void_p]
        in_bstr = oleaut32.SysAllocStringByteLen(cipher, len(cipher))
        out_bstr = ctypes.c_void_p()
        com_err = ctypes.c_ulong()
        vtbl_addr = ctypes.cast(
            ptr.value, ctypes.POINTER(ctypes.c_void_p)).contents.value
        vtable = (ctypes.c_void_p * 16).from_address(vtbl_addr)
        decrypt = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_ulong))(vtable[slot])
        hr = decrypt(ptr.value, in_bstr, ctypes.byref(out_bstr),
                     ctypes.byref(com_err))
        if hr != 0:
            raise OSError("DecryptData ناموفق (0x%08X)"
                          % (hr & 0xFFFFFFFF))
        if not out_bstr.value:
            raise OSError("DecryptData خروجیِ خالی")
        n = oleaut32.SysStringByteLen(out_bstr)
        out = ctypes.string_at(out_bstr.value, n)
        oleaut32.SysFreeString(in_bstr)
        oleaut32.SysFreeString(out_bstr)
        return out
    finally:
        try:
            vtbl_addr = ctypes.cast(
                ptr.value, ctypes.POINTER(ctypes.c_void_p)).contents.value
            vtable = (ctypes.c_void_p * 16).from_address(vtbl_addr)
            rel = ctypes.WINFUNCTYPE(
                ctypes.c_ulong, ctypes.c_void_p)(vtable[2])
            rel(ptr.value)
        except Exception:
            pass


def _ais_chromium_keys_win(user_data: str, label: str = "") -> list:
    """کلیدهای کوکی ویندوز: app-bound (v20، کروم ۱۲۷+) و DPAPI (قدیمی)."""
    import base64 as _b64
    p = os.path.join(user_data, "Local State")
    with open(p, "r", encoding="utf-8") as f:
        st = json.load(f)
    oc = st.get("os_crypt") or {}
    keys = []
    abe = oc.get("app_bound_encrypted_key", "")
    if abe:
        raw = _b64.b64decode(abe)
        if raw[:4] == b"APPB":
            conf = _AIS_ELEVATORS.get(label)
            if not conf:
                raise OSError("کوکی app-bound (v20) — %s پشتیبانی نمیشود"
                              % label)
            clsid = conf[0]
            last = None
            for iid_str, slot in conf[1:]:
                try:
                    key = _ais_win_com_elevator(clsid, iid_str, slot,
                                                raw[4:])
                    if len(key) >= 32:
                        keys.append(key[:32])
                        break
                except OSError as e:
                    last = e
            if not keys:
                raise OSError(
                    "v20: %s — کروم را ببند و دوباره امتحان کن، یا از"
                    " افزونه/فایرفاکس استفاده کن" % str(last)[:60])
    enc = oc.get("encrypted_key", "")
    if enc:
        raw = _b64.b64decode(enc)
        if raw[:5] == b"DPAPI":
            try:
                keys.append(_ais_win_dpapi(raw[5:]))
            except OSError:
                pass
        elif raw and raw not in keys:
            keys.append(raw)
    if not keys:
        raise OSError("هیچ کلیدی در Local State نیست")
    return keys


def _ais_keyring_passwords() -> list:
    """رمزهای Safe Storage مرورگرها از گنومکیرینگ: secret-tool و اگر
    نبود secretstorage (نصبِ بی‌صدایِ فقط همین بسته با pip)."""
    out = []
    seen = set()

    def _add(pwd):
        if pwd and pwd not in seen:
            seen.add(pwd)
            out.append(pwd)

    apps = ("chrome", "chromium", "microsoft-edge", "brave", "vivaldi")
    for app in apps:
        try:
            r = subprocess.run(
                ["secret-tool", "lookup", "application", app],
                capture_output=True, timeout=6)
            if r.returncode == 0 and r.stdout:
                _add(r.stdout.strip())
        except Exception:
            pass
    if out:
        return out
    # اسکیمای v2 (کرومهایِ جدید) — رمز زیرِ برچسبِ Safe Storage
    for schema in ("chrome_libsecret_os_crypt_password_v2",
                   "chromium_libsecret_os_crypt_password_v2"):
        try:
            r = subprocess.run(
                ["secret-tool", "lookup", "xdg:schema", schema],
                capture_output=True, timeout=6)
            if r.returncode == 0 and r.stdout:
                _add(r.stdout.strip())
        except Exception:
            pass
    if out:
        return out
    # secret-tool نیست → secretstorage (python-dbus)؛ اگر هم نصب
    # نباشد یک بار بی‌صدا نصب میشود
    try:
        import secretstorage
    except ImportError:
        try:
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "--quiet",
                 "--user", "secretstorage"],
                capture_output=True, timeout=180)
            import secretstorage
        except Exception:
            secretstorage = None
    if secretstorage is not None:
        try:
            conn = secretstorage.dbus_init()
            for coll in secretstorage.get_all_collections(conn):
                try:
                    if coll.is_locked():
                        coll.unlock()
                except Exception:
                    pass
                for item in coll.get_all_items():
                    try:
                        lb = (item.get_label() or "").lower()
                        if "safe storage" not in lb:
                            continue
                        _add(item.get_secret())
                    except Exception:
                        continue
        except Exception:
            pass
    return out


def _ais_chromium_keys_linux(user_data: str) -> list:
    import base64 as _b64
    import hashlib as _hl
    keys = []
    seen = set()
    for pwd in _ais_keyring_passwords():
        k = _hl.pbkdf2_hmac("sha1", pwd, b"saltysalt", 1, 16)
        if k not in seen:
            seen.add(k)
            keys.append(k)
    pwd = b"peanuts"
    ls = os.path.join(user_data, "Local State")
    if os.path.isfile(ls):
        try:
            with open(ls, "r", encoding="utf-8") as f:
                st = json.load(f)
            enc = st.get("os_crypt", {}).get("encrypted_key", "")
            if enc:
                dec = _b64.b64decode(enc)
                pwd = dec[5:] if dec[:5] == b"DPAPI" else dec
        except Exception:
            pass
    try:
        k = _hl.pbkdf2_hmac("sha1", pwd, b"saltysalt", 1, 16)
        if k not in seen:
            seen.add(k)
            keys.append(k)
    except Exception:
        pass
    return keys


def _ais_dec_win(value: bytes, key: bytes) -> str:
    # v10/v11 (کلیدِ DPAPI) و v20 (کلیدِ app-bound) — هر دو
    # AES-256-GCM با فرمتِ prefix + nonce(12) + ct + tag(16)
    if value[:3] in (b"v10", b"v11", b"v20"):
        from Crypto.Cipher import AES
        plain = AES.new(key, AES.MODE_GCM,
                        nonce=value[3:15]).decrypt_and_verify(
            value[15:-16], value[-16:])
        return plain.decode("utf-8", "replace")
    return value.decode("utf-8", "replace")


def _ais_dec_linux(value: bytes, key: bytes) -> str:
    if value[:3] in (b"v10", b"v11"):
        from Crypto.Cipher import AES
        try:
            plain = AES.new(key[:16], AES.MODE_GCM,
                            nonce=value[3:15]).decrypt_and_verify(
                value[15:-16], value[-16:])
            return plain.decode("utf-8", "replace")
        except Exception:
            pass
        ct = value[3:]
        if len(ct) % 16:
            ct = ct + b" " * (16 - len(ct) % 16)
        plain = AES.new(key[:16], AES.MODE_CBC,
                        iv=b" " * 16).decrypt(ct)
        try:
            plain = plain.rstrip(b" ")
            if plain and plain[-1] and 0 < plain[-1] <= 16:
                plain = plain[:-plain[-1]]
        except Exception:
            pass
        if not plain or any(b < 0x20 or b > 0x7E for b in plain):
            raise OSError("cbc garbage")
        return plain.decode("utf-8", "replace")
    if value[:3] == b"v20":
        raise OSError("کوکیِ app-bound (v20)")
    return value.decode("utf-8", "replace")


def _ais_chromium_dbs(user_data: str) -> list:
    import glob as _glob
    if not os.path.isdir(user_data):
        return []
    dbs = []
    for pat in (os.path.join(user_data, "*", "Network", "Cookies"),
                os.path.join(user_data, "*", "Cookies")):
        for p in _glob.glob(pat):
            if os.path.isfile(p) and p not in dbs:
                dbs.append(p)
    return dbs


def _ais_chromium_emails(user_data: str) -> dict:
    out = {}
    try:
        entries = os.listdir(user_data)
    except Exception:
        return out
    for prof in entries:
        prefs = os.path.join(user_data, prof, "Preferences")
        if not os.path.isfile(prefs):
            continue
        try:
            with open(prefs, "r", encoding="utf-8") as f:
                st = json.load(f)
            accs = st.get("account_info")
            if not isinstance(accs, list):
                continue
            for a in accs:
                if not isinstance(a, dict):
                    continue
                em = str(a.get("email") or "").strip()
                if "@" in em:
                    out[prof] = em
                    break
        except Exception:
            continue
    return out


def _ais_browser_accounts(label: str, user_data: str, keys: list,
                          emails: dict, dec) -> list:
    import shutil as _sh
    import sqlite3
    import tempfile
    out = []
    if not keys:
        return []
    for db in _ais_chromium_dbs(user_data):
        try:
            prof = db
            for _ in range(3):
                prof = os.path.dirname(prof)
                if os.path.dirname(prof) == user_data:
                    prof = os.path.basename(prof)
                    break
            else:
                prof = os.path.basename(os.path.dirname(os.path.dirname(db)))
            tmp = os.path.join(tempfile.gettempdir(),
                               "ais_ck_%d.sqlite" % (abs(hash(db)) % 10 ** 8))
            _sh.copyfile(db, tmp)
            for suffix in ("-wal", "-shm"):
                try:
                    _sh.copyfile(db + suffix, tmp + suffix)
                except Exception:
                    pass
            con = sqlite3.connect(tmp)
            try:
                rows = con.execute(
                    "SELECT host_key, name, encrypted_value, value "
                    "FROM cookies WHERE host_key LIKE '%.google.com' "
                    "OR host_key = 'google.com'").fetchall()
            finally:
                con.close()
            try:
                os.remove(tmp)
            except OSError:
                pass
            for key in keys:
                jar = {}
                for _host, name, ev, val in rows:
                    v = ""
                    if val:
                        v = str(val)
                    elif ev:
                        try:
                            v = dec(ev, key)
                        except Exception:
                            continue
                    if v:
                        jar[name] = v
                if not all(k in jar for k in ("SAPISID", "__Secure-1PSID")):
                    continue
                if "__Secure-3PSID" not in jar:
                    continue
                header = "; ".join(f"{k}={v}" for k, v in jar.items())
                if header not in [a["cookie"] for a in out]:
                    out.append({
                        "label": "%s — %s"
                                 % (label, emails.get(prof) or prof),
                        "authuser": 0, "cookie": header})
                break
        except Exception:
            continue
    return out


def _ais_ff_scan_profile(label: str, pdir: str) -> list:
    """یک پروفایلِ فایرفاکسی (کوکیها plaintext در cookies.sqlite)."""
    import shutil as _sh
    import sqlite3
    import tempfile
    db = os.path.join(pdir, "cookies.sqlite")
    if not os.path.isfile(db):
        return []
    try:
        tmp = os.path.join(tempfile.gettempdir(),
                           "ais_ff_%d.sqlite" % (abs(hash(db)) % 10 ** 8))
        _sh.copyfile(db, tmp)
        for suffix in ("-wal", "-shm"):
            try:
                _sh.copyfile(db + suffix, tmp + suffix)
            except Exception:
                pass
        con = sqlite3.connect(tmp)
        try:
            rows = con.execute(
                "SELECT name, value FROM moz_cookies "
                "WHERE host LIKE '%.google.com'").fetchall()
        finally:
            con.close()
        try:
            os.remove(tmp)
        except OSError:
            pass
        jar = {str(n): str(v) for n, v in rows if v}
        if not all(k in jar for k in ("SAPISID", "__Secure-1PSID",
                                      "__Secure-3PSID")):
            return []
        header = "; ".join(f"{k}={v}" for k, v in jar.items())
        return [{"label": "%s — %s" % (label, os.path.basename(
            pdir.rstrip("/\\"))), "authuser": 0, "cookie": header}]
    except Exception:
        return []


def _ais_own_ff_accounts() -> list:
    """مرورگرِ خودِ اپ (waasolver/Camoufox — پروفایلِ فایرفاکسی):
    اگر با دکمهٔ «ورود به AI Studio» وارد شدهای، کوکی همانجاست."""
    import glob as _glob
    base = os.environ.get("MANGA_AISTUDIO_HOME") or os.path.join(
        os.path.expanduser("~"), ".cache", "manga_waasolver")
    root = os.path.join(base, "browser_profile")
    if not os.path.isdir(root):
        return []
    out = []
    seen = set()
    for pat in (os.path.join(root, "cookies.sqlite"),
                os.path.join(root, "*", "cookies.sqlite"),
                os.path.join(root, "*", "*", "cookies.sqlite")):
        for db in _glob.glob(pat):
            pdir = os.path.dirname(db)
            if pdir in seen:
                continue
            seen.add(pdir)
            out += _ais_ff_scan_profile("مرورگرِ اپ", pdir)
    return out


def _ais_firefox_accounts() -> list:
    import configparser
    system = platform.system()
    if system == "Windows":
        root = os.path.join(os.environ.get("APPDATA", ""),
                            "Mozilla", "Firefox")
    elif system == "Darwin":
        root = os.path.expanduser(
            "~/Library/Application Support/Firefox")
    else:
        root = os.path.expanduser("~/.mozilla/firefox")
    ini = os.path.join(root, "profiles.ini")
    if not os.path.isfile(ini):
        return []
    cp = configparser.ConfigParser()
    try:
        cp.read(ini, encoding="utf-8")
    except Exception:
        return []
    out = []
    for sec in cp.sections():
        if not sec.lower().startswith("profile"):
            continue
        path = cp.get(sec, "Path", fallback="")
        if not path:
            continue
        pdir = os.path.join(root, path) \
            if cp.get(sec, "IsRelative", fallback="1") == "1" else path
        out += _ais_ff_scan_profile("Firefox", pdir)
    return out


def aistudio_system_accounts():
    """کوکیِ لاگینِ گوگل را از مرورگرهای همین سیستم بیرون میکشد —
    روشِ AIStudio2API: کروم/اج/بریو/کرومیوم + فایرفاکس. هر مرورگر/
    پروفایل یک حساب میشود؛ خروجی: [{label, authuser, cookie}]."""
    if _ais_is_android():
        return []
    out = []
    system = (platform.system() or "").lower()
    if system == "windows":
        local = os.environ.get("LOCALAPPDATA", "")
        cands = []
        if local:
            cands = [
                ("Chrome", os.path.join(local, "Google", "Chrome",
                                        "User Data")),
                ("Edge", os.path.join(local, "Microsoft", "Edge",
                                      "User Data")),
                ("Brave", os.path.join(local, "BraveSoftware",
                                       "Brave-Browser", "User Data")),
                ("Chromium", os.path.join(local, "Chromium", "User Data")),
            ]
        for label, ud in cands:
            if not os.path.isdir(ud):
                continue
            try:
                keys = _ais_chromium_keys_win(ud, label)
            except OSError as e:
                print("[aistudio] %s: %s — از فایرفاکس یا افزونه استفاده کن."
                      % (label, str(e)[:80]))
                continue
            except Exception:
                continue
            emails = _ais_chromium_emails(ud)
            out += _ais_browser_accounts(label, ud, keys, emails,
                                         _ais_dec_win)
    elif system in ("linux", ""):
        conf = os.path.expanduser("~/.config")
        cands = [
            ("Chrome", os.path.join(conf, "google-chrome")),
            ("Chromium", os.path.join(conf, "chromium")),
            ("Edge", os.path.join(conf, "microsoft-edge")),
            ("Brave", os.path.join(conf, "BraveSoftware",
                                   "Brave-Browser")),
            ("Vivaldi", os.path.join(conf, "vivaldi")),
        ]
        for label, ud in cands:
            if not os.path.isdir(ud):
                continue
            try:
                keys = _ais_chromium_keys_linux(ud)
            except Exception:
                keys = []
            emails = _ais_chromium_emails(ud)
            out += _ais_browser_accounts(label, ud, keys, emails,
                                         _ais_dec_linux)
    else:
        cands = []
    try:
        out += _ais_firefox_accounts()
    except Exception:
        pass
    # مرورگرِ خودِ اپ (waasolver/Camoufox) — پروفایلِ فایرفاکسی
    try:
        out += _ais_own_ff_accounts()
    except Exception:
        pass
    uniq = []
    seen = set()
    for a in out:
        if a["cookie"] not in seen:
            seen.add(a["cookie"])
            uniq.append(a)
    return uniq


def _ais_browser_profile_dir() -> str:
    try:
        base = os.environ.get("MANGA_AISTUDIO_HOME") or os.path.join(
            os.path.expanduser("~"), ".cache", "manga_waasolver")
        p = os.path.join(base, "browser_profile")
        return p
    except Exception:
        return ""


def _ais_browser_binaries() -> list:
    system = (platform.system() or "").lower()
    out = []
    if system == "windows":
        seen = set()
        for env in ("PROGRAMFILES", "PROGRAMFILES(X86)",
                    "LOCALAPPDATA"):
            r = os.environ.get(env, "")
            if not r:
                continue
            for exe, sub in (("chrome.exe",
                              os.path.join("Google", "Chrome",
                                           "Application")),
                             ("msedge.exe",
                              os.path.join("Microsoft", "Edge",
                                           "Application")),
                             ("brave.exe",
                              os.path.join("BraveSoftware",
                                           "Brave-Browser", "Application")),
                             ("chrome.exe",
                              os.path.join("Chromium", "Application"))):
                p = os.path.join(r, sub, exe)
                if os.path.isfile(p) and p not in seen:
                    seen.add(p)
                    out.append(p)
    else:
        for n in ("google-chrome", "google-chrome-stable", "chromium",
                  "chromium-browser", "microsoft-edge",
                  "microsoft-edge-stable", "brave-browser", "vivaldi"):
            try:
                import shutil as _sh
                p = _sh.which(n)
            except Exception:
                p = None
            if p and os.path.isfile(p) and p not in out:
                out.append(p)
    return out


class _AisCdp:
    def __init__(self, ws_url: str):
        import base64 as _b64
        import struct as _st
        self._st = _st
        self._b64 = _b64
        self._id = 0
        parts = urllib.parse.urlsplit(ws_url)
        host = parts.hostname or "127.0.0.1"
        port = parts.port or 80
        self.sock = socket.create_connection((host, port), timeout=10)
        key = _b64.b64encode(os.urandom(16)).decode()
        path = parts.path + ("?" + parts.query if parts.query else "")
        req = ("GET %s HTTP/1.1\r\nHost: %s:%d\r\n"
               "Upgrade: websocket\r\nConnection: Upgrade\r\n"
               "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n"
               "\r\n" % (path, host, port, key))
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("CDP handshake failed")
            buf += chunk
        if b"101" not in buf.split(b"\r\n", 1)[0]:
            raise RuntimeError("CDP websocket rejected")

    def send(self, obj: dict):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        head = bytearray([0x81])
        n = len(data)
        mask = os.urandom(4)
        if n < 126:
            head.append(0x80 | n)
        elif n < 65536:
            head.append(0x80 | 126)
            head += self._st.pack(">H", n)
        else:
            head.append(0x80 | 127)
            head += self._st.pack(">Q", n)
        head += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(head) + masked)

    def recv(self, timeout=10.0):
        self.sock.settimeout(timeout)
        buf = b""
        while True:
            head = self._recv_exact(2)
            opcode = head[0] & 0x0F
            n = head[1] & 0x7F
            if n == 126:
                n = self._st.unpack(
                    ">H", self._recv_exact(2))[0]
            elif n == 127:
                n = self._st.unpack(
                    ">Q", self._recv_exact(8))[0]
            if head[1] & 0x80:
                self._recv_exact(4)
            payload = self._recv_exact(n) if n else b""
            if opcode in (0x1, 0x2):
                buf += payload
                if opcode == 0x1:
                    return buf.decode("utf-8", "replace")
            elif opcode == 0x8:
                raise RuntimeError("CDP socket closed")
            elif opcode in (0x9, 0xA):
                continue

    def _recv_exact(self, n: int) -> bytes:
        out = b""
        while len(out) < n:
            chunk = self.sock.recv(n - len(out))
            if not chunk:
                raise RuntimeError("CDP socket closed")
            out += chunk
        return out

    def call(self, method: str, params=None, timeout=30.0):
        self._id += 1
        mid = self._id
        self.send({"id": mid, "method": method,
                   "params": params or {}})
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                msg = self.recv(timeout=max(1.0, deadline - time.time()))
            except Exception:
                raise RuntimeError("CDP timeout: %s" % method)
            try:
                obj = json.loads(msg)
            except Exception:
                continue
            if obj.get("id") == mid:
                if "error" in obj:
                    raise RuntimeError("CDP %s: %s"
                                       % (method, obj["error"]))
                return obj.get("result", {})
        raise RuntimeError("CDP timeout: %s" % method)

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def _ais_cdp_page_ws(port: int, timeout=25.0) -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            req = urllib.request.Request(
                "http://127.0.0.1:%d/json" % port,
                headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=3) as r:
                pages = json.loads(r.read().decode("utf-8", "replace"))
            for p in pages:
                if p.get("type") == "page" and p.get("webSocketDebuggerUrl"):
                    return p["webSocketDebuggerUrl"]
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError("پنجرهٔ دیباگِ مرورگر پیدا نشد")


def _ais_cdp_cookies(cdp) -> dict:
    res = cdp.call("Network.getAllCookies", timeout=15)
    jar = {}
    for c in res.get("cookies", []):
        dom = str(c.get("domain") or "").lower().lstrip(".")
        if dom == "google.com" or dom.endswith(".google.com"):
            name = str(c.get("name") or "")
            val = str(c.get("value") or "")
            if name and val:
                jar[name] = val
    return jar


def _ais_cdp_eval(cdp, expr: str, timeout=20.0):
    res = cdp.call("Runtime.evaluate",
                   {"expression": expr,
                    "returnByValue": True,
                    "awaitPromise": False},
                   timeout=timeout)
    try:
        return res.get("result", {}).get("value")
    except Exception:
        return None


def _ais_cdp_wait_login(cdp, timeout=1800.0, log=print):
    deadline = time.time() + timeout
    while time.time() < deadline:
        jar = _ais_cdp_cookies(cdp)
        if "SAPISID" in jar and ("__Secure-1PSID" in jar
                                or "__Secure-3PSID" in jar):
            return jar
        time.sleep(3.0)
    return {}


def aistudio_browser_login(log=print, url: str = "") -> list:
    """حالتِ مرورگر رویِ PC — مثلِ گوشی: پنجرهٔ مرورگرِ خودِ سیستم با
    پروفایلِ جدا باز میشود؛ کاربر با جیمیلِ موجودِ دیگر وارد میشود
    (ثبتنام از خودِ صفحهٔ گوگل ممکن است)؛ بعد از ورود، همهٔ حسابها با
    اسکنِ authuser=0..9 برداشته میشوند و مرورگر خودکار بسته میشود.
    (روشِ CDP مثل AIStudio2API)"""
    if _ais_is_android():
        raise RuntimeError("این قابلیت فقط رویِ PC است.")
    bins = _ais_browser_binaries()
    if not bins:
        raise RuntimeError(
            "کروم/اج/کرومیوم رویِ سیستم پیدا نشد — نصب کن یا از "
            "افزونهٔ کوکی استفاده کن.")
    binary = bins[0]
    profile = _ais_browser_profile_dir()
    os.makedirs(profile, exist_ok=True)
    port = _ais_free_port()
    start_url = url or ("https://accounts.google.com/AddSession?continue="
                        + urllib.parse.quote(_AIS_ORIGIN, safe="") + "&hl=en")
    cmd = [binary,
           "--user-data-dir=" + profile,
           "--remote-debugging-port=" + str(port),
           "--no-first-run", "--no-default-browser-check",
           "--restore-last-session=false",
           "--window-size=1100,860", start_url]
    popen_kw = {}
    if os.name == "nt":
        try:
            popen_kw["creationflags"] = subprocess.CREATE_NO_WINDOW
        except Exception:
            popen_kw = {}
    log("[aistudio] بازکردنِ مرورگر برایِ ورود با جیمیلِ دیگر…")
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, **popen_kw)
    cdp = None
    try:
        ws = _ais_cdp_page_ws(port)
        cdp = _AisCdp(ws)
        try:
            cdp.call("Network.enable", timeout=10)
        except Exception:
            pass
        try:
            cdp.call("Page.enable", timeout=10)
        except Exception:
            pass
        jar = _ais_cdp_wait_login(cdp, timeout=3600.0, log=log)
        if not jar:
            return []
        log("[aistudio] ورود شناسایی شد — اسکنِ همهٔ جیمیلها…")
        accounts = []
        seen = set()
        base_jar = dict(jar)
        for n in range(10):
            try:
                cdp.call("Page.navigate",
                         {"url": "%s/?authuser=%d" % (_AIS_ORIGIN, n)},
                         timeout=30)
            except Exception:
                break
            time.sleep(6.5)
            cur = _ais_cdp_cookies(cdp)
            if "SAPISID" not in cur:
                if n > 0:
                    break
                continue
            email = None
            for _ in range(6):
                email = _ais_cdp_eval(
                    cdp,
                    "(function(){try{var t=Array.from(document.scripts||[])"
                    ".map(function(s){return s.textContent||''}).join('\\n');"
                    "var m=t.match(/\"oPEP7c\":\"([^\"]+)\"/);"
                    "if(m&&m[1]&&m[1].indexOf('@')>=0)return m[1];"
                    "m=t.match(/[a-zA-Z0-9._%\\-]+@(gmail|googlemail|google)"
                    "\\.com/);return m?m[0]:''}catch(e){return ''}})()")
                if email and "@" in str(email):
                    email = str(email).strip().lower()
                    break
                time.sleep(2.0)
            email = (email or "").strip().lower()
            if email and email in seen:
                break
            if email:
                seen.add(email)
            header = "; ".join("%s=%s" % kv for kv in cur.items())
            accounts.append({
                "label": email or ("حسابِ مرورگر %d" % (n + 1)),
                "authuser": n,
                "cookie": header})
            log("[aistudio] ✔ جیمیلِ %s ثبت شد" % (email or "بی‌نام"))
            if not email and n > 0:
                break
        if not accounts:
            header = "; ".join("%s=%s" % kv for kv in base_jar.items())
            accounts.append({"label": "حسابِ مرورگر",
                              "authuser": 0, "cookie": header})
        return accounts
    finally:
        if cdp is not None:
            try:
                cdp.call("Browser.close", timeout=5)
            except Exception:
                pass
            cdp.close()
        try:
            proc.wait(timeout=5)
        except Exception:
            try:
                proc.terminate()
            except Exception:
                pass
