from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime

from ingestion.core.base import BaseConnector, parse_dt
from ingestion.core.models import NormalizedJob, RawRecord, compute_content_hash, html_to_text
from ingestion.core.storage import utcnow

URL = "https://remotive.com/api/remote-jobs"


class RemotiveConnector(BaseConnector):
    """Single request per run (Remotive asks for <=4 calls/day); category filter is client-side."""

    parser_version = "remotive-1.0"

    async def fetch(self) -> AsyncIterator[RawRecord]:
        data = await self.client.get_json(URL)
        now = utcnow()
        allow = {c.lower() for c in self.cfg.options.get("categories") or []}
        for job in data.get("jobs", []):
            if allow and (job.get("category") or "").lower() not in allow:
                continue
            yield self.raw(job["id"], job, URL, now)

    def normalize(self, raw: RawRecord, collected_at: datetime) -> NormalizedJob:
        p = raw.payload
        text = html_to_text(p.get("description"))
        return NormalizedJob(
            source_id=raw.source_id,
            external_id=raw.external_id,
            source_url=p["url"],
            application_url=p["url"],  # Remotive requires linking back to its own listing
            title=p["title"],
            company_name=p["company_name"],
            description_text=text,
            description_html=p.get("description"),
            department=p.get("category"),
            location_raw=p.get("candidate_required_location") or None,
            work_mode="remote",
            employment_type_raw=p.get("job_type") or None,
            posted_at=parse_dt(p.get("publication_date")),
            salary_text=(p.get("salary") or "").strip() or None,
            content_hash=compute_content_hash(p["title"], p["company_name"], text),
            collected_at=collected_at,
            parser_version=self.parser_version,
            attribution=self.cfg.attribution,
        )
