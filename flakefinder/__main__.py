"""Command line: python -m flakefinder [options] [paths] [-- pytest args]."""
import argparse
import json
import sys

from .core import detect, render


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    pytest_args = []
    if "--" in argv:
        split = argv.index("--")
        argv, pytest_args = argv[:split], argv[split + 1:]

    parser = argparse.ArgumentParser(
        prog="flakefinder",
        description="Run a pytest suite repeatedly, also in shuffled order, and report "
                    "flaky and order-dependent tests.",
    )
    parser.add_argument("paths", nargs="*", default=["."], help="files or folders to test")
    parser.add_argument("--runs", type=int, default=5, help="runs in the original order")
    parser.add_argument("--shuffles", type=int, default=5, help="runs in shuffled order")
    parser.add_argument("--seed", type=int, default=1234, help="seed for the shuffled orders")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)

    if args.runs < 1 or args.shuffles < 0:
        print("error: --runs must be >= 1 and --shuffles >= 0", file=sys.stderr)
        return 2
    try:
        detection = detect(args.paths, args.runs, args.shuffles, args.seed, pytest_args)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        payload = {
            "seed": detection.seed,
            "runs": detection.runs,
            "shuffles": detection.shuffles,
            "tests": [vars(v) for v in detection.verdicts],
        }
        print(json.dumps(payload, indent=2))
    else:
        print(render(detection))
    return 1 if detection.problems else 0


if __name__ == "__main__":
    sys.exit(main())
