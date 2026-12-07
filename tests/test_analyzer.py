import json
import tempfile
import unittest
from pathlib import Path

from log_analyzer.analyzer import analyze_logs
from log_analyzer.cli import main


SAMPLE_LOG = """2026-12-06T10:00:01Z INFO method=GET path=/health status=200 latency_ms=12.5
2026-12-06T10:00:02Z WARN method=POST path=/login status=401 latency_ms=85.0
2026-12-06T10:00:03Z ERROR method=GET path=/orders status=500 latency_ms=920.0
corrupted line without required fields
2026-12-06T10:00:04Z INFO method=GET path=/orders status=200 latency_ms=180.0
"""


class TestLogAnalyzer(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.log_path = Path(self.temp_dir.name) / "app.log"
        self.log_path.write_text(SAMPLE_LOG, encoding="utf-8")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_analyze_logs_metrics_and_malformed_handling(self) -> None:
        report = analyze_logs(self.log_path, slow_threshold_ms=500.0)
        summary = report["summary"]

        self.assertEqual(summary["total_parsed"], 4)
        self.assertEqual(summary["malformed_lines"], 1)
        self.assertEqual(summary["error_responses"], 2)
        self.assertEqual(summary["slow_responses"], 1)
        self.assertEqual(report["status_codes"], {"200": 2, "401": 1, "500": 1})

    def test_cli_json_output_file(self) -> None:
        out_path = Path(self.temp_dir.name) / "report.json"
        exit_code = main([str(self.log_path), "--format", "json", "--out", str(out_path)])

        self.assertEqual(exit_code, 0)
        self.assertTrue(out_path.exists())
        parsed = json.loads(out_path.read_text(encoding="utf-8"))
        self.assertEqual(parsed["summary"]["total_parsed"], 4)

    def test_missing_log_file_returns_nonzero(self) -> None:
        missing = Path(self.temp_dir.name) / "does_not_exist.log"
        exit_code = main([str(missing)])
        self.assertEqual(exit_code, 1)


if __name__ == "__main__":
    unittest.main()
