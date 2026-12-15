"""Browserless chapter reader with 5-tier resilient fetch:
1) Direct (curl_cffi Chrome TLS -> httpx HTTP/2 -> requests)
2) gh-proxy.com / GitHub mirrors
3) jsDelivr (for GitHub URLs) / wsrv.nl (for images)
4) Google Translate (.translate.goog)
5) Proxifly free-proxy-list (parallel pool)
"""

import hashlib
import html as _html
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path as _ChapterPath
from urllib.parse import quote, urljoin, urlsplit as _chapter_split, urlunsplit

_chapter_slots = threading.BoundedSemaphore(3)

_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

_JUNK_URL_RE = re.compile(
    r"(?i)(?:avatar|logo|banner|icon|spinner|loading|placeholder|"
    r"emoji|sticker|badge|discord|patreon|ko-?fi|paypal|donate|"
    r"ads?/|/ads\.|doubleclick|googlesyndication|gravatar|"
    r"default-pp|announcement|profile|/covers?/|/banners?/|"
    r"wp-includes|themes/.*?\.(?:png|jpg|webp|svg)|"
    r"credit|recruit|note-?reader|promo\b)"
)

_PROXIFLY_FEEDS = (
    "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/https/data.json",
    "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/http/data.json",
    "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/socks5/data.json",
)
_PROXY_LOCK = threading.RLock()
_PROXY_CACHE = {"until": 0.0, "cands": [], "working": []}


def _chapter_public(url):
    import ipaddress
    import socket

    try:
        if not isinstance(url, str) or len(url) > 4096 or re.search(r"[\s\\\x00-\x1f]", url):
            return False
        p = _chapter_split(url)
        if p.scheme not in ("http", "https") or not p.hostname or p.username is not None:
            return False
        if p.port not in (None, 80, 443) or "%" in p.netloc:
            return False
        host = p.hostname.lower().rstrip(".")
        if host in ("localhost",) or host.endswith((".local", ".internal", ".localhost")):
            return False

        def _ip_ok(ip_obj):
            if ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_unspecified:
                return False
            if ip_obj.version == 4 and ip_obj in ipaddress.IPv4Network("198.18.0.0/15"):
                return True
            if ip_obj.version == 6 and ip_obj in ipaddress.IPv6Network("2001:2::/48"):
                return True
            return ip_obj.is_global

        try:
            return _ip_ok(ipaddress.ip_address(host))
        except ValueError:
            pass
        addresses = socket.getaddrinfo(p.hostname, p.port or 443, type=socket.SOCK_STREAM)
        return bool(addresses) and all(_ip_ok(ipaddress.ip_address(a[4][0])) for a in addresses)
    except (ValueError, OSError, UnicodeError):
        return False


def _chapter_dynamic(url):
    host = (_chapter_split(url).hostname or "").lower()
    return any(
        host == domain or host.endswith("." + domain)
        for domain in (
            "comix.li",
            "mangafire.to",
            "weebcentral.com",
            "asuracomic.net",
            "asurascans.com",
            "mangapill.com",
        )
    )


class _SimpleResp:
    def __init__(self, status_code, content, headers=None, url=""):
        self.status_code = int(status_code)
        self.content = content or b""
        self.headers = headers or {}
        self.url = url

    @property
    def text(self):
        return self.content.decode("utf-8", "replace")


class _ChapterHTTP:
    """Browserless HTTP session: curl_cffi (Chrome TLS) -> httpx (HTTP/2) -> requests."""

    def __init__(self, impersonate=True):
        self.kind = "requests"
        self.sess = None
        if impersonate:
            try:
                from curl_cffi import requests as c_req
                self.sess = c_req.Session(impersonate="chrome")
                self.kind = "curl_cffi"
                return
            except Exception:
                pass
        try:
            import httpx
            try:
                self.sess = httpx.Client(http2=True, follow_redirects=True, timeout=25.0)
            except Exception:
                self.sess = httpx.Client(follow_redirects=True, timeout=25.0)
            self.kind = "httpx"
            return
        except Exception:
            pass
        import requests
        self.sess = requests.Session()
        self.kind = "requests"

    def get(self, url, headers=None, params=None, timeout=20.0, proxy=None):
        hdrs = {"User-Agent": _BROWSER_UA, "Accept-Language": "en-US,en;q=0.9"}
        if headers:
            hdrs.update(headers)
        if proxy:
            return self._get_via_proxy(url, hdrs, params, timeout, proxy)
        if self.kind == "httpx":
            return self.sess.get(url, headers=hdrs, params=params, timeout=timeout)
        return self.sess.get(url, headers=hdrs, params=params, timeout=timeout, allow_redirects=True)

    @staticmethod
    def _get_via_proxy(url, hdrs, params, timeout, proxy):
        try:
            from curl_cffi import requests as c_req
            with c_req.Session(impersonate="chrome") as ps:
                return ps.get(
                    url,
                    headers=hdrs,
                    params=params,
                    proxies={"http": proxy, "https": proxy},
                    verify=False,
                    timeout=timeout,
                    allow_redirects=True,
                )
        except Exception:
            import requests
            return requests.get(
                url,
                headers=hdrs,
                params=params,
                proxies={"http": proxy, "https": proxy},
                timeout=timeout,
                allow_redirects=True,
            )

    def close(self):
        try:
            self.sess.close()
        except Exception:
            pass


