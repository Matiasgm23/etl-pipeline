"""
PipelineMetrics — lightweight in-process metrics with StatsD emission.

Falls back to logging when a StatsD host is not configured so that the
pipeline never fails due to a missing metrics backend.
"""

import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)


class PipelineMetrics:
    def __init__(
        self,
        pipeline_name: str,
        host: Optional[str] = None,
        port: int = 8125,
    ):
        self.pipeline_name = pipeline_name
        self._host = host or os.getenv("STATSD_HOST")
        self._port = port
        self._client = self._build_client()

        # In-memory counters — useful for testing without a StatsD server
        self._counters: dict[str, float] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def increment(self, key: str, value: int = 1) -> None:
        full_key = self._prefixed(key)
        self._counters[full_key] = self._counters.get(full_key, 0) + value
        if self._client:
            try:
                self._client.incr(full_key, value)
            except Exception:
                logger.debug("statsd_send_failed", exc_info=True)
        else:
            logger.debug("metric_increment", extra={"key": full_key, "value": value})

    def gauge(self, key: str, value: float) -> None:
        full_key = self._prefixed(key)
        self._counters[full_key] = value
        if self._client:
            try:
                self._client.gauge(full_key, value)
            except Exception:
                logger.debug("statsd_send_failed", exc_info=True)
        else:
            logger.debug("metric_gauge", extra={"key": full_key, "value": value})

    def timing(self, key: str, seconds: float) -> None:
        full_key = self._prefixed(key)
        ms = int(seconds * 1000)
        if self._client:
            try:
                self._client.timing(full_key, ms)
            except Exception:
                logger.debug("statsd_send_failed", exc_info=True)
        else:
            logger.debug("metric_timing", extra={"key": full_key, "ms": ms})

    def snapshot(self) -> dict:
        """Return a copy of all in-process counters (useful in tests)."""
        return dict(self._counters)

    # ------------------------------------------------------------------

    def _prefixed(self, key: str) -> str:
        return f"etl.{self.pipeline_name}.{key}"

    def _build_client(self):
        if not self._host:
            return None
        try:
            import statsd  # type: ignore
            return statsd.StatsClient(self._host, self._port)
        except ImportError:
            logger.warning("statsd_unavailable: pip install statsd to enable")
            return None
