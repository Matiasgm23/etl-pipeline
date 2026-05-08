"""
Unit tests for CSVExtractor.
Uses tmp_path fixture — no real files needed.
"""

import pytest
from pathlib import Path

from src.extractors.csv_extractor import CSVExtractor


def write_csv(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


class TestCSVExtractor:
    def test_basic_extraction(self, tmp_path):
        f = write_csv(tmp_path / "data.csv", "id,name,amount\n1,Alice,50.0\n2,Bob,75.5\n")
        records = CSVExtractor(str(f)).extract()
        assert len(records) == 2
        assert records[0]["id"] == "1"
        assert records[1]["name"] == "Bob"

    def test_empty_file_returns_empty_list(self, tmp_path):
        f = write_csv(tmp_path / "empty.csv", "id,name\n")
        records = CSVExtractor(str(f)).extract()
        assert records == []

    def test_header_only_returns_empty_list(self, tmp_path):
        f = write_csv(tmp_path / "headers.csv", "id,name,status\n")
        records = CSVExtractor(str(f)).extract()
        assert records == []

    def test_missing_file_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            CSVExtractor(str(tmp_path / "ghost.csv")).extract()

    def test_custom_delimiter(self, tmp_path):
        f = write_csv(tmp_path / "pipe.csv", "id|name\n1|Carol\n")
        records = CSVExtractor(str(f), delimiter="|").extract()
        assert records[0]["name"] == "Carol"

    def test_utf8_bom_handled(self, tmp_path):
        path = tmp_path / "bom.csv"
        path.write_bytes(b"\xef\xbb\xbfid,name\n1,\xc3\x89l\xc3\xa8ve\n")
        records = CSVExtractor(str(path)).extract()
        assert len(records) == 1
        assert records[0]["name"] == "Élève"
