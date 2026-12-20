# Shared by the runtime and fetch_models.yml. Only standard library imports here.
_HYBRID_FILES = {
    "CnOCR-LICENSE.txt": (
        "zh",
        "a7007c408272fd87cee9ce5071057963294acc264fa770497d40309ce4829dbf",
        "https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/main/.github/ocr/CnOCR-LICENSE.txt",
    ),
    "Nanum-OFL.txt": (
        "ko",
        "eeacf16032901d0ed0456876ec77b8f0fda6b3fecec7d972f8543eb602e6c30f",
        "https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/main/.github/ocr/Nanum-OFL.txt",
    ),
    "Noto-OFL.txt": (
        "ko zh",
        "6a73f9541c2de74158c0e7cf6b0a58ef774f5a780bf191f2d7ec9cc53efe2bf2",
        "https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/main/.github/ocr/Noto-OFL.txt",
    ),
    "OCRia-LICENSE.txt": (
        "en ko ja zh",
        "e371da791402bf9595ecf02adc455905ae453225a978024b9ebe5da9979b16cd",
        "https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/main/.github/ocr/OCRia-LICENSE.txt",
    ),
    "TinyManga-LICENSE.txt": (
        "ja",
        "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
        "https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/main/.github/ocr/TinyManga-LICENSE.txt",
    ),
    "ng.npz": (
        "ko",
        "c7ba15c5ff98c96f8c7fbae4dbeb227c2fbfed9e1e5899cb37eeea1a2ae26bac",
        "https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/main/.github/ocr/ng.npz",
    ),
    "print.npz": (
        "ko",
        "74fda256b12f1f93909d50ce1c71a30ab9819f29faab84b8b20388855287cbe2",
        "https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/main/.github/ocr/print.npz",
    ),
    "decoder_quantized.onnx": (
        "ja",
        "b73d381814ee568151572a547a5126d4336484f9ca6ff7094dd6e98e17341b34",
        "https://huggingface.co/tinylens/tiny-manga-ocr-base/resolve/main/onnx/decoder_quantized.onnx",
    ),
    "encoder_quantized.onnx": (
        "ja",
        "81d3595b7a34f12fdb185ae7dc5cb20377823f4bcba6c770d4309781d5c7c2f6",
        "https://huggingface.co/tinylens/tiny-manga-ocr-base/resolve/main/onnx/encoder_quantized.onnx",
    ),
    "rec_cjk.charset.json": (
        "ko ja zh",
        "0e48eca81c1c0afa5a3e081fdf5fcbdc669e746e7e0a7f264e85ac76c496035b",
        "https://huggingface.co/llamaindex/OCRia-nano/resolve/main/rec_cjk.charset.json",
    ),
    "rec_cjk.onnx": (
        "ko ja zh",
        "075fc393410aaa706f1230932e83550c20bcb86ef09f6d37711c705befa0997b",
        "https://huggingface.co/llamaindex/OCRia-nano/resolve/main/rec_cjk.onnx",
    ),
    "rec_latin.charset.json": (
        "en",
        "28750343723775058ac5f5455bca5d23bd31a9f93d887ae70260e3ac029988d0",
        "https://huggingface.co/llamaindex/OCRia-nano/resolve/main/rec_latin.charset.json",
    ),
    "rec_latin.onnx": (
        "en",
        "98c4d195af6f9926c96ee0d7c87f5d0dea77f9b868ffb5cba79a616fc5483cc8",
        "https://huggingface.co/llamaindex/OCRia-nano/resolve/main/rec_latin.onnx",
    ),
    "Mozc-LICENSE.txt": (
        "ja",
        "60d4b0129152163feb73eb3879aef39b3a5f0ac6656561b20407a5b9c17f03cf",
        "https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/main/.github/ocr/Mozc-LICENSE.txt",
    ),
    "ja-compounds.txt": (
        "ja",
        "0155f2314c7c2e0462939d4fbdec50f247426795928e5360ae9ffa62e93a5df0",
        "https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/main/.github/ocr/ja-compounds.txt",
    ),
    "vocab.json": (
        "ja",
        "edee83dd448425ef4de06704e0bc4e18ee8970a502a4b3a0913bd6e7085dc951",
        "https://huggingface.co/tinylens/tiny-manga-ocr-base/resolve/main/onnx/vocab.json",
    ),
    "label_cn.txt": (
        "zh",
        "ceb1c66c063f6ba9fb2aec89ff2531443d3a77374806e66f5cf4cafefcd8090c",
        "https://raw.githubusercontent.com/breezedeus/CnOCR/master/cnocr/label_cn.txt",
    ),
    "han.npz": (
        "zh",
        "ec6e35064f6d2883e6b0114116b86268c13990f9e7ad15b078b046d02032a9a2",
        "https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/main/.github/ocr/han.npz",
    ),
    "cn.onnx": (
        "zh",
        "338ca9309cbe7bc1d7bc74d276d7edf190ed2ad882abf268f87dc75a0ddf0913",
        "https://huggingface.co/breezedeus/cnstd-cnocr-models/resolve/main/models/cnocr/2.3/densenet_lite_136-gru-onnx.zip",
    ),
}
_HYBRID_PREFIX = "hybrid-v1-"
_HYBRID_RELEASE = (
    "https://github.com/amirwolf512k/Manga-AutoTranslate/releases/download/models/"
)