def _is_cf_challenge(status_code, text):
    if status_code in (403, 429, 503):
        low = (text or "")[:6000].lower()
        if any(
            k in low
            for k in (
                "just a moment",
                "cf-browser-verification",
                "challenge-platform",
                "cf_chl_opt",
                "attention required! | cloudflare",
                "turnstile",
                "window.__cf$cv$params",
            )
        ):
            return True
    return False


def _to_gh_proxy(url):
    return "https://gh-proxy.com/" + url


def _to_jsdelivr(url):
    p = _chapter_split(url)
    host = (p.hostname or "").lower()
    if host == "raw.githubusercontent.com":
        parts = [x for x in p.path.split("/") if x]
        if len(parts) >= 4:
            owner, repo, branch = parts[0], parts[1], parts[2]
            rest = "/".join(parts[3:])
            return [
                f"https://cdn.jsdelivr.net/gh/{owner}/{repo}@{branch}/{rest}",
                f"https://gcore.jsdelivr.net/gh/{owner}/{repo}@{branch}/{rest}",
            ]
    elif host in ("github.com", "www.github.com"):
        m = re.match(r"^/([^/]+)/([^/]+)/(?:raw|blob)/([^/]+)/(.+)$", p.path)
        if m:
            owner, repo, branch, rest = m.groups()
            return [
                f"https://cdn.jsdelivr.net/gh/{owner}/{repo}@{branch}/{rest}",
                f"https://gcore.jsdelivr.net/gh/{owner}/{repo}@{branch}/{rest}",
            ]
    return []


def _to_translate_goog(url):
    p = _chapter_split(url)
    host = p.hostname or ""
    if not host or host.endswith(".translate.goog"):
        return ""
    trans_host = host.replace("-", "--").replace(".", "-") + ".translate.goog"
    netloc = f"{trans_host}:{p.port}" if p.port else trans_host
    extra = "_x_tr_sl=en&_x_tr_tl=fa&_x_tr_hl=fa&_x_tr_pto=wapp"
    nq = f"{p.query}&{extra}" if p.query else extra
    return urlunsplit(("https", netloc, p.path or "/", nq, ""))


def _restore_goog_url(url):
    p = _chapter_split(url)
    host = (p.hostname or "").lower()
    if not host.endswith(".translate.goog"):
        return url
    orig = host[: -len(".translate.goog")].replace("--", "\x00").replace("-", ".").replace("\x00", "-")
    qs = "&".join(part for part in p.query.split("&") if part and not part.startswith("_x_tr_"))
    return urlunsplit(("https", orig, p.path, qs, ""))


def _looks_valid_response(resp, expect):
    if not resp or resp.status_code != 200 or not resp.content:
        return False
    ct = (resp.headers.get("Content-Type") or "").lower() if hasattr(resp, "headers") else ""
    head = resp.content[:128]
    if expect == "image":
        if "text/html" in ct or head.lstrip().startswith((b"<", b"{")):
            return False
        return (
            head[:3] == b"\xff\xd8\xff"
            or head[:8] == b"\x89PNG\r\n\x1a\n"
            or (head[:4] == b"RIFF" and head[8:12] == b"WEBP")
            or (len(head) >= 12 and head[4:8] == b"ftyp" and head[8:10] == b"av")
            or ct.startswith("image/")
        )
    if expect == "json":
        if "text/html" in ct or head.lstrip().startswith(b"<"):
            return False
        try:
            json.loads(resp.content.decode("utf-8"))
            return True
        except Exception:
            return False
    # html / any
    if _is_cf_challenge(resp.status_code, resp.content[:6000].decode("utf-8", "ignore")):
        return False
    if b"__CF$cv$params" in head or b"https://www.google.com/search?q=manga" in resp.content[:500]:
        return False
    return True


