# Paired prediction and release contract

Both CSVs require inspection_id, part_id, station, variant, model_version, split, score, label, latency_ms. Optional evidence_ref and other context are retained in source files. One model version and one split per file are required. Scores are in [0, 1] with higher values indicating an anomaly. Labels are good, defective or unknown. Each inspection ID must be unique.

Join by inspection_id, then verify matching part, station, variant, split and label. Any mismatch, baseline-only frame or candidate-only frame blocks the gate. When image_sha256 is provided, both exports must declare the same digest for the paired image. The engine checks reported digest equality; the accompanying synthetic image replay computes it directly from PNG bytes. Missing or invalid scores or timings are inference errors and block the gate. A mismatch is also visible in the JSON report.

For the same paired sample, compare overall metrics and each station/variant group.

| Check | Policy key |
| --- | --- |
| Defect interception drop | max_recall_drop |
| Good false rejection increase | max_false_reject_increase |
| Review workload rate increase | max_review_increase |
| Candidate nearest-rank p95 latency | max_p95_ms |
| Minimum labeled good and defective observations per group | min_good, min_defective |

The thresholds review_at and reject_at define the proposed route for both artifacts, and reject takes precedence. Use consistent normalized score semantics or export calibrated scores before comparison. Missing ground truth blocks release, as do insufficient per-group support and any inference/timing errors. A latency percentile is a distribution statistic; it is separate from a per-inspection timing deadline. For a line-specific policy, validate deadline misses with Inspection Gate.

Return codes: 0 when all configured gates pass, 1 when blocked, 2 for an invalid invocation or input. The report is written for both successful and blocked comparisons. Use these exit codes in CI. Local promotion rehearsal requires a passing comparison, records digest-bearing pointers, atomically switches the state file and verifies the restored baseline digest. It is single-writer demonstration state in an explicitly selected output directory.

The inputs contain observed or illustrative timing. Hardware measurements must be captured at the relevant station under comparable loads. For a real rollout, record immutable model and preprocessing artifacts, versioned evaluation data, domain-approved release criteria, station compatibility, observation windows, rollout authorization and operational rollback procedures. The built-in thresholds are illustrative and intentionally strict for the sample.

Extend the paired schema to add defect types or separate cohorts if they are available. For statistically defensible gates use representative grouped samples, confidence bounds and an accepted minimum detectable regression.
