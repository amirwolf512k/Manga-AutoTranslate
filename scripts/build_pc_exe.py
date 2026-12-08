#!/usr/bin/env python3
"""ساختِ MangaTranslator-PC.exe — دو مرحله:

۱) pc/launcher.ps1 → base64(UTF-16LE بدونِ BOM) → pc/launcher_b64.h
   (BOM را خودِ launcher.c جلویِ بایتها میگذارد.)
۲) کامپایلِ pc/launcher.c با اولین کامپایلرِ موجود:
   x86_64-w64-mingw32-gcc → clang → MSVC (cl) — اگر هیچکدام نبود،
   فقط هدر ساخته میشود و پیامِ راهنما چاپ میگردد.

مثال:
  python3 scripts/build_pc_exe.py
  python3 scripts/build_pc_exe.py --out dist/MangaTranslator-PC.exe
"""
import argparse
import base64
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PS1 = os.path.join(ROOT, "pc", "launcher.ps1")
HEADER = os.path.join(ROOT, "pc", "launcher_b64.h")
SRC_C = os.path.join(ROOT, "pc", "launcher.c")


def gen_header() -> str:
    with open(PS1, "r", encoding="utf-8", newline="") as f:
        src = f.read()
    # نرمالسازی: بدونِ BOM، خطِ آخر با \n (پاورشل \r\n هم میپذیرد)
    if src.startswith("\ufeff"):
        src = src[1:]
    raw = src.encode("utf-16-le")
    b64 = base64.b64encode(raw).decode("ascii")
    lines = [b64[i:i + 96] for i in range(0, len(b64), 96)]
    body = "\n".join('"%s"' % ln for ln in lines)
    out = ("/* خودکار ساخته شده توسط scripts/build_pc_exe.py — دستی ویرایش"
           " نکن */\n#ifndef LAUNCHER_B64_H\n#define LAUNCHER_B64_H\n"
           "static const char PS_B64[] =\n%s;\n"
           "#endif\n" % body)
    with open(HEADER, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    return HEADER


def find_compiler():
    for cc in ("x86_64-w64-mingw32-gcc", "i686-w64-mingw32-gcc"):
        p = shutil.which(cc)
        if p:
            return [p, "-O2", "-s", "-Wall", "-municode"], cc
    clang = shutil.which("clang")
    if clang:
        return [clang, "--target=x86_64-w64-mingw32", "-O2", "-s", "-Wall"], clang
    # zig از pip — بدونِ mingw هم کراس‌کامپایل میکند (CI هم از zig استفاده میکند)
    py = shutil.which("python3") or shutil.which("python")
    if py:
        try:
            r = subprocess.run([py, "-c", "import ziglang"], capture_output=True)
            if r.returncode == 0:
                return [py, "-m", "ziglang", "cc", "-target",
                        "x86_64-windows-gnu", "-O2", "-s", "-Wall"], "zig(cc)"
        except Exception:
            pass
    cl = shutil.which("cl")
    if cl:
        return [cl, "/O2", "/W4"], "cl"
    return None, None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(
        os.path.dirname(HEADER), "MangaTranslator-PC.exe"))
    args = ap.parse_args()
    if not os.path.isfile(PS1):
        sys.exit("[X] %s پیدا نشد" % PS1)
    hdr = gen_header()
    print("[OK] %s ساخته شد" % os.path.relpath(hdr, ROOT))
    if not os.path.isfile(SRC_C):
        sys.exit("[X] %s پیدا نشد" % SRC_C)
    cmd, name = find_compiler()
    if not cmd:
        print("[!] کامپایلرِ ویندوز (mingw/clang/cl/zig) پیدا نشد — فقط هدر"
              " ساخته شد. برای exe:")
        print("    pip install ziglang")
        print("    python3 scripts/build_pc_exe.py")
        print("    (یا رویِ ویندوز: x86_64-w64-mingw32-gcc pc/launcher.c"
              " -O2 -s -o MangaTranslator-PC.exe)")
        return 0
    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)
    r = subprocess.run(cmd + [SRC_C, "-o", args.out])
    if r.returncode != 0 or not os.path.isfile(args.out):
        sys.exit("[X] کامپایل با %s شکست خورد" % name)
    print("[OK] %s ساخته شد (%.1f KB، کامپایلر: %s)"
          % (os.path.relpath(args.out, ROOT),
             os.path.getsize(args.out) / 1024.0, name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