def _fetch_proxifly_candidates():
    with _PROXY_LOCK:
        now = time.monotonic()
        if now < _PROXY_CACHE["until"] and _PROXY_CACHE["cands"]:
            return list(_PROXY_CACHE["working"]) + list(_PROXY_CACHE["cands"])

        cands = []
        sess = _ChapterHTTP(impersonate=True)
        try:
            for feed in _PROXIFLY_FEEDS:
                urls = [feed, _to_gh_proxy(feed)] + _to_jsdelivr(feed)
                for u in urls:
                    try:
                        r = sess.get(u, timeout=8.0)
                        if r.status_code != 200:
                            continue
                        entries = json.loads(r.text)
                        if not isinstance(entries, list):
                            continue
                        for e in entries[:80]:
                            ip = str(e.get("ip") or "").strip()
                            port = e.get("port")
                            proto = str(e.get("protocol") or "").lower()
                            if not ip or not isinstance(port, int):
                                continue
                            if proto == "socks5":
                                cands.append(f"socks5h://{ip}:{port}")
                            elif proto == "https":
                                cands.append(f"http://{ip}:{port}")
                                cands.append(f"https://{ip}:{port}")
                            else:
                                cands.append(f"http://{ip}:{port}")
                        break
                    except Exception:
                        continue
                if len(cands) >= 60:
                    break
        finally:
            sess.close()

        # Deduplicate while preserving diverse subnets
        uniq = list(dict.fromkeys(cands))
        _PROXY_CACHE["cands"] = uniq
        _PROXY_CACHE["until"] = now + (900.0 if uniq else 60.0)
        return list(_PROXY_CACHE["working"]) + uniq


def _resilient_get(url, headers=None, params=None, timeout=16.0, impersonate=True, expect="any", stopped=None):
    """5-tier resilient GET: Direct -> gh-proxy.com -> jsDelivr/wsrv.nl -> translate.goog -> Proxifly."""
    if params:
        from urllib.parse import urlencode
        sep = "&" if "?" in url else "?"
        url = url + sep + urlencode(params, doseq=True)

    hdrs = dict(headers or {})
    sess = _ChapterHTTP(impersonate=impersonate)
    try:
        # Tier 1: Direct
        try:
            r = sess.get(url, headers=hdrs, timeout=timeout)
            if _looks_valid_response(r, expect):
                return r
        except Exception:
            pass

        # If curl_cffi failed/challenged on API JSON, try plain requests/httpx direct once
        if impersonate and expect == "json":
            s2 = _ChapterHTTP(impersonate=False)
            try:
                r = s2.get(url, headers=hdrs, timeout=min(timeout, 10.0))
                if _looks_valid_response(r, expect):
                    return r
            except Exception:
                pass
            finally:
                s2.close()

        if stopped and stopped():
            raise InterruptedError("دریافت متوقف شد.")

        # Tier 2: gh-proxy.com
        try:
            r = sess.get(_to_gh_proxy(url), headers=hdrs, timeout=min(timeout, 12.0))
            if _looks_valid_response(r, expect):
                return r
        except Exception:
            pass

        # Tier 3: jsDelivr (for GitHub URLs) + wsrv.nl (for images)
        tier3_urls = _to_jsdelivr(url)
        if expect == "image":
            tier3_urls.append("https://wsrv.nl/?url=" + quote(url, safe=""))
        for u3 in tier3_urls:
            try:
                r = sess.get(u3, headers=hdrs, timeout=min(timeout, 12.0))
                if _looks_valid_response(r, expect):
                    return r
            except Exception:
                continue

        if stopped and stopped():
            raise InterruptedError("دریافت متوقف شد.")

        # Tier 4: Google Translate (.translate.goog)
        g_url = _to_translate_goog(url)
        if g_url:
            try:
                r = sess.get(g_url, headers=hdrs, timeout=min(timeout, 12.0))
                if _looks_valid_response(r, expect):
                    return r
            except Exception:
                pass

        # Tier 5: Proxifly free-proxy-list (first try cached working proxies, then parallel probe)
        cands = _fetch_proxifly_candidates()
        if cands:
            working_snapshot = list(_PROXY_CACHE["working"])
            for px in working_snapshot[:3]:
                try:
                    r = sess.get(url, headers=hdrs, timeout=8.0, proxy=px)
                    if _looks_valid_response(r, expect):
                        return r
                except Exception:
                    with _PROXY_LOCK:
                        if px in _PROXY_CACHE["working"]:
                            _PROXY_CACHE["working"].remove(px)

            probe_list = [p for p in cands if p not in working_snapshot][:18]
            if probe_list:
                def _try_px(px):
                    if stopped and stopped():
                        return None
                    try:
                        r = _ChapterHTTP._get_via_proxy(
                            url,
                            {"User-Agent": _BROWSER_UA, "Accept-Language": "en-US,en;q=0.9", **hdrs},
                            None,
                            6.5,
                            px,
                        )
                        if _looks_valid_response(r, expect):
                            return px, r
                    except Exception:
                        pass
                    return None

                with ThreadPoolExecutor(max_workers=6) as pool:
                    for res in pool.map(_try_px, probe_list):
                        if res is not None:
                            px_ok, resp_ok = res
                            with _PROXY_LOCK:
                                if px_ok not in _PROXY_CACHE["working"]:
                                    _PROXY_CACHE["working"].insert(0, px_ok)
                                    _PROXY_CACHE["working"] = _PROXY_CACHE["working"][:6]
                            return resp_ok
    finally:
        sess.close()

    return None


