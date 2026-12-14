# -*- coding: utf-8 -*-
"""retouch_core — قابلیتِ «مداد» در نمایشگر.

کاربر روی صفحهٔ خروجی، ناحیهٔ ترجمه‌نشده را برمی‌کشد؛ همان ناحیه
بریده می‌شود، به استخراج (OCR) داده می‌شود، پاکسازی (inpaint) می‌شود،
با مدلِ منتخب در «یک درخواستِ» پایدارِ سشن ترجمه می‌شود (استریم) و
ترجمه در همان جایگاه روی صفحه رندر و ذخیره می‌شود؛ نمایشگر هم
خودش تصویر تازه را می‌گیرد.

پلتفرم‌ها:
  web    — در پروسهٔ اپِ گرادیو (manga_app.py)؛ رویدادها از طریق فایلِ
            rt_events.jsonl در پوشهٔ live.
  android — در پروسهٔ Chaquopy (bridge.py)؛ رویدادها با /rt/api?op=events.
"""
import json
import os
import re
import threading
import time

EV_NAME = "rt_events.jsonl"
EV_MAX = 400_000

_LOCK = threading.RLock()
_BY_TOKEN = {}
_GC_AT = 0.0

_PERSIAN_RE = re.compile(r'[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]')
_TOKEN_RE = re.compile(r'^[A-Za-z0-9_-]{6,32}$')


def _looks_farsi(t: str) -> bool:
    t = str(t or "").strip()
    if not t:
        return False
    n = max(1, len(t))
    f = len(_PERSIAN_RE.findall(t))
    return f >= max(3, int(n * 0.5))


def _cv2():
    import cv2
    return cv2


def _np():
    import numpy as np
    return np


def _manga():
    import manga
    return manga


def _gc_sessions():
    global _GC_AT
    now = time.time()
    if now - _GC_AT < 60:
        return
    _GC_AT = now
    dead = []
    with _LOCK:
        for tok, s in _BY_TOKEN.items():
            if s.closed or (now - s.last_busy) > 900:
                dead.append(tok)
        for tok in dead:
            s = _BY_TOKEN.pop(tok)
            try:
                s.close()
            except Exception:
                pass


def _token_of(params: dict) -> str:
    tok = str((params or {}).get("token") or "")
    if not _TOKEN_RE.match(tok):
        return ""
    return tok


def _get(token: str):
    _gc_sessions()
    with _LOCK:
        return _BY_TOKEN.get(token)


def _fsj(v, d=0.0):
    try:
        return float(v)
    except Exception:
        return d


def _fint(v, d=0):
    try:
        return int(v)
    except Exception:
        return d


# ---------------------------------------------------------------------------
# محدودسازی ناحیه روی تصویرِ زندهٔ نمایشگر (وب: برش‌های ۲۰۰۰ پیکسلی)
# ---------------------------------------------------------------------------
def _rect_from_fractions_web(page_img, live_img, k, fx, fy, fw, fh):
    lh, lw = live_img.shape[:2]
    k = max(0, int(k or 0))
    base = k * 2000
    slice_h = min(2000, lh - base)
    if slice_h <= 8:
        slice_h = max(8, lh - base)
    x1 = _fsj(fx) * lw
    x2 = (_fsj(fx) + _fsj(fw)) * lw
    y1 = base + _fsj(fy) * slice_h
    y2 = base + (_fsj(fy) + _fsj(fh)) * slice_h
    scale = float(page_img.shape[1]) / float(lw)
    rx1 = int(max(0, round(x1 * scale)))
    rx2 = int(round(x2 * scale))
    ry1 = int(max(0, round(y1 * scale)))
    ry2 = int(round(y2 * scale))
    ph, pw = page_img.shape[:2]
    rx1 = max(0, min(pw - 2, rx1))
    rx2 = max(rx1 + 8, min(pw, rx2))
    ry1 = max(0, min(ph - 2, ry1))
    ry2 = max(ry1 + 8, min(ph, ry2))
    return (rx1, ry1, rx2, ry2), scale


