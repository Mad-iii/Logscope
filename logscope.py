#!/usr/bin/env python3
"""
logscope — server log analyser
Usage: python logscope.py <logfile> [--slow N] [--errors-only]
"""

import argparse
import sys
from src.parse import parse_file
from src.analyze import analyze
from src.report import render


def count_lines(path: str) -> int:
    n = 0
    with open(path, "rb") as f:
        for _ in f:
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser(
        description="logscope — analyse web server log files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("logfile", help="path to the log file")
    ap.add_argument(
        "--slow", metavar="N", type=int, default=10,
        help="show N slowest endpoints (default 10)"
    )
    ap.add_argument(
        "--errors-only", action="store_true",
        help="only print error summary"
    )
    args = ap.parse_args()

    try:
        total = count_lines(args.logfile)
    except FileNotFoundError:
        print(f"error: file not found: {args.logfile}", file=sys.stderr)
        sys.exit(1)
    except PermissionError:
        print(f"error: permission denied: {args.logfile}", file=sys.stderr)
        sys.exit(1)

    result = parse_file(args.logfile)
    report = analyze(result.entries, result.skip_reasons, total)
    report.slowest_endpoints = report.slowest_endpoints[: args.slow]

    render(report, args.logfile, errors_only=args.errors_only)


if __name__ == "__main__":
    main()

# v1.1