def _clean_urls(urls, base_url):
    out = []
    seen = set()
    for raw in urls:
        if not raw or not isinstance(raw, str):
            continue
        u = _restore_goog_url(raw.strip().replace("\\/", "/"))
        if u.startswith("data:") or u.startswith("blob:") or u.startswith("javascript:"):
            continue
        if u.startswith("//"):
            u = "https:" + u
        elif not u.startswith(("http://", "https://")):
            u = urljoin(base_url, u)
        if not _chapter_public(u):
            continue
        if _JUNK_URL_RE.search(u):
            continue
        key = u.split("#")[0]
        if key in seen:
            continue
        seen.add(key)
        out.append(u)
    return out


_MF_T1 = None
_MF_STAGES = None


def _mf_vrf_sign(path_and_query: str) -> str:
    global _MF_STAGES
    import base64 as _b64
    if _MF_STAGES is None:
        _MF_STAGES = (
            (
                _b64.b64decode("yINlmUNho8VYJT+ibTIP+9ESiULpVEtMOoD6U6lRE0R/xwXo/Xp9NrUgC4cw/Lmo33vUyjUE40kUoEWIr/fxfNNcq2s79ShQ5NhNrFnJ4hXPwOu/SuXzIbuTQKGFvfm08E9jvCfqAtoDqvQq3dVWPQFmJjgvkISBeXY3BgANR+yVnjGbcxZ47d6kLNfZPIayTq3/YGySb1KuVZodWp/WGNAO5pfMcpaK53Hhs0allBszaMaxuouOwdxbwgxIw6YunSsXjI05Yi0j9j4eHKfSXR8Ifo/Od+8iamRfCXTyvm7NGRGYdcQ0ywcK/u6RXhrbcCm4t2eCtrDgQVecJGkQ+A=="),
                _b64.b64decode("0Ec58JOY3uBzJK9m3zqIOpdlF7UFiax9DmA="),
                0x5A,
            ),
            (
                _b64.b64decode("IUFltCxD3Oc2cwCgkJffthaOg9cgPUb0LgW6H/VtfcF0kc5F25t+aWj6JH9VOhOaY0rAFdUxlDnl5BLNvwEJvQtP5qcw7vdb/K+chnbwnspSHT8mz5lqwz41TezG0hkO06FTjJZhsyNuFLDpD2ZZxQj/QIRcF90zpmQ7Byu483WsQqUE0C342HL+JXngRB6fRzxRyVTaKu83h7UYTJ0QMt6ixFh6S3F8gqkKwrGTL3jHNBsD45UnifK8+RGtishQV2K3rujLKEkiZxpr2dYcudFW4oFsDKhad3CLBvuyTqsCo4B7mL5IKQ1vXo/MOOvq1I1d8ar9X6Ttu5KF4fZgiA=="),
                _b64.b64decode("AAdjb1iPY8CiDmq9H34tKTBF8a3oDQ=="),
                0x35,
            ),
            (
                _b64.b64decode("NQHlu1/wVO5EmkwQymF810qqY2xG1k2obcas4Z9mCsPEIFl9pRIjFxbJ7ybMHbBckT5Ton85E0FOeHezbh/mjlEYpmpnlXOS8dgrqeq2KfxImTh1YK9y0PeMNhzA1OQzSY9brYOJq/l2QnE/hwOeZIhPixVSKIUlDb5vLcH6RWKxkIEMuP0bDwIqQ71AJJaEaMJL7A6YtyIwoRT+L5v4aZzodN/0+3nOGsfblFjgxSfPzVDjNFeNl5P26+kEC/8AHgdrpAbt3hHz3HrRN1Y6e+JHgF7ncFWnoF0y3THL1S71WgWGCa6KtSzTCCG58n68nTyj2T3Sshk7utqCtMi/ZQ=="),
                _b64.b64decode("DELOJgPsVaCcblDtTGMdHzM="),
                0xBA,
            ),
        )
    data = path_and_query.encode("utf-8")
    for table, key, iv in _MF_STAGES:
        out = bytearray(len(data))
        prev = iv
        kl = len(key)
        for i, b in enumerate(data):
            prev = table[(b ^ key[i % kl] ^ prev) & 0xFF]
            out[i] = prev
        data = bytes(out)
    return _b64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _mf_signed_url(path: str, params=None) -> str:
    from urllib.parse import urlencode
    params = list(params or [])
    sorted_p = sorted(params, key=lambda x: x[0])
    idx_map = {}
    parts = []
    for k, v in sorted_p:
        if k.endswith("[]"):
            n = idx_map.get(k, 0)
            idx_map[k] = n + 1
            nk = f"{k[:-2]}[{n}]"
        else:
            nk = k
        parts.append(f"{nk}={v}")
    sign_str = path.removeprefix("/api") + ("?" + "&".join(parts) if parts else "")
    vrf = _mf_vrf_sign(sign_str)
    q = urlencode(sorted_p + [("vrf", vrf)])
    return f"https://mangafire.to{path}?{q}"


