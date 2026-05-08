#!/usr/bin/env python3
"""
CLI entry point for the ETL pipeline.

Usage examples:

  # CSV → SQLite (default)
  python run_pipeline.py --source data/raw/sample.csv

  # CSV → Parquet with custom batch size
  python run_pipeline.py --source data/raw/sample.csv --format parquet --batch-size 500

  # API source, dry run
  python run_pipeline.py --source https://api.example.com/records --source-type api --dry-run

  # Triggered by GitHub Actions (uses env vars for secrets)
  ETL_API_KEY=xxx python run_pipeline.py --source https://api.example.com/records
"""

import argparse
import sys
import json

from src.pipeline import ETLPipeline, PipelineConfig
from src.utils.logger import setup_logger

logger = setup_logger("run_pipeline")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run the ETL pipeline")
    p.add_argument("--source",       required=True,  help="Path or URL to source data")
    p.add_argument("--source-type",  default="csv",  choices=["csv", "api"])
    p.add_argument("--output",       default="data/processed/output.db")
    p.add_argument("--format",       default="sqlite", choices=["sqlite", "parquet"])
    p.add_argument("--batch-size",   type=int, default=1000)
    p.add_argument("--max-retries",  type=int, default=3)
    p.add_argument("--dry-run",      action="store_true")
    p.add_argument("--fail-fast",    action="store_true")
    p.add_argument("--name",         default="main")
    return p.parse_args()


def main() -> int:
    args = parse_args()

    config = PipelineConfig(
        name=args.name,
        source_type=args.source_type,
        source_path=args.source,
        output_format=args.format,
        output_path=args.output,
        batch_size=args.batch_size,
        max_retries=args.max_retries,
        dry_run=args.dry_run,
        fail_fast=args.fail_fast,
    )

    result = ETLPipeline(config).run()

    # Print human-readable summary to stdout
    print(json.dumps({
        "status":     result.status,
        "extracted":  result.records_extracted,
        "loaded":     result.records_loaded,
        "failed":     result.records_failed,
        "duration_s": result.duration_seconds,
    }, indent=2))

    # Exit code: 0 = success/partial, 1 = failed
    return 0 if result.status != "failed" else 1


if __name__ == "__main__":
    sys.exit(main())
