"""Read one paired comparison on stdin. Exit 0 pass, 3 fail, 4 review, 2 invalid."""
import argparse
import json
import sys

from . import evaluate
from ._input import decode, require


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--set", dest="fixed", action="append", default=[], metavar="ID=true|false")
    args = p.parse_args()
    try:
        fixed = {}
        for term in args.fixed:
            key, value = term.split("=")
            require(key not in fixed and value in ("true", "false"), "bad assignment")
            fixed[key] = value == "true"
        data = sys.stdin.buffer.read(8388609)
        require(len(data) <= 8388608, "limit")
        report = evaluate(decode(data), fixed)
    except (ValueError, RecursionError, OSError):
        print("Invalid comparison, ruling or resource limit", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True, indent=2))
    return {"pass": 0, "fail": 3, "review": 4}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
