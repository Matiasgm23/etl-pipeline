"""
ParquetLoader — writes records to columnar Parquet files.

Uses pyarrow for maximum compatibility with the broader data ecosystem
(Spark, DuckDB, Pandas, Polars, etc.).

Partitioning strategy: one file per run, named with a UTC timestamp so
runs are naturally ordered and never overwrite each other.
"""

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class ParquetLoader:
    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def load(self, records: list[dict]) -> Path:
        import pyarrow as pa
        import pyarrow.parquet as pq

        if not records:
            logger.warning("parquet_load_skipped: empty batch")
            return None

        table = pa.Table.from_pylist(records)
        ts = datetime.now(tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out_path = self.output_dir / f"batch_{ts}.parquet"

        pq.write_table(
            table,
            out_path,
            compression="snappy",
            write_statistics=True,
        )

        size_kb = out_path.stat().st_size / 1024
        logger.info(
            "parquet_written",
            extra={
                "path": str(out_path),
                "rows": len(records),
                "size_kb": round(size_kb, 1),
                "columns": table.num_columns,
            },
        )
        return out_path
