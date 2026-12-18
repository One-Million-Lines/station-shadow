"""Rehearse a local artifact pointer switch and verify the restored baseline."""
from pathlib import Path
import os

from .common import digest, read_json, write_json
from .compare import compare


def rehearse(baseline: Path, candidate: Path, policy: Path, output: Path) -> dict:
    comparison = compare(baseline, candidate, policy, output / "gate")
    if comparison["decision"] != "PASS":
        raise ValueError("candidate blocked by shadow comparison")
    output.mkdir(parents=True, exist_ok=True)
    state = output / "active.json"
    # Rehearsal state is local, single-owner, and uses immutable fixture digests.
    original = {"model": comparison["baseline_model"], "artifact_sha256": digest(baseline)}
    replacement = {"model": comparison["candidate_model"], "artifact_sha256": digest(candidate)}

    def switch(pointer: dict) -> None:
        temp = state.with_suffix(".tmp")
        write_json(temp, pointer)
        os.replace(temp, state)

    switch(original)
    switch(replacement)
    promoted = read_json(state)
    if digest(baseline) != original["artifact_sha256"]:
        raise ValueError("baseline artifact changed during rehearsal")
    switch(original)
    restored = read_json(state)
    result = {"mode": "local prediction artifact pointer rehearsal", "original": original,
              "promoted": promoted, "restored": restored, "verified": restored == original,
              "baseline_artifact_verified": digest(baseline) == original["artifact_sha256"]}
    write_json(output / "rollback.json", result)
    return result
