import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterator, List, Optional

LOG_PATTERN = re.compile(
    r"^(?P<timestamp>\S+)\s+"
    r"(?P<level>[A-Z]+)\s+"
    r"method=(?P<method>[A-Z]+)\s+"
    r"path=(?P<path>\S+)\s+"
    r"status=(?P<status>\d{3})\s+"
    r"latency_ms=(?P<latency>\d+(?:\.\d+)?)"
)


# Stream non-empty lines lazily so multi-gigabyte log files never load into memory all at once
def stream_log_lines(log_path: Path) -> Iterator[str]:
    if not log_path.exists():
        raise FileNotFoundError(f"Log file not found: {log_path}")

    with log_path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            stripped = line.strip()
            if stripped:
                yield stripped


# Yield parsed log records and count malformed lines separately instead of crashing on bad rows
def parse_log_entries(lines: Iterator[str], malformed_counter: Optional[Counter] = None) -> Iterator[Dict[str, object]]:
    for line_num, raw_line in enumerate(lines, start=1):
        match = LOG_PATTERN.match(raw_line)
        if not match:
            if malformed_counter is not None:
                malformed_counter["malformed_lines"] += 1
            continue

        yield {
            "line_num": line_num,
            "timestamp": match.group("timestamp"),
            "level": match.group("level"),
            "method": match.group("method"),
            "path": match.group("path"),
            "status": int(match.group("status")),
            "latency_ms": float(match.group("latency")),
        }


def analyze_logs(log_path: Path, slow_threshold_ms: float = 500.0) -> Dict[str, object]:
    counters: Counter = Counter()
    status_counts: Counter = Counter()
    endpoint_hits: Counter = Counter()
    endpoint_errors: Counter = Counter()
    latencies_by_path: Dict[str, List[float]] = defaultdict(list)
    slow_requests: List[Dict[str, object]] = []

    raw_lines = stream_log_lines(log_path)
    for entry in parse_log_entries(raw_lines, malformed_counter=counters):
        counters["total_parsed"] += 1
        status = int(entry["status"])
        path = str(entry["path"])
        latency = float(entry["latency_ms"])

        status_counts[str(status)] += 1
        endpoint_hits[path] += 1
        latencies_by_path[path].append(latency)

        if status >= 400:
            counters["error_responses"] += 1
            endpoint_errors[path] += 1

        if latency >= slow_threshold_ms:
            counters["slow_responses"] += 1
            slow_requests.append(
                {
                    "timestamp": entry["timestamp"],
                    "method": entry["method"],
                    "path": path,
                    "status": status,
                    "latency_ms": latency,
                }
            )

    endpoint_summary: List[Dict[str, object]] = []
    for path, hits in endpoint_hits.most_common():
        samples = latencies_by_path[path]
        avg_latency = round(sum(samples) / len(samples), 2) if samples else 0.0
        max_latency = round(max(samples), 2) if samples else 0.0
        endpoint_summary.append(
            {
                "path": path,
                "requests": hits,
                "errors": endpoint_errors[path],
                "avg_latency_ms": avg_latency,
                "max_latency_ms": max_latency,
            }
        )

    return {
        "source_file": str(log_path),
        "slow_threshold_ms": slow_threshold_ms,
        "summary": {
            "total_parsed": counters["total_parsed"],
            "malformed_lines": counters["malformed_lines"],
            "error_responses": counters["error_responses"],
            "slow_responses": counters["slow_responses"],
        },
        "status_codes": dict(sorted(status_counts.items())),
        "endpoints": endpoint_summary,
        "slow_requests": slow_requests,
    }


def format_markdown_report(report: Dict[str, object]) -> str:
    summary = report["summary"]  # type: ignore[index]
    status_codes = report["status_codes"]  # type: ignore[index]
    endpoints = report["endpoints"]  # type: ignore[index]
    slow_requests = report["slow_requests"]  # type: ignore[index]

    lines = [
        "# Log Analysis Report",
        "",
        f"- **Source:** `{report['source_file']}`",
        f"- **Slow Threshold:** `{report['slow_threshold_ms']} ms`",
        f"- **Parsed Entries:** `{summary['total_parsed']}`",
        f"- **Malformed Lines Skipped:** `{summary['malformed_lines']}`",
        f"- **4xx/5xx Responses:** `{summary['error_responses']}`",
        f"- **Slow Responses:** `{summary['slow_responses']}`",
        "",
        "## Status Code Breakdown",
        "",
    ]

    if status_codes:
        for code, count in status_codes.items():
            lines.append(f"- HTTP `{code}`: {count}")
    else:
        lines.append("- No valid status codes recorded.")

    lines.extend(
        [
            "",
            "## Endpoint Summary",
            "",
            "| Endpoint | Requests | Errors | Avg Latency (ms) | Max Latency (ms) |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
    )

    for row in endpoints:
        lines.append(
            f"| `{row['path']}` | {row['requests']} | {row['errors']} | {row['avg_latency_ms']} | {row['max_latency_ms']} |"
        )

    if slow_requests:
        lines.extend(["", "## Slow Requests", ""])
        for item in slow_requests[:10]:
            lines.append(
                f"- `{item['timestamp']}` `{item['method']} {item['path']}` -> status `{item['status']}` (`{item['latency_ms']} ms`)"
            )

    return "\n".join(lines) + "\n"


def write_report(report: Dict[str, object], output_path: Path, fmt: str = "markdown") -> None:
    if fmt == "json":
        output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    elif fmt == "markdown":
        output_path.write_text(format_markdown_report(report), encoding="utf-8")
    else:
        raise ValueError(f"Unsupported format '{fmt}'. Use 'markdown' or 'json'.")
