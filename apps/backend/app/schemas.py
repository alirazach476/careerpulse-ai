"""Shapes of the answers. Shares are 0 to 1. A missing value is null, never a guess."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel

Status = Literal["current", "open", "all"]


class Count(BaseModel):
    name: str
    ads: int


class Filters(BaseModel):
    countries: list[Count]
    fields: list[Count]
    statuses: dict[str, str]


class Totals(BaseModel):
    ads: int
    confirmed_open: int
    not_known_closed: int
    closed: int
    employers: int
    countries: int
    says_remote: int
    says_hybrid: int
    beginner: int
    with_pay: int
    first_posted: date | None
    last_posted: date | None


class Skill(BaseModel):
    skill: str
    ads: int
    share: float


class Overview(BaseModel):
    totals: Totals
    fields: list[Count]
    levels: list[Count]
    countries: list[Count]
    employers: list[Count]
    skills: list[Skill]
    loaded_at: datetime | None
    notes: list[str]


class Pair(BaseModel):
    skill_a: str
    skill_b: str
    together: int
    lift: float | None = None


class FieldSkill(BaseModel):
    job_field: str
    skill: str
    share: float


class TextSkill(Skill):
    category: str
    required_share: float | None = None


class Skills(BaseModel):
    ads_read: int
    ads_with_skills: int
    skills: list[TextSkill]
    by_field: list[FieldSkill]
    pairs: list[Pair]
    notes: list[str]


class PayGroup(BaseModel):
    name: str
    ads: int
    employers: int
    q1: float
    median: float
    q3: float
    p10: float | None = None
    p90: float | None = None


class Bin(BaseModel):
    low: float
    high: float
    ads: int


class Pay(BaseModel):
    currency: str
    currencies: list[Count]
    total: PayGroup | None
    histogram: list[Bin]
    by_field: list[PayGroup]
    by_level: list[PayGroup]
    by_country: list[PayGroup]
    groups_hidden: int
    notes: list[str]


class Country(BaseModel):
    name: str
    ads: int
    employers: int


class City(BaseModel):
    country: str
    city: str
    ads: int


class Locations(BaseModel):
    countries: list[Country]
    cities: list[City]
    notes: list[str]


class Month(BaseModel):
    month: date
    open: int
    unknown: int
    closed: int


class Trends(BaseModel):
    months: list[Month]
    without_date: int
    notes: list[str]


class Employer(BaseModel):
    employer: str
    ads: int
    countries: int
    main_field: str
    main_country: str
    with_pay: int


class Employers(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[Employer]


class Dataset(BaseModel):
    dataset: str
    rows_total: int
    ai_profiles: int
    real_rows: int
    real_ads_unique: int
    real_ads_with_ai_text: int
    loaded_at: datetime | None
    rejected: int | None
    has_country: float | None
    has_place: float | None
    has_posted_date: float | None
    has_employment_type: float | None
    has_pay: float | None
    has_link: float | None
    text_from_ad: float | None


class Quality(BaseModel):
    datasets: list[Dataset]
    notes: list[str]


class Research(BaseModel):
    made_at: datetime
    seed: int
    findings: list[dict[str, Any]]
