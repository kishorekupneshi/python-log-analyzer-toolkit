# Python Log Analyzer Toolkit

A standard-library Python tool that streams log files line by line using generators, extracts structured fields with regular expressions, tracks error rates and slow endpoints, and exports Markdown or JSON reports.

## What This Project Covers

- **Memory-Safe Streaming:** Reading files lazily via generators (`yield`) rather than loading entire files into a list.
- **Resilient Log Parsing:** Handling malformed lines without aborting batch analysis.
- **Latency & Status Aggregation:** Counting HTTP status codes, per-endpoint request/error totals, average/max latency, and slow-request alerts.

## Commands

```bash
python -m log_analyzer.cli path/to/app.log --slow-ms 500
python -m log_analyzer.cli path/to/app.log --format json --out report.json