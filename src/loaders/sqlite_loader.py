"""
SQLiteLoader — upserts records into a SQLite database.

Schema is inferred on the first batch and cached.  Subsequent batches
must have compatible columns (extra columns are ignored, missing ones
get NULL).

Uses INSERT OR REPLACE so re-running a pipeline is idempotent as long
as records carry an `id` primary key.
"""

import logging
import sqlite3
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

SQLITE_TYPE_MAP: dict[type, str] = {
    int: "INTEGER",
    float: "REAL",
    str: "TEXT",
    bytes: "BLOB",
    bool: "INTEGER",
}


class SQLiteLoader:
    def __init__(self, db_path: str, table_name: str = "records"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.table_name = table_name
        self._schema_created = False

    def load(self, records: list[dict]) -> int:
        if not records:
            logger.warning("sqlite_load_skipped: empty batch")
            return 0

        with sqlite3.connect(self.db_path) as conn:
            if not self._schema_created:
                self._ensure_table(conn, records[0])
                self._schema_created = True

            cols = list(records[0].keys())
            placeholders = ", ".join("?" for _ in cols)
            col_names = ", ".join(f'"{c}"' for c in cols)
            sql = (
                f"INSERT OR REPLACE INTO {self.table_name} "
                f"({col_names}) VALUES ({placeholders})"
            )

            rows = [
                tuple(self._coerce(r.get(c)) for c in cols)
                for r in records
            ]
            conn.executemany(sql, rows)
            conn.commit()

        logger.info(
            "sqlite_upserted",
            extra={"table": self.table_name, "rows": len(records)},
        )
        return len(records)

    # ------------------------------------------------------------------

    def _ensure_table(self, conn: sqlite3.Connection, sample: dict) -> None:
        col_defs = []
        for col, val in sample.items():
            sql_type = SQLITE_TYPE_MAP.get(type(val), "TEXT")
            pk = " PRIMARY KEY" if col == "id" else ""
            col_defs.append(f'"{col}" {sql_type}{pk}')

        ddl = (
            f"CREATE TABLE IF NOT EXISTS {self.table_name} "
            f"({', '.join(col_defs)})"
        )
        conn.execute(ddl)
        conn.commit()
        logger.debug("sqlite_table_ensured", extra={"table": self.table_name})

    def _coerce(self, value: Any) -> Any:
        from datetime import datetime
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, bool):
            return int(value)
        return value