class _Session:
    def __init__(self, token, ctx, cfg):
        self.token = token
        self.ctx = dict(ctx or {})
        self.cfg = dict(cfg or {})
        self.created = time.time()
        self.last_busy = time.time()
        self.closed = False
        self.ev_seq = 0
        self.phase = "idle"
        self.last_error = ""
        self.regions = {}
        self.queue = []
        self.qcond = threading.Condition(threading.Lock())
        self.models = list(self.cfg.get("models") or [])
        self.hist = []
        self.eng_key = None
        self.eng = None
        self.ev_dir = self._ev_dir()
        try:
            os.makedirs(self.ev_dir, exist_ok=True)
        except Exception:
            pass
        threading.Thread(target=self._worker, daemon=True,
                         name="mt-retouch-" + token[:8]).start()

    # -- مسیرها ------------------------------------------------------------
    def _live_dir(self):
        c = self.ctx
        if c.get("live_dir"):
            return str(c["live_dir"])
        j = c.get("job") or {}
        ld = j.get("live") or ""
        if ld and os.path.isdir(ld):
            return str(ld)
        return ""

    def _ev_dir(self):
        d = self._live_dir()
        if d:
            return d
        c = self.ctx
        out_v = c.get("out_v") or ""
        if out_v:
            base = os.path.dirname(os.path.abspath(out_v))
            if os.path.isdir(base):
                return base
        j = c.get("job") or {}
        for k in ("out", "out_file_path"):
            p = j.get(k) or ""
            if p and os.path.isdir(os.path.dirname(os.path.abspath(p))):
                return os.path.dirname(os.path.abspath(p))
        try:
            return os.getcwd()
        except Exception:
            return "/tmp"

    def _live_page(self, page_i):
        d = self._live_dir()
        if not d:
            return ""
        p = os.path.join(d, "live_%04d.jpg" % (page_i + 1))
        return p if os.path.isfile(p) else ""

    def _out_page_web(self, page_i):
        c = self.ctx
        out_v = c.get("out_v") or ""
        if not out_v:
            return ""
        try:
            m = _manga()
            cache = m.MangaTranslator._cache_dir_for(out_v)
        except Exception:
            return ""
        if not os.path.isdir(cache):
            return ""
        best = ""
        best_mt = -1.0
        prefix = "%04d_" % (page_i + 1)
        try:
            for name in sorted(os.listdir(cache)):
                if not name.startswith("out") or not os.path.isdir(
                        os.path.join(cache, name)):
                    continue
                dd = os.path.join(cache, name)
                for f in sorted(os.listdir(dd)):
                    if not f.startswith(prefix):
                        continue
                    fp = os.path.join(dd, f)
                    if not os.path.isfile(fp):
                        continue
                    try:
                        mt = os.path.getmtime(fp)
                    except OSError:
                        continue
                    if mt >= best_mt:
                        best_mt = mt
                        best = fp
        except Exception:
            return ""
        return best

    def _out_page_android(self, page_path):
        j = self.ctx.get("job") or {}
        imgs = list(j.get("images") or [])
        for p in imgs:
            if p and os.path.abspath(str(p)) == os.path.abspath(str(page_path)):
                return str(p), imgs.index(p) + 1
        if page_path and os.path.isfile(str(page_path)):
            return str(page_path), 0
        return "", 0

    def _slot_of_page(self, page_i):
        # شمارهٔ اسلاتِ زندهٔ همین صفحه برای بروزرسانیِ live
        if self.ctx.get("platform") == "android":
            j = self.ctx.get("job") or {}
            imgs = list(j.get("images") or [])
            if 0 <= page_i < len(imgs):
                return page_i + 1
            return 0
        return page_i + 1

    # -- رویدادها ----------------------------------------------------------
    def _emit(self, obj):
        obj = dict(obj or {})
        with _LOCK:
            self.ev_seq += 1
            obj["seq"] = self.ev_seq
            obj["t"] = int(time.time() * 1000)
        line = json.dumps(obj, ensure_ascii=False)
        path = os.path.join(self.ev_dir, EV_NAME)
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
            try:
                if os.path.getsize(path) > EV_MAX:
                    with open(path, encoding="utf-8") as f:
                        keep = f.readlines()[-300:]
                    tmp = path + ".tmp"
                    with open(tmp, "w", encoding="utf-8") as f:
                        f.writelines(keep)
                    os.replace(tmp, path)
            except Exception:
                pass
        except Exception:
            pass

    def events_tail(self, off):
        path = os.path.join(self.ev_dir, EV_NAME)
        off = _fint(off, 0)
        try:
            size = os.path.getsize(path)
        except OSError:
            return {"ok": True, "off": off, "data": ""}
        if off < 0 or off > size:
            off = 0
        try:
            with open(path, "rb") as f:
                f.seek(off)
                data = f.read()
        except Exception:
            return {"ok": True, "off": off, "data": ""}
        return {"ok": True, "off": off + len(data),
                "data": data.decode("utf-8", "replace")}

    # -- موتور -------------------------------------------------------------
    def _engine(self):
        if self.closed:
            return None
        if self.eng is not None:
            return self.eng
        m = _manga()
        cfg = self.cfg
        prov = str(cfg.get("provider") or "gemini").strip() or "gemini"
        model = str(cfg.get("model") or "").strip()
        keys = str(cfg.get("api_key") or "").strip()
        base = str(cfg.get("api_base") or "").strip() or None
        langs = [str(x) for x in (cfg.get("ocr_langs") or []) if str(x).strip()] \
            or ["en"]
        font = str(cfg.get("font") or "").strip() or None
        temp = cfg.get("temperature")
        top_p = cfg.get("top_p")
        key = (prov, base or "", keys, model, str(temp), str(top_p))
        if key != self.eng_key and getattr(self, "_eng_building", None) is None:
            self._eng_building = key
        try:
            kw = dict(
                api_key=keys or "",
                provider=prov,
                model_name=model or None,
                api_base=base,
                font_path=font,
                ocr_langs=langs,
                gpu=False,
                reading_order=str(cfg.get("reading_order") or "rtl"),
            )
            try:
                if temp is not None:
                    kw["translation_temperature"] = float(temp)
                if top_p is not None:
                    kw["translation_top_p"] = float(top_p)
            except Exception:
                pass
            inst = m.MangaTranslator(**kw)
        except Exception as e:
            self._eng_building = None
            raise RuntimeError("آماده‌سازی موتور ناموفق: %s" % str(e)[:160])
        self._eng_building = None
        self.eng = inst
        self.eng_key = key
        return inst

    def _switch_model(self, model, provider=None, api_base=None,
                      api_key=None, temperature=None, top_p=None):
        inst = self.eng
        self.cfg["model"] = str(model or "").strip()
        if provider is not None:
            self.cfg["provider"] = str(provider)
        if api_base is not None:
            self.cfg["api_base"] = str(api_base)
        if api_key is not None:
            self.cfg["api_key"] = str(api_key)
        if temperature is not None:
            self.cfg["temperature"] = temperature
        if top_p is not None:
            self.cfg["top_p"] = top_p
        if inst is None:
            return
        m = _manga()
        try:
            inst.model_name = self.cfg.get("model") or inst.model_name
            try:
                inst._model_cascade = inst._build_model_cascade(inst.model_name)
            except Exception:
                inst._model_cascade = [inst.model_name]
            try:
                inst._set_thread_model(inst.model_name, 0)
            except Exception:
                pass
            if provider is not None:
                try:
                    presets = m.PROVIDER_PRESETS
                    p = str(provider)
                    if p in presets:
                        inst.provider = p
                        inst.provider_type = presets[p]["type"]
                        if presets[p].get("base_url"):
                            inst.api_base = presets[p]["base_url"]
                except Exception:
                    pass
        except Exception:
            pass

    # -- صف و کارگر --------------------------------------------------------
    def add(self, item):
        with self.qcond:
            self.queue.append(item)
            self.qcond.notify_all()

    def close(self):
        if self.closed:
            return
        self.closed = True
        with self.qcond:
            self.qcond.notify_all()
        try:
            self._emit({"kind": "closed"})
        except Exception:
            pass

    def _worker(self):
        while not self.closed:
            batch = []
            with self.qcond:
                while not self.queue and not self.closed:
                    self.qcond.wait(timeout=20.0)
                if self.closed:
                    return
                batch = self.queue[:]
                self.queue.clear()
            if not batch:
                continue
            self.last_busy = time.time()
            try:
                self._process(batch)
            except Exception as e:
                self.last_error = str(e)[:200]
                self.phase = "error"
                for it in batch:
                    try:
                        self._emit({"kind": "region", "rid": it["rid"],
                                    "phase": "error",
                                    "msg": self.last_error})
                    except Exception:
                        pass
                try:
                    self._emit({"kind": "error", "msg": self.last_error})
                except Exception:
                    pass
            self.phase = "idle"
            self.last_busy = time.time()

    # -- فاز‌ها -------------------------------------------------------------
    def _imread(self, path):
        m = _manga()
        try:
            return m.MangaTranslator._imread_any(path)
        except Exception:
            return None

    def _process(self, batch):
        # ۱) آماده‌سازی موتور
        self.phase = "engine"
        for it in batch:
            self._emit({"kind": "region", "rid": it["rid"],
                        "phase": "queued"})
        inst = self._engine()

        # ۲) گروه‌بندی بر اساس صفحه
        by_page = {}
        for it in batch:
            pk = it["page_key"]
            by_page.setdefault(pk, []).append(it)

        page_states = []
        for pk, items in by_page.items():
            st = self._page_ocr_clean(inst, items)
            if st is not None:
                page_states.append(st)

        # ۳) یک درخواستِ ترجمه برای همهٔ متنهای این نوبت
        all_items = []
        for st in page_states:
            for ent in st["entries"]:
                if ent["regions"]:
                    for r in ent["regions"]:
                        all_items.append((ent["rid"], r))
        if all_items:
            self._translate_turn(inst, all_items)

        # ۴) رندر و نوشتن
        for st in page_states:
            try:
                self._page_render_write(inst, st)
            except Exception as e:
                for ent in st["entries"]:
                    self._emit({"kind": "region", "rid": ent["rid"],
                                "phase": "error", "msg": str(e)[:160]})
                self._emit({"kind": "error", "msg": str(e)[:200]})

    def _page_ocr_clean(self, inst, items):
        first = items[0]
        page_path = first["page_path"]
        page_i = first["page_i"]
        live_path = first.get("live_path") or ""
        img = self._imread(page_path)
        if img is None:
            for it in items:
                self._emit({"kind": "region", "rid": it["rid"], "phase": "error",
                            "msg": "صفحه پیدا نشد"})
            return None
        live_img = None
        if live_path and os.path.isfile(live_path):
            live_img = self._imread(live_path)
        entries = []
        all_regs = []
        for it in items:
            rid = it["rid"]
            try:
                rect = it.get("rect")
                if rect is None and it.get("from_live"):
                    if live_img is None:
                        self._emit({"kind": "region", "rid": rid,
                                    "phase": "error",
                                    "msg": "تصویر زندهٔ این صفحه در دسترس نیست"})
                        entries.append({"rid": rid, "rect": None,
                                        "regions": []})
                        continue
                    rect, _sc = _rect_from_fractions_web(
                        img, live_img, it.get("k", 0),
                        it.get("fx", 0), it.get("fy", 0),
                        it.get("fw", 0), it.get("fh", 0))
                self._emit({"kind": "region", "rid": rid, "phase": "ocr"})
                regs = self._ocr_region(inst, img, rect)
                if not regs:
                    self._emit({"kind": "region", "rid": rid, "phase": "error",
                                "msg": "متنی در این ناحیه پیدا نشد"})
                    entries.append({"rid": rid, "rect": rect, "regions": []})
                    continue
                self._emit({"kind": "region", "rid": rid, "phase": "clean",
                            "src": "\n".join(r.source_text for r in regs)})
                entries.append({"rid": rid, "rect": rect, "regions": regs})
                all_regs.extend(regs)
            except Exception as e:
                self._emit({"kind": "region", "rid": rid, "phase": "error",
                            "msg": str(e)[:160]})
        if not all_regs:
            return {"page_i": page_i, "page_path": page_path,
                    "live_path": live_path, "img": img,
                    "cleaned": None, "entries": entries,
                    "slices": first.get("slices") or []}
        self.phase = "clean"
        try:
            cleaned = inst.clean_image(img, all_regs)
        except Exception:
            cleaned = img
        return {"page_i": page_i, "page_path": page_path,
                "live_path": live_path, "img": img, "cleaned": cleaned,
                "entries": entries, "slices": first.get("slices") or []}

    def _ocr_region(self, inst, img, rect):
        m = _manga()
        try:
            res = inst._ocr_crop(img, tuple(int(v) for v in rect))
        except Exception:
            return []
        try:
            text, polys, angs, ltexts, blks = (res + ("", [], [], [], []))[:5]
        except Exception:
            return []
        if not polys:
            return []
        groups = {}
        for i, b in enumerate(blks):
            try:
                bid = int(b)
            except Exception:
                bid = 0
            groups.setdefault(bid, []).append(i)
        np = _np()
        out = []
        for bid, idxs in groups.items():
            try:
                pp = [np.asarray(polys[i], dtype=np.int32)
                      for i in idxs if i < len(polys)]
                pp = [p for p in pp if getattr(p, "size", 0) >= 6]
                txt = " ".join(
                    str(ltexts[i] or "").strip() for i in idxs
                    if i < len(ltexts)).strip()
                if not txt or not pp:
                    continue
                if _looks_farsi(txt):
                    continue
                xs = [float(p[:, 0].min()) for p in pp]
                ys = [float(p[:, 1].min()) for p in pp]
                xe = [float(p[:, 0].max()) for p in pp]
                ye = [float(p[:, 1].max()) for p in pp]
                x0, y0 = int(min(xs)), int(min(ys))
                x1, y1 = int(max(xe)), int(max(ye))
                r = m.TextRegion(
                    id=1000 + bid,
                    boxes=[pp[0]],
                    source_text=txt,
                    rect=(x0, y0, max(8, x1 - x0), max(8, y1 - y0)),
                    angle=0.0,
                    kind="dialogue",
                    bubble_style="normal",
                    det_class="text_bubble",
                    ocr_polys=pp,
                )
                out.append(r)
            except Exception:
                continue
        return out

    def _translate_turn(self, inst, all_items):
        m = _manga()
        self.phase = "translating"
        payload = [[i + 1, r.source_text] for i, (rid, r) in enumerate(all_items)]
        pages = [["p1", payload]]
        ctx_txt = ""
        try:
            if self.hist:
                ctx_txt = " | ".join(
                    "%s -> %s" % (s[:48], f[:48]) for s, f in self.hist[-6:])
        except Exception:
            ctx_txt = ""
        try:
            rules = m.PROMPT_PRESETS.get("professional")
        except Exception:
            rules = ""
        try:
            prompt = m.mt_user_prompt(
                rules or "", pages, japanese=False, style_ref=None,
                context=("Context (previous retouch translations, keep consistent): "
                         + ctx_txt) if ctx_txt else "")
        except Exception:
            prompt = json.dumps([["p1", payload]])
        sys_i = ""
        try:
            sys_i = m.mt_system_instruction(japanese=False)
        except Exception:
            sys_i = ""

        state = self

        def on_item(pages2):
            try:
                for pg in (pages2 or []):
                    trs = (pg or {}).get("translations") or []
                    for tr in trs:
                        try:
                            i = int(tr.get("id") or tr.get("i") or 0) - 1
                        except Exception:
                            continue
                        if 0 <= i < len(all_items):
                            rid, r = all_items[i]
                            fa = str(tr.get("fa") or tr.get("fa_text") or "").strip()
                            if fa and fa != (r.translated_text or ""):
                                r.translated_text = fa
                                state._emit({"kind": "region", "rid": rid,
                                             "phase": "translating",
                                             "partial": fa})
            except Exception:
                pass

        txt = ""
        try:
            txt = inst._translate_via_provider(
                prompt, sys_i, on_item=on_item) or ""
        except Exception as e:
            for rid, r in all_items:
                state._emit({"kind": "region", "rid": rid, "phase": "error",
                             "msg": ("ترجمه ناموفق: " + str(e)[:120])})
            return
        try:
            if txt:
                inst._parse_translation_response(
                    txt, [r for _, r in all_items], None)
        except Exception:
            pass
        for rid, r in all_items:
            fa = (r.translated_text or "").strip()
            if fa:
                self.hist.append((r.source_text or "", fa))
                self._emit({"kind": "region", "rid": rid,
                            "phase": "translating", "partial": fa})
            else:
                self._emit({"kind": "region", "rid": rid, "phase": "error",
                            "msg": "ترجمهٔ این ناحیه ناموفق ماند"})

    def _page_render_write(self, inst, st):
        img = st["img"]
        cleaned = st["cleaned"] if st["cleaned"] is not None else img
        regs = []
        rids = []
        for ent in st["entries"]:
            for r in ent["regions"]:
                regs.append(r)
                rids.append(ent["rid"])
        if not regs:
            return
        self.phase = "render"
        rendered = inst.render_translations(cleaned, regs, img)
        page_path = st["page_path"]
        try:
            inst._write_image(rendered, page_path, final=True)
        except Exception:
            _imwrite_fallback(page_path, rendered)

        # به‌روزرسانی live و برش‌های نمایشگر
        slot = self._slot_of_page(st["page_i"])
        live_path = st.get("live_path") or ""
        live_dir = self._live_dir()
        updated_live = None
        if slot > 0 and live_dir:
            try:
                _live_write(live_dir, slot, rendered)
                if live_path:
                    updated_live = self._imread(live_path)
            except Exception:
                pass

        slices = st.get("slices") or []
        if slices:
            src_img = updated_live if updated_live is not None else rendered
            if (not live_path) or (not os.path.abspath(live_path) ==
                                   os.path.abspath(page_path)):
                src_img = rendered
            _rewrite_slices(slices, src_img)

        for rid in rids:
            self._emit({"kind": "region", "rid": rid, "phase": "rendered"})
        if slot > 0:
            self._emit({"kind": "page", "slot": slot,
                        "page": st["page_i"],
                        "page_path": str(page_path)})


