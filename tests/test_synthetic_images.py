"""Actual image replays reproduce the aggregate improvement and station regression."""

import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from station_shadow.compare import compare

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "examples/synthetic_images"


class ImageShadowTests(unittest.TestCase):
    def test_same_capture_regression(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "examples/replay_synthetic_images.py"),
                    "--out",
                    str(output),
                ],
                check=True,
            )
            self.assertEqual(
                (output / "baseline.csv").read_bytes(),
                (FIXTURES / "baseline.csv").read_bytes(),
            )
            self.assertEqual(
                (output / "candidate.csv").read_bytes(),
                (FIXTURES / "candidate.csv").read_bytes(),
            )
            result = compare(
                output / "baseline.csv",
                output / "candidate.csv",
                FIXTURES / "policy.json",
                output / "report",
            )
            self.assertEqual(result["paired_frames"], 16)
            self.assertEqual(result["decision"], "BLOCK")
            self.assertEqual(
                result["reasons"], ["ST-02 / gloss: defect_interception_regression"]
            )
            self.assertGreater(
                result["groups"][0]["candidate"]["defect_interception"],
                result["groups"][0]["baseline"]["defect_interception"],
            )
            self.assertIn(
                "gloss-07", {r["inspection_id"] for r in result["disagreements"]}
            )
            with (output / "candidate.csv").open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            rows[0]["image_sha256"] = "0" * 64
            with (output / "candidate.csv").open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            mismatched = compare(
                output / "baseline.csv",
                output / "candidate.csv",
                FIXTURES / "policy.json",
                output / "mismatch",
            )
            self.assertIn(rows[0]["inspection_id"], mismatched["context_mismatches"])


if __name__ == "__main__":
    unittest.main()
