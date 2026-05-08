"""
Unit tests for DataCleaner and DataValidator.
Run with: pytest tests/unit/test_transformers.py -v
"""

import pytest
from datetime import datetime

from src.transformers.cleaner import DataCleaner
from src.transformers.validator import DataValidator


# ======================================================================
# DataCleaner
# ======================================================================

class TestDataCleaner:
    def setup_method(self):
        self.cleaner = DataCleaner()

    def test_strips_whitespace(self):
        result = self.cleaner.clean({"Name": "  Alice  ", "City": " NYC "})
        assert result["name"] == "Alice"
        assert result["city"] == "NYC"

    def test_empty_string_becomes_none(self):
        result = self.cleaner.clean({"email": ""})
        assert result["email"] is None

    def test_keys_are_lowercased(self):
        result = self.cleaner.clean({"FirstName": "Bob", "LAST_NAME": "Smith"})
        assert "firstname" in result
        assert "last_name" in result

    def test_integer_coercion(self):
        result = self.cleaner.clean({"age": "42", "score": "0"})
        assert result["age"] == 42
        assert result["score"] == 0

    def test_float_coercion(self):
        result = self.cleaner.clean({"price": "9.99", "rate": "0.75"})
        assert result["price"] == pytest.approx(9.99)
        assert result["rate"] == pytest.approx(0.75)

    def test_iso_date_parsed(self):
        result = self.cleaner.clean({"created_at": "2024-01-15T10:30:00"})
        assert isinstance(result["created_at"], datetime)
        assert result["created_at"].day == 15

    def test_non_numeric_string_preserved(self):
        result = self.cleaner.clean({"name": "123abc"})
        assert result["name"] == "123abc"

    def test_none_value_preserved(self):
        result = self.cleaner.clean({"field": None})
        assert result["field"] is None

    def test_numeric_value_not_changed(self):
        result = self.cleaner.clean({"count": 5})
        assert result["count"] == 5


# ======================================================================
# DataValidator
# ======================================================================

class TestDataValidator:
    def setup_method(self):
        self.validator = DataValidator()

    def _valid(self) -> dict:
        return {"id": "abc-123", "name": "Acme Corp", "status": "active", "amount": 100.0}

    def test_valid_record_passes(self):
        self.validator.validate(self._valid())  # should not raise

    def test_missing_id_fails(self):
        record = self._valid()
        del record["id"]
        with pytest.raises(ValueError, match="'id' is required"):
            self.validator.validate(record)

    def test_empty_id_fails(self):
        record = self._valid()
        record["id"] = "   "
        with pytest.raises(ValueError, match="'id' is required"):
            self.validator.validate(record)

    def test_name_too_long_fails(self):
        record = self._valid()
        record["name"] = "x" * 256
        with pytest.raises(ValueError, match="max length 255"):
            self.validator.validate(record)

    def test_invalid_status_fails(self):
        record = self._valid()
        record["status"] = "deleted"
        with pytest.raises(ValueError, match="must be one of"):
            self.validator.validate(record)

    def test_none_status_allowed(self):
        record = self._valid()
        record["status"] = None
        self.validator.validate(record)  # should not raise

    def test_negative_amount_fails(self):
        record = self._valid()
        record["amount"] = -1.0
        with pytest.raises(ValueError, match="non-negative"):
            self.validator.validate(record)

    def test_zero_amount_allowed(self):
        record = self._valid()
        record["amount"] = 0.0
        self.validator.validate(record)  # should not raise
