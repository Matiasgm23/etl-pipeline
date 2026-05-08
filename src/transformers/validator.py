"""
DataValidator — schema-based validation with descriptive error messages.

Validators are composable: subclass or extend _FIELD_RULES to add domain-
specific rules without touching the core logic.
"""

import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)

# Type alias for a rule: (value, field_name) → raises ValueError on failure
Rule = Callable[[Any, str], None]


def required(value: Any, field: str) -> None:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        raise ValueError(f"{field!r} is required but missing or empty")


def max_length(n: int) -> Rule:
    def _check(value: Any, field: str) -> None:
        if isinstance(value, str) and len(value) > n:
            raise ValueError(f"{field!r} exceeds max length {n} (got {len(value)})")
    return _check


def positive(value: Any, field: str) -> None:
    if value is not None and isinstance(value, (int, float)) and value < 0:
        raise ValueError(f"{field!r} must be non-negative (got {value})")


def one_of(*choices) -> Rule:
    def _check(value: Any, field: str) -> None:
        if value is not None and value not in choices:
            raise ValueError(f"{field!r} must be one of {choices!r} (got {value!r})")
    return _check


class DataValidator:
    """
    Validates a cleaned record against a set of field rules.

    Override `_FIELD_RULES` in a subclass to enforce domain-specific
    constraints (e.g. SalesOrderValidator, UserProfileValidator).
    """

    # Map field name → list of rule functions to apply
    _FIELD_RULES: dict[str, list[Rule]] = {
        "id": [required],
        "name": [required, max_length(255)],
        "status": [one_of("active", "inactive", "pending", None)],
        "amount": [positive],
    }

    def validate(self, record: dict) -> None:
        errors = []

        for field, rules in self._FIELD_RULES.items():
            value = record.get(field)
            for rule in rules:
                try:
                    rule(value, field)
                except ValueError as exc:
                    errors.append(str(exc))

        if errors:
            raise ValueError(f"Validation failed: {'; '.join(errors)}")
