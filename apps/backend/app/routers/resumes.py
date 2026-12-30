"""Resume upload, editing, analysis and deletion. A resume belongs to one account: every query filters by the signed-in user id. Text and profile are stored encrypted,
are never added to a search index, and are deleted on request, at the end of the retention period, or with the account."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel, Field

from data_platform.resume import analyze as AN
from data_platform.resume import parse as PA
from data_platform.resume import profile as PR

from .. import appdb, crypto
from .. import security as S

router = APIRouter(prefix="/api/v1/resumes", tags=["resumes"])


def purge_expired() -> int:
    r = appdb.run("DELETE FROM app.resume WHERE retain_until < current_date RETURNING resume_id")
    # guest sessions nobody can open any more (cookie expired) go with everything they own
    appdb.run("""DELETE FROM app.account a WHERE a.email LIKE '%%@guest.invalid' AND a.created_at < now() - interval '30 days'
                 AND NOT EXISTS (SELECT 1 FROM app.session s WHERE s.user_id = a.user_id AND s.expires_at > now())""", None, "none")
    return len(r or [])


def _get(u: S.User, resume_id: int) -> dict:
    row = appdb.run("SELECT * FROM app.resume WHERE resume_id = %s AND user_id = %s", (resume_id, u.id), "one")
    if not row: raise HTTPException(404, "No such resume.")   # the same answer for someone else's resume
    return row


def _summary(row: dict) -> dict:
    return {"resume_id": row["resume_id"], "filename": row["filename"], "size_bytes": row["size_bytes"], "uploaded_at": row["uploaded_at"], "retain_until": row["retain_until"]}


@router.post("/upload", dependencies=[Depends(S.limit("upload"))])
async def upload(request: Request, u: S.Signed, file: UploadFile = File(...), consent: bool = Form(...), retain_days: int = Form(90)) -> dict[str, Any]:
    if not consent: raise HTTPException(422, "Consent is needed to store your resume. Without it nothing is saved.")
    if not 7 <= retain_days <= 365: raise HTTPException(422, "retain_days must be between 7 and 365.")
    data = await file.read(PA.MAX_BYTES + 1)
    try:
        text, kind = PA.read(file.filename or "", data)
    except PA.ResumeError as e:
        raise HTTPException(422, str(e)) from e
    purge_expired()
    if appdb.run("SELECT count(*)::int AS n FROM app.resume WHERE user_id = %s", (u.id,), "one")["n"] >= 5: raise HTTPException(409, "You can keep up to 5 resumes. Delete one first.")
    prof = PR.extract(text)
    row = appdb.run("""INSERT INTO app.resume (user_id, filename, mime, size_bytes, text_enc, profile_enc, consent_at, retain_until) VALUES (%s,%s,%s,%s,%s,%s, now(), %s)
                       RETURNING resume_id, filename, size_bytes, uploaded_at, retain_until""",
                    (u.id, (file.filename or "resume")[:120], kind, len(data), crypto.enc(text), crypto.enc(prof), date.today() + timedelta(days=retain_days)), "one")
    S.audit("resume_upload", u.id, str(row["resume_id"]), S.client_ip(request), kind=kind, size=len(data))
    return {**_summary(row), "profile": prof, "completeness": AN.completeness(prof), "hints": AN.hints(prof), "occupation": AN.occupations(text)}


@router.get("")
def list_resumes(u: S.Signed) -> dict:
    purge_expired()
    return {"resumes": [_summary(r) for r in appdb.run("SELECT resume_id, filename, size_bytes, uploaded_at, retain_until FROM app.resume WHERE user_id = %s ORDER BY uploaded_at DESC", (u.id,))]}


@router.get("/{resume_id}")
def get_resume(resume_id: int, u: S.Signed) -> dict:
    r = _get(u, resume_id); prof = crypto.dec(r["profile_enc"])
    return {**_summary(r), "profile": prof, "completeness": AN.completeness(prof), "hints": AN.hints(prof)}


class ProfileEdit(BaseModel):
    profile: dict = Field(...)


@router.put("/{resume_id}/profile")
def edit_profile(resume_id: int, body: ProfileEdit, request: Request, u: S.Signed) -> dict:
    _get(u, resume_id); prof = PR.clean_profile(body.profile)
    appdb.run("UPDATE app.resume SET profile_enc = %s WHERE resume_id = %s AND user_id = %s", (crypto.enc(prof), resume_id, u.id), "none")
    S.audit("resume_profile_edit", u.id, str(resume_id), S.client_ip(request))
    return {"profile": prof, "completeness": AN.completeness(prof), "hints": AN.hints(prof)}


class AnalyzeReq(BaseModel):
    resume_id: int = Field(gt=0)
    ad_key: int | None = Field(default=None, gt=0)
    job_field: str | None = Field(default=None, max_length=80)
    country: str | None = Field(default=None, max_length=60)


@router.post("/analyze")
def analyze(req: AnalyzeReq, u: S.Signed) -> dict[str, Any]:
    r = _get(u, req.resume_id); prof = crypto.dec(r["profile_enc"]); text = crypto.dec(r["text_enc"])
    target = AN.target_skills(req.ad_key, req.job_field, req.country)
    return {"completeness": AN.completeness(prof), "keyword_coverage": AN.coverage(prof, target), "hints": AN.hints(prof), "occupation": AN.occupations(text),
            "profile_used": "your edited profile", "disclaimer": "Transparent measures only: not an ATS score, not a hiring probability."}


@router.get("/{resume_id}/report")
def report(resume_id: int, u: S.Signed, ad_key: int | None = None, job_field: str | None = None, country: str | None = None, format: str = "md") -> Response:
    r = _get(u, resume_id); prof = crypto.dec(r["profile_enc"]); cov = AN.coverage(prof, AN.target_skills(ad_key, job_field, country)); comp = AN.completeness(prof)
    md = [f"# Resume check: {r['filename']}", f"_Generated {date.today()}. Transparent measures; not an ATS score and not a hiring probability._", "", "## Completeness", f"{comp['score']:.0%} of 8 checklist items found.",
          "Found: " + ", ".join(comp["present"]), "Missing: " + (", ".join(comp["missing"]) or "none"), "", "## Skills read", ", ".join(prof["skills"]) or "none"]
    if cov.get("available"):
        a = cov["required_or_technical"]
        md += ["", f"## Keyword coverage ({cov['target']})", f"Technical or required skills matched: {len(a['matched'])} of {len(a['matched']) + len(a['missing'])}", "Missing: " + (", ".join(a["missing"]) or "none"), "Add a missing skill only if you really have it."]
    md += ["", "## Hints"] + [f"- {h}" for h in AN.hints(prof)]
    if format == "pdf":
        from data_platform.export import pdf
        blocks = [("h", x[3:]) if x.startswith("## ") else ("li", x[2:]) if x.startswith("- ") else ("p", x.strip("_")) for x in md[1:] if x.strip()]
        return Response(pdf.build(md[0][2:], blocks), media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="resume-check.pdf"'})
    return PlainTextResponse("\n".join(md))


@router.delete("/{resume_id}")
def delete(resume_id: int, request: Request, u: S.Signed) -> dict:
    _get(u, resume_id)
    appdb.run("DELETE FROM app.resume WHERE resume_id = %s AND user_id = %s", (resume_id, u.id), "none"); S.audit("resume_delete", u.id, str(resume_id), S.client_ip(request))
    return {"status": "deleted"}
