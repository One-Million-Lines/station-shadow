"""Paired replay and conservative candidate release gates."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .common import digest, metric, number, percentile, ratio, read_csv, read_json, report, table, text, write_json

FIELDS = {"inspection_id", "part_id", "station", "variant", "model_version", "split", "score", "label", "latency_ms"}
CONTEXT = ("part_id", "station", "variant", "split", "label")


@dataclass(frozen=True)
class Limits:
    review_at: float
    reject_at: float
    max_recall_drop: float
    max_false_reject_increase: float
    max_review_increase: float
    max_p95_ms: float
    min_defective: int
    min_good: int

    @classmethod
    def load(cls, policy: dict) -> Limits:
        values = {key: number(policy[key], key, 0, 1) for key in
                  ("review_at", "reject_at", "max_recall_drop", "max_false_reject_increase", "max_review_increase")}
        if values["review_at"] >= values["reject_at"]:
            raise ValueError("review_at must precede reject_at")
        for key in ("min_defective", "min_good"):
            minimum = number(policy[key], key, 1)
            if not minimum.is_integer():
                raise ValueError(f"{key} must be integer")
            values[key] = int(minimum)
        values["max_p95_ms"] = number(policy["max_p95_ms"], "max_p95_ms", 0.001)
        return cls(**values)

    def route(self, score: float | None) -> str:
        if score is None:
            return "error"
        return "reject" if score >= self.reject_at else "review" if score >= self.review_at else "pass"


def load_predictions(path: Path, limits: Limits) -> dict[str, dict]:
    raw = read_csv(path)
    if not raw or FIELDS - raw[0].keys():
        raise ValueError(f"{path}: requires {', '.join(sorted(FIELDS))}")
    rows = {}
    for row in raw:
        key = row["inspection_id"]
        if not key or key in rows:
            raise ValueError(f"{path}: empty or duplicate inspection_id {key}")
        if any(not row[field].strip() for field in FIELDS - {"score", "label", "latency_ms"}):
            raise ValueError(f"{key}: missing required context")
        label = row["label"].strip().lower() or "unknown"
        if label not in ("good", "defective", "unknown"):
            raise ValueError(f"{key}: invalid label")
        try:
            score = number(row["score"], "score", 0, 1)
        except ValueError:
            score = None
        try:
            timing = number(row["latency_ms"], "latency_ms")
        except ValueError:
            timing = None
        rows[key] = {**row, "label": label, "score": score, "latency_ms": timing,
                     "route": limits.route(score) if timing is not None else "error"}
    if len({r["model_version"] for r in rows.values()}) != 1:
        raise ValueError(f"{path}: expected one model version")
    if len({r["split"] for r in rows.values()}) != 1:
        raise ValueError(f"{path}: expected one evaluation split")
    return rows


def metrics(rows: list[dict]) -> dict:
    defects = [r for r in rows if r["label"] == "defective"]
    good = [r for r in rows if r["label"] == "good"]
    durations = [r["latency_ms"] for r in rows if r["latency_ms"] is not None]
    return {"count": len(rows), "defective": len(defects), "good": len(good),
            "unknown": len(rows) - len(defects) - len(good),
            "defect_interception": ratio(sum(r["route"] in ("review", "reject") for r in defects), len(defects)),
            "false_reject_rate": ratio(sum(r["route"] == "reject" for r in good), len(good)),
            "review_rate": ratio(sum(r["route"] == "review" for r in rows), len(rows)),
            "errors": sum(r["route"] == "error" for r in rows),
            "p95_ms": percentile(durations, 0.95)}


def check_group(name: str, pairs: list[tuple[dict, dict]], limits: Limits) -> dict:
    current, candidate = (metrics([pair[i] for pair in pairs]) for i in (0, 1))
    findings = []
    if current["defective"] < limits.min_defective or current["good"] < limits.min_good:
        findings.append("insufficient_labeled_support")
    if current["unknown"]:
        findings.append("missing_ground_truth")
    if current["errors"] or candidate["errors"]:
        findings.append("inference_or_timing_error")
    for measure, allowed, direction in (
        ("defect_interception", limits.max_recall_drop, -1),
        ("false_reject_rate", limits.max_false_reject_increase, 1),
        ("review_rate", limits.max_review_increase, 1),
    ):
        a, b = current[measure], candidate[measure]
        if a is not None and b is not None and direction * (b - a) > allowed + 1e-12:
            findings.append(measure + "_regression")
    if candidate["p95_ms"] is None or candidate["p95_ms"] > limits.max_p95_ms:
        findings.append("latency_budget")
    return {"group": name, "baseline": current, "candidate": candidate, "findings": findings}


def compare(baseline_path: Path, candidate_path: Path, policy_path: Path, output: Path) -> dict[str, Any]:
    policy = read_json(policy_path)
    limits = Limits.load(policy)
    baseline = load_predictions(baseline_path, limits)
    candidate = load_predictions(candidate_path, limits)
    pairs = []
    mismatches = []
    disagreements = []
    missing = sorted(baseline.keys() - candidate.keys())
    extra = sorted(candidate.keys() - baseline.keys())
    for key in sorted(baseline.keys() & candidate.keys()):
        a, b = baseline[key], candidate[key]
        if any(a[field] != b[field] for field in CONTEXT) or a.get("image_sha256", "") != b.get("image_sha256", ""):
            mismatches.append(key)
            continue
        pairs.append((a, b))
        if a["route"] != b["route"]:
            disagreements.append({"inspection_id": key, "part_id": a["part_id"], "station": a["station"],
                                  "variant": a["variant"], "label": a["label"], "baseline_route": a["route"],
                                  "candidate_route": b["route"], "baseline_score": a["score"], "candidate_score": b["score"],
                                  "evidence_ref": a.get("evidence_ref", ""), "image_sha256": a.get("image_sha256", "")})
    grouped = defaultdict(list)
    for pair in pairs:
        row = pair[0]
        grouped[(row["station"], row["variant"])].append(pair)
    groups = [check_group("Overall", pairs, limits)]
    groups.extend(check_group(f"{station} / {variant}", observations, limits) for (station, variant), observations in sorted(grouped.items()))
    reasons = []
    if missing or extra or mismatches:
        reasons.append("unpaired_or_inconsistent_frames")
    if not pairs:
        reasons.append("no_paired_frames")
    for group in groups:
        reasons.extend(f"{group['group']}: {finding}" for finding in group["findings"])
    result = {"schema_version": 1, "decision": "BLOCK" if reasons else "PASS",
              "policy": policy, "inputs": {"baseline": digest(baseline_path), "candidate": digest(candidate_path), "policy": digest(policy_path)},
              "baseline_model": next(iter(baseline.values()))["model_version"],
              "candidate_model": next(iter(candidate.values()))["model_version"],
              "paired_frames": len(pairs), "missing_candidate": missing, "extra_candidate": extra,
              "context_mismatches": mismatches, "reasons": reasons, "groups": groups, "disagreements": disagreements}
    write_json(output / "comparison.json", result)
    create_report(output / "index.html", result)
    markdown = f"# Shadow comparison — {result['decision']}\n\nPaired frames: {len(pairs)}\n\n" + "\n".join(f"- {r}" for r in reasons)
    (output / "comparison.md").write_text(markdown + "\n", encoding="utf-8")
    return result


def pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def create_report(path: Path, result: dict) -> None:
    body = '<div class="metrics">' + metric("Release decision", result["decision"]) + metric("Paired frames", result["paired_frames"]) + metric("Routing disagreements", len(result["disagreements"])) + metric("Failed checks", len(result["reasons"])) + "</div>"
    body += "<h2>Release checks</h2>" + ("<ul>" + "".join(f"<li>{text(r)}</li>" for r in result["reasons"]) + "</ul>" if result["reasons"] else "<p>All configured sample gates passed.</p>")
    body += "<h2>Paired measurements</h2>" + table(["Scope", "Pairs", "Interception (base → new)", "False reject", "Review", "P95 ms", "Checks"],
      [[g["group"], g["baseline"]["count"], *[f"{pct(g['baseline'][k])} → {pct(g['candidate'][k])}" for k in ("defect_interception", "false_reject_rate", "review_rate")],
        f"{g['baseline']['p95_ms']} → {g['candidate']['p95_ms']}", ", ".join(g["findings"]) or "pass"] for g in result["groups"]])
    body += "<h2>Unpaired or conflicting frames</h2>" + table(["Kind", "IDs"], [[key, ", ".join(result[key])] for key in ("missing_candidate", "extra_candidate", "context_mismatches")])
    body += "<h2>Routing disagreements (first 100)</h2>" + table(["Inspection", "Station", "Label", "Baseline", "Candidate", "Evidence"], [[d["inspection_id"], d["station"], d["label"], d["baseline_route"], d["candidate_route"], d["evidence_ref"]] for d in result["disagreements"][:100]])
    body += "<p>Interception counts both review and reject for verified defects. Reviews require adjudication. The result is a sample gate, with no claim of production acceptance.</p>"
    report(path, "Station Shadow", "Inspection model release review", f"{result['baseline_model']} → {result['candidate_model']} · offline paired replay", body)
