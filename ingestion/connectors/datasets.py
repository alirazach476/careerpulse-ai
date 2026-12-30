"""Licensed downloadable datasets, ingested through the same bronze/silver/state pipeline."""
from __future__ import annotations

import csv
import hashlib
import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

from ingestion.core.base import BaseConnector, parse_dt
from ingestion.core.models import NormalizedJob, RawRecord, compute_content_hash
from ingestion.core.storage import utcnow

PKR_RANGE = re.compile(r"(?i)^\s*PKR\s*([\d,]+)(?:\s*[-\u2013\u2014]\s*([\d,]+))?\s*$")


def _num(s: str | None) -> float | None:
    return float(s.replace(",", "")) if s else None


class SkillzDunyaDatasetConnector(BaseConnector):
    """SkillzDunya monthly open dataset (CC BY 4.0, Zenodo/Hugging Face). options.path = CSV file.
    The file is a snapshot of OPEN ads on its snapshot date; ads absent from a later snapshot expire."""

    parser_version = "skillzdunya-dataset-1.0"

    async def fetch(self) -> AsyncIterator[RawRecord]:
        path = Path(self.cfg.options["path"])
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        now = utcnow()
        with path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                row["_dataset"] = {"file": path.name, "sha256": digest,
                                   "licence": self.cfg.options.get("licence"),
                                   "doi": self.cfg.options.get("doi")}
                yield self.raw(row["id"], row, str(self.cfg.options.get("source_page", "")), now)

    def normalize(self, raw: RawRecord, collected_at: datetime) -> NormalizedJob:
        p = raw.payload
        m = PKR_RANGE.match(p.get("salary_range") or "")
        lo, hi = (_num(m.group(1)), _num(m.group(2) or m.group(1))) if m else (None, None)
        cities = "; ".join(c.strip() for c in (p.get("cities") or "").split(";") if c.strip())
        loc = cities or (p.get("province") or None)
        deadline = parse_dt(p["deadline"]) if p.get("deadline") else None
        return NormalizedJob(
            source_id=raw.source_id, external_id=raw.external_id,
            source_url=p["url"], application_url=p["url"],  # apply steps are on the ad page
            title=p["title"], company_name=p.get("organization") or "",  # blank -> quarantined
            department=p.get("organization_type") or None,
            location_raw=loc,
            posted_at=parse_dt(p["published_at"]).astimezone(UTC) if p.get("published_at") else None,
            expires_at=deadline,
            salary_text=(p.get("salary_range") or None),
            salary_min=lo, salary_max=hi, salary_currency="PKR" if m else None,
            salary_period=None,  # the dataset does not state the period; never assumed
            content_hash=compute_content_hash(
                p["title"], p.get("organization"), p.get("salary_range"), p.get("deadline"),
                p.get("cities"), p.get("education_required"), p.get("experience_required")),
            collected_at=collected_at, parser_version=self.parser_version,
            attribution=self.cfg.attribution,
        )
