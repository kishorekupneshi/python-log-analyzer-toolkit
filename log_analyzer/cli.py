import argparse
import sys
from pathlib import Path
from typing import List, Optional

from log_analyzer.analyzer import analyze_logs, format_markdown_report, write_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="log-analyzer",
        description="Streaming Python log analyzer for HTTP status counts, latency, and error summaries.",
    )
    parser.add_argument("log_file", type=Path, help="Path to input log file")
    parser.add_argument(
        "--slow-ms",
        type=float,
        default=500.0,
        help="Latency threshold in milliseconds to flag slow requests (default: 500.0)",
    )
    parser.add_argument(
        "--format",
        choices=["markdown", "json"],
        default="markdown",
        help="Output report format (default: markdown)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional output file path; prints to stdout when omitted",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        report = analyze_logs(args.log_file, slow_threshold_ms=args.slow_ms)
        if args.out:
            write_report(report, args.out, fmt=args.format)
            print(f"Wrote {args.format} report to {args.out}.")
        elif args.format == "json":
            import json

            print(json.dumps(report, indent=2))
        else:
            print(format_markdown_report(report), end="")
        return 0
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