def _extract_mangafire(url, stopped=None):
    host = (_chapter_split(url).hostname or "").lower()
    if "mangafire.to" not in host:
        return None
    m_cid = re.search(r"[?&]cid=(\d+)", url)
    if not m_cid:
        m_cid = re.search(r"/(\d+)-chapter-", url)
    cid = m_cid[1] if m_cid else ""
    if not cid:
        # Resolve hid + lang + chapter number from /read/<hid>-<slug>/<lang>/chapter-<num>
        m_rd = re.search(r"/read/([a-zA-Z0-9]+)(?:-[^/]+)?/([^/]+)/chapter-([0-9]+(?:\.[0-9]+)?)", url)
        if m_rd:
            hid, lang, num = m_rd.groups()
            cu = _mf_signed_url(
                f"/api/titles/{hid}/chapters",
                [("language", lang), ("sort", "number"), ("order", "desc"), ("page", "1"), ("limit", "200")],
            )
            rc = _resilient_get(cu, headers={"Accept": "application/json", "Referer": "https://mangafire.to/"}, timeout=16.0, impersonate=True, expect="json", stopped=stopped)
            if rc:
                for it in json.loads(rc.text).get("items") or []:
                    if str(it.get("number")) == num or str(float(it.get("number") or -1)) == str(float(num)):
                        cid = str(it.get("id") or "")
                        break
    if not cid:
        return None
    pu = _mf_signed_url(f"/api/chapters/{cid}")
    r = _resilient_get(
        pu,
        headers={"Accept": "application/json", "Referer": "https://mangafire.to/"},
        timeout=16.0,
        impersonate=True,
        expect="json",
        stopped=stopped,
    )
    if not r:
        return None
    pages = json.loads(r.text).get("data", {}).get("pages") or []
    urls = _clean_urls([p.get("url") for p in pages if isinstance(p, dict)], "https://mangafire.to/")
    return (urls, {"Referer": "https://mangafire.to/"}) if urls else None


def _extract_mangadex(url, stopped=None):
    m = re.fullmatch(
        r"https?://(?:www\.)?mangadex\.org/chapter/([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})(?:/\d+)?/?(?:\?[^\s]*)?",
        url,
        re.I,
    )
    if not m:
        return None
    cid = m[1]
    r = _resilient_get(
        f"https://api.mangadex.org/at-home/server/{cid}",
        headers={"User-Agent": "MangaTranslator/1.0", "Accept": "application/json"},
        timeout=16.0,
        impersonate=False,
        expect="json",
        stopped=stopped,
    )
    if not r:
        raise ValueError("سایت MangaDex پاسخ نداد.")
    data = json.loads(r.text)
    origin = (data.get("baseUrl") or "").rstrip("/")
    ch = data.get("chapter") or {}
    hsh = ch.get("hash") or ""
    pages = ch.get("data") or ch.get("dataSaver") or []
    folder = "data" if ch.get("data") else "data-saver"
    if not origin or not hsh or not pages:
        raise ValueError("صفحات این فصل در MangaDex پیدا نشد.")
    return [f"{origin}/{folder}/{hsh}/{p}" for p in pages], {"Referer": "https://mangadex.org/"}


