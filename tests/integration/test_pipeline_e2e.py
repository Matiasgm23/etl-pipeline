"""
Integration test — runs the full pipeline end-to-end with a local CSV
and a SQLite output, no external services required.
"""

import csv
import sqlite3
import pytest
from pathlib import Path

from src.pipeline import ETLPipeline, PipelineConfig


def make_csv(path: Path, rows: list[dict]) -> Path:
    if not rows:
        path.write_text("id,name,status,amount\n")
        return path
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    return path


GOOD_ROWS = [
    {"id": "1", "name": "Alpha Corp", "status": "active", "amount": "100"},
    {"id": "2", "name": "Beta Ltd",   "status": "inactive", "amount": "250"},
    {"id": "3", "name": "Gamma Inc",  "status": "pending",  "amount": "0"},
]

BAD_ROWS = [
    {"id": "",  "name": "NoID",       "status": "active",   "amount": "50"},   # missing id
    {"id": "5", "name": "NegAmount",  "status": "active",   "amount": "-10"},  # negative amount
]


class TestPipelineIntegration:
    def _config(self, src: Path, out: Path) -> PipelineConfig:
        return PipelineConfig(
            name="test_run",
            source_type="csv",
            source_path=str(src),
            output_format="sqlite",
            output_path=str(out / "output.db"),
            batch_size=10,
        )

    def test_happy_path(self, tmp_path):
        src = make_csv(tmp_path / "input.csv", GOOD_ROWS)
        result = ETLPipeline(self._config(src, tmp_path)).run()

        assert result.status == "success"
        assert result.records_extracted == 3
        assert result.records_transformed == 3
        assert result.records_loaded == 3
        assert result.records_failed == 0
        assert result.duration_seconds > 0

        db = sqlite3.connect(tmp_path / "output.db")
        rows = db.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        assert rows == 3

    def test_partial_failure_soft(self, tmp_path):
        src = make_csv(tmp_path / "mixed.csv", GOOD_ROWS + BAD_ROWS)
        result = ETLPipeline(self._config(src, tmp_path)).run()

        assert result.status == "partial"
        assert result.records_extracted == 5
        assert result.records_failed == 2
        assert result.records_loaded == 3

    def test_dry_run_skips_load(self, tmp_path):
        src = make_csv(tmp_path / "input.csv", GOOD_ROWS)
        cfg = self._config(src, tmp_path)
        cfg.dry_run = True
        result = ETLPipeline(cfg).run()

        assert result.status == "success"
        assert result.records_loaded == 0
        assert not (tmp_path / "output.db").exists()

    def test_missing_source_fails(self, tmp_path):
        cfg = PipelineConfig(
            name="missing_test",
            source_type="csv",
            source_path=str(tmp_path / "ghost.csv"),
            output_format="sqlite",
            output_path=str(tmp_path / "out.db"),
        )
        result = ETLPipeline(cfg).run()
        assert result.status == "failed"
        assert len(result.errors) == 1
