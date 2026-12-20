def _build_hybrid_ocr(language, model_root, threads=2):
    """RT-DETR supplies the coordinates. Run the optional recognizers only on those crops."""
    from pathlib import Path
    import json
    import cv2
    import numpy as np
    import onnxruntime as rt
    from PIL import Image
    from concurrent.futures import ThreadPoolExecutor

    def quad(x, y, r, b):
        return np.array([[x, y], [r, y], [r, b], [x, b]], np.float32)

    def reflow(im):
        a = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        h, w = a.shape
        if np.median(a) < 110:
            a = 255 - a
        binary = cv2.threshold(a, 0, 1, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
        proj = binary[int(0.08 * h) : int(0.92 * h)].sum(0).astype(float)
        nz = np.flatnonzero(proj > max(1, h * 0.045))
        if not nz.size:
            return im
        start, end = nz[0], nz[-1] + 1
        span = end - start
        best = None
        for n in range(
            max(1, round(span / (1.12 * h))), max(2, round(span / (0.43 * h)) + 1)
        ):
            size = span / n
            cuts = [0]
            cost = 0
            for i in range(1, n):
                center = start + i * size
                xc = np.arange(
                    max(1, round(center - 0.30 * size)),
                    min(w, round(center + 0.30 * size) + 1),
                )
                score = ((proj[xc - 1] + proj[xc]) / h) * 1.5 + (
                    (xc - center) / size
                ) ** 2 * 2
                p = np.argmin(score)
                cost += score[p]
                cuts.append(xc[p])
            cuts.append(w)
            cost = cost / max(n - 1, 1) + 0.35 * (size / h - 0.72) ** 2
            if best is None or cost < best[0]:
                best = (cost, cuts, size)
        _, cuts, size = best
        out = []
        for p, q in zip(cuts, cuts[1:]):
            yy, xx = np.where(binary[:, p:q])
            if len(xx) < 2:
                continue
            left = max(p, int(p + xx.min()) - 1)
            right = min(q, int(p + xx.max()) + 2)
            piece = cv2.rotate(a[:, left:right], cv2.ROTATE_90_CLOCKWISE)
            dest = np.full((h, h), 255, np.uint8)
            ph = piece.shape[0]
            if ph > h:
                piece = cv2.resize(piece, (h, h))
                ph = h
            off = (h - ph) // 2
            dest[off : off + ph] = piece
            out.append(dest[:, round(h * 0.08) : round(h * 0.92)])
        if not out:
            return im
        return np.hstack(out)

    def symbol_suffix(strip):
        # Look for a detached wavy mark aligned at the x-height near the end.
        h, w = strip.shape
        if h < 10 or w < h * 2:
            return strip, ""
        _, labels, stats, _ = cv2.connectedComponentsWithStats(
            (strip < 135).astype("uint8")
        )
        for i, (x, y, a, b, size) in enumerate(stats[1:], 1):
            if not (
                x > w - h * 1.35
                and 0.39 * h < a < 0.8 * h
                and 0.13 * h < b < 0.36 * h
                and a >= 2 * b
                and abs(y + b / 2 - h * 0.5) < h * 0.1
            ):
                continue
            rows, cols = np.where(labels == i)
            means = [rows[cols == j].mean() for j in range(x, x + a)]
            if np.ptp(means) < max(0.8, 0.06 * h) or np.any(
                labels[:, x : x + a] * (labels[:, x : x + a] != i)
            ):
                continue
            if w - x - a > 0.36 * h:
                tail = stats[(stats[:, 0] >= x + a) & (stats[:, 4] >= 2)]
                if len(tail) != 2 or not (
                    max(tail[:, 3]) >= 0.45 * h
                    and min(tail[:, 3]) < 0.3 * h
                    and max(tail[:, 2]) > 0.25 * h
                ):
                    continue
                suffix = "~?"
            else:
                suffix = "~"
            return (
                cv2.copyMakeBorder(
                    strip[:, :x],
                    0,
                    0,
                    0,
                    round(h * 0.15),
                    cv2.BORDER_CONSTANT,
                    value=255,
                ),
                suffix,
            )
        return strip, ""

    def vertical_suffix(strip):
        # The column is rotated counterclockwise. Separate a run of narrow punctuation
        # from the square ideographs before estimating the character pitch.
        h, w = strip.shape
        mask = strip < 145
        xs = np.flatnonzero(mask.any(axis=0))
        if not xs.size:
            return strip, ""
        pieces = np.split(xs, np.where(np.diff(xs) > 1)[0] + 1)
        widths = [np.ptp(np.flatnonzero(mask[:, c].any(axis=1))) for c in pieces]
        for i in range(1, len(pieces) - 1):
            start = pieces[i][0]
            if start < h * 0.6 or w - start < h:
                continue
            sizes = [len(c) for c in pieces[i:]]
            dots = 0
            for size, width in zip(sizes, widths[i:]):
                if size > 0.22 * h or width > 0.22 * h:
                    break
                dots += 1
            if dots >= 4 and len(sizes) - dots <= 2:
                suffix = "…"
                if len(sizes) > dots:
                    # A line and dot indicate an exclamation mark.
                    if widths[i + dots] < 0.24 * h:
                        suffix += "！"
                    elif len(sizes) - dots == 2 and widths[-1] > 0.40 * h:
                        suffix += "！？"
                    else:
                        continue
            elif (
                len(sizes) >= 2
                and all(0.46 * h < v < 0.69 * h for v in sizes)
                and all(0.19 * h < v < 0.35 * h for v in widths[i:])
            ):
                suffix = "？" * len(sizes)
            else:
                continue
            return (
                cv2.copyMakeBorder(
                    strip[:, :start],
                    0,
                    0,
                    0,
                    round(h * 0.15),
                    cv2.BORDER_CONSTANT,
                    value=255,
                ),
                suffix,
            )
        return strip, ""

    def cut(im, lang, page_edge=False):
        h, w = im.shape[:2]
        a = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        fallback = [(a, quad(0, 0, w, h), "")]
        if min(h, w) < 5:
            return fallback
        if np.median(a[h // 4 : 3 * h // 4, w // 4 : 3 * w // 4]) < 110:
            a = 255 - a
        if (
            lang in ("zh", "ko", "en")
            and w >= h
            and np.median(a) > 200
            and (
                lang != "en"
                or (np.median(a) < 250 and np.mean(np.ptp(im, axis=2) > 20) > 0.35)
            )
        ):
            # Keep ink inside the largest continuous bright balloon.
            t = max(185, np.percentile(a, 65) - 24)
            bg = (a > t).astype("uint8")
            nb, labels, st, _ = cv2.connectedComponentsWithStats(bg)
            j = 1 + np.argmax(st[1:, 4])
            if st[j, 4] > 0.43 * h * w:
                contours, _ = cv2.findContours(
                    (labels == j).astype("uint8"),
                    cv2.RETR_EXTERNAL,
                    cv2.CHAIN_APPROX_SIMPLE,
                )
                region = cv2.drawContours(np.zeros_like(a), contours, -1, 255, -1)
                if np.mean(region) > 0.58 * 255:
                    a[region == 0] = 255
        _, b = cv2.threshold(a, 0, 1, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        n, l, st, c = cv2.connectedComponentsWithStats(b)
        x, y, ww, hh, area = st.T
        good = (
            (x > 0)
            & (y > 0)
            & (x + ww < w)
            & (y + hh < h)
            & (ww < w * 0.77)
            & (hh < h * 0.82)
            & (area >= 3)
        )
        if lang == "zh" and h > w:
            # Fragments of balloon frames and screentones near the crop edges.
            good &= (x > 2) & (x + ww < w - 2) & (y > 2) & (y + hh < h - 2)
        if lang == "en" and page_edge:
            # Letters may extend to the page edge.
            good |= (
                (ww < w * 0.18)
                & (hh < h * 0.37)
                & (area >= 12)
                & (y == 0)
                & (x > 0)
                & (x + ww < w)
            )
        if lang == "ko" and h > 180 and w > h:
            # Ignore decorative borders in the top and bottom margins.
            good &= ~(
                ((y + hh < h * 0.15) | (y > h * 0.85))
                & ((x < 0.1 * w) | (x + ww > w * 0.9) | (hh < h * 0.06))
            )
        if lang == "zh" and h > w * 1.6 and np.mean(b) > 0.12:
            good &= (area >= 5) & (np.maximum(hh, ww) >= 4)
        if lang == "zh" and w > h and np.median(a) > 220:
            # Solid remnants near corners, e.g. triangular panel corners.
            good &= ~(
                ((x + ww < w * 0.2) | (x > w * 0.8))
                & ((y + hh < h * 0.17) | (y > h * 0.83))
                & (area > 0.4 * ww * hh)
                & (area > h * w * 0.003)
            )
        if lang == "en" and good.sum() > 15 and h > w * 1.12:
            ht = np.percentile(hh[good], 70)
            margin = (x < w * 0.12) | (x + ww > w * 0.88)
            good &= ~(
                margin & (hh > ht * 1.5) & (ww > ht * 0.62) & (area > 0.19 * ww * hh)
            )
        good[0] = False
        if good.sum() < 1:
            return fallback
        b = good[l].astype(np.uint8)
        a = np.where(cv2.dilate(b, np.ones((3, 3), np.uint8)) > 0, a, 255).astype(
            "uint8"
        )
        vert = lang in ("ja", "zh") and h > w * 1.04
        if vert:
            b = cv2.rotate(b, cv2.ROTATE_90_COUNTERCLOCKWISE)
            a = cv2.rotate(a, cv2.ROTATE_90_COUNTERCLOCKWISE)
            hh = ww
        if lang == "en" and good.sum() > 4 and w > h * 1.5:
            ht = np.percentile(hh[good], 70)
            idx = good & (hh >= ht * 0.65) & (hh <= ht * 1.4)
            pts = c[idx]
            if len(pts) >= 4 and np.ptp(pts[:, 0]) > w * 0.5:
                co = np.polyfit(pts[:, 0], pts[:, 1], 2)
                if (
                    np.std(pts[:, 1] - np.polyval(co, pts[:, 0])) < ht * 0.18
                    and np.ptp(pts[:, 1]) > ht * 0.4
                ):
                    cx = np.arange(w)
                    mid = np.polyval(co, cx)
                    ang = np.arctan(2 * co[0] * cx + co[1])
                    oy = np.arange(-round(ht * 0.7), round(ht * 0.7))[:, None]
                    return [
                        (
                            cv2.remap(
                                a,
                                (cx - oy * np.sin(ang)).astype("f"),
                                (mid + oy * np.cos(ang)).astype("f"),
                                cv2.INTER_LINEAR,
                                borderMode=cv2.BORDER_CONSTANT,
                                borderValue=255,
                            ),
                            cv2.boxPoints(
                                cv2.minAreaRect(
                                    np.column_stack(np.where(b)[::-1]).astype("f")
                                )
                            ),
                            "",
                        )
                    ]
        p = b.sum(1)
        hs = np.percentile(hh[good], 80)
        if lang == "ko" and not vert and h > 5 * hs:
            # Find valleys between handwritten lines even if a descender touches the next line.
            core = np.flatnonzero(p > max(1, 0.06 * p.max()))
            if core.size:
                for z in np.split(core, np.flatnonzero(np.diff(core) > 1) + 1):
                    if z.size < 2:
                        continue
                    if z[0] > 0 and p[z[0] - 1] <= 1:
                        p[z[0] - 1] = 0
        if lang == "zh" and vert and np.mean(good[l]) > 0.01:
            p[p <= 2] = 0
        nz = np.flatnonzero(p)
        if not len(nz):
            return fallback
        groups = np.split(
            nz,
            np.flatnonzero(
                np.diff(nz)
                > (1 if vert or (lang == "ko" and h > 5 * hs) else 1 + hs * 0.10)
            )
            + 1,
        )
        groups = [
            (z[0], z[-1] + 1)
            for z in groups
            if z.size and p[z].sum() >= max(4, b.sum() * 0.012)
        ]
        if not groups:
            return fallback
        ht = max(v - u for u, v in groups)
        out = []
        for u, v in groups:
            if v - u < ht * (0.61 if vert else 0.36):
                continue
            rows = b[u:v]
            xx = np.flatnonzero(rows.sum(0))
            pad = round((v - u) * 0.19)
            strip = a[u:v, xx[0] : xx[-1] + 1]
            strip = cv2.copyMakeBorder(
                strip, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255
            )
            suffix = ""
            if vert:
                poly = quad(w - v, xx[0], w - u, xx[-1] + 1)
                if lang == "zh":
                    strip, suffix = vertical_suffix(strip)
                strip = reflow(cv2.cvtColor(strip, cv2.COLOR_GRAY2BGR))
            else:
                poly = quad(xx[0], u, xx[-1] + 1, v)
                if lang == "en":
                    strip, suffix = symbol_suffix(strip)
            out.append((strip, poly, suffix))
        return out or fallback

    class FastOCR:
        def __init__(self, lang, folder=None, threads=2):
            self.lang = lang
            self.ocr_threads = max(1, int(threads))
            folder = Path(folder or Path(__file__).with_name("fast_models"))

            def session(name):
                opts = rt.SessionOptions()
                opts.intra_op_num_threads = 1 if lang == "ja" else self.ocr_threads
                opts.inter_op_num_threads = 1
                opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
                return rt.InferenceSession(
                    str(folder / name),
                    sess_options=opts,
                    providers=["CPUExecutionProvider"],
                )

            if lang == "ja":
                Native = FastOCR

                self.horizontal = Native("zh", folder, threads)
                self.horizontal.ja_rows = True
                self.enc = session("encoder_quantized.onnx")
                self.dec = session("decoder_quantized.onnx")
                self.v = json.loads((folder / "vocab.json").read_text(encoding="utf-8"))
            elif lang in ("en", "ko", "zh"):
                stem = "rec_latin" if lang == "en" else "rec_cjk"
                self.model = session(stem + ".onnx")
                self.chars = [""] + json.loads(
                    (folder / (stem + ".charset.json")).read_text(encoding="utf-8")
                )
            else:
                raise ValueError(lang)

        def join_vertical_tails(self, boxes):
            """Reunite a detached lower fragment of a narrow Japanese side note."""
            if self.lang != "ja":
                return boxes
            out = list(boxes)
            used = set()
            for i, head in enumerate(boxes):
                if head.get("class_name") != "text_bubble":
                    continue
                x, y, r, b = map(int, head["rect"])
                w, h = r - x, b - y
                if not 0 < w < h * 0.68:
                    continue
                candidates = []
                for j, tail in enumerate(boxes):
                    if j in used or tail.get("class_name") != "text_free":
                        continue
                    l, t, u, v = map(int, tail["rect"])
                    if not (
                        0.45 * w <= u - l <= w
                        and 0.2 * h <= v - t <= 0.75 * h
                        and v > b
                    ):
                        continue
                    if not (
                        0 < b - t <= 0.25 * (v - t)
                        and min(r, u) - max(x, l) >= 0.9 * (u - l)
                    ):
                        continue
                    candidates.append((j, l, u, v))
                if len(candidates) == 1:
                    j, l, u, v = candidates[0]
                    used.add(j)
                    out[i] = dict(head, rect=[min(x, l), y, max(r, u), v])
            return [box for j, box in enumerate(out) if j not in used]

        @staticmethod
        def japanese_crops(crops, rects):
            """Keep smaller overlapping notes out of the neighbouring speech bubble."""
            result = list(crops)
            padding = {}
            coords = [tuple(map(int, rect)) for rect in rects]
            for i, (x, y, r, b) in enumerate(coords):
                area = (r - x) * (b - y)
                for j, (l, t, u, v) in enumerate(coords):
                    small = (u - l) * (v - t)
                    if i == j or not 0 < small < area * 0.35:
                        continue
                    intersection = max(0, min(r, u) - max(l, x)) * max(
                        0, min(b, v) - max(t, y)
                    )
                    if not 0.15 * small < intersection < 0.55 * small or not (
                        l < x < u or l < r < u
                    ):
                        continue
                    if y <= t and v <= b and x <= (u + l) / 2 <= r:
                        continue
                    if result[i] is crops[i]:
                        result[i] = crops[i].copy()
                    origin_x, origin_y = max(0, x - 4), max(0, y - 4)
                    result[i][
                        max(0, t - origin_y) : v - origin_y,
                        max(0, l - origin_x) : u - origin_x,
                    ] = 255
                    if v - t > 1.5 * (u - l):
                        padding[j] = max(2, round((u - l) * 0.10))
            for j, pad in padding.items():
                result[j] = cv2.copyMakeBorder(
                    result[j],
                    pad,
                    pad,
                    pad,
                    pad,
                    cv2.BORDER_CONSTANT,
                    value=(255, 255, 255),
                )
            return result

        def japanese(self, crop):
            text, confidence = self.decode_ja(crop)
            # Isolated slashes/backticks from a panel edge are not dialogue.
            if text in ("\\", "`") and crop.shape[0] > 1.5 * crop.shape[1]:
                return ""
            # A large outline around one glyph can resemble an extra stroke.
            h, w = crop.shape[:2]
            if min(h, w) < 32 or len(text) > 1 or confidence >= 0.55:
                return text
            if text.isdigit() and 0.75 < w / h < 1.35:
                p = round(min(h, w) * 0.13)
                candidate, score = self.decode_ja(crop[p:-p, p:-p])
                if len(candidate) == 1 and "ぁ" <= candidate <= "ヿ" and score > 0.65:
                    return candidate
            elif w > h:
                # Restore contrast for faint lettering and coloured sound effects.
                gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
                if text and (confidence >= 0.2 or not "ぁ" <= text <= "ヿ"):
                    return text
                mask = cv2.threshold(
                    gray, 179 if text else 127, 255, cv2.THRESH_BINARY
                )[1]
                if not 0.025 < (mask == 0).mean() < 0.4:
                    return text
                padded = np.pad(mask, round(h * 0.22), constant_values=255)
                candidate, score = self.decode_ja(
                    cv2.cvtColor(padded, cv2.COLOR_GRAY2BGR)
                )
                if text:
                    if (
                        len(candidate) == 1
                        and "ぁ" <= candidate <= "ヿ"
                        and score > max(0.25, confidence * 1.8)
                    ):
                        return candidate
                elif (
                    2 <= len(candidate) <= 2 * w / h
                    and score > 0.65
                    and all("ぁ" <= c <= "ヿ" or "一" <= c <= "鿿" for c in candidate)
                ):
                    return candidate
            return text

        def decode_ja(self, crop):
            img = Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
            a = (
                np.asarray(
                    img.convert("L").resize((224, 224), Image.Resampling.BICUBIC),
                    dtype=np.float32,
                )
                / 127.5
                - 1
            )
            memory = self.enc.run(
                None, {"pixel_values": np.repeat(a[None, None], 3, axis=1)}
            )[0]
            ids = [2]
            scores = []
            for j in range(63):
                out = self.dec.run(
                    None, {"memory": memory, "input_ids": np.int64([ids])}
                )[0][0]
                t = int(np.argmax(out))
                if t == 3:
                    break
                ids.append(t)
                scores.append(float(1 / np.exp(out - out[t]).sum()))
            return "".join(self.v[x] for x in ids if x >= 15), (
                sum(scores) / len(scores) if scores else 0.0
            )

        def recognize(self, lines):
            out = self._batch(lines)
            if not getattr(self, "ja_rows", False):
                return out
            # Recheck uncertain horizontal Japanese lines at two narrower widths.
            # A single ambiguous kanji can be hidden by high page confidence.
            retry = [
                i
                for i, (t, q) in enumerate(out)
                if 0.78 <= q < 0.95
                and len(t) >= 3
                and any("ぁ" <= c <= "ヿ" for c in t)
            ]
            if retry:
                variants = self._batch(
                    [
                        cv2.resize(
                            lines[i], None, fx=f, fy=1, interpolation=cv2.INTER_CUBIC
                        )
                        for i in retry
                        for f in (0.8, 0.9)
                    ]
                )
                for i, (a, qa), (b, qb) in zip(retry, variants[::2], variants[1::2]):
                    old, q = out[i]
                    if (
                        a == b
                        and len(a) == len(old)
                        and sum(x != y for x, y in zip(a, old)) == 1
                        and min(qa, qb) >= 0.9
                        and (qa + qb) / 2 > q
                    ):
                        out[i] = a, (qa + qb) / 2
            return out

        def _batch(self, lines):
            m, chars = self.model, self.chars
            groups = {}
            ans = [None] * len(lines)
            for i, crop in enumerate(lines):
                crop = (
                    cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
                )
                h, w = crop.shape
                nw = min(1920, max(8, round(w * 48 / h)))
                groups.setdefault((nw + 127) // 128 * 128, []).append(
                    (
                        i,
                        cv2.resize(
                            crop,
                            (nw, 48),
                            interpolation=(
                                cv2.INTER_AREA if h > 48 else cv2.INTER_LINEAR
                            ),
                        ),
                    )
                )
            for ww, parts in groups.items():
                for p in range(0, len(parts), 32):
                    batch = parts[p : p + 32]
                    x = np.ones((len(batch), 1, 48, ww), np.float32)
                    for j, (_, l) in enumerate(batch):
                        x[j, 0, :, : l.shape[1]] = l.astype(np.float32) / 127.5 - 1
                    ids, cs = m.run(["ids", "conf"], {"x": x})
                    stride = ww // ids.shape[1]
                    for (i, l), seq, conf in zip(batch, ids, cs):
                        seq = seq[: max(1, l.shape[1] // stride)]
                        keep = np.where((seq != 0) & (seq != np.r_[0, seq[:-1]]))[0]
                        ans[i] = (
                            "".join(chars[seq[t]] for t in keep).strip(),
                            float(conf[keep].mean()) if len(keep) else 0.0,
                        )
            return ans

        def read_page(self, image, rects):
            """BGR image, xyxy boxes. Return text, score and page-space line polygons in input order."""
            if not len(rects):
                return []
            if image.ndim == 2:
                image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
            h, w = image.shape[:2]
            variants = {}
            crops = []
            groups = []
            for x, y, r, b in rects:
                l, t = max(0, int(x) - 4), max(0, int(y) - 4)
                crop = image[t : min(h, int(b) + 4), l : min(w, int(r) + 4), :3]
                if not crop.size:
                    raise ValueError("Empty detector region")
                crops.append(crop)
                scale = 1
                if self.lang == "ko" and max(crop.shape[:2]) < 900:
                    low, high = np.percentile(crop, [4, 96])
                    if 35 < high - low < 195:
                        variants[len(groups)] = cut(crop, self.lang)
                        scale = 2
                        crop = cv2.resize(
                            crop, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC
                        )
                groups.append(
                    [
                        (line, poly / scale + np.float32([l, t]), suffix)
                        for line, poly, suffix in cut(crop, self.lang, t == 0)
                    ]
                )
            if self.lang == "ja":
                picks = [
                    i
                    for i, crop in enumerate(crops)
                    if crop.shape[1] > 1.08 * crop.shape[0]
                ]
                ans = [None] * len(rects)
                for i, res in zip(
                    picks, self.horizontal.read_page(image, [rects[i] for i in picks])
                ):
                    if res[1] > 0.91 and any("ぁ" <= c <= "ヿ" for c in res[0]):
                        ans[i] = res
                remaining = [i for i, a in enumerate(ans) if a is None]
                crops = self.japanese_crops(crops, rects)
                with ThreadPoolExecutor(max_workers=min(2, self.ocr_threads)) as pool:
                    for i, txt in zip(
                        remaining,
                        pool.map(self.japanese, [crops[j] for j in remaining]),
                    ):
                        ans[i] = (
                            txt,
                            None,
                            [p for _, p, _ in groups[i]],
                            [txt] + [""] * (len(groups[i]) - 1),
                        )
                return ans
            results = iter(
                self.recognize([line for group in groups for line, _, _ in group])
            )
            out = []
            for group in groups:
                texts = []
                scores = []
                polys = []
                for _, poly, suffix in group:
                    text, score = next(results)
                    if (
                        self.lang == "ko"
                        and len(group) > 1
                        and score < 0.65
                        and not any("가" <= ch <= "힣" for ch in text)
                        and any("一" <= ch <= "鿿" or "ぁ" <= ch <= "ヿ" for ch in text)
                    ):
                        continue
                    if text:
                        texts.append(text + suffix)
                        scores.append(score)
                        polys.append(poly)
                out.append(
                    (
                        ("" if self.lang == "zh" else " ").join(texts),
                        float(np.mean(scores)) if scores else 0.0,
                        polys,
                        texts,
                    )
                )
            if variants:
                # Compare two scales and only break ties for disputed crops.
                def read_variants(items):
                    seq = iter(
                        self.recognize(
                            [line for group in items.values() for line, _, _ in group]
                        )
                    )
                    return {
                        k: " ".join(next(seq)[0] for _ in group)
                        for k, group in items.items()
                    }

                native = read_variants(variants)
                diff = {
                    k: cut(
                        cv2.resize(
                            crops[k],
                            None,
                            fx=2.5,
                            fy=2.5,
                            interpolation=cv2.INTER_CUBIC,
                        ),
                        self.lang,
                    )
                    for k, v in native.items()
                    if v.replace(" ", "") != out[k][0].replace(" ", "")
                }
                third = read_variants(diff)
                for k, other in third.items():
                    text, score, polys, texts = out[k]
                    first, second, last = [
                        s.replace(" ", "") for s in (text, native[k], other)
                    ]
                    if len(first) == len(second) == len(last):
                        chars = iter(
                            b if b == c else a for a, b, c in zip(first, second, last)
                        )
                        text = "".join(
                            next(chars) if char != " " else char for char in text
                        )
                    elif second == last:
                        text = native[k]
                    if text != out[k][0]:
                        texts = [text] + [""] * (len(polys) - 1)
                    out[k] = (text, score, polys, texts)
            return out

        def ocr(self, img, **kwargs):
            h, w = img.shape[:2]
            text, score, *_ = self.read_page(img, [(0, 0, w, h)])[0]
            return (
                [
                    [
                        (
                            quad(0, 0, w, h).tolist(),
                            (text, score if score is not None else 1.0),
                        )
                    ]
                ]
                if text
                else [[]]
            )

    def feature(a):
        z = a.reshape(len(a), -1)
        z = z - z.mean(1, keepdims=True)
        return z / (np.linalg.norm(z, axis=1, keepdims=True) + 1e-6)

    class Pen:
        def __init__(self):
            g = np.load(model_root / "ng.npz")
            self.c = g["chars"]
            self.meta = g["meta"]
            self.img = g["im"]
            self.db = feature(
                np.float32(
                    [
                        cv2.resize(a, (12, 12), interpolation=cv2.INTER_AREA)
                        for a in self.img
                    ]
                )
            )

        def data(self, s):
            a = 255 - s
            h, w = a.shape
            mask = a > 110
            p = mask.sum(0)
            xs = np.flatnonzero(p)
            if not xs.size:
                return []
            # Consider whitespace and local minima as character boundaries.
            cuts = (
                np.flatnonzero(
                    (p[:-1] + p[1:] <= max(2, h * 0.105))
                    | (
                        (p[:-1] <= p[np.r_[0, 0 : w - 2]])
                        & (p[:-1] < p[1:])
                        & (p[:-1] < h * 0.14)
                    )
                )
                + 1
            )
            lo = np.unique(
                xs[np.searchsorted(xs, np.r_[xs.min(), cuts[cuts <= xs[-1]]])]
            )
            hi = (
                np.unique(xs[np.searchsorted(xs, np.r_[cuts[cuts > xs[0]], w]) - 1]) + 1
            )
            feats = []
            meta = []
            if len(lo) > 220:
                return []
            for x in lo:
                if x > 0 and p[x - 1] and p[x - 1] > p[x] and p[x] > h * 0.10:
                    continue
                for r in hi[(hi - x >= h * 0.21) & (hi - x <= h * 1.1)]:
                    rows = np.flatnonzero(mask[:, x:r].any(1))
                    y, b = rows[0], rows[-1] + 1
                    if b - y < h * 0.29 or (r - x) > (b - y) * 1.95:
                        continue
                    feats.append(
                        cv2.resize(a[y:b, x:r], (12, 12), interpolation=cv2.INTER_AREA)
                    )
                    meta.append((x, y, r - x, b - y))
            if not feats:
                return []
            scores = feature(np.float32(feats)) @ self.db.T
            ix = scores.argmax(1)
            sc = scores[np.arange(len(ix)), ix]
            rec = []
            for (x, y, w, hg), i, c in zip(meta, ix, sc):
                if c < 0.65:
                    continue
                l, t, m, n, adv = self.meta[i]
                em = (w + hg) / (m + n)
                rec.append(
                    (
                        int(x),
                        int(y),
                        int(w),
                        int(hg),
                        self.c[i],
                        float(c),
                        float(em),
                        float(y - t * em),
                    )
                )
            return rec

    class Scan(Pen):
        def __init__(self):
            super().__init__()
            mats = []
            for img, (x, y, w, h, adv) in zip(self.img, self.meta):
                mat = np.float32(
                    [[w * 18 / 20, 0, x * 18 + 2], [0, h * 18 / 20, 2 + y * 18]]
                )
                mats.append(cv2.warpAffine(img, mat, (24, 26), flags=cv2.INTER_LINEAR))
            a = np.float32(mats) / 255
            a = np.array([cv2.GaussianBlur(m, (3, 3), 0.65) for m in a])
            self.features = a.reshape(len(a), -1)
            self.norm = (self.features**2).sum(1)

        def detect(self, s):
            d = [r for r in self.data(s) if r[5] > 0.84]
            if not d:
                return
            em, y0 = np.median([r[6:8] for r in d], axis=0)
            return em, y0, len(d)

    class Reader(Scan):
        def __init__(self):
            super().__init__()
            # Actual ink boundaries in normalized font coordinates
            self.beg = np.maximum(0, (2 + self.meta[:, 0] * 18).round().astype(int) - 1)
            self.end = np.minimum(
                24,
                (2 + (self.meta[:, 0] + self.meta[:, 2]) * 18).round().astype(int) + 1,
            )

        def decode(self, s, em, y0):
            a = (255 - s).astype("f") / 255
            sc = 18 / em
            mask = cv2.warpAffine(
                a,
                np.float32([[sc, 0, 8], [0, sc, 2 - sc * y0]]),
                (int(a.shape[1] * sc) + 36, 26),
            )
            mask = cv2.GaussianBlur(mask, (3, 3), 0.6)
            rows = np.lib.stride_tricks.sliding_window_view(mask, (26, 24))[0].reshape(
                -1, 624
            )
            scores = rows @ self.features.T
            cum = np.r_[np.float32(0), (mask**2).sum(0).cumsum()]
            idx = np.arange(len(scores))[:, None]
            energy = cum[idx + self.end] - cum[idx + self.beg]
            sim = 2 * scores / (self.norm + energy + 1e-4)
            ix = sim.argmax(1)
            val = sim[np.arange(len(ix)), ix]
            # Best coverage of the original line without overlapping glyphs.
            p = np.zeros(len(cum))
            seq = [[] for _ in p]
            for i, j in enumerate(ix):
                u = i + 2
                p0 = p[u - 1]
                if p0 > p[u]:
                    p[u] = p0
                    seq[u] = seq[u - 1]
                if val[i] < 0.75:
                    continue
                adv = round(self.meta[j, 4] * 18)
                score = (val[i] - 0.73) * self.norm[j] ** 0.45
                end = u + adv - 2
                if p[end] < score + p[u]:
                    p[end] = score + p[u]
                    seq[end] = seq[u] + [(self.c[j], i, adv, val[i])]
            result = seq[np.argmax(p)]
            return result, max(p), cum[-1]

    class Better(Reader):
        def __init__(self):
            super().__init__()
            self.syms = {ch: j for j, ch in enumerate(self.c)}
            self.full = np.zeros((len(self.c), 54, 48), np.uint8)
            for i, (img, (x, y, w, h, adv)) in enumerate(zip(self.img, self.meta)):
                mat = np.float32(
                    [[w * 36 / 20, 0, x * 36 + 4], [0, h * 36 / 20, 4 + y * 36]]
                )
                self.full[i] = cv2.warpAffine(img, mat, (48, 54), flags=cv2.INTER_CUBIC)

        def refine(self, s, em, y0, seq):
            if not seq:
                return []
            sc = 36 / em
            mask = cv2.warpAffine(
                255 - s,
                np.float32([[sc, 0, 16], [0, sc, 4 - sc * y0 + 1.5]]),
                (int(s.shape[1] * sc) + 72, 58),
            )
            mask = cv2.GaussianBlur(mask, (3, 3), 0.65)
            xs = np.int32([2 * x for c, x, v, q in seq])
            X = np.maximum(0, xs[:, None] + np.arange(-5, 6))
            # Re-evaluate the highest ranking alternatives at half-pixel offsets.
            small = cv2.resize(mask, (mask.shape[1], 29), interpolation=cv2.INTER_AREA)
            small = cv2.GaussianBlur(small, (3, 3), 0.58)
            imgs = (
                np.lib.stride_tricks.sliding_window_view(small, (26, 48))[
                    1, X[:, :, None], :, :
                ]
                .reshape(-1, 26, 24, 2)
                .mean(-1)
                .reshape(-1, 624)
                .astype("f")
                / 255
            )
            sim = imgs @ self.features.T
            cum = np.pad(
                np.cumsum((imgs**2).reshape(-1, 26, 24).sum(1), axis=1),
                ((0, 0), (1, 0)),
            )
            sim = 2 * sim / (cum[:, self.end] - cum[:, self.beg] + self.norm + 1e-4)
            sim = sim.reshape(len(seq), -1, len(self.c)).max(1)
            chosen = np.argpartition(sim, -8, axis=1)[:, -8:]
            out = []
            for u, (c, x, v, q) in enumerate(seq):
                ids = np.unique(np.r_[chosen[u], self.syms[c]])
                best = (0, c)
                patch = mask[:, max(0, 2 * x - 5) : 2 * x + 53]
                for j in ids:
                    a = self.full[j]
                    l = max(0, 2 * self.beg[j])
                    r = 2 * self.end[j]
                    temp = a[:, l:r]
                    vals = cv2.matchTemplate(
                        patch[:, l : r + 10], temp, cv2.TM_CCORR_NORMED
                    )
                    val = float(vals.max())
                    best = max(best, (val, self.c[j]))
                out.append((best[1], x, v, best[0]))
            return out

        def one(self, s):
            h, w = s.shape
            if h < 10 or h > 200 or w < 6 or w > 1200 or w > 36 * h:
                return []
            ini = self.detect(s)
            if not ini:
                return []
            em, y0, n = ini
            if em < 10 or w / em > 35:
                return []
            seq = self.decode(s, em, y0)[0]
            return self.refine(s, em, y0, seq)

    class Printed:
        def __init__(self):
            g = np.load(model_root / "print.npz")
            self.db = feature(np.float32(g["images"].reshape(-1, 256)))
            self.chars = g["labels"]
            self.by_char = {c: i for i, c in enumerate(self.chars)}

        def read(self, line, text):
            pos = [i for i, c in enumerate(text) if "가" <= c <= "힣"]
            if not 3 <= len(pos) <= 45:
                return text
            ink = 255 - line
            keep = ink > 100
            ys = np.flatnonzero(keep.any(axis=1))
            if not ys.size:
                return text
            h = ys[-1] - ys[0] + 1
            if h < 11 or h > 112:
                return text
            cols = np.flatnonzero(keep.any(axis=0))
            boxes = []
            # Each syllable occupies almost an em, with narrow gaps between jamo.
            runs = []
            for xs in np.split(cols, np.where(np.diff(cols) > 1)[0] + 1):
                if (
                    runs
                    and xs[-1] - runs[-1][0] + 1 <= 1.02 * h
                    and xs[0] - runs[-1][-1] <= 0.28 * h
                ):
                    runs[-1] = np.r_[runs[-1], xs]
                else:
                    runs.append(xs)
            for xs in runs:
                if len(xs) < 0.53 * h:
                    continue
                yy = np.flatnonzero(keep[:, xs].any(axis=1))
                b = yy[-1] - yy[0] + 1
                if len(xs) > 1.21 * h or b < 0.68 * h:
                    return text
                boxes.append(ink[yy[0] : yy[-1] + 1, xs[0] : xs[-1] + 1])
            if len(boxes) != len(pos):
                return text
            feats = feature(
                np.float32(
                    [
                        cv2.resize(b, (16, 16), interpolation=cv2.INTER_AREA)
                        for b in boxes
                    ]
                )
            )
            m = (feats @ self.db.T).reshape(len(pos), -1, len(self.chars))
            font = m.max(2).mean(0).argmax()
            scores = m[:, font]
            ix = scores.argmax(1)
            conf = scores.max(1)
            if np.median(conf) < 0.82 or sum(
                self.chars[j] == text[i] for i, j in zip(pos, ix)
            ) < 0.55 * len(pos):
                return text
            res = list(text)
            for i, j, q in zip(pos, ix, conf):
                prev = self.by_char.get(text[i])
                if (
                    q > 0.82
                    and prev is not None
                    and q - scores[pos.index(i), prev] > 0.095
                ):
                    res[i] = self.chars[j]
            return "".join(res)

    def repeated(a):
        h, w = a.shape
        if not 22 <= h <= 128 or w > 5 * h:
            return
        mask = a < 140
        cols = np.where(mask.any(0))[0]
        if not len(cols):
            return
        pieces = []
        heights = []
        dots = 0
        for xs in np.split(cols, np.where(np.diff(cols) > 1)[0] + 1):
            yy = np.flatnonzero(mask[:, xs].any(axis=1))
            height = len(range(yy[0], yy[-1] + 1))
            if height < h * 0.22:
                if len(pieces) > 1 and height < h * 0.15 and len(xs) < h * 0.15:
                    dots += 1
                continue
            if len(xs) < height * 0.32 or len(xs) > height * 1.35:
                return
            pieces.append(
                cv2.resize(
                    a[yy[0] : yy[-1] + 1, xs[0] : xs[-1] + 1],
                    (32, 32),
                    interpolation=cv2.INTER_CUBIC,
                )
            )
            heights.append(height)
        if not 3 <= len(pieces) <= 5 or max(heights) < 1.55 * min(heights):
            return
        corr = np.corrcoef([cv2.GaussianBlur(p, (5, 5), 1.3).ravel() for p in pieces])
        if not np.all(corr > 0.5):
            return
        return (
            np.hstack([np.pad(p, 4, constant_values=255) for p in pieces]),
            len(pieces),
            dots,
        )

    def revise(text, score, seq):
        raw = seq
        seq = [q for q in seq if q[3] > 0.855]
        if not seq:
            return text, score
        confidence = float(np.mean([q for c, x, a, q in seq]))
        if confidence < 0.90:
            return text, score
        pos = [i for i, c in enumerate(text) if c.isalnum()]
        if len(pos) == len(seq):
            out = list(text)
            for j, (c, x, a, q) in zip(pos, seq):
                if (
                    q >= 0.88
                    and not (out[j].isdigit() and score > 0.85)
                    and (q > 0.915 or score < 0.94)
                ):
                    out[j] = c
            return "".join(out), score
        if len(seq) < len(raw) or len(seq) < 2:
            return text, score
        if confidence < 0.915 or (
            len(pos) > 0 and abs(len(pos) - len(seq)) > 2 and score > 0.73
        ):
            return text, score
        # Preserve edge punctuation, allow missing/repeated characters to be recovered.
        if len(pos) > len(seq) and (score > 0.94 or any(a.isdigit() for a in text)):
            return text, score
        if len(pos) < len(seq) and score > 0.95:
            return text, score
        if not len(pos) and len(seq) < 2:
            return text, score
        chunks = []
        p = 0
        for c, x, a, q in seq:
            if chunks and x - p >= 4:
                chunks.append(" ")
            chunks.append(c)
            p = x + a
        pre = text[: pos[0]] if pos else ""
        post = text[pos[-1] + 1 :] if pos else text
        return pre + "".join(chunks) + post, confidence

    class Hybrid(FastOCR):
        def __init__(self, l, folder, threads=2):
            super().__init__(l, folder, threads)
            if l == "zh":
                opt = rt.SessionOptions()
                opt.intra_op_num_threads = threads
                opt.add_session_config_entry("session.intra_op.allow_spinning", "0")
                self.cn = rt.InferenceSession(
                    str(model_root / "cn.onnx"),
                    sess_options=opt,
                    providers=["CPUExecutionProvider"],
                )
                self.v = (model_root / "label_cn.txt").read_text(
                    encoding="utf-8"
                ).splitlines() + [""]
            elif l == "ko":
                self.pen = Better()
                self.printed = Printed()

        def chinese(self, line):
            h, w = line.shape
            a = cv2.resize(
                line,
                (min(1536, max(24, round(w * 32 / h))), 32),
                interpolation=cv2.INTER_CUBIC,
            )
            inputs = {
                "x": a[None, None].astype("f") / 255,
                "input_lengths": np.int64([a.shape[1]]),
            }
            logits = self.cn.run(["logits"], inputs)[0][0]
            ids = logits.argmax(-1)
            ix = np.where((ids != len(self.v) - 1) & (ids != np.r_[-1, ids[:-1]]))[0]
            if not len(ix):
                return "", 0.0
            probs = np.exp(logits[ix] - logits[ix].max(-1, keepdims=True))
            return "".join(self.v[ids[i]] for i in ix).replace(
                "<space>", " "
            ).strip(), float((1 / probs.sum(-1)).mean())

        def before_ellipsis(self, line):
            """Read one ideograph without the adjacent dots being decoded as strokes."""
            h, w = line.shape
            if not (16 <= h <= 100 and h < w <= 3 * h):
                return
            ink = line < 140
            cols = np.flatnonzero(ink.any(0))
            parts = np.split(cols, np.flatnonzero(np.diff(cols) > 1) + 1)
            if len(parts) < 4:
                return
            tail = ""
            if (
                len(parts[-1]) <= 0.22 * h
                and np.ptp(np.flatnonzero(ink[:, parts[-1]].any(1))) > 0.48 * h
            ):
                ys = np.flatnonzero(ink[:, parts[-1]].any(1))
                if (np.diff(ys) > 1).sum() != 1:
                    return
                tail = "！"
                parts.pop()
            if (
                len(parts) < 4
                or not 0.50 * h <= parts[-4][-1] - cols[0] + 1 <= 1.15 * h
            ):
                return
            dots = parts[-3:]
            centers = []
            for part in dots:
                ys = np.flatnonzero(ink[:, part].any(1))
                if max(len(part), np.ptp(ys) + 1) > h * 0.22:
                    return
                centers.append(ys.mean())
            if (
                np.ptp(centers) > 0.09 * h
                or np.ptp(np.diff([x.mean() for x in dots])) > 0.13 * h
            ):
                return
            char = line[:, : dots[0][0] - 1]
            (a, qa), (b, qb) = [
                self.chinese(
                    cv2.resize(char, None, fx=f, fy=1, interpolation=cv2.INTER_CUBIC)
                )
                for f in (0.85, 1.15)
            ]
            if a == b and len(a) == 1 and "一" <= a <= "鿿" and min(qa, qb) > 0.90:
                return a + "…" + tail, min(qa, qb)

        def retry_rows(self, image, rect):
            """Recover tightly packed horizontal rows lost to a joined outline."""
            x, y, r, b = map(int, rect)
            a = image[y:b, x:r]
            if not a.size:
                return
            if a.ndim == 3:
                a = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
            if np.median(a) < 160:
                return
            ink = a < cv2.threshold(a, 0, 255, cv2.THRESH_OTSU)[0] + 1
            p = ink.sum(1).astype(float)
            runs = (ink[:, 1:] & ~ink[:, :-1]).sum(1)
            active = np.flatnonzero((p > 4) & (runs >= max(4, runs.max() * 0.28)))
            if len(active) < 32:
                return
            top, end = active[0], active[-1] + 1
            # Find a regular row pitch which crosses the least ink.
            choices = []
            for n in range(2, min(12, (end - top) // 14) + 1):
                step = (end - top) / n
                if step > 65:
                    continue
                cuts = [top]
                cost = []
                for center in np.linspace(top, end, n + 1)[1:-1]:
                    radius = max(1, int(step * 0.12))
                    ys = np.arange(round(center) - radius, round(center) + radius + 1)
                    z = (p[ys] + p[ys - 1]) / (2 * p[top:end].mean()) + (
                        (ys - center) / step
                    ) ** 2 * 4
                    cuts.append(ys[z.argmin()])
                    cost.append(z.min())
                choices.append((np.mean(cost) + 0.35 / n, cuts + [end]))
            if not choices:
                return
            loss, cuts = min(choices)
            if loss > 0.79:
                return
            strips = []
            polys = []
            for lo, hi in zip(cuts, cuts[1:]):
                xs = np.where(ink[lo:hi].sum(0) >= max(2, (hi - lo) * 0.12))[0]
                if not xs.size:
                    continue
                # Remove isolated pieces of the curved balloon outline.
                chunks = np.split(xs, np.where(np.diff(xs) > 0.6 * (hi - lo))[0] + 1)
                spans = [c for c in chunks if np.ptp(c) >= 0.42 * (hi - lo)]
                if spans:
                    xs = np.concatenate(spans)
                i, j = max(0, xs[0] - 1), xs[-1] + 2
                pad = max(2, round((hi - lo) * 0.16))
                strips.append(np.pad(a[lo:hi, i:j], pad, constant_values=255))
                polys.append(quad(x + i, y + lo, min(r, x + j), y + hi))
            keep = [
                (t, c, p)
                for (t, c), p in zip(self.recognize(strips), polys)
                if c > 0.45 and any("一" <= ch <= "鿿" for ch in t)
            ]
            if len(keep) < 2 or len(keep) < len(strips) * 0.7:
                return
            texts, conf, boxes = zip(*keep)
            if np.mean(conf) > 0.70:
                return "".join(texts), float(np.mean(conf)), list(boxes), list(texts)

        def read_page(self, image, rects):
            res = super().read_page(image, rects)
            if self.lang != "zh":
                return res
            for i, ((x, y, r, b), (s, q, polys, texts)) in enumerate(zip(rects, res)):
                if (
                    q < 0.55
                    and 42 <= b - y <= 480
                    and b - y < r - x <= 720
                    and len(polys) <= 1
                ):
                    candidate = self.retry_rows(image, (x, y, r, b))
                    if candidate and len(candidate[0]) > len(s):
                        res[i] = candidate
                        continue
                # Components touching the line boundary can be removed by border cleanup.
                if (
                    q >= 0.73
                    or not 1.18 * (b - y) < r - x < 300
                    or not 12 <= b - y <= 80
                ):
                    continue
                crop = image[max(0, int(y)) : int(b), max(0, int(x)) : int(r)]
                if not crop.size:
                    continue
                t, c = self.recognize([crop])[0]
                if c > 0.91 and sum(v.isalnum() for v in t) >= max(
                    1, sum(v.isalnum() for v in s)
                ):
                    res[i] = t, c, [np.float32([[x, y], [r, y], [r, b], [x, b]])], [t]
            return res

        def recognize(self, lines):
            out = super().recognize(lines)
            for i, (line, (s, q)) in enumerate(zip(lines, out)):
                if line.ndim == 3:
                    line = cv2.cvtColor(line, cv2.COLOR_BGR2GRAY)
                if self.lang in ("zh", "ko") and (q < 0.65 or len(s) < 3):
                    run = repeated(line)
                    if run:
                        strip, n, dots = run
                        if self.lang == "ko":
                            seq = self.pen.one(
                                np.pad(
                                    cv2.resize(strip, None, fx=0.48, fy=1),
                                    6,
                                    constant_values=255,
                                )
                            )
                            t = "".join(v[0] for v in seq)
                            c = min((v[3] for v in seq), default=0.0)
                        else:
                            t, c = self.chinese(strip)
                        if len(t) == n and len(set(t)) == 1 and c > 0.88:
                            out[i] = t + ("…" if dots >= 3 else ""), c
                            continue
                if self.lang == "zh":
                    h, w = line.shape
                    t, c = self.chinese(line)
                    count = lambda v: sum(a.isalnum() for a in v)
                    if q < 0.85 and count(s) <= 1 and count(t) <= 1:
                        recovered = self.before_ellipsis(line)
                        if recovered:
                            out[i] = recovered
                            continue
                    if q < 0.86 and h >= 12 and w < 720:
                        # Widen condensed characters and correct a mild oblique slant.
                        alt = cv2.warpAffine(
                            line,
                            np.float32([[1.30, 0.14, 0], [0, 1, 0]]),
                            (round(w * 1.3 + h * 0.14), h),
                            borderValue=255,
                        )
                        v, r = self.chinese(alt)
                        if count(v) and (r > c or not count(t)) and r >= 0.77:
                            t, c = v, r
                        if (
                            count(v)
                            and count(v) == count(t)
                            and t.strip("、 ") == v.strip("、 ")
                            and c > 0.91
                            and count(s) == count(t) + 1
                            and (t.endswith(("!", "！", "?", "？")) or s[:1].isdigit())
                        ):
                            out[i] = t, c
                            continue
                    if q < 0.85 and c < 0.85 and 12 <= h <= 30 and 45 <= w < 500:
                        compact = cv2.resize(
                            line, None, fx=0.85, fy=1, interpolation=cv2.INTER_CUBIC
                        )
                        v, r = self.chinese(compact)
                        if r > 0.95 and count(v) >= count(s):
                            t, c = v, r
                    # A kana/Hangul misread would discard the entire Chinese bubble.
                    if (
                        any("ぁ" <= ch <= "ヿ" or "가" <= ch <= "힣" for ch in s)
                        and c >= 0.82
                        and count(t) >= count(s)
                        and any("一" <= ch <= "鿿" for ch in t)
                    ):
                        out[i] = t, c
                        continue
                    if count(t) and (
                        (
                            c >= 0.87
                            and (q < 0.95 or c > 0.91)
                            and count(t) >= count(s)
                            and (count(t) == count(s) or c > q or q < 0.65)
                        )
                        or (
                            q < 0.7
                            and c > q + 0.12
                            and c > 0.77
                            and count(t) == count(s)
                        )
                    ):
                        out[i] = t, c
                if self.lang == "ko":
                    seq = self.pen.one(line)
                    h, w = line.shape
                    if (
                        q < 0.81
                        and h > 28
                        and w < 650
                        and (not seq or np.mean([v for _, _, _, v in seq]) < 0.85)
                    ):
                        # Thin heavy italic strokes at subpixel resolution.
                        scale = 3 if h <= 128 else 1
                        sz = max(2, round(h * scale * 0.034))
                        alt = cv2.warpAffine(
                            (
                                cv2.resize(
                                    line,
                                    (scale * w, scale * h),
                                    interpolation=cv2.INTER_CUBIC,
                                )
                                if scale > 1
                                else line
                            ),
                            np.float32([[1, 0.14, 0], [0, 1, 0]]),
                            (round(scale * (w + 0.14 * h)), scale * h),
                            borderValue=255,
                        )
                        thin = cv2.dilate(
                            alt, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (sz, sz))
                        )
                        if scale > 1:
                            thin = cv2.resize(
                                thin,
                                (round(w + 0.14 * h), h),
                                interpolation=cv2.INTER_AREA,
                            )
                        b = self.pen.one(thin)
                        if b and np.mean([v for _, _, _, v in b]) > 0.89:
                            seq = b
                    out[i] = revise(s, q, seq)
                    if not seq:
                        out[i] = self.printed.read(line, s), q
            return out

        def regions(self, image, rects):
            results = []
            for text, score, polys, lines in self.read_page(image, rects):
                if not text:
                    results.append(("", [], [], [], []))
                else:
                    results.append(
                        (text, polys, [0.0] * len(polys), lines, [0] * len(polys))
                    )
            return results

    return Hybrid(language, model_root, threads)