def _extract_weebcentral(url, stopped=None):
    from bs4 import BeautifulSoup

    m = re.search(r"https?://(?:www\.)?weebcentral\.com/chapters/([A-Za-z0-9]+)", url, re.I)
    if not m:
        return None
    cid = m[1]
    r = _resilient_get(
        f"https://weebcentral.com/chapters/{cid}/images",
        params={"is_prev": "False", "current_page": "1", "reading_style": "long_strip"},
        headers={"Referer": url, "HX-Request": "true"},
        timeout=20.0,
        impersonate=True,
        expect="html",
        stopped=stopped,
    )
    if not r:
        return None
    soup = BeautifulSoup(r.text, "html.parser")
    urls = [(im.get("data-src") or im.get("src") or "").strip() for im in soup.select("img")]
    cleaned = _clean_urls(urls, url)
    return (cleaned, {"Referer": "https://weebcentral.com/"}) if cleaned else None


def _extract_mangapill(url, stopped=None):
    from bs4 import BeautifulSoup

    if "mangapill.com" not in (_chapter_split(url).hostname or "").lower():
        return None
    r = _resilient_get(url, headers={"Referer": "https://mangapill.com/"}, timeout=20.0, impersonate=True, expect="html", stopped=stopped)
    if not r:
        return None
    soup = BeautifulSoup(r.text, "html.parser")
    imgs = soup.select("img.js-page") or soup.select("img[data-src]")
    urls = [(im.get("data-src") or im.get("src") or "").strip() for im in imgs]
    cleaned = _clean_urls(urls, url)
    return (cleaned, {"Referer": "https://mangapill.com/"}) if cleaned else None


def _extract_asura(url, stopped=None):
    host = (_chapter_split(url).hostname or "").lower()
    if "asura" not in host:
        return None
    target = re.sub(r"^https?://asuracomic\.net/", "https://asurascans.com/", url, flags=re.I)
    r = _resilient_get(target, headers={"Referer": "https://asurascans.com/"}, timeout=20.0, impersonate=True, expect="html", stopped=stopped)
    if not r and target != url:
        r = _resilient_get(url, headers={"Referer": f"https://{host}/"}, timeout=20.0, impersonate=True, expect="html", stopped=stopped)
    if not r:
        return None
    txt = _html.unescape(r.text)
    urls = re.findall(
        r"https://cdn\.asurascans\.com/asura-images/chapters/[^\s\"'<>\\]+\.(?:webp|jpe?g|png|avif)",
        txt,
        re.I,
    )
    if not urls:
        urls = re.findall(
            r"https://gg\.asuracomic\.net/storage/media/\d+/conversions/[^\s\"'<>\\]+",
            txt,
            re.I,
        )
    cleaned = _clean_urls(urls, target)
    return (cleaned, {"Referer": "https://asurascans.com/"}) if cleaned else None


def _extract_mangaplus_api(url, stopped=None):
    m = re.search(r"mangaplus\.shueisha\.co\.jp/viewer/(\d+)", url, re.I)
    if not m:
        return None
    cid = m[1]
    for quality in ("super_high", "high", "low"):
        r = _resilient_get(
            "https://jumpg-webapi.tokyo-cdn.com/api/manga_viewer_v3",
            params={"chapter_id": cid, "split": "yes", "img_quality": quality, "clang": "English", "format": "json"},
            headers={"Referer": "https://mangaplus.shueisha.co.jp/"},
            timeout=20.0,
            impersonate=False,
            expect="json",
            stopped=stopped,
        )
        if not r:
            continue
        try:
            data = json.loads(r.text)
        except Exception:
            continue
        pages = []
        stack = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                iu = node.get("imageUrl")
                if isinstance(iu, str) and iu.startswith("http"):
                    pages.append((iu, node.get("encryptionKey") or ""))
                else:
                    stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(reversed(node))
        if pages:
            return pages, {"Referer": "https://mangaplus.shueisha.co.jp/"}
    return None


