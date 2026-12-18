"""Generate paired housings showing a candidate's station-specific crop regression."""

import csv
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent / "synthetic_images"
W, H = 320, 240


def housing(variant, seed, defect=None):
    rng = random.Random(seed)
    gloss = variant == "gloss"
    img = Image.new("RGB", (W, H))
    pixels = []
    for y in range(H):
        for x in range(W):
            light = 18 + 10 * (1 - y / H)
            if 25 < x < W - 25 and 25 < y < H - 25:
                light = (
                    56
                    + 18 * (1 - y / H)
                    + (32 * math.exp(-(((x - 195) / 50) ** 2)) if gloss else 0)
                )
            value = int(max(0, min(255, light + rng.gauss(0, 1.4))))
            pixels.append((value, value + 3, value + 5))
    img.putdata(pixels)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(
        (25, 25, W - 25, H - 25), radius=13, outline=(142, 145, 148), width=3
    )
    d.rounded_rectangle(
        (42, 46, W - 42, H - 46), radius=7, outline=(94, 99, 103), width=2
    )
    for x, y in ((47, 47), (W - 47, 47), (47, H - 47), (W - 47, H - 47)):
        d.ellipse(
            (x - 8, y - 8, x + 8, y + 8),
            fill=(142, 147, 150),
            outline=(185, 191, 193),
            width=2,
        )
        d.line((x - 4, y - 4, x + 4, y + 4), fill=(38, 40, 42), width=2)
    for y in (85, 110, 135):
        d.rounded_rectangle(
            (63, y, 104, y + 9), radius=3, fill=(23, 30, 32), outline=(99, 105, 107)
        )
    d.rounded_rectangle((124, 70, 195, 161), radius=4, outline=(103, 109, 112), width=2)
    d.line((130, 74, 187, 74), fill=(145, 147, 147), width=2)
    if defect:
        box, level = defect
        x, y = box
        # Bright material abrasion on the housing surface.
        base = img.getpixel((x, y))[0]
        bright = min(255, base + level)
        d.polygon(
            [
                (x + 1, y + 5),
                (x + 9, y + 1),
                (x + 21, y + 3),
                (x + 30, y + 10),
                (x + 26, y + 23),
                (x + 15, y + 28),
                (x + 3, y + 21),
            ],
            fill=(bright, bright, bright),
        )
        for j in range(5):
            d.line(
                (x + 5 + j * 3, y + 6, x + 9 + j * 3, y + 22),
                fill=(max(0, bright - 6),) * 3,
                width=1,
            )
    return img


def generate():
    ROOT.mkdir(parents=True, exist_ok=True)
    data = []
    for station, variant in (("ST-01", "matte"), ("ST-02", "gloss")):
        ref = f"reference-{variant}.png"
        housing(variant, 101).save(ROOT / ref)
        for i in range(8):
            defect = None
            if i >= 4:
                # Three matte defects are subtle; one glossy defect is beyond the candidate crop.
                x = 250 if variant == "gloss" and i == 7 else 145
                y = 95 if i % 2 == 0 else 129
                level = 35 if variant == "matte" and i < 7 else 117
                defect = ((x, y), level)
            key = f"{variant}-{i:02}"
            name = f"{key}.png"
            housing(variant, 1000 + i, defect).save(ROOT / name)
            data.append(
                {
                    "inspection_id": key,
                    "part_id": "HOUSING-" + key,
                    "station": station,
                    "variant": variant,
                    "label": "defective" if defect else "good",
                    "image": name,
                    "reference": ref,
                    "split": "test",
                }
            )
    with (ROOT / "manifest.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    policy = {
        "version": "synthetic-crop-regression",
        "review_at": 0.4,
        "reject_at": 0.8,
        "max_recall_drop": 0,
        "max_false_reject_increase": 0,
        "max_review_increase": 0.5,
        "max_p95_ms": 100,
        "min_defective": 4,
        "min_good": 4,
    }
    (ROOT / "policy.json").write_text(json.dumps(policy, indent=2) + "\n")


if __name__ == "__main__":
    generate()
