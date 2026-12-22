"""Run isolated OCR comparisons on an explicit image or verified frozen snapshot."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiment_runner import PARAMETERS, preprocess, run


def variants(bgr):
    return {name: preprocess(bgr, name) for name in PARAMETERS}


def main():
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path)
    source.add_argument("--data", type=Path, help="Frozen snapshot data directory")
    parser.add_argument("--split", choices=("dev", "heldout", "unassigned"), default="dev")
    parser.add_argument("--ids", nargs="+")
    parser.add_argument("--variants", nargs="+", choices=tuple(PARAMETERS))
    parser.add_argument("--warmup", type=int, default=1)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20261220)
    parser.add_argument('--timeout', type=float, default=120, help='Per inference hard timeout in seconds')
    parser.add_argument('--startup-timeout', type=float, default=180)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.ids and args.data is None:
        parser.error("--ids requires --data")
    report = run(args.input, args.output, data=args.data, split=args.split, ids=args.ids,
                 names=args.variants, warmup=args.warmup, repeats=args.repeats, seed=args.seed,
                 timeout=args.timeout, startup_timeout=args.startup_timeout)
    print(json.dumps({"output": str(args.output.resolve()), "status": report["status"], "records": len(report["records"])}))
    if report["status"] != "completed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
