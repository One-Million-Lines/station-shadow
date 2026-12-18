import argparse
from pathlib import Path
import sys

from .compare import compare
from .rehearsal import rehearse


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare paired inspection predictions.")
    subs = parser.add_subparsers(dest="command", required=True)
    for name in ("compare", "rehearse"):
        sub = subs.add_parser(name)
        sub.add_argument("baseline", type=Path)
        sub.add_argument("candidate", type=Path)
        sub.add_argument("--policy", type=Path, required=True)
        sub.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "compare":
            result = compare(args.baseline, args.candidate, args.policy, args.out)
            print(f"{result['decision']} — {result['paired_frames']} paired frames; {len(result['reasons'])} failed checks")
            return 0 if result["decision"] == "PASS" else 1
        result = rehearse(args.baseline, args.candidate, args.policy, args.out)
        print("Local rollback verified" if result["verified"] else "Rollback failed")
        return 0 if result["verified"] and result["baseline_artifact_verified"] else 1
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"station-shadow: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