# ---------------------------------------------------------------------------
# نوشتنِ فایلِ زندهٔ نمایشگر (هم‌قالبِ _write_live_now موتور)
# ---------------------------------------------------------------------------
def _live_write(d, slot, bgr):
    import cv2
    from PIL import Image
    h, w = bgr.shape[:2]
    tw = 900
    if w > tw:
        bgr = cv2.resize(bgr, (tw, max(1, round(h * tw / w))),
                         interpolation=cv2.INTER_AREA)
    out = os.path.join(d, "live_%04d.jpg" % int(slot))
    try:
        Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)).save(
            out, format="JPEG", quality=80, optimize=True, progressive=True)
    except Exception:
        cv2.imwrite(out, bgr, [cv2.IMWRITE_JPEG_QUALITY, 80])
    try:
        cnt = os.path.join(d, ".count")
        n = 0
        try:
            with open(cnt, encoding="utf-8") as f:
                n = int(f.read().strip() or "0")
        except Exception:
            n = 0
        with open(cnt, "w", encoding="utf-8") as f:
            f.write(str(max(n, int(slot))))
    except Exception:
        pass
    try:
        with open(os.path.join(d, "mtimes.txt"), "a", encoding="utf-8") as f:
            f.write("%d %d\n" % (int(slot), int(time.time() * 1000)))
    except Exception:
        pass


