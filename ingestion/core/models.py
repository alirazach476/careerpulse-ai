"""Typed records flowing through ingestion: RawRecord (bronze) -> NormalizedJob (silver-ready)."""
from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from datetime import datetime
from typing import Any, Literal

from bs4 import BeautifulSoup
from pydantic import BaseModel, field_validator, model_validator


class RawRecord(BaseModel):
    """One unmodified source record plus provenance. Written immutably to bronze."""

    source_id: str
    external_id: str
    payload: dict[str, Any]
    request_url: str
    fetched_at: datetime
    parser_version: str


WorkMode = Literal["remote", "hybrid", "onsite"]


class NormalizedJob(BaseModel):
    """Source-agnostic job. Unknown values stay None; nothing is inferred or invented."""

    source_id: str
    external_id: str
    source_url: str
    application_url: str | None = None
    title: str
    company_name: str
    description_text: str | None = None
    description_html: str | None = None
    department: str | None = None
    location_raw: str | None = None
    work_mode: WorkMode | None = None  # only set when the source states it
    employment_type_raw: str | None = None
    posted_at: datetime | None = None
    expires_at: datetime | None = None
    # Compensation: only values the source itself disclosed. Never predicted here.
    salary_text: str | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    salary_period: Literal["hour", "day", "week", "month", "year"] | None = None
    content_hash: str
    collected_at: datetime
    parser_version: str
    attribution: str | None = None  # required credit string for sources that demand it

    @field_validator("title", "company_name")
    @classmethod
    def _non_blank(cls, v: str) -> str:
        v = clean_text(v)
        if not v:
            raise ValueError("must not be blank")
        return v

    @field_validator("source_url", "application_url")
    @classmethod
    def _http_url(cls, v: str | None) -> str | None:
        if v is not None and not re.match(r"^https?://", v):
            raise ValueError("must be an http(s) URL")
        return v

    @field_validator("posted_at", "expires_at", "collected_at")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime must be timezone-aware")
        return v

    @model_validator(mode="after")
    def _salary_sane(self) -> NormalizedJob:
        lo, hi = self.salary_min, self.salary_max
        if lo is not None and lo < 0 or hi is not None and hi < 0:
            raise ValueError("negative salary")
        if lo is not None and hi is not None and lo > hi:
            raise ValueError("salary_min > salary_max")
        if (lo is not None or hi is not None) and not self.salary_currency:
            raise ValueError("salary value without currency")
        return self


def clean_text(s: str | None) -> str:
    """NFKC-normalise and collapse whitespace; keeps tokens such as C++, C#, .NET intact."""
    if not s:
        return ""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s)).strip()


def html_to_text(raw: str | None) -> str | None:
    if not raw:
        return None
    soup = BeautifulSoup(html.unescape(raw) if "&lt;" in raw else raw, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for blk in soup.find_all(["p", "div", "li", "ul", "ol", "h1", "h2", "h3", "h4", "tr"]):
        blk.append("\n")  # line breaks only at block boundaries; inline tags stay inline
    text = soup.get_text()
    text = "\n".join(clean_text(line) for line in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text or None


def compute_content_hash(*parts: str | None) -> str:
    """Hash of the semantically meaningful fields, used for change detection."""
    joined = "\x1f".join(clean_text(p) for p in parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()
