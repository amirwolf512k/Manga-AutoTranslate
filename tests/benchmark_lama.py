"""Run from the project root with python tests/benchmark_lama.py ci_imgs results."""
import argparse
import csv
import os
import sys
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import manga


def language(path):
    # These are the filenames in the upstream ci_imgs collection.
    for prefix, lang in (("232264684-", "ja"), ("lang_ja", "ja"), ("lang_ko", "ko"),
                         ("lang_zh", "zh"), ("IMG_20260929_", "zh"), ("up0929_zh", "zh")):
        if path.name.startswith(prefix):
            return lang
    return "en"


def main():
    parser = argparse.ArgumentParser(description="Benchmark CPU OCR and LaMa ONNX on ci_imgs.")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--side", type=int, choices=(192, 256), default=192)
    parser.add_argument("--hybrid", action="store_true", help="Allow direct fill on plain backgrounds")
    args = parser.parse_args()
    pages = sorted(p for p in args.source.rglob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".webp", ".png"))
    if not pages or args.output.resolve().is_relative_to(args.source.resolve()):
        parser.error("Use a non-empty source and a separate output folder outside it")
    os.environ.update(MANGA_LAMA_ALL="0" if args.hybrid else "1", MANGA_LAMA_BACKEND="onnx",
                      MANGA_LAMA_CPU_SIDE=str(args.side), MANGA_LAMA_PATCH_SIDE="0")
    args.output.mkdir(exist_ok=True, parents=True)
    model = None
    with (args.output / "timing.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["file", "lang", "extract_s", "clean_s", "regions", "onnx_calls", "fill", "fallback", "skip"])
        for lang in ("en", "zh", "ja", "ko"):
            group = [p for p in pages if language(p) == lang]
            if not group:
                continue
            tr = manga.MangaTranslator("", provider="ollama", device_pref="cpu", fake_translate=True,
                                       font_path=str(ROOT / "fonts/Vazirmatn-Regular.ttf"),
                                       clean_method="lama-manga", ocr_langs=[lang])
            tr._ocr_img_parallel = True
            if model is None:
                model = tr._get_lama()
                if not isinstance(model, manga.LamaMangaONNX) or model.session.get_providers() != ["CPUExecutionProvider"]:
                    raise RuntimeError("The benchmark requires LaMa-Manga ONNX on CPU")
            tr._lama = model
            for path in group:
                page = cv2.imread(str(path))
                if page is None:
                    raise ValueError(f"Cannot read {path}")
                start = perf_counter()
                regions, _, ctx = tr.extract_regions_phase(page)
                elapsed = perf_counter() - start
                selected = [r for r in regions if r.kind == "dialogue" and r.source_text.strip() and not r.no_touch]
                tags = []
                original = tr._cc_clean_job

                def record(out, job):
                    tag = original(out, job)
                    tags.append(tag)
                    return tag

                with patch.object(tr, "_cc_clean_job", record), patch.object(model, "_run_tensors", wraps=model._run_tensors) as run:
                    start = perf_counter()
                    result = tr.clean_image(page, selected, page_boxes=ctx["boxes"])
                    cleaned = perf_counter() - start
                relative = path.relative_to(args.source)
                dest = args.output / relative.with_suffix(".png")
                dest.parent.mkdir(exist_ok=True, parents=True)
                if not cv2.imwrite(str(dest), result):
                    raise OSError(dest)
                writer.writerow([str(relative), lang, round(elapsed, 4), round(cleaned, 4),
                                 len(tags), run.call_count, tags.count("bgfill"), tags.count("telea"), tags.count("skip")])
                stream.flush()
                if not args.hybrid and (len(tags) != tags.count("lama") or run.call_count != len(tags)):
                    raise RuntimeError(f"Incomplete ONNX cleanup for {relative}: {tags}")
            del tr


if __name__ == "__main__":
    main()
