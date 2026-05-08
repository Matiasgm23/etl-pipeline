"""
DataCleaner — normalises raw records before validation.

Rules applied in order:
  1. Strip leading/trailing whitespace from all string values
  2. Normalise empty strings → None
  3. Lowercase keys
  4. Parse ISO-8601 date strings into datetime objects
  5. Coerce numeric strings to int/float where unambiguous
"""

import re
import logging
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)

ISO_DATE_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?$"
)


class DataCleaner:
    def clean(self, record: dict) -> dict:
        lowered = {k.strip().lower(): v for k, v in record.items()}
        return {k: self._clean_value(v) for k, v in lowered.items()}

    # ------------------------------------------------------------------

    def _clean_value(self, value: Any) -> Any:
        if isinstance(value, str):
            value = value.strip()
            if value == "":
                return None
            if ISO_DATE_RE.match(value):
                return self._parse_date(value)
            coerced = self._coerce_numeric(value)
            if coerced is not None:
                return coerced
        return value

    def _parse_date(self, s: str) -> datetime:
        for fmt in (
            "%Y-%m-%dT%H:%M:%S.%f%z",
            "%Y-%m-%dT%H:%M:%S%z",
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d",
        ):
            try:
                return datetime.strptime(s, fmt)
            except ValueError:
                continue
        return s  # fall back to raw string if nothing matches

    def _coerce_numeric(self, s: str) -> int | float | None:
        try:
            return int(s)
        except ValueError:
            pass
        try:
            return float(s)
        except ValueError:
            pass
        return None