def _extract_from_html(url, stopped=None):
    parsed = _chapter_split(url)
    referer = f"{parsed.scheme}://{parsed.netloc}/"
    r = _resilient_get(url, headers={"Referer": referer}, timeout=20.0, impersonate=True, expect="html", stopped=stopped)
    if not r:
        raise ValueError(
            "سایت با تمام روش‌ها (مستقیم، آینه، گوگل ترنسلیت و پروکسی) در دسترس نبود یا محافظت Cloudflare دارد. "
            "فصل را در مرورگر داخلی اپ باز کنید."
        )

    raw_html = r.text
    unescaped = _html.unescape(raw_html)
    candidates = []

    ts_m = re.search(r"ts_reader\.run\(\s*(\{.*?\})\s*\)\s*;?", unescaped, re.S)
    if ts_m:
        try:
            obj = json.loads(ts_m[1])
            for src in obj.get("sources") or []:
                for im in src.get("images") or []:
                    if isinstance(im, str):
                        candidates.append(im)
        except Exception:
            pass

    if not candidates:
        preload_m = re.search(r"chapter_preloaded_images\s*=\s*(\[[^\]]+\])", unescaped, re.S)
        if preload_m:
            try:
                arr = json.loads(preload_m[1])
                candidates.extend(x for x in arr if isinstance(x, str))
            except Exception:
                pass

    if not candidates:
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(raw_html, "html.parser")
            selectors = (
                ".reading-content img",
                "#readerarea img",
                ".chapter-content img",
                ".chapter-pages img",
                "#chapter-reader img",
                ".reader-area img",
                ".page-break img",
                ".container-chapter-reader img",
                "img.wp-manga-chapter-img",
                "img.chapter-img",
                "img[data-src]",
                "main img",
                "article img",
            )
            for sel in selectors:
                imgs = soup.select(sel)
                if not imgs:
                    continue
                found = []
                for im in imgs:
                    if im.find_parent(["nav", "header", "footer", "aside"]):
                        continue
                    for attr in ("data-src", "data-lazy-src", "data-original", "data-full-url", "data-cfsrc", "src"):
                        val = (im.get(attr) or "").strip()
                        if val and not val.startswith("data:"):
                            found.append(val)
                            break
                cleaned = _clean_urls(found, url)
                if len(cleaned) >= 2 or (cleaned and sel in selectors[:8]):
                    candidates = cleaned
                    break
        except Exception:
            pass

    if not candidates and "wp-manga" in raw_html.lower() and "style=list" not in url:
        sep = "&" if "?" in url else "?"
        r2 = _resilient_get(url + sep + "style=list", headers={"Referer": url}, timeout=20.0, impersonate=True, expect="html", stopped=stopped)
        if r2:
            imgs = re.findall(r'class=["\'][^"\']*wp-manga-chapter-img[^"\']*["\'][^>]+(?:data-src|src)=["\']([^"\']+)["\']', r2.text, re.I)
            if imgs:
                candidates = imgs

    if not candidates:
        qwik_m = re.search(r'<script[^>]+type=["\']qwik/json["\'][^>]*>(.*?)</script>', raw_html, re.S | re.I)
        if qwik_m:
            q_urls = re.findall(r'https?://[^\s"\'<>\\]+\.(?:jpe?g|png|webp|avif)(?:\?[^\s"\'<>\\]*)?', qwik_m[1], re.I)
            candidates.extend(u for u in q_urls if "/_f/" in u or "/chapter" in u.lower() or "img" in u.lower())

    if not candidates:
        for m in re.finditer(r'https?://[^\s"\'<>\\]+\.(?:jpe?g|png|webp|avif)(?:\?[^\s"\'<>\\]*)?', unescaped, re.I):
            u = m.group(0).replace("\\/", "/")
            low = u.lower()
            if any(k in low for k in ("/chapter", "/chapters/", "/comic/", "/manga/", "/pages/", "/wp-manga/", "/data/", "/media/", "/_f/")):
                candidates.append(u)

    if not candidates:
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(raw_html, "html.parser")
            for im in soup.select("img"):
                val = (im.get("data-src") or im.get("data-lazy-src") or im.get("data-original") or im.get("src") or "").strip()
                if val:
                    candidates.append(val)
        except Exception:
            pass

    cleaned = _clean_urls(candidates, url)
    return cleaned, {"Referer": referer}


