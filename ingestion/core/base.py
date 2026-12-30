"""Base connector contract. New sources implement fetch() and normalize() only."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

from .http import ThrottledClient
from .models import NormalizedJob, RawRecord
from .registry import SourceConfig


def parse_dt(value: Any) -> datetime | None:
    """ISO-8601 string or epoch milliseconds -> aware UTC datetime; None if unparseable."""
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value / 1000, tz=UTC)
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except (ValueError, OverflowError, OSError):
        return None


def parse_epoch_s(value: Any) -> datetime | None:
    """Epoch SECONDS -> aware UTC datetime (parse_dt treats numbers as milliseconds)."""
    try:
        return datetime.fromtimestamp(float(value), tz=UTC) if value not in (None, "") else None
    except (ValueError, OverflowError, OSError):
        return None


class BaseConnector(ABC):
    parser_version: str = "0"
    # Paged feeds may be collected across several runs. `checkpoint` persists between runs;
    # `complete` is False when a run saw only part of the feed (then nothing may be expired).
    complete: bool = True

    def __init__(self, cfg: SourceConfig, client: ThrottledClient) -> None:
        self.cfg = cfg
        self.client = client
        self.checkpoint: dict[str, Any] = {}
        self.errors: list[str] = []  # partial failures (e.g. one board down); run continues

    @abstractmethod
    def fetch(self) -> AsyncIterator[RawRecord]:
        """Yield raw, unmodified source records."""

    @abstractmethod
    def normalize(self, raw: RawRecord, collected_at: datetime) -> NormalizedJob:
        """Map a raw record to NormalizedJob. Raise on invalid data -> record is quarantined."""

    def raw(self, external_id: Any, payload: dict[str, Any], url: str, now: datetime) -> RawRecord:
        return RawRecord(
            source_id=self.cfg.source_id,
            external_id=str(external_id),
            payload=payload,
            request_url=url,
            fetched_at=now,
            parser_version=self.parser_version,
        )
