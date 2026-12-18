# Station Shadow

**Industrial machine learning · model release evaluation**

[AI.DATA.VISION](https://ai-data-vision.fragrant-poetry-678a.workers.dev/) · MIT · Python 3.10+

Evaluate a new visual inspection model against the current model on identical recorded inspections. Block a candidate when it regresses in one station or product variant, exceeds its observed timing budget, lacks verified labels or fails to cover the same observations.

An aggregate improvement can conceal a localized regression. Station Shadow generates an auditable, paired release recommendation with station/variant gates, prediction disagreements and a local rollback rehearsal.

## Quick start

```bash
# Expected exit 1: deliberately regressing candidate
python -m station_shadow compare examples/baseline.csv examples/regression.csv --policy examples/policy.json --out output/regression

# Expected exit 0: passing candidate
python -m station_shadow compare examples/baseline.csv examples/passing.csv --policy examples/policy.json --out output/passing

# Rehearse an artifact pointer switch and restore the baseline
python -m station_shadow rehearse examples/baseline.csv examples/passing.csv --policy examples/policy.json --out output/rollback

python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

Open the resulting `index.html` files. `comparison.json` contains all gate results, the paired comparison, mismatch IDs and source digests. `comparison.md` is a concise CI-friendly summary.

[Example blocked release report](docs/example-report.html) · [Release contract](docs/contract.md) · [Portfolio architecture](docs/portfolio.md)

Install with `python -m pip install .` in a virtual environment to use the `station-shadow` CLI.

## Demonstrated regression

The fictional PCB fixture is the same score export used by [Inspection Gate](https://github.com/One-Million-Lines/inspection-gate). The candidate improves the aggregate interception rate to 87.5% from 75%, but declines at the glossy product station. The policy requires no drop, so the candidate is blocked.

| Scope | Baseline interception | Regressing candidate |
| --- | ---: | ---: |
| Overall | 75% | 87.5% |
| ST-01 / matte | 75% | 100% |
| ST-02 / matte | 75% | 100% |
| ST-03 / gloss | 75% | 62.5% |

Interception is the fraction of labeled defects sent to review or reject. Review still requires adjudication.

```mermaid
flowchart LR
  A[Same inspection IDs] --> B[Baseline predictions]
  A --> C[Candidate predictions]
  B --> D[Pair and validate context]
  C --> D
  D --> E[Overall and station gates]
  E --> F[Pass or block]
  E --> G[Disagreement evidence]
```

## Integrating your model

Run both model artifacts against the same frozen set of frames, with identical identifiers and verified labels. Export a CSV for each with the documented schema. Preserve measured timing, hardware and preprocessing configuration separately. A comparison may be used in an existing CI pipeline or as an offline gate before human approval.

The rollback command rehearses promotion and restoration of a local, content-hashed **prediction artifact pointer** after a passing report. The original digest and restored pointer are verified. It does not replace production inference artifacts or communicate with factory equipment.

This is an evaluation/decision tool. All built-in examples contain synthetic prediction data. A passing sample gate does not establish production readiness, especially where rare defects have limited verified support. Run a representative shadow validation on the intended equipment before deciding whether to deploy.

## Paired housing image replay

| Matte housing subtle abrasion | Gloss housing right-edge abrasion |
| --- | --- |
| ![Matte housing subtle abrasion](examples/synthetic_images/matte-04.png) | ![Gloss housing right-edge abrasion](examples/synthetic_images/gloss-07.png) |

Two variant references and 16 held-out plastic housing captures are processed by two classical image scoring configurations. Candidate preprocessing crops the glossy station's right edge, causing an otherwise improving candidate to miss one defect. The gate blocks the regression and checks for disagreement in reported frame SHA-256. Timing values are illustrative and do not measure inference latency.

All images are deterministic, procedurally generated test fixtures with explicit expected results. They do not represent photographs of customer equipment. The images, manifest and generation script are committed to the repository.

```bash
python -m pip install -r requirements-test.txt
python examples/replay_synthetic_images.py --out output/housing-scores
python -m station_shadow compare output/housing-scores/baseline.csv output/housing-scores/candidate.csv --policy examples/synthetic_images/policy.json --out output/housing-report
python -m unittest discover -s tests -v
```

The source generator can be run with `python -m examples.generate_synthetic_images` from the repository root. Existing committed fixtures can be tested without regenerating them. See the manifest under `examples/synthetic_images/` for sample-level context and expected results.

## License

MIT. See [LICENSE](LICENSE).
