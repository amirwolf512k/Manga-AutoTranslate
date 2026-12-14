"""Public chapter reader. Each run has an empty, temporary browser context."""

import os
import re
import time
import threading
import tempfile
from pathlib import Path as _ChapterPath
from urllib.parse import urlsplit as _chapter_split

_chapter_install_lock = threading.Lock()
_chapter_slots = threading.BoundedSemaphore(2)


def _chapter_public(url):
    import ipaddress
    import socket

    try:
        if len(url) > 4096 or re.search(r"[\s\\\x00-\x1f]", url):
            return False
        p = _chapter_split(url)
        if (
            p.scheme not in ("http", "https")
            or not p.hostname
            or p.username is not None
        ):
            return False
        if p.port not in (None, 80, 443) or "%" in p.netloc:
            return False
        addresses = socket.getaddrinfo(
            p.hostname, p.port or 443, type=socket.SOCK_STREAM
        )
        return bool(addresses) and all(
            ipaddress.ip_address(a[4][0]).is_global
            and not ipaddress.ip_address(a[4][0]).is_multicast
            for a in addresses
        )
    except (ValueError, OSError, UnicodeError):
        return False


def _chapter_dynamic(url):
    host = (_chapter_split(url).hostname or "").lower()
    return any(
        host == domain or host.endswith("." + domain)
        for domain in ("comix.li", "mangafire.to")
    )


def _chapter_browser(pw):
    import shutil
    import subprocess
    import sys

    exe = (
        os.environ.get("MANGA_CHROMIUM")
        or shutil.which("chromium")
        or shutil.which("google-chrome")
        or shutil.which("chromium-browser")
    )

    def launch():
        return pw.chromium.launch(
            executable_path=exe,
            headless=True,
            args=["--disable-dev-shm-usage"],
            timeout=25000,
        )

    try:
        return launch()
    except Exception as exc:
        if exe or "Executable doesn" not in str(exc):
            raise RuntimeError("اجرای Chromium روی سرور ممکن نشد.") from exc
        if not os.getenv("SPACE_ID"):
            raise RuntimeError(
                "برای فصل‌های پویا دستور python -m playwright install chromium را اجرا کنید."
            ) from exc
    with _chapter_install_lock:
        try:
            return launch()
        except Exception:
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "playwright",
                    "install",
                    "--only-shell",
                    "chromium",
                ],
                check=True,
                timeout=160,
            )
        return launch()


_CHAPTER_SCAN = r"""() => {
 const cards = [...document.querySelectorAll('.rpage-page,.reader-page')];
 const reader = '.rpage-page,.reader-page,#readerarea,.reading-content,.chapter-content,.chapter-pages,#chapter-reader,.reader-area,.webtoon,.page-break,.chapter-img,.reader-container,[data-page]';
 const items = [...document.images].filter(el=>!el.closest('nav,header,footer,aside,.ad,.ads,.avatar,.recommendations'));
 const main = items.filter(el=>el.closest(reader) || /^page\s*\d+/i.test(el.alt));
 const urls = [];
 for(const el of main.length ? main : items){
   if (!main.length && (el.naturalWidth < 260 || el.naturalHeight < 180)) continue;
   if (/avatar|logo|banner|cover|icon|spinner|loading|placeholder/i.test(el.className+' '+el.alt)) continue;
   const src = el.currentSrc || el.src;
   if (!/^https?:/.test(src) || (el.naturalWidth && el.naturalWidth < 80)) continue;
   const num = Number(el.closest('[data-page]')?.dataset.page || el.alt.match(/^page\s*(\d+)/i)?.[1]);
   urls.push([src,num||0]);
 }
 return {urls, count:cards.length, expected:Math.max(cards.length,
     document.querySelectorAll('[aria-label^="Go to page "],.reader-swiper .swiper-slide:not(:last-child)').length),
     height:document.documentElement.scrollHeight, bottom:scrollY+innerHeight};
}"""