def _rewrite_slices(slices, page_bgr):
    import cv2
    if not page_bgr is None and (not hasattr(page_bgr, "shape")):
        return
    ph, pw = page_bgr.shape[:2]
    for s in (slices or []):
        try:
            p = str(s.get("p") or "")
            if not p:
                continue
            y0 = _fint(s.get("y0"), 0)
            y1 = _fint(s.get("y1"), 0)
            if y1 <= y0:
                y1 = min(ph, y0 + 1)
            y0 = max(0, min(ph, y0))
            y1 = max(y0 + 1, min(ph, y1))
            crop = page_bgr[y0:y1, 0:pw]
            if crop is None or crop.size == 0:
                continue
            tmp = p + ".tmp"
            cv2.imwrite(tmp, crop, [cv2.IMWRITE_JPEG_QUALITY, 88])
            if os.path.isfile(tmp):
                os.replace(tmp, p)
        except Exception:
            continue


def _imwrite_fallback(path, bgr):
    import cv2
    try:
        cv2.imwrite(path, bgr)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# API یکپارچه
# ---------------------------------------------------------------------------
def api(op, params):
    params = dict(params or {})
    op = str(op or "").strip()
    try:
        _gc_sessions()
        if op == "open":
            return _api_open(params)
        tok = _token_of(params)
        if not tok:
            return {"ok": False, "error": "توکن نامعتبر"}
        sess = _get(tok)
        if sess is None:
            return {"ok": False, "error": "سشن یافت نشد — دوباره مداد را بزن"}
        if op == "add":
            return _api_add(sess, params)
        if op == "model":
            return _api_model(sess, params)
        if op == "events":
            return sess.events_tail(params.get("off"))
        if op == "status":
            return {"ok": True, "phase": sess.phase,
                    "queue": len(sess.queue),
                    "error": sess.last_error}
        if op == "close":
            with _LOCK:
                _BY_TOKEN.pop(tok, None)
            sess.close()
            return {"ok": True}
        return {"ok": False, "error": "عملیات ناشناخته"}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}


