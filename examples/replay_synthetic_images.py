"""Compute two deliberately different classical image scores on the same committed PNGs."""

import argparse
import csv
import hashlib
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent / "synthetic_images"


def infer(image, reference, variant, candidate):
    residual = ImageChops.difference(image.convert("L"), reference.convert("L"))
    width, height = residual.size
    # Candidate preprocessing clips the glossy station's right edge.
    if candidate and variant == "gloss":
        width = 235
    pixels = residual.load()
    peak = 0.0
    for y in range(48, height - 56, 8):
        for x in range(48, width - 16, 8):
            mean = (
                sum(
                    pixels[xx, yy] for yy in range(y, y + 12) for xx in range(x, x + 12)
                )
                / 144
            )
            peak = max(peak, mean)
    return min(1, peak / (40 if candidate else 110))


def replay(output: Path):
    output.mkdir(parents=True, exist_ok=True)
    with (ROOT / "manifest.csv").open(newline="", encoding="utf-8") as stream:
        cases = list(csv.DictReader(stream))
    for candidate in (False, True):
        rows = []
        for case in cases:
            path = ROOT / case["image"]
            with (
                Image.open(path) as image,
                Image.open(ROOT / case["reference"]) as reference,
            ):
                score = infer(image, reference, case["variant"], candidate)
            rows.append(
                {
                    k: case[k]
                    for k in (
                        "inspection_id",
                        "part_id",
                        "station",
                        "variant",
                        "label",
                        "split",
                    )
                }
                | {
                    "model_version": "crop-v2" if candidate else "full-field-v1",
                    "score": f"{score:.8f}",
                    "latency_ms": 22
                    if candidate
                    else 26,  # scenario timing, not a device benchmark
                    "evidence_ref": f"examples/synthetic_images/{case['image']}",
                    "image_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
        target = output / ("candidate.csv" if candidate else "baseline.csv")
        with target.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(
                stream, fieldnames=list(rows[0]), lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    replay(args.out)
