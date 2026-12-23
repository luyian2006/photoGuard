"""Print C display JSON without importing Paddle, numpy, or FastAPI."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from photoguard_b.mock import load_case, MockDetectionError


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', default='candidate')
    args = parser.parse_args()
    try:
        print(json.dumps(load_case(args.case)['display'], ensure_ascii=False, indent=2))
    except MockDetectionError as exc:
        print(json.dumps({'error': {'code': exc.code, 'message': str(exc)}},ensure_ascii=False),file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
