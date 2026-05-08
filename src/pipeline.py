"""
ETL Pipeline Orchestrator
Coordinates extraction, transformation, and loading stages with full observability.
"""

import time
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from src.extractors.api_extractor import APIExtractor
from src.extractors.csv_extractor import CSVExtractor
from src.transformers.cleaner import DataCleaner
from src.transformers.validator import DataValidator
from src.loaders.parquet_loader import ParquetLoader
from src.loaders.sqlite_loader import SQLiteLoader
from src.utils.metrics import PipelineMetrics
from src.utils.logger import setup_logger


@dataclass
class PipelineConfig:
    name: str
    source_type: str           # "api" | "csv"
    source_path: str
    output_format: str         # "parquet" | "sqlite"
    output_path: str
    batch_size: int = 1000
    max_retries: int = 3
    fail_fast: bool = False
    dry_run: bool = False
    tags: list[str] = field(default_factory=list)


@dataclass
class PipelineResult:
    status: str = "pending"    # "success" | "partial" | "failed"
    records_extracted: int = 0
    records_transformed: int = 0
    records_loaded: int = 0
    records_failed: int = 0
    duration_seconds: float = 0.0
    errors: list[str] = field(default_factory=list)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class ETLPipeline:
    """
    Production-grade ETL pipeline with:
      - Retry logic with exponential backoff
      - Partial failure handling (bad rows don't kill the run)
      - Structured logging + metrics emission
      - Dry-run mode for CI validation
    """

    def __init__(self, config: PipelineConfig):
        self.config = config
        self.logger = setup_logger(f"pipeline.{config.name}")
        self.metrics = PipelineMetrics(pipeline_name=config.name)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run(self) -> PipelineResult:
        result = PipelineResult(started_at=datetime.utcnow())
        start = time.perf_counter()

        self.logger.info(
            "pipeline_started",
            extra={
                "pipeline": self.config.name,
                "source": self.config.source_path,
                "dry_run": self.config.dry_run,
            },
        )

        try:
            raw_data = self._extract()
            result.records_extracted = len(raw_data)

            clean_data, failed = self._transform(raw_data)
            result.records_transformed = len(clean_data)
            result.records_failed = len(failed)

            if not self.config.dry_run:
                self._load(clean_data)
                result.records_loaded = len(clean_data)
            else:
                self.logger.info("dry_run_skip_load", extra={"rows": len(clean_data)})

            result.status = "success" if not failed else "partial"

        except Exception as exc:
            result.status = "failed"
            result.errors.append(str(exc))
            self.logger.error("pipeline_failed", exc_info=True)
            self.metrics.increment("pipeline.failures")

        finally:
            result.duration_seconds = round(time.perf_counter() - start, 3)
            result.finished_at = datetime.utcnow()
            self._emit_summary(result)

        return result

    # ------------------------------------------------------------------
    # Private stages
    # ------------------------------------------------------------------

    def _extract(self) -> list[dict]:
        self.logger.info("stage_extract_start")
        extractor = self._build_extractor()

        for attempt in range(1, self.config.max_retries + 1):
            try:
                data = extractor.extract()
                self.metrics.gauge("extract.records", len(data))
                self.logger.info("stage_extract_done", extra={"records": len(data)})
                return data
            except Exception as exc:
                wait = 2 ** attempt
                self.logger.warning(
                    "extract_retry",
                    extra={"attempt": attempt, "wait_s": wait, "error": str(exc)},
                )
                if attempt == self.config.max_retries:
                    raise
                time.sleep(wait)

        return []  # unreachable, satisfies type checker

    def _transform(self, raw: list[dict]) -> tuple[list[dict], list[dict]]:
        self.logger.info("stage_transform_start", extra={"input_rows": len(raw)})
        cleaner = DataCleaner()
        validator = DataValidator()

        clean, failed = [], []
        for record in raw:
            try:
                cleaned = cleaner.clean(record)
                validator.validate(cleaned)
                clean.append(cleaned)
            except Exception as exc:
                failed.append({"record": record, "error": str(exc)})
                if self.config.fail_fast:
                    raise RuntimeError(f"fail_fast triggered: {exc}") from exc

        self.metrics.gauge("transform.clean", len(clean))
        self.metrics.gauge("transform.failed", len(failed))
        self.logger.info(
            "stage_transform_done",
            extra={"clean": len(clean), "failed": len(failed)},
        )
        return clean, failed

    def _load(self, data: list[dict]) -> None:
        self.logger.info("stage_load_start", extra={"rows": len(data)})
        loader = self._build_loader()

        for i in range(0, len(data), self.config.batch_size):
            batch = data[i : i + self.config.batch_size]
            loader.load(batch)
            self.logger.debug("batch_loaded", extra={"batch": i // self.config.batch_size + 1})

        self.metrics.gauge("load.records", len(data))
        self.logger.info("stage_load_done")

    # ------------------------------------------------------------------
    # Factories
    # ------------------------------------------------------------------

    def _build_extractor(self):
        if self.config.source_type == "api":
            return APIExtractor(self.config.source_path)
        if self.config.source_type == "csv":
            return CSVExtractor(self.config.source_path)
        raise ValueError(f"Unknown source_type: {self.config.source_type!r}")

    def _build_loader(self):
        if self.config.output_format == "parquet":
            return ParquetLoader(self.config.output_path)
        if self.config.output_format == "sqlite":
            return SQLiteLoader(self.config.output_path)
        raise ValueError(f"Unknown output_format: {self.config.output_format!r}")

    # ------------------------------------------------------------------
    # Observability
    # ------------------------------------------------------------------

    def _emit_summary(self, result: PipelineResult) -> None:
        self.logger.info(
            "pipeline_summary",
            extra={
                "status": result.status,
                "extracted": result.records_extracted,
                "transformed": result.records_transformed,
                "loaded": result.records_loaded,
                "failed": result.records_failed,
                "duration_s": result.duration_seconds,
            },
        )
        self.metrics.increment(f"pipeline.{result.status}")
        self.metrics.timing("pipeline.duration", result.duration_seconds)
