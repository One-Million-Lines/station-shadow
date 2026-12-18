"""Produce two illustrative challenger prediction exports from the baseline."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def generate():
    with (ROOT / "baseline.csv").open(encoding="utf-8", newline="") as f:
        baseline = list(csv.DictReader(f))
    for scenario in ("regression", "passing", "unlabeled"):
        rows = []
        for row in baseline:
            row = dict(row)
            idx = (int(row["part_id"].split("-")[-1]) - 1) % 40
            row["model_version"] = f"candidate-{scenario}-v2"
            if row["label"] == "defective":
                row["score"] = "0.85"
                # The aggregate improves, but station 3 falls below the baseline.
                if scenario == "regression" and row["station"] == "ST-03" and idx < 3:
                    row["score"] = "0.15"
            if scenario == "unlabeled" and row["station"] == "ST-03":
                row["label"] = "unknown"
            row["latency_ms"] = str(int(row["latency_ms"]) + 5)
            rows.append(row)
        with (ROOT / f"{scenario}.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    generate()
