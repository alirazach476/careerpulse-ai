"""Greenhouse, Lever and Ashby public job-board APIs. One failing board never stops the rest."""
from __future__ import annotations

import re
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

from ingestion.core.base import BaseConnector, parse_dt
from ingestion.core.http import FetchError
from ingestion.core.models import NormalizedJob, RawRecord, compute_content_hash, html_to_text
from ingestion.core.storage import utcnow

PERIODS = {"year": "year", "annual": "year", "month": "month", "week": "week", "day": "day",
           "hour": "hour"}


def _period(text: str | None) -> str | None:
    t = (text or "").lower()
    return next((v for k, v in PERIODS.items() if k in t), None)


def _mode(text: str | None) -> str | None:
    t = re.sub(r"[^a-z]", "", (text or "").lower())
    return {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite"}.get(t)


class _BoardConnector(BaseConnector):
    """Config: options.boards = [{token: str, company: str}]."""

    def _boards(self) -> list[dict[str, str]]:
        boards = list(self.cfg.options.get("boards", []))
        if self.cfg.options.get("boards_file"):  # verified board lists live in configs/boards/
            from pathlib import Path

            import yaml
            boards += yaml.safe_load(Path(self.cfg.options["boards_file"]).read_text("utf-8"))["boards"]
        seen: set[str] = set()
        return [b for b in boards if not (b["token"] in seen or seen.add(b["token"]))]

    def _board_url(self, token: str) -> tuple[str, dict[str, Any] | None]:
        raise NotImplementedError

    def _jobs_from(self, data: Any) -> list[dict[str, Any]]:
        raise NotImplementedError

    async def fetch(self) -> AsyncIterator[RawRecord]:
        for board in self._boards():
            url, params = self._board_url(board["token"])
            try:
                data = await self.client.get_json(url, params=params)
            except FetchError as e:
                self.errors.append(f"{board['token']}: {e}")
                continue
            now = utcnow()
            for job in self._jobs_from(data):
                job["_board"] = board  # provenance for company fallback
                yield self.raw(f"{board['token']}:{job['id']}", job, url, now)


class GreenhouseConnector(_BoardConnector):
    parser_version = "greenhouse-1.0"

    def _board_url(self, token: str):
        return f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs", {"content": "true"}

    def _jobs_from(self, data: Any) -> list[dict[str, Any]]:
        return data.get("jobs", [])

    def normalize(self, raw: RawRecord, collected_at: datetime) -> NormalizedJob:
        p = raw.payload
        company = p.get("company_name") or p["_board"].get("company")
        text = html_to_text(p.get("content"))  # Greenhouse HTML arrives entity-escaped
        depts = ", ".join(d["name"] for d in p.get("departments") or [] if d.get("name"))
        return NormalizedJob(
            source_id=raw.source_id,
            external_id=raw.external_id,
            source_url=p["absolute_url"],
            application_url=p["absolute_url"],
            title=p["title"],
            company_name=company or "",
            description_text=text,
            department=depts or None,
            location_raw=(p.get("location") or {}).get("name"),
            posted_at=parse_dt(p.get("first_published")),
            content_hash=compute_content_hash(p["title"], company, text),
            collected_at=collected_at,
            parser_version=self.parser_version,
        )


class LeverConnector(_BoardConnector):
    parser_version = "lever-1.0"

    def _board_url(self, token: str):
        return f"https://api.lever.co/v0/postings/{token}", {"mode": "json"}

    def _jobs_from(self, data: Any) -> list[dict[str, Any]]:
        return data if isinstance(data, list) else []

    def normalize(self, raw: RawRecord, collected_at: datetime) -> NormalizedJob:
        p = raw.payload
        cat = p.get("categories") or {}
        sal = p.get("salaryRange") or {}
        has_sal = sal.get("min") is not None or sal.get("max") is not None
        text = p.get("descriptionPlain") or html_to_text(p.get("description"))
        company = p["_board"].get("company")
        return NormalizedJob(
            source_id=raw.source_id,
            external_id=raw.external_id,
            source_url=p["hostedUrl"],
            application_url=p.get("applyUrl") or p["hostedUrl"],
            title=p["text"],
            company_name=company or "",
            description_text=text,
            department=cat.get("department") or cat.get("team"),
            location_raw=cat.get("location"),
            work_mode=_mode(p.get("workplaceType")),
            employment_type_raw=cat.get("commitment"),
            posted_at=parse_dt(p.get("createdAt")),
            salary_min=sal.get("min") if has_sal else None,
            salary_max=sal.get("max") if has_sal else None,
            salary_currency=sal.get("currency") if has_sal else None,
            salary_period=_period(sal.get("interval")) if has_sal else None,
            content_hash=compute_content_hash(p["text"], company, text),
            collected_at=collected_at,
            parser_version=self.parser_version,
        )


class AshbyConnector(_BoardConnector):
    parser_version = "ashby-1.0"

    def _board_url(self, token: str):
        return (f"https://api.ashbyhq.com/posting-api/job-board/{token}",
                {"includeCompensation": "true"})

    def _jobs_from(self, data: Any) -> list[dict[str, Any]]:
        return [j for j in data.get("jobs", []) if j.get("isListed", True)]

    def normalize(self, raw: RawRecord, collected_at: datetime) -> NormalizedJob:
        p = raw.payload
        comp = p.get("compensation") or {}
        salary = next((c for c in comp.get("summaryComponents") or []
                       if c.get("compensationType") == "Salary"
                       and (c.get("minValue") is not None or c.get("maxValue") is not None)), None)
        text = p.get("descriptionPlain") or html_to_text(p.get("descriptionHtml"))
        company = p["_board"].get("company")
        mode = _mode(p.get("workplaceType")) or ("remote" if p.get("isRemote") else None)
        return NormalizedJob(
            source_id=raw.source_id,
            external_id=raw.external_id,
            source_url=p["jobUrl"],
            application_url=p.get("applyUrl") or p["jobUrl"],
            title=p["title"],
            company_name=company or "",
            description_text=text,
            description_html=p.get("descriptionHtml"),
            department=p.get("department"),
            location_raw=p.get("location"),
            work_mode=mode,
            employment_type_raw=p.get("employmentType"),
            posted_at=parse_dt(p.get("publishedAt")),
            salary_text=comp.get("scrapeableCompensationSalarySummary") if salary else None,
            salary_min=salary.get("minValue") if salary else None,
            salary_max=salary.get("maxValue") if salary else None,
            salary_currency=salary.get("currencyCode") if salary else None,
            salary_period=_period(salary.get("interval")) if salary else None,
            content_hash=compute_content_hash(p["title"], company, text),
            collected_at=collected_at,
            parser_version=self.parser_version,
        )


class WorkableConnector(_BoardConnector):
    """Workable public widget API (documented embed endpoint). Only boards linked from the employer's
    own career page are listed; Workable rate-limits bulk probing, so keep the board list explicit."""

    parser_version = "workable-1.0"

    def _board_url(self, token: str):
        return f"https://apply.workable.com/api/v1/widget/accounts/{token}", {"details": "true"}

    def _jobs_from(self, data: Any) -> list[dict[str, Any]]:
        return [{**j, "id": j["shortcode"], "_company": data.get("name")} for j in data.get("jobs", [])]

    def normalize(self, raw: RawRecord, collected_at: datetime) -> NormalizedJob:
        p = raw.payload
        company = p.get("_company") or p["_board"].get("company")
        text = html_to_text(p.get("description"))
        loc = ", ".join(x for x in (p.get("city"), p.get("state"), p.get("country")) if x) or None
        tele = str(p.get("telecommuting")).lower() == "true"
        return NormalizedJob(
            source_id=raw.source_id,
            external_id=raw.external_id,
            source_url=p["url"],
            application_url=p.get("application_url") or p["url"],
            title=p["title"],
            company_name=company or "",
            description_text=text,
            description_html=p.get("description"),
            department=p.get("department") or p.get("function"),
            location_raw=loc,
            work_mode="remote" if tele else None,
            employment_type_raw=p.get("employment_type"),
            posted_at=parse_dt(p.get("published_on")),
            content_hash=compute_content_hash(p["title"], company, text),
            collected_at=collected_at,
            parser_version=self.parser_version,
        )