def _hybrid_models(folder, lang, *, mirror=False, source_dir=None):
    """Populate only this recognizer's dependencies, atomically, even across jobs."""
    import hashlib
    import os
    from pathlib import Path
    import shutil
    import tempfile
    import urllib.request
    import zipfile
    import time

    def digest(path):
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(262144), b""):
                h.update(chunk)
        return h.hexdigest()

    root = Path(folder)
    root.mkdir(exist_ok=True, parents=True)
    for name, (langs, sha, url) in _HYBRID_FILES.items():
        if lang not in langs.split():
            continue
        asset = _HYBRID_PREFIX + name
        dest = root / (asset if mirror else name)
        if dest.is_file() and digest(dest) == sha:
            continue
        urls = [url] if mirror else [_HYBRID_RELEASE + asset, url]
        if source_dir and (Path(source_dir) / name).is_file():
            urls = [(Path(source_dir) / name).resolve().as_uri()]
        print("[Hybrid OCR]", asset, flush=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            tmpfile = Path(tmp) / name
            for index, src in enumerate(urls + [urls[-1]]):
                try:
                    if index == len(urls):
                        time.sleep(1)
                    archive = src.endswith(".zip")
                    target = Path(tmp) / "cn.zip" if archive else tmpfile
                    req = urllib.request.Request(
                        src, headers={"User-Agent": "Manga-AutoTranslate"}
                    )
                    with urllib.request.urlopen(
                        req, timeout=45
                    ) as response, target.open("wb") as stream:
                        for chunk in iter(lambda: response.read(262144), b""):
                            stream.write(chunk)
                            if stream.tell() > 32 * 1024 * 1024:
                                raise ValueError("Oversized Hybrid OCR file")
                    if archive:
                        if (
                            digest(target)
                            != "44a92fbaea5f3df2f9dcc63ba17af0e9fc8b208027ff33578e5e7e7fe09b56e2"
                        ):
                            raise ValueError("Unexpected CnOCR archive")
                        with zipfile.ZipFile(target) as z, z.open(
                            "densenet_lite_136-gru/cnocr-v2.3-densenet_lite_136-gru-epoch=004-ft-model.onnx"
                        ) as f, tmpfile.open("wb") as out:
                            shutil.copyfileobj(f, out)
                    if digest(tmpfile) != sha:
                        raise ValueError("SHA-256 mismatch")
                    os.replace(tmpfile, dest)
                    break
                except Exception as exc:
                    if index == len(urls):
                        raise RuntimeError(f"Hybrid OCR: {name} ({exc})") from exc
    return root