def _chapter_capture(page, url, directory, stopped):
    """Match only displayed page images to completed browser responses in reading order."""
    import hashlib
    from io import BytesIO
    from PIL import Image

    responses, indexes, saved = {}, {}, {}
    total_bytes = 0
    end = time.monotonic() + 145

    def guard():
        if stopped and stopped():
            raise InterruptedError("دریافت فصل متوقف شد.")
        if time.monotonic() > end:
            raise TimeoutError("زمان دریافت فصل تمام شد.")

    def finished(req):
        if req.resource_type == "image":
            res = req.response()
            if res and res.ok:
                responses[req.url] = res

    page.on("requestfinished", finished)
    result = page.goto(url, wait_until="domcontentloaded", timeout=30000)
    if not result or not result.ok:
        raise ValueError(
            "سایت اجازهٔ دریافت این فصل را به سرور نداد. در فهرست فصل‌ها «دریافت با دستگاه» را بزنید."
        )
    try:
        page.wait_for_selector(
            'img[alt^="Page "],.reading-content img,#readerarea img,main img,article img',
            state="attached",
            timeout=6500,
        )
    except Exception:
        pass
    if _chapter_dynamic(url):
        page.wait_for_timeout(450)
    expected = 0

    def collect():
        nonlocal expected, total_bytes
        guard()
        state = page.evaluate(_CHAPTER_SCAN)
        expected = max(expected, state["expected"])
        if expected > 600:
            raise ValueError("فصل بیش از ۶۰۰ صفحه دارد.")
        for src, number in state["urls"]:
            if src not in indexes:
                indexes[src] = number or len(indexes) + 1
        if len(indexes) > 600:
            raise ValueError("تعداد تصاویر بیش از حد مجاز است.")
        for src, number in indexes.items():
            if src in saved or src not in responses:
                continue
            response = responses.pop(src)
            try:
                raw = response.body()
                if not raw or len(raw) > 25 * 1024**2:
                    continue
                with Image.open(BytesIO(raw)) as im:
                    ext = {
                        "JPEG": "jpg",
                        "PNG": "png",
                        "WEBP": "webp",
                        "AVIF": "avif",
                    }.get(im.format)
                    if (
                        not ext
                        or min(im.size) < 80
                        or max(im.size) < 200
                        or im.width * im.height > 65000000
                    ):
                        continue
                    im.verify()
            except Exception:
                continue
            total_bytes += len(raw)
            if total_bytes > 400 * 1024**2:
                raise ValueError("حجم این فصل بیش از ۴۰۰ مگابایت است.")
            path = directory / (hashlib.sha256(src.encode()).hexdigest() + "." + ext)
            path.write_bytes(raw)
            saved[src] = path
        return state

    state = collect()
    if state["count"]:
        # Strip readers mount only a few images and discard offscreen nodes.
        cards = page.locator(".rpage-page,.reader-page")
        for k in range(0, state["count"], 3):
            guard()
            cards.nth(min(k + 1, state["count"] - 1)).evaluate(
                "el=>el.scrollIntoView({block:'center',behavior:'instant'})",
                timeout=3500,
            )
            page.wait_for_timeout(155)
            collect()
    else:
        stable = 0
        for _ in range(320):
            guard()
            page.evaluate("window.scrollBy(0,innerHeight*.88)")
            page.wait_for_timeout(210 if stable else 125)
            state = collect()
            stable = stable + 1 if state["bottom"] >= state["height"] - 4 else 0
            if stable >= 5:
                break
        else:
            raise ValueError("انتهای فصل پیدا نشد.")
    for _ in range(36):
        collect()
        if saved and len(saved) == len(indexes) and len(saved) >= expected:
            break
        page.wait_for_timeout(250)
    if not saved:
        raise ValueError(
            "صفحهٔ قابل دریافت پیدا نشد. فصل را در مرورگر خود باز کنید و استخراج را بزنید."
        )
    needed = max(expected, len(indexes))
    if len(saved) < needed:
        raise ValueError(
            f"فقط {len(saved)} از {needed} تصویر رسید. فایل ناقص ذخیره نشد."
        )
    return [saved[src] for src in sorted(saved, key=indexes.get)]


def _chapter_read(url, directory, stopped=None):
    if not _chapter_public(url):
        raise ValueError("فقط نشانی عمومی HTTP یا HTTPS پذیرفته می‌شود.")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "برای فصل پویا از نسخهٔ سرور یا مرورگر داخلی استفاده کنید."
        ) from exc
    with _chapter_slots, sync_playwright() as pw:
        browser = _chapter_browser(pw)
        try:
            context = browser.new_context(
                viewport={"width": 1024, "height": 1700},
                service_workers="block",
                accept_downloads=False,
            )
            page = context.new_page()
            allowed = {}

            def route_request(route):
                req = route.request
                if req.resource_type in (
                    "media",
                    "websocket",
                    "eventsource",
                ) or req.method not in ("GET", "HEAD", "POST", "OPTIONS"):
                    return route.abort()
                try:
                    if req.frame != page.main_frame:
                        return route.abort()
                    parsed = _chapter_split(req.url)
                    key = (parsed.scheme, parsed.netloc)
                    if key not in allowed:
                        allowed[key] = len(allowed) < 100 and _chapter_public(req.url)
                    if allowed[key]:
                        return route.continue_()
                except Exception:
                    pass
                return route.abort()

            context.route("**/*", route_request)
            context.route_web_socket("**/*", lambda ws: ws.close())
            page.on("popup", lambda p: p.close())
            return _chapter_capture(page, url, directory, stopped)
        finally:
            browser.close()


def _chapter_zip(value, output_dir, progress=None):
    import zipfile

    links = list(
        dict.fromkeys(x.strip() for x in str(value or "").splitlines() if x.strip())
    )
    if not 1 <= len(links) <= 30:
        raise ValueError("برای هر بسته ۱ تا ۳۰ لینک فصل، هر کدام در یک خط، وارد کنید.")
    out = _ChapterPath(output_dir) / "chapters.zip"
    count = total = 0
    try:
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as z:
            for i, link in enumerate(links, 1):
                if progress:
                    progress(
                        (i - 1) / len(links), desc=f"دریافت فصل {i} از {len(links)}"
                    )
                with tempfile.TemporaryDirectory(dir=output_dir) as d:
                    paths = _chapter_read(link, _ChapterPath(d))
                    for j, path in enumerate(paths, 1):
                        total += path.stat().st_size
                        if total > 800 * 1024**2:
                            raise ValueError(
                                "حجم بسته بیش از ۸۰۰ مگابایت است. تعداد فصل‌ها را کم کنید."
                            )
                        z.write(path, f"{i:03d}/{j:04d}{path.suffix}")
                        count += 1
        return str(out), count
    except Exception:
        out.unlink(missing_ok=True)
        raise
