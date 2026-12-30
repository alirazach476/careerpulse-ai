from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime

from ingestion.core.base import BaseConnector, parse_dt
from ingestion.core.models import NormalizedJob, RawRecord, compute_content_hash, html_to_text
from ingestion.core.storage import utcnow

URL = "https://jobicy.com/api/jobs"


def _first(v: object) -> str | None:
    if isinstance(v, list):
        return ", ".join(str(x) for x in v) or None
    return str(v) if v else None


class JobicyConnector(BaseConnector):
    parser_version = "jobicy-1.0"

    async def fetch(self) -> AsyncIterator[RawRecord]:
        params = {"count": int(self.cfg.options.get("count", 50))}
        if self.cfg.options.get("industry"):
            params["industry"] = self.cfg.options["industry"]
        data = await self.client.get_json(URL, params=params)
        now = utcnow()
        for job in data.get("jobs", []):
            yield self.raw(job["id"], job, URL, now)

    def normalize(self, raw: RawRecord, collected_at: datetime) -> NormalizedJob:
        p = raw.payload
        html = p.get("jobDescription")
        text = html_to_text(html)
        return NormalizedJob(
            source_id=raw.source_id,
            external_id=raw.external_id,
            source_url=p["url"],
            application_url=p["url"],  # Jobicy requires apply buttons to use its feed URL
            title=p["jobTitle"],
            company_name=p["companyName"],
            description_text=text,
            description_html=html,
            department=_first(p.get("jobIndustry")),
            location_raw=_first(p.get("jobGeo")),
            work_mode="remote",
            employment_type_raw=_first(p.get("jobType")),
            posted_at=parse_dt(p.get("pubDate")),
            expires_at=parse_dt(p.get("expiryDate")),
            content_hash=compute_content_hash(p["jobTitle"], p["companyName"], text),
            collected_at=collected_at,
            parser_version=self.parser_version,
            attribution=self.cfg.attribution,
        )
