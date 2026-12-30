"""Report generation and export (Markdown, CSV, Excel). Market reports need a researcher or administrator account; they are built from the same tools and report tables as the dashboards,
with the coverage notes attached. PDF is not built. Cells are protected against spreadsheet formulas."""
from __future__ import annotations

import csv
import io
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from data_platform.rag import copilot as CP
from data_platform.rag import tools as T

from .. import security as S
from .. import service

router = APIRouter(prefix="/api/v1/reports", tags=["reports"], dependencies=[Depends(S.limit("default"))])


class ReportReq(BaseModel):
    kind: Literal["market", "skills", "salary", "company", "regional"]
    country: str | None = Field(default=None, max_length=60)
    job_field: str | None = Field(default=None, max_length=80)
    employer: str | None = Field(default=None, max_length=100)
    format: Literal["md", "csv", "xlsx", "pdf"] = "md"


def table(name: str, rows: list[dict], note: str = "") -> dict:
    cols = list(rows[0]) if rows else []
    return {"name": name, "columns": cols, "rows": [[r.get(c) for c in cols] for r in rows], "note": note}


def build(req: ReportReq) -> tuple[str, list[dict], list[str]]:
    notes = [T.LIMITS, f"Generated {date.today()}."]; tabs = []
    if req.kind in ("market", "skills") and not req.country and req.kind == "skills": pass
    if req.kind == "market":
        o = T.ads_overview(req.country); tabs.append(table("Ad counts", o.rows))
        s = T.top_skills(req.country, req.job_field, None, 15); tabs.append(table("Most named skills", s.rows, s.insufficient or ""))
        if req.country:
            p = T.pay_summary(req.country, req.job_field); tabs.append(table("Advertised pay (stated in ads)", p.rows, p.insufficient or "Advertised pay, not what people earn."))
        e = T.top_employers(req.country, req.job_field, 10); tabs.append(table("Employers with the most ads", e.rows, e.insufficient or ""))
        return f"Job market report: {req.country or 'all countries'}", tabs, notes
    if req.kind == "skills":
        s = T.top_skills(req.country, req.job_field, None, 25); tabs.append(table("Most named skills", s.rows, s.insufficient or ""))
        return f"Skills report: {req.country or 'all countries'}, {req.job_field or 'all job fields'}", tabs, notes
    if req.kind == "salary":
        if not req.country: raise HTTPException(422, "A salary report needs a country.")
        p = T.pay_summary(req.country, None); tabs.append(table("Advertised pay, all fields", p.rows, p.insufficient or ""))
        rows = []
        for f in CP.FIELDS:
            r = T.pay_summary(req.country, f)
            if not r.insufficient and r.rows: rows.append({"job_field": f, **r.rows[0]})
        tabs.append(table("By job field (only groups with enough ads)", rows, "Fields with too few ads are left out, not shown as zero."))
        notes.append("These are pay figures stated in ads. They are not model estimates and not what people earn.")
        return f"Salary benchmarking: {req.country}", tabs, notes
    if req.kind == "company":
        if not req.employer: raise HTTPException(422, "A company report needs an employer name.")
        from data_platform.agents import tools as A
        o = A.call("get_company_profile", {"employer": req.employer})
        if not o.ok: raise HTTPException(404, o.insufficient or o.error or "no such employer")
        tabs.append(table("Ads by country and field", o.data["rows"]))
        return f"Company hiring report: {', '.join(o.data['employers_matched'][:3])}", tabs, notes
    d = service.locations(req.country, req.job_field, "current")
    tabs.append(table("Countries", d["countries"])); tabs.append(table("Cities", d["cities"]))
    notes += d.get("notes", []) + ["A place with no ads here may simply be a place our sources do not cover; it does not mean no demand."]
    return f"Regional report: {req.country or 'all countries'}", tabs, notes


def safe(v: Any) -> Any:
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@") else v


@router.post("/generate")
def generate(req: ReportReq, request: Request, u: S.ResearcherUp) -> Response:
    title, tabs, notes = build(req); S.audit("report", u.id, req.kind, S.client_ip(request), fmt=req.format)
    fname = f"{req.kind}-report-{date.today()}"
    if req.format == "md":
        md = [f"# {title}", ""] + [f"_{n}_" for n in notes] + [""]
        for t in tabs:
            md += [f"## {t['name']}", t["note"] and f"_{t['note']}_", ""]
            if t["rows"]:
                md += ["| " + " | ".join(map(str, t["columns"])) + " |", "|" + "---|" * len(t["columns"])] + ["| " + " | ".join(str(safe(c)) if c is not None else "" for c in r) + " |" for r in t["rows"][:60]] + [""]
            else: md += ["No rows.", ""]
        return Response("\n".join(md), media_type="text/markdown; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{fname}.md"'})
    if req.format == "pdf":
        from data_platform.export import pdf
        blocks: list[tuple] = [("p", n) for n in notes]
        for t in tabs:
            blocks.append(("h", t["name"]))
            if t["note"]: blocks.append(("p", t["note"]))
            blocks.append(("table", t["columns"], [[safe(c) if c is not None else "" for c in r] for r in t["rows"]]) if t["rows"] else ("p", "No rows."))
        return Response(pdf.build(title, blocks), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{fname}.pdf"'})
    if req.format == "csv":
        buf = io.StringIO(); w = csv.writer(buf); w.writerow([title])
        for n in notes: w.writerow([n])
        for t in tabs:
            w.writerow([]); w.writerow([t["name"]]); w.writerow(t["columns"])
            for r in t["rows"]: w.writerow([safe(c) for c in r])
        return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{fname}.csv"'})
    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active; ws.title = "About"; ws.append([title])
    for n in notes: ws.append([n])
    for t in tabs:
        sh = wb.create_sheet(t["name"][:31]); sh.append([safe(c) for c in t["columns"]])
        for r in t["rows"]: sh.append([safe(c) for c in r])
        if t["note"]: sh.append([]); sh.append([t["note"]])
    out = io.BytesIO(); wb.save(out)
    return Response(out.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="{fname}.xlsx"'})
