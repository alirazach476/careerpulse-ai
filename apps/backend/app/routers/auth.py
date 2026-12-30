"""Registration, login, logout, email verification, password reset, account export and deletion."""
from __future__ import annotations

import json
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .. import appdb, mailer
from .. import security as S

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
GENERIC = "Email or password is wrong, or the account is locked for a few minutes."


class Credentials(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(min_length=1, max_length=200)


class Reset(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=1, max_length=200)


class EmailOnly(BaseModel):
    email: str = Field(max_length=200)


class Token(BaseModel):
    token: str = Field(min_length=20, max_length=200)


def _issue(user_id: int, purpose: str, minutes: int) -> str:
    t = secrets.token_urlsafe(32)
    appdb.run("INSERT INTO app.one_time_token (token_hash, user_id, purpose, expires_at) VALUES (%s,%s,%s,%s)", (S.sha(t), user_id, purpose, datetime.now(UTC) + timedelta(minutes=minutes)), "none")
    ob = appdb.run("INSERT INTO app.outbox (user_id, purpose) VALUES (%s,%s) RETURNING outbox_id", (user_id, purpose), "one")
    if mailer.queue(ob["outbox_id"], user_id, purpose, t): MAILED.add(t)   # sent by email when SMTP_HOST is set; otherwise only recorded
    return t


MAILED: set[str] = set()


def _dev(token: str) -> dict:
    if token in MAILED:   # the token went by email: never in the response
        MAILED.discard(token); return {}
    return {} if S.production() else {"dev_token": token, "dev_note": "Email is not set up on this server (SMTP_HOST is empty), so the one-time token is shown here instead. This only happens outside production."}


@router.post("/register", dependencies=[Depends(S.limit("auth"))])
def register(c: Credentials, request: Request) -> dict:
    email = c.email.strip().lower()
    if not S.EMAIL.match(email): raise HTTPException(422, "That does not look like an email address.")
    why = S.check_password_rules(c.password, email)
    if why: raise HTTPException(422, f"Password: {why}.")
    row = appdb.run("INSERT INTO app.account (email, password_hash) VALUES (%s,%s) ON CONFLICT (email) DO NOTHING RETURNING user_id", (email, S.hash_password(c.password)), "one")
    out = {"status": "created", "message": "If this email can be registered, the account now exists. Verify it with the one-time token, then sign in."}
    if row:
        S.audit("register", row["user_id"], ip=S.client_ip(request)); out |= _dev(_issue(row["user_id"], "verify", 60 * 24))
    else:
        S.audit("register_existing_email", None, ip=S.client_ip(request))
    return out


@router.post("/guest", dependencies=[Depends(S.limit("auth"))])
def guest(request: Request, response: Response) -> dict:
    """A private session without an email or password, for the resume and interview pages. The account belongs to this browser's cookie only: nobody else can open its resumes, and it cannot be signed in to again once the cookie is gone."""
    import secrets
    if S.current_user(request): raise HTTPException(409, "You already have a session.")
    email = f"guest-{secrets.token_hex(8)}@guest.invalid"
    row = appdb.run("INSERT INTO app.account (email, password_hash, email_verified) VALUES (%s,%s,true) RETURNING user_id", (email, S.hash_password(secrets.token_urlsafe(24))), "one")
    csrf = S.start_session(response, request, row["user_id"]); S.audit("guest_session", row["user_id"], ip=S.client_ip(request))
    return {"email": email, "role": "candidate", "email_verified": True, "guest": True, "csrf_token": csrf}


@router.post("/verify-email", dependencies=[Depends(S.limit("auth"))])
def verify(t: Token) -> dict:
    row = appdb.run("UPDATE app.one_time_token SET used_at = now() WHERE token_hash = %s AND purpose = 'verify' AND used_at IS NULL AND expires_at > now() RETURNING user_id", (S.sha(t.token),), "one")
    if not row: raise HTTPException(400, "This link is invalid or has expired.")
    appdb.run("UPDATE app.account SET email_verified = true WHERE user_id = %s", (row["user_id"],), "none"); S.audit("verify_email", row["user_id"])
    return {"status": "verified"}


@router.post("/login", dependencies=[Depends(S.limit("auth"))])
def login(c: Credentials, request: Request, response: Response) -> dict:
    email = c.email.strip().lower()
    u = appdb.run("SELECT user_id, password_hash, role, disabled, failed_logins, locked_until, email_verified FROM app.account WHERE email = %s", (email,), "one")
    now = datetime.now(UTC)
    if not u or u["disabled"] or (u["locked_until"] and u["locked_until"] > now):
        if not u: S.verify_password(c.password, S.hash_password("x" * 12))   # same work whether or not the account exists
        S.audit("login_refused", u["user_id"] if u else None, ip=S.client_ip(request)); raise HTTPException(401, GENERIC)
    if not S.verify_password(c.password, u["password_hash"]):
        fails = u["failed_logins"] + 1; lock = now + timedelta(minutes=S.LOCK_MINUTES) if fails >= S.MAX_FAILS else None
        appdb.run("UPDATE app.account SET failed_logins = %s, locked_until = %s WHERE user_id = %s", (0 if lock else fails, lock, u["user_id"]), "none")
        S.audit("login_failed", u["user_id"], ip=S.client_ip(request), locked=bool(lock)); raise HTTPException(401, GENERIC)
    appdb.run("UPDATE app.account SET failed_logins = 0, locked_until = NULL WHERE user_id = %s", (u["user_id"],), "none")
    csrf = S.start_session(response, request, u["user_id"]); S.audit("login", u["user_id"], ip=S.client_ip(request))
    return {"email": email, "role": u["role"], "email_verified": u["email_verified"], "csrf_token": csrf}


@router.post("/logout")
def logout(request: Request, response: Response) -> dict:
    u = S.current_user(request)
    if u: S.check_csrf(request, u); S.audit("logout", u.id)
    S.end_session(response, request)
    return {"status": "signed out"}


@router.get("/me")
def me(request: Request) -> dict:
    u = S.current_user(request)
    if u is None: return {"role": "guest", "signed_in": False}
    return {"signed_in": True, "email": u["email"], "role": u.role, "email_verified": u["email_verified"], "csrf_token": u["csrf_token"]}


@router.post("/password-reset/request", dependencies=[Depends(S.limit("auth"))])
def reset_request(e: EmailOnly) -> dict:
    row = appdb.run("SELECT user_id FROM app.account WHERE email = %s AND NOT disabled", (e.email.strip().lower(),), "one")
    out = {"status": "ok", "message": "If the account exists, a one-time reset token was created."}
    if row: S.audit("password_reset_requested", row["user_id"]); out |= _dev(_issue(row["user_id"], "reset", 30))
    return out


@router.post("/password-reset/confirm", dependencies=[Depends(S.limit("auth"))])
def reset_confirm(r: Reset) -> dict:
    row = appdb.run("SELECT t.user_id, a.email FROM app.one_time_token t JOIN app.account a USING (user_id) WHERE t.token_hash = %s AND t.purpose = 'reset' AND t.used_at IS NULL AND t.expires_at > now()", (S.sha(r.token),), "one")
    if not row: raise HTTPException(400, "This token is invalid or has expired.")
    why = S.check_password_rules(r.new_password, row["email"])
    if why: raise HTTPException(422, f"Password: {why}.")
    appdb.run("UPDATE app.one_time_token SET used_at = now() WHERE token_hash = %s", (S.sha(r.token),), "none")
    appdb.run("UPDATE app.account SET password_hash = %s, failed_logins = 0, locked_until = NULL WHERE user_id = %s", (S.hash_password(r.new_password), row["user_id"]), "none")
    appdb.run("DELETE FROM app.session WHERE user_id = %s", (row["user_id"],), "none")   # every session ends
    S.audit("password_reset", row["user_id"])
    return {"status": "password changed; sign in again"}


@router.get("/export")
def export_my_data(u: S.Signed) -> dict:
    """Everything stored about the signed-in user, except the encrypted resume text (see /resumes)."""
    f = lambda sql: appdb.run(sql, (u.id,))   # noqa: E731
    return json.loads(json.dumps({"account": {"email": u["email"], "role": u.role, "email_verified": u["email_verified"]},
                                  "saved_jobs": f("SELECT * FROM app.saved_job WHERE user_id=%s"), "feedback": f("SELECT * FROM app.feedback WHERE user_id=%s"),
                                  "applications": f("SELECT * FROM app.application WHERE user_id=%s"), "preferences": f("SELECT data FROM app.preference WHERE user_id=%s"),
                                  "resumes": f("SELECT resume_id, filename, uploaded_at, retain_until FROM app.resume WHERE user_id=%s")}, default=str))


class Delete(BaseModel):
    password: str = Field(max_length=200)


@router.post("/delete-account")
def delete_account(d: Delete, request: Request, response: Response, u: S.Signed) -> dict:
    row = appdb.run("SELECT password_hash FROM app.account WHERE user_id = %s", (u.id,), "one")
    if not S.verify_password(d.password, row["password_hash"]): raise HTTPException(403, "Password is wrong.")
    appdb.run("DELETE FROM app.account WHERE user_id = %s", (u.id,), "none")   # cascades to resumes, saved jobs, applications, sessions
    appdb.run("UPDATE app.audit SET user_id = NULL WHERE user_id = %s", (u.id,), "none")
    S.audit("account_deleted", None, ip=S.client_ip(request)); S.end_session(response, request)
    return {"status": "account and personal data deleted"}