def _api_open(params):
    token = "rt" + ("%x" % int(time.time() * 1000))[-8:] + \
        re.sub(r"[^a-z0-9]", "", os.urandom(6).hex())[:6]
    ctx = dict(params.get("ctx") or {})
    cfg = dict(params.get("cfg") or {})
    with _LOCK:
        old_same_job = None
        for t, s in _BY_TOKEN.items():
            if s.ctx.get("sid") and ctx.get("sid") \
                    and s.ctx.get("sid") == ctx.get("sid"):
                old_same_job = t
                break
        if old_same_job:
            try:
                _BY_TOKEN.pop(old_same_job).close()
            except Exception:
                pass
        sess = _Session(token, ctx, cfg)
        _BY_TOKEN[token] = sess
    sess._emit({"kind": "open", "token": token})
    return {"ok": True, "token": token,
            "models": sess.models,
            "cur": sess.cfg.get("model") or ""}


def _api_add(sess, params):
    if sess.closed:
        return {"ok": False, "error": "سشن بسته است"}
    rid = int(time.time() * 1000) % 100000000
    platform = sess.ctx.get("platform") or "web"
    item = None
    if platform == "android":
        page_path = str(params.get("page") or params.get("img") or "")
        if not page_path or not os.path.isfile(page_path):
            return {"ok": False, "error": "صفحهٔ هدف پیدا نشد"}
        out_path, page_i = sess._out_page_android(page_path)
        live_path = sess._live_page((page_i - 1) if page_i > 0 else 0)
        img = sess._imread(out_path or page_path)
        if img is None:
            return {"ok": False, "error": "تصویر صفحه خوانده نشد"}
        h, w = img.shape[:2]
        y0 = _fint(params.get("y0"), 0)
        y1 = _fint(params.get("y1"), 0)
        if y1 <= y0:
            y1 = h
        sh = max(1, y1 - y0)
        x1 = _fsj(params.get("fx")) * w
        x2 = (_fsj(params.get("fx")) + _fsj(params.get("fw"))) * w
        yy1 = y0 + _fsj(params.get("fy")) * sh
        yy2 = y0 + (_fsj(params.get("fy")) + _fsj(params.get("fh"))) * sh
        x1, x2 = int(max(0, min(w - 2, x1))), int(max(x1 + 8, min(w, x2)))
        yy1, yy2 = int(max(0, min(h - 2, yy1))), int(max(yy1 + 8, min(h, yy2)))
        item = {
            "rid": rid, "page_key": "p%s" % out_path,
            "page_path": out_path or page_path,
            "live_path": live_path, "page_i": (page_i - 1) if page_i > 0 else 0,
            "rect": (x1, yy1, x2, yy2), "from_live": False, "k": 0,
            "slices": _slices_of(params),
        }
    else:
        page_i = _fint(params.get("page"), -1)
        live_path = sess._live_page(page_i)
        page_path = sess._out_page_web(page_i) or live_path
        if not page_path:
            return {"ok": False, "error": "صفحهٔ خروجی این اسلات پیدا نشد"}
        item = {
            "rid": rid, "page_key": "p%d" % page_i, "page_path": page_path,
            "live_path": live_path, "page_i": page_i, "from_live": True,
            "k": _fint(params.get("k"), 0),
            "fx": _fsj(params.get("fx")), "fy": _fsj(params.get("fy")),
            "fw": _fsj(params.get("fw")), "fh": _fsj(params.get("fh")),
            "slices": [],
        }
    sess.add(item)
    return {"ok": True, "rid": rid}


def _slices_of(params):
    out = []
    sl = params.get("slices")
    if isinstance(sl, str):
        try:
            sl = json.loads(sl)
        except Exception:
            sl = None
    for s in (sl or []):
        if isinstance(s, dict) and s.get("p"):
            out.append({"p": str(s.get("p")),
                        "y0": _fint(s.get("y0")), "y1": _fint(s.get("y1"))})
    return out


def _api_model(sess, params):
    model = str(params.get("model") or "").strip()
    if not model:
        return {"ok": False, "error": "نام مدل خالی است"}
    sess._switch_model(
        model,
        provider=params.get("provider"),
        api_base=params.get("api_base"),
        api_key=params.get("api_key"),
        temperature=params.get("temperature"),
        top_p=params.get("top_p"))
    sess._emit({"kind": "model", "model": model})
    return {"ok": True, "model": model}


def retouch_api(op, params_json):
    """نقطهٔ ورودِ اندروید (bridge.retouch_api)."""
    try:
        params = json.loads(params_json) if params_json else {}
    except Exception:
        params = {}
    return api(op, params)
