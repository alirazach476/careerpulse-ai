"""SmartRecruiters public Posting API (list + per-posting detail for the description)."""
from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path

import yaml

from ingestion.core.base import BaseConnector, parse_dt
from ingestion.core.http import FetchError
from ingestion.core.models import NormalizedJob, RawRecord, compute_content_hash, html_to_text
from ingestion.core.storage import utcnow

BASE = "https://api.smartrecruiters.com/v1/companies/{t}/postings"


def _truthy(v: object) -> bool:
    return v is True or str(v).lower() == "true"


class SmartRecruitersConnector(BaseConnector):
    """options.boards (+ boards_file): [{token, company}]. One failing board never stops the rest."""

    parser_version = "smartrecruiters-1.0"

    def _boards(self) -> list[dict[str, str]]:
        boards = list(self.cfg.options.get("boards", []))
        if self.cfg.options.get("boards_file"):
            boards += yaml.safe_load(Path(self.cfg.options["boards_file"]).read_text("utf-8"))["boards"]
        seen: set[str] = set()
        return [b for b in boards if not (b["token"] in seen or seen.add(b["token"]))]

    async def fetch(self) -> AsyncIterator[RawRecord]:
        for board in self._boards():
            url = BASE.format(t=board["token"])
            try:
                ids: list[str] = []
                offset = 0
                while True:
                    page = await self.client.get_json(url, params={"limit": 100, "offset": offset})
                    ids += [p["id"] for p in page.get("content", [])]
                    offset += 100
                    if offset >= int(page.get("totalFound", 0)) or not page.get("content"):
                        break
                for pid in ids:
                    detail = await self.client.get_json(f"{url}/{pid}")
                    detail["_board"] = board
                    yield self.raw(f"{board['token']}:{pid}", detail, url, utcnow())
            except FetchError as e:
                self.errors.append(f"{board['token']}: {e}")

    def normalize(self, raw: RawRecord, collected_at: datetime) -> NormalizedJob:
        p = raw.payload
        loc = p.get("location") or {}
        sections = ((p.get("jobAd") or {}).get("sections")) or {}
        html = "\n".join(s.get("text", "") for k in
                         ("jobDescription", "qualifications", "additionalInformation")
                         if (s := sections.get(k)))
        text = html_to_text(html)
        mode = "remote" if _truthy(loc.get("remote")) else "hybrid" if _truthy(loc.get("hybrid")) else None
        company = (p.get("company") or {}).get("name") or p["_board"].get("company")
        return NormalizedJob(
            source_id=raw.source_id, external_id=raw.external_id,
            source_url=p["postingUrl"], application_url=p.get("applyUrl") or p["postingUrl"],
            title=p["name"], company_name=company or "",
            description_text=text, description_html=html or None,
            department=((p.get("function") or {}).get("label")),
            location_raw=loc.get("fullLocation") or None, work_mode=mode,
            employment_type_raw=(p.get("typeOfEmployment") or {}).get("label"),
            posted_at=parse_dt(p.get("releasedDate")),
            content_hash=compute_content_hash(p["name"], company, text),
            collected_at=collected_at, parser_version=self.parser_version,
        )
