"""Rebuild the Chinese glyph index using the OFL Noto CJK fonts.

Run with the system Noto Serif and Sans CJK Regular TTC files installed.
After regeneration, update the digest in manga_sections/32_hybrid_models.py.
"""

from pathlib import Path
import cv2
import numpy as np
from PIL import ImageFont


def render(font):
    face = ImageFont.truetype(str(font), 32, index=2)
    for code in range(0x4E00, 0xA000):
        mask = face.getmask(chr(code), mode="L")
        image = np.asarray(mask, dtype=np.uint8).reshape(mask.size[::-1])
        x, y, w, h = cv2.boundingRect((image > 90).astype(np.uint8))
        if not w or not h:
            yield np.zeros((16, 16), np.uint8)
            continue
        yield cv2.resize(
            image[y : y + h, x : x + w], (16, 16), interpolation=cv2.INTER_AREA
        )


if __name__ == "__main__":
    fonts = Path("/usr/share/fonts/opentype/noto")
    glyphs = np.array(
        [
            list(render(fonts / f"Noto{style}CJK-Regular.ttc"))
            for style in ("Serif", "Sans")
        ]
    )
    levels = np.rint(glyphs / 255 * 3).astype(np.uint8).reshape(-1, 4)
    packed = np.bitwise_or.reduce(levels << np.arange(0, 8, 2, dtype=np.uint8), axis=1)
    np.savez_compressed(Path(__file__).with_name("han.npz"), patterns=packed)
