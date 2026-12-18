import csv
from pathlib import Path
import tempfile
import unittest

from station_shadow.compare import compare
from station_shadow.rehearsal import rehearse

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "examples/baseline.csv"
POLICY = ROOT / "examples/policy.json"


class ShadowTests(unittest.TestCase):
    def test_hidden_regression_blocks_release(self):
        with tempfile.TemporaryDirectory() as folder:
            result = compare(BASELINE, ROOT / "examples/regression.csv", POLICY, Path(folder))
            self.assertEqual(result["decision"], "BLOCK")
            overall = result["groups"][0]
            self.assertGreater(overall["candidate"]["defect_interception"], overall["baseline"]["defect_interception"])
            self.assertEqual(result["reasons"], ["ST-03 / gloss: defect_interception_regression"])

    def test_passing_and_rollback(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            result = compare(BASELINE, ROOT / "examples/passing.csv", POLICY, root)
            self.assertEqual(result["decision"], "PASS")
            restored = rehearse(BASELINE, ROOT / "examples/passing.csv", POLICY, root / "rollback")
            self.assertEqual(restored["original"], restored["restored"])
            self.assertTrue(restored["verified"])

    def test_inadequate_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            result = compare(BASELINE, ROOT / "examples/unlabeled.csv", POLICY, Path(folder))
            self.assertEqual(result["decision"], "BLOCK")
            self.assertEqual(len(result["context_mismatches"]), 40)

    def test_unpaired_and_errors_block_release(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with (ROOT / "examples/passing.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            rows.pop()
            rows[0]["score"] = ""
            path = root / "partial.csv"
            with path.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            result = compare(BASELINE, path, POLICY, root / "result")
            self.assertEqual(result["decision"], "BLOCK")
            self.assertIn("unpaired_or_inconsistent_frames", result["reasons"])
            self.assertIn("Overall: inference_or_timing_error", result["reasons"])


if __name__ == "__main__":
    unittest.main()
