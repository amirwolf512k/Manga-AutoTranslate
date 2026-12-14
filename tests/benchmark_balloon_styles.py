"""Measure classification at hand-marked locations on the 554px balloon sheet.

This is a visual regression fixture, not a test of automatic detection or OCR.
The reference is supplied separately and is never downloaded by this script.
"""

import argparse
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manga as m

# Expected style, left, top, width, height
boxes = [
    ("shout", 12, 25, 54, 54),
    ("shout", 8, 81, 120, 110),
    ("shout", 28, 183, 147, 117),
    ("sun_thought", 74, 17, 73, 68),
    ("sun_thought", 151, 19, 126, 130),
    ("broadcast", 278, 13, 61, 58),
    ("broadcast", 342, 15, 106, 82),
    ("broadcast", 453, 15, 91, 106),
    ("thought", 289, 83, 42, 42),
    ("thought", 331, 101, 105, 82),
    ("thought", 254, 152, 85, 100),
    ("fear", 175, 161, 69, 87),
    ("normal", 347, 207, 44, 59),
    ("normal", 402, 127, 137, 148),
    ("normal", 495, 234, 40, 39),
    ("comedy_shout", 22, 307, 127, 107),
    ("comedy_shout", 154, 257, 104, 104),
    ("comedy_shout", 79, 371, 165, 154),
    ("normal", 263, 270, 84, 98),
    ("normal", 353, 281, 83, 94),
    ("normal", 437, 282, 105, 78),
    ("normal", 365, 374, 172, 68),
    ("whisper", 261, 380, 44, 44),
    ("whisper", 249, 438, 75, 97),
    ("thought", 310, 400, 48, 48),
    ("thought", 334, 449, 116, 82),
    ("thought", 455, 446, 84, 96),
]


def run(ref, scale=1, letters=False):
    im = cv2.resize(ref, None, fx=scale, fy=scale)
    regs = []
    for i, (expect, x, y, w, h) in enumerate(boxes):
        x, y, w, h = [v * scale for v in (x, y, w, h)]
        cx, cy = x + w // 2, y + h // 2
        poly = np.array(
            [
                [cx - w // 5, cy - h // 8],
                [cx + w // 5, cy - h // 8],
                [cx + w // 5, cy + h // 8],
                [cx - w // 5, cy + h // 8],
            ]
        )
        if letters:
            cv2.putText(
                im,
                "Hi",
                (cx - w // 8, cy + h // 14),
                0,
                min(w, h) / 150,
                (0, 0, 0),
                scale,
                cv2.LINE_AA,
            )
        regs.append(
            m.TextRegion(
                i,
                [poly],
                "Hi",
                rect=(x, y, w, h),
                ocr_polys=[poly] if letters else [],
                det_class="text_bubble",
            )
        )
    clf = m.BalloonToneClassifier()
    out = [clf.classify_region(im, r) for r in regs]

    misses = [
        (i, b[0], actual)
        for i, (b, actual) in enumerate(zip(boxes, out))
        if b[0] != actual
    ]
    print(
        f"{scale}x, letters={letters}: {len(boxes) - len(misses)}/{len(boxes)} matches"
    )
    for i, wanted, actual in misses:
        print(f"  box {i}: expected {wanted}, got {actual}")
    return len(misses)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", help="Original 554 x 554 balloon reference")
    args = parser.parse_args()
    ref = cv2.imread(args.image)
    if ref is None or ref.shape[:2] != (554, 554):
        parser.error("Supply the original 554 x 554 reference image.")
    failures = 0
    for scale in (1, 3):
        for letters in (False, True):
            misses = run(ref, scale, letters)
            failures += max(0, misses - (1 if scale == 3 else 0))
    sys.exit(int(failures > 0))
