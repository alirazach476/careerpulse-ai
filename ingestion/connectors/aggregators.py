"""Large public job-feed APIs: Himalayas (cursor-paged), Arbeitnow (page-paged), RemoteOK."""
from __future__ import annotations

import os
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

from ingestion.core.base import BaseConnector, parse_epoch_s
from ingestion.core.models import NormalizedJob, RawRecord, compute_content_hash, html_to_text
from ingestion.core.storage import utcnow

from .boards import _period

HIMALAYAS = "https://himalayas.app/jobs/api"
ARBEITNOW = "https://www.arbeitnow.com/api/job-board-api"
REMOTEOK = "https://remoteok.com/api"


class HimalayasConnector(BaseConnector):
    """Full feed (~125k jobs, 20/page). Resumes from a saved cursor; each run reads up to
    options.max_pages_per_run pages. A run that does not reach the end is `partial` (no expiry)."""

    parser_version = "himalayas-1.0"

    async def fetch(self) -> AsyncIterator[RawRecord]:
        cursor = self.checkpoint.get("cursor")
        max_pages = int(self.cfg.options.get("max_pages_per_run", 100))
        key = os.environ.get("HIMALAYAS_API_KEY")  # optional: free key = higher rate limits
        if key:
            self.client._client.headers["Authorization"] = f"Bearer {key}"
        pages = 0
        while True:
            params: dict[str, Any] = {"limit": 20}
            if cursor:
                params["cursor"] = cursor
            data = await self.client.get_json(HIMALAYAS, params=params)
            jobs = data.get("jobs") or []
            now = utcnow()
            for j in jobs:
                yield self.raw(j["guid"], j, HIMALAYAS, now)
            cursor, pages = data.get("nextCursor"), pages + 1
            if not cursor or not jobs:
                self.checkpoint, self.complete = {"cursor": None}, True
                return
            self.checkpoint = {"cursor": cursor}
            if pages >= max_pages:
                self.complete = False
                return

    def normalize(self, raw: RawRecord, collected_at: datetime) -> NormalizedJob:
        p = raw.payload
        text = html_to_text(p.get("description"))
        has_sal = p.get("minSalary") is not None or p.get("maxSalary") is not None
        cats = ", ".join(p.get("parentCategories") or []) or None
        return NormalizedJob(
            source_id=raw.source_id, external_id=raw.external_id,
            source_url=p["guid"], application_url=p.get("applicationLink") or p["guid"],
            title=p["title"], company_name=p["companyName"],
            description_text=text, description_html=p.get("description"),
            department=cats,
            location_raw=", ".join(p.get("locationRestrictions") or []) or None,
            work_mode="remote", employment_type_raw=p.get("employmentType"),
            posted_at=parse_epoch_s(p.get("pubDate")), expires_at=parse_epoch_s(p.get("expiryDate")),
            salary_min=p.get("minSalary") if has_sal else None,
            salary_max=p.get("maxSalary") if has_sal else None,
            salary_currency=p.get("currency") if has_sal else None,
            salary_period=_period(p.get("salaryPeriod")) if has_sal else None,
            content_hash=compute_content_hash(p["title"], p["companyName"], text),
            collected_at=collected_at, parser_version=self.parser_version,
            attribution=self.cfg.attribution,
        )


class ArbeitnowConnector(BaseConnector):
    parser_version = "arbeitnow-1.0"

    async def fetch(self) -> AsyncIterator[RawRecord]:
        max_pages = int(self.cfg.options.get("max_pages_per_run", 10))
        for page in range(1, max_pages + 1):
            data = await self.client.get_json(ARBEITNOW, params={"page": page})
            jobs = data.get("data") or []
            now = utcnow()
            for j in jobs:
                yield self.raw(j["slug"], j, ARBEITNOW, now)
            if not jobs or not (data.get("links") or {}).get("next"):
                return
        self.complete = False  # stopped at the page cap, not at the end of the feed

    def normalize(self, raw: RawRecord, collected_at: datetime) -> NormalizedJob:
        p = raw.payload
        text = html_to_text(p.get("description"))
        return NormalizedJob(
            source_id=raw.source_id, external_id=raw.external_id,
            source_url=p["url"], application_url=p["url"],
            title=p["title"], company_name=p["company_name"],
            description_text=text, description_html=p.get("description"),
            department=", ".join(p.get("tags") or []) or None,
            location_raw=p.get("location") or None,
            work_mode="remote" if p.get("remote") else None,  # False != on-site; unknown
            employment_type_raw=", ".join(p.get("job_types") or []) or None,
            posted_at=parse_epoch_s(p.get("created_at")),
            content_hash=compute_content_hash(p["title"], p["company_name"], text),
            collected_at=collected_at, parser_version=self.parser_version,
            attribution=self.cfg.attribution,
        )


class RemoteOKConnector(BaseConnector):
    parser_version = "remoteok-1.0"

    async def fetch(self) -> AsyncIterator[RawRecord]:
        data = await self.client.get_json(REMOTEOK)
        now = utcnow()
        for j in data:
            if isinstance(j, dict) and j.get("id") and j.get("position"):  # first item is legal notice
                yield self.raw(j["id"], j, REMOTEOK, now)

    def normalize(self, raw: RawRecord, collected_at: datetime) -> NormalizedJob:
        p = raw.payload
        text = html_to_text(p.get("description"))
        lo, hi = p.get("salary_min") or None, p.get("salary_max") or None  # 0 = not disclosed
        return NormalizedJob(
            source_id=raw.source_id, external_id=raw.external_id,
            source_url=p["url"], application_url=p.get("apply_url") or p["url"],
            title=p["position"], company_name=p["company"],
            description_text=text, description_html=p.get("description"),
            department=", ".join(p.get("tags") or []) or None,
            location_raw=p.get("location") or None, work_mode="remote",
            posted_at=parse_epoch_s(p.get("epoch")),
            salary_min=lo, salary_max=hi, salary_currency="USD" if (lo or hi) else None,
            salary_period="year" if (lo or hi) else None,  # RemoteOK documents annual USD
            content_hash=compute_content_hash(p["position"], p["company"], text),
            collected_at=collected_at, parser_version=self.parser_version,
            attribution=self.cfg.attribution,
        )
