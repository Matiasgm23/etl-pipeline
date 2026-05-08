"""
CSV Extractor — reads local or remote CSV files with encoding detection.
"""

import csv
import io
import logging
import urllib.request
from pathlib import Path

logger = logging.getLogger(__name__)

SUPPORTED_ENCODINGS = ("utf-8-sig", "utf-8", "latin-1", "cp1252")


class CSVExtractor:
    """
    Extracts records from a CSV file (local path or http/s URL).
    Tries common encodings automatically before raising.
    """

    def __init__(self, source: str, delimiter: str = ","):
        self.source = source
        self.delimiter = delimiter

    def extract(self) -> list[dict]:
        raw_bytes = self._read_bytes()
        return self._parse(raw_bytes)

    # ------------------------------------------------------------------

    def _read_bytes(self) -> bytes:
        if self.source.startswith(("http://", "https://")):
            logger.info("csv_fetch_remote", extra={"url": self.source})
            with urllib.request.urlopen(self.source, timeout=30) as resp:
                return resp.read()

        path = Path(self.source)
        if not path.exists():
            raise FileNotFoundError(f"CSV not found: {self.source}")
        logger.info("csv_read_local", extra={"path": str(path)})
        return path.read_bytes()

    def _parse(self, raw: bytes) -> list[dict]:
        for enc in SUPPORTED_ENCODINGS:
            try:
                text = raw.decode(enc)
                reader = csv.DictReader(io.StringIO(text), delimiter=self.delimiter)
                records = [dict(row) for row in reader]
                logger.info(
                    "csv_parsed",
                    extra={"encoding": enc, "rows": len(records)},
                )
                return records
            except (UnicodeDecodeError, csv.Error):
                continue

        raise ValueError(f"Could not decode {self.source!r} with any known encoding")
