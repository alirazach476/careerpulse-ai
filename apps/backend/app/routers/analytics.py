"""Market overview endpoints."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from .. import schemas as S
from .. import service

router = APIRouter(prefix="/api/v1", tags=["analytics"])


def _known(value: str | None, group: str, name: str) -> str | None:
    if value is not None and value not in {x["name"] for x in service.filters()[group]}:
        raise HTTPException(422, f"unknown {name}")
    return value


def country(country: Annotated[str | None, Query(max_length=80)] = None) -> str | None:
    return _known(country, "countries", "country")


def field(field: Annotated[str | None, Query(max_length=80)] = None) -> str | None:
    return _known(field, "fields", "field")


Country, Field = Annotated[str | None, Depends(country)], Annotated[str | None, Depends(field)]


@router.get("/filters", response_model=S.Filters)
def filters(status: S.Status = "current"):
    return service.filters(status)


@router.get("/analytics/overview", response_model=S.Overview)
def overview(country: Country, field: Field, status: S.Status = "current"):
    return service.overview(country, field, status)


@router.get("/analytics/skills", response_model=S.Skills)
def skills(country: Country, field: Field, status: S.Status = "current", level: Annotated[str | None, Query(pattern="^(required|preferred|mentioned)$")] = None):
    return service.skills(country, field, status, level)


@router.get("/analytics/salaries", response_model=S.Pay)
def salaries(country: Country, field: Field, status: S.Status = "current", currency: Annotated[str | None, Query(pattern="^[A-Z]{3}$")] = None):
    return service.pay(country, field, status, currency)


@router.get("/analytics/flows")
def flows(country: Country, field: Field, status: S.Status = "current"):
    return service.flows(country, field, status)


@router.get("/analytics/locations", response_model=S.Locations)
def locations(country: Country, field: Field, status: S.Status = "current"):
    return service.locations(country, field, status)


@router.get("/analytics/trends", response_model=S.Trends)
def trends(country: Country, field: Field):
    return service.trends(country, field)


@router.get("/analytics/employers", response_model=S.Employers)
def employers(country: Country, field: Field, status: S.Status = "current", search: Annotated[str | None, Query(min_length=2, max_length=80)] = None,
              page: Annotated[int, Query(ge=1, le=5000)] = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 25):
    return service.employers(country, field, status, search, page, page_size)


@router.get("/analytics/data-quality", response_model=S.Quality)
def quality():
    return service.quality()


@router.get("/analytics/research", response_model=S.Research)
def research():
    found = service.research()
    if not found:
        raise HTTPException(503, "The statistical analysis has not been run yet")
    return found