def _decrypt_mp_aes(content: bytes, key_text: str) -> bytes:
    key = key_text.encode("utf-8")[:32]
    key = key + b"\x00" * (32 - len(key))
    iv = b"\x00" * 16
    try:
        from Crypto.Cipher import AES
        dec = AES.new(key, AES.MODE_CBC, iv).decrypt(content)
    except Exception:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        c = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        dec = c.update(content) + c.finalize()
    if dec and 1 <= dec[-1] <= 16 and dec[-dec[-1]:] == bytes([dec[-1]]) * dec[-1]:
        dec = dec[:-dec[-1]]
    return dec


def _chapter_read(url, directory, stopped=None):
    if not _chapter_public(url):
        raise ValueError("فقط نشانی عمومی HTTP یا HTTPS پذیرفته می‌شود.")

    directory = _ChapterPath(directory)
    directory.mkdir(parents=True, exist_ok=True)

    with _chapter_slots:
        if stopped and stopped():
            raise InterruptedError("دریافت فصل متوقف شد.")

        pages_with_keys = None
        extra_headers = {}

        md = _extract_mangadex(url, stopped=stopped)
        if md:
            urls, extra_headers = md
            pages_with_keys = [(u, "") for u in urls]

        if pages_with_keys is None:
            mp = _extract_mangaplus_api(url, stopped=stopped)
            if mp:
                pages_with_keys, extra_headers = mp

        if pages_with_keys is None:
            for extractor in (_extract_mangafire, _extract_weebcentral, _extract_mangapill, _extract_asura):
                res = extractor(url, stopped=stopped)
                if res and res[0]:
                    urls, extra_headers = res
                    pages_with_keys = [(u, "") for u in urls]
                    break

        if pages_with_keys is None:
            urls, extra_headers = _extract_from_html(url, stopped=stopped)
            if urls:
                pages_with_keys = [(u, "") for u in urls]

        if not pages_with_keys:
            raise ValueError(
                "صفحهٔ قابل دریافت بدون مرورگر پیدا نشد. فصل را در مرورگر داخلی اپ باز کنید و استخراج را بزنید."
            )

        if len(pages_with_keys) > 600:
            raise ValueError("فصل بیش از ۶۰۰ صفحه دارد.")

        from PIL import Image

        lock = threading.Lock()
        tlocal = threading.local()
        tlocal_list = []
        total_bytes = 0

        def _worker_sess():
            ws = getattr(tlocal, "sess", None)
            if ws is None:
                ws = _ChapterHTTP(impersonate=True)
                tlocal.sess = ws
                with lock:
                    tlocal_list.append(ws)
            return ws

        def fetch_one(item):
            nonlocal total_bytes
            idx, (img_url, enc_key) = item
            if stopped and stopped():
                raise InterruptedError("دریافت فصل متوقف شد.")
            ws = _worker_sess()
            raw = None
            img_hdrs = {
                **extra_headers,
                "Accept": "image/avif,image/webp,image/png,image/jpeg,*/*;q=0.8",
            }
            # Fast Tier 1 attempt on worker session
            try:
                resp = ws.get(img_url, headers=img_hdrs, timeout=16.0)
                if _looks_valid_response(resp, "any" if enc_key else "image"):
                    raw = resp.content
            except Exception:
                pass

            # Full 5-tier fallback if direct failed
            if raw is None:
                r_fb = _resilient_get(
                    img_url,
                    headers=img_hdrs,
                    timeout=14.0,
                    impersonate=True,
                    expect="any" if enc_key else "image",
                    stopped=stopped,
                )
                if r_fb is not None:
                    raw = r_fb.content

            if not raw or len(raw) > 25 * 1024**2:
                return None
            if enc_key:
                try:
                    raw = _decrypt_mp_aes(raw, enc_key)
                except Exception:
                    return None
            try:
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
                        return None
                    im.verify()
            except Exception:
                return None

            with lock:
                total_bytes += len(raw)
                if total_bytes > 400 * 1024**2:
                    raise ValueError("حجم این فصل بیش از ۴۰۰ مگابایت است.")

            name = f"{idx:04d}_{hashlib.sha256(img_url.encode()).hexdigest()[:12]}.{ext}"
            path = directory / name
            path.write_bytes(raw)
            return idx, path

        saved = []
        try:
            with ThreadPoolExecutor(max_workers=4) as pool:
                for result in pool.map(fetch_one, enumerate(pages_with_keys, 1)):
                    if result is not None:
                        saved.append(result)
        finally:
            for ws in tlocal_list:
                ws.close()

        saved.sort(key=lambda x: x[0])
        if not saved:
            raise ValueError(
                "تصاویر فصل با تمام روش‌ها دانلود نشدند — از مرورگر داخلی اپ استفاده کنید."
            )
        return [p for _, p in saved]
