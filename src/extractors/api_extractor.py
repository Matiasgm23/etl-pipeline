"""
API Extractor — fetches paginated JSON from a REST endpoint.
Supports Bearer auth, rate-limit backoff, and configurable page size.
"""

import os
import time
import logging
import requests
from typing import Optional

logger = logging.getLogger(__name__)


class APIExtractor:
    """
    Extracts records from a paginated REST API.

    Pagination protocol: responses must include a top-level `data` list
    and an optional `next_page` cursor. When `next_page` is null/absent,
    extraction stops.
    """

    DEFAULT_PAGE_SIZE = 100
    RATE_LIMIT_STATUS = 429

    def __init__(
        self,
        base_url: str,
        api_key: Optional[str] = None,
        page_size: int = DEFAULT_PAGE_SIZE,
        timeout: int = 30,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or os.getenv("ETL_API_KEY", "")
        self.page_size = page_size
        self.timeout = timeout
        self._session = self._build_session()

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def extract(self) -> list[dict]:
        records: list[dict] = []
        cursor: Optional[str] = None
        page = 1

        while True:
            params = {"page_size": self.page_size}
            if cursor:
                params["cursor"] = cursor

            logger.debug("api_fetch_page", extra={"page": page, "cursor": cursor})
            response = self._get_with_backoff(params)
            payload = response.json()

            batch = payload.get("data", [])
            records.extend(batch)
            logger.info("api_page_received", extra={"page": page, "count": len(batch)})

            cursor = payload.get("next_page")
            if not cursor:
                break
            page += 1

        logger.info("api_extract_complete", extra={"total": len(records)})
        return records

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    def _get_with_backoff(self, params: dict, max_retries: int = 5) -> requests.Response:
        for attempt in range(1, max_retries + 1):
            resp = self._session.get(self.base_url, params=params, timeout=self.timeout)

            if resp.status_code == self.RATE_LIMIT_STATUS:
                retry_after = int(resp.headers.get("Retry-After", 2 ** attempt))
                logger.warning("rate_limited", extra={"wait_s": retry_after, "attempt": attempt})
                time.sleep(retry_after)
                continue

            resp.raise_for_status()
            return resp

        raise RuntimeError(f"API extraction failed after {max_retries} retries")

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update(
            {
                "Accept": "application/json",
                "User-Agent": "etl-pipeline/1.0",
                **({"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}),
            }
        )
        return session
