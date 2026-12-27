"""Local quality checks, page index and explicit export for reader edits."""
import json
import os
import re
import tempfile
import zipfile
from pathlib import Path


def write_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        try:
            f.write(data)
            f.close()
            os.replace(f.name, path)
        finally:
            f.close()
            Path(f.name).unlink(missing_ok=True)


def save(path, data):
    write_atomic(path, json.dumps(data, ensure_ascii=False).encode("utf-8"))


def read(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def mark_residue(original, cleaned, regions):
    """Check only OCR polygons, before lettering, never modify artwork."""
    import numpy as np
    import cv2
    for region in regions:
        region._review_residue = False
        for poly in (getattr(region, "ocr_polys", None) or [])[:24]:
            pts = np.asarray(poly, np.int32).reshape(-1, 2)
            if len(pts) < 3:
                continue
            x, y, w, h = cv2.boundingRect(pts)
            if x < 0 or y < 0 or min(w, h) < 8 or w*h > 300000:
                continue
            before = original[y:y+h, x:x+w]
            after = cleaned[y:y+h, x:x+w]
            if before.shape[:2] != (h, w) or before.shape != after.shape:
                continue
            mask = cv2.fillPoly(np.zeros((h, w), np.uint8), [pts - np.array([x, y], np.int32)], 1)
            mask = cv2.erode(mask, np.ones((3, 3), np.uint8), borderValue=0)
            def edges(img):
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                return cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, np.ones((3,3), np.uint8))
            ink = (edges(before) > 85) & (mask > 0)
            n = int(ink.sum())
            if n < max(45, mask.sum()*.03) or n > mask.sum()*.65:
                continue
            left = edges(after) > 46
            if (left & ink).sum() > .36*n and (left & ~ink & (mask > 0)).sum() < .12*mask.sum():
                region._review_residue = True
                break


def issues(src, fa, font=0, width=0, residue=False, failed=False, target="fa"):
    flags = []
    if not fa and any(c.isalpha() for c in src):
        flags.append("بدون ترجمه")
    if fa and ((target == "fa" and re.search(r"[A-Za-z]{3,}|[ぁ-ヿ一-鿿가-힣]{2,}", fa))
               or (src.casefold() == fa.casefold() and any(c.isalpha() for c in src))):
        flags.append("متن اصلی")
    if width and 0 < font < width / 52:
        flags.append("فونت ریز")
    if residue:
        flags.append("احتمال لکه")
    if failed:
        flags.append("خطای نمایش")
    return flags


def rows_for(regions, width, height):
    rows = []
    for r in regions:
        if r.kind != "dialogue" or getattr(r, "no_touch", False):
            continue
        src, fa = (r.source_text or "").strip(), (r.translated_text or "").strip()
        if not (src or fa):
            continue
        x, y, w, h = map(int, r.rect)
        if w < 1 or h < 1 or y >= height:
            continue
        flags = issues(src, fa, getattr(r, "_review_size", 0), width,
                       getattr(r, "_review_residue", False), getattr(r, "_review_failed", False),
                       getattr(r, "_target_lang", "fa"))
        rows.append(dict(src=src, fa=fa, flags=flags, box=[x/width, y/height, w/width, h/height]))
    return rows


def page_record(live, slot):
    return Path(live) / ".originals" / ("%04d.json" % slot)


def cache_record(output):
    p = Path(output)
    return p.parent.parent / "reader" / p.parent.name / (p.name + ".json")


def record(live, slot, output, regions=None, shape=None):
    """Reuse the index only if it belongs to this exact rendered file."""
    if not live:
        return
    try:
        stamp = os.stat(output).st_mtime_ns
        if regions is None:
            data = read(cache_record(output))
            if data.get("stamp") != stamp:
                data = {"rows": []}
        else:
            data = {"rows": rows_for(regions, shape[1], shape[0]), "stamp": stamp}
            save(cache_record(output), data)
        data["file"] = [Path(output).parent.name, Path(output).name]
        save(page_record(live, slot), data)
    except Exception as exc:
        print("[!] reader index:", type(exc).__name__)


def result_path(cache, pair):
    if not isinstance(pair, list) or len(pair) != 2 or not cache:
        return None
    folder, name = pair
    if not re.fullmatch(r"out[\w.-]*", folder) or not re.fullmatch(
            r"\d{4,}_[^/\\]+\.(?:png|webp|jpe?g)", name, re.I):
        return None
    path = (Path(cache) / folder / name).resolve()
    return path if path.parent.parent == Path(cache).resolve() and path.is_file() else None


def export_plan(live, output, pages, folder, glossary, brief):
    if not live:
        return
    try:
        # Never reconstruct a partial archive for chapters that mix cached jobs.
        valid = all(Path(p).parent == Path(folder) for p in pages)
        plan = dict(files=[[Path(p).parent.name, Path(p).name] for p in pages] if valid else [],
                    glossary=glossary, brief=brief, stamp=os.stat(output).st_mtime_ns)
        save(Path(live)/".originals"/"chapter.json", plan)
    except (OSError, TypeError):
        pass


def export(live, output, cache, engine):
    """Rewrite only an unchanged, finished job's archive, preserving page order."""
    plan_path = Path(live)/".originals"/"chapter.json"
    plan = read(plan_path)
    dest = Path(output)
    ext = dest.suffix.lower()
    files = [result_path(cache, pair) for pair in plan.get("files", [])]
    if not files or not all(files) or ext not in (".pdf", ".zip", ".html"):
        raise ValueError("خروجی کامل PDF، ZIP یا HTML این فصل در دسترس نیست.")
    stamp = plan.get("stamp")
    if not dest.is_file() or dest.stat().st_mtime_ns != stamp:
        raise ValueError("فایل خروجی تغییر کرده. نسخهٔ جدید را از نمایش باز کنید.")
    with tempfile.NamedTemporaryFile(dir=dest.parent, suffix=ext, delete=False) as f:
        temp = Path(f.name)
    try:
        if ext == ".zip":
            by_name = {p.name: p for p in files}
            with zipfile.ZipFile(dest) as old, zipfile.ZipFile(temp, "w") as new:
                if not by_name.keys() <= set(old.namelist()):
                    raise ValueError("صفحه‌های فایل با این فصل یکسان نیستند.")
                for entry in old.infolist():
                    if entry.filename in by_name:
                        new.write(by_name[entry.filename], entry.filename)
                    else:
                        new.writestr(entry, old.read(entry))
        elif ext == ".pdf":
            engine._save_as_pdf(list(map(str, files)), str(temp), strict=True)
        else:
            engine._save_as_html(list(map(str, files)), str(temp))
        if not temp.stat().st_size or dest.stat().st_mtime_ns != stamp or read(plan_path) != plan:
            raise ValueError("فصل تغییر کرده، خروجی قبلی حفظ شد.")
        os.replace(temp, dest)
        plan["stamp"] = dest.stat().st_mtime_ns
        save(plan_path, plan)
    finally:
        temp.unlink(missing_ok=True)
