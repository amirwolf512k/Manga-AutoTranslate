"""Reproduce the exact release assets used by the app, without importing manga.py."""
from pathlib import Path
import runpy
import sys

root = Path(__file__).resolve().parents[2]
models = runpy.run_path(str(root / "manga_sections/32_hybrid_models.py"))
for lang in ("en", "zh", "ko", "ja"):
    models["_hybrid_models"](sys.argv[1], lang, mirror=True, source_dir=Path(__file__).parent)
