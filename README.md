# ETL Pipeline — Automated Data Processing with CI/CD

[![CI/CD](https://github.com/YOUR_USER/etl-pipeline/actions/workflows/etl_pipeline.yml/badge.svg)](https://github.com/YOUR_USER/etl-pipeline/actions)
[![Coverage](https://codecov.io/gh/YOUR_USER/etl-pipeline/branch/main/graph/badge.svg)](https://codecov.io/gh/YOUR_USER/etl-pipeline)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

A production-grade **Extract → Transform → Load** pipeline with automated CI/CD, structured observability, and partial-failure handling.

---

## Architecture

```
┌──────────────┐    ┌──────────────────────────┐    ┌──────────────┐
│  Extractors  │───▶│      Transformers        │───▶│   Loaders    │
│              │    │                          │    │              │
│  CSV files   │    │  DataCleaner             │    │  SQLite      │
│  REST APIs   │    │  ├─ Whitespace strip     │    │  Parquet     │
│  (paginated) │    │  ├─ Type coercion        │    │              │
│              │    │  └─ Date parsing         │    │  Batched     │
│  Retry +     │    │                          │    │  upserts     │
│  rate-limit  │    │  DataValidator           │    │              │
│  backoff     │    │  ├─ Required fields      │    │              │
│              │    │  ├─ Length limits        │    │              │
│              │    │  └─ Domain rules         │    │              │
└──────────────┘    └──────────────────────────┘    └──────────────┘
        │                      │                           │
        └──────────────────────┴───────────────────────────┘
                               │
                    ┌──────────▼─────────┐
                    │   ETLPipeline      │
                    │                   │
                    │ • Retry logic      │
                    │ • Partial failure  │
                    │ • Dry-run mode     │
                    │ • JSON logging     │
                    │ • StatsD metrics   │
                    └───────────────────┘
```

## Features

- **Dual source support** — reads from CSV files (local or remote) and paginated REST APIs
- **Dual output support** — writes Parquet (columnar, Snappy-compressed) or SQLite (idempotent upserts)
- **Graceful partial failures** — bad rows are quarantined; valid rows still load
- **Retry with exponential backoff** — configurable retries for both extraction and transient API errors
- **Rate-limit awareness** — respects `Retry-After` headers on HTTP 429
- **Dry-run mode** — validates extraction and transformation without writing output (safe for CI)
- **Structured JSON logging** — every log line is machine-parseable; plug into any aggregator
- **StatsD metrics** — emits counters and timings; falls back to logging when StatsD is absent
- **Automated CI/CD** via GitHub Actions with lint, unit tests, integration tests, and scheduled runs

## Quick Start

```bash
# 1. Clone and install
git clone https://github.com/YOUR_USER/etl-pipeline.git
cd etl-pipeline
pip install -r requirements.txt

# 2. Run on the sample CSV
python run_pipeline.py --source data/raw/sample.csv

# 3. Inspect the output
sqlite3 data/processed/output.db "SELECT * FROM records LIMIT 5;"
```

## CLI Reference

```
python run_pipeline.py [OPTIONS]

Options:
  --source TEXT           Path or URL to source data          [required]
  --source-type TEXT      csv | api                           [default: csv]
  --output TEXT           Output path                         [default: data/processed/output.db]
  --format TEXT           sqlite | parquet                    [default: sqlite]
  --batch-size INT        Records per write batch             [default: 1000]
  --max-retries INT       Max extraction retry attempts       [default: 3]
  --dry-run               Skip the load stage
  --fail-fast             Abort on first transform error
  --name TEXT             Pipeline run name (used in logs)    [default: main]
```

## Running Tests

```bash
pip install -r requirements-dev.txt

# All tests with coverage
pytest --cov=src --cov-report=term-missing

# Unit tests only
pytest tests/unit/ -v

# Integration tests only
pytest tests/integration/ -v
```

Coverage target: **≥ 80 %** (enforced in CI).

## CI/CD Pipeline

The GitHub Actions workflow (`.github/workflows/etl_pipeline.yml`) runs on every push and PR:

```
push / PR
    │
    ├── lint            ruff + black + mypy
    │       │
    ├── test-unit       pytest tests/unit/ + coverage upload
    │       │
    ├── test-integration pytest tests/integration/
    │       │
    └── run-pipeline    (main branch + scheduled + manual trigger only)
            │
            ├── Upload processed data as artifact (30-day retention)
            ├── Upload failed records as artifact (7-day retention)
            └── Slack notification on failure
```

**Scheduled runs:** nightly at 02:00 UTC via `cron: "0 2 * * *"`.

**Manual dispatch:** trigger from the GitHub Actions UI with optional `--dry-run` and custom source path.

## Project Structure

```
etl-pipeline/
├── src/
│   ├── pipeline.py              # Orchestrator
│   ├── extractors/
│   │   ├── api_extractor.py     # Paginated REST API
│   │   └── csv_extractor.py     # Local / remote CSV
│   ├── transformers/
│   │   ├── cleaner.py           # Type coercion, normalisation
│   │   └── validator.py         # Schema validation
│   ├── loaders/
│   │   ├── parquet_loader.py    # Columnar Parquet output
│   │   └── sqlite_loader.py     # SQLite upserts
│   └── utils/
│       ├── logger.py            # Structured JSON logging
│       └── metrics.py           # StatsD + in-process counters
├── tests/
│   ├── unit/                    # Fast, no I/O
│   └── integration/             # End-to-end with temp files
├── data/
│   ├── raw/sample.csv
│   ├── processed/
│   └── failed/
├── .github/workflows/
│   └── etl_pipeline.yml
├── run_pipeline.py              # CLI entry point
├── pyproject.toml
├── requirements.txt
└── requirements-dev.txt
```

## Extending the Pipeline

**Add a new source** — create `src/extractors/my_extractor.py` with an `extract() -> list[dict]` method, then add a branch in `ETLPipeline._build_extractor()`.

**Add validation rules** — subclass `DataValidator` and override `_FIELD_RULES`:

```python
class SalesOrderValidator(DataValidator):
    _FIELD_RULES = {
        **DataValidator._FIELD_RULES,
        "order_date": [required],
        "currency":   [one_of("USD", "EUR", "GBP")],
    }
```

**Add a new output** — create `src/loaders/my_loader.py` with a `load(records) -> int` method, then add a branch in `ETLPipeline._build_loader()`.

## Environment Variables

| Variable        | Description                              | Required |
|-----------------|------------------------------------------|----------|
| `ETL_API_KEY`   | Bearer token for API extractor           | No       |
| `STATSD_HOST`   | StatsD server hostname                   | No       |
| `SLACK_BOT_TOKEN` | Slack bot token for failure alerts     | No       |
| `SLACK_CHANNEL_ID` | Slack channel for failure alerts      | No       |
| `CODECOV_TOKEN` | Codecov upload token                     | No       |

All variables are optional — the pipeline runs without any of them.

## License

MIT
