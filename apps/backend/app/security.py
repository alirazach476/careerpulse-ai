"""Accounts, sessions and protection. Passwords: scrypt with a random salt. Sessions: random token in an HttpOnly cookie, only its hash is stored; a separate CSRF token
must be sent in a header on every state-changing request. Rate limits are in memory (one API process); lockout after repeated failed logins; audit rows for sensitive actions."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from . import appdb

COOKIE, CSRF_COOKIE = "cp_session", "cp_csrf"
SESSION_DAYS = 7
MAX_FAILS, LOCK_MINUTES = 5, 15
COMMON = {"password", "password1", "1234567890", "qwertyuiop", "letmein123", "iloveyou12", "welcome123", "admin12345", "changeme123", "password123"}


def production() -> bool:
    return os.environ.get("APP_ENV", "development") == "production"


# ---- passwords ----
def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return "scrypt$16384$8$1$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(h).decode()


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, h = stored.split("$")
        calc = hashlib.scrypt(pw.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(calc, base64.b64decode(h))
    except Exception:  # noqa: BLE001
        return False


def check_password_rules(pw: str, email: str) -> str | None:
    if len(pw) < 10: return "use at least 10 characters"
    if len(pw) > 200: return "too long"
    if pw.lower() in COMMON or pw.lower() == email.lower() or email.split("@")[0].lower() in pw.lower() and len(email.split("@")[0]) >= 4: return "too easy to guess"
    if len(set(pw)) < 5: return "use more different characters"
    return None


EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,120}\.[A-Za-z]{2,}$")


def sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# ---- rate limiting (login, upload and assistant counted in the database; the general limit in memory) ----
_hits: dict[tuple, deque] = defaultdict(deque)
_lock = threading.Lock()
LIMITS = {"auth": (10, 60), "upload": (10, 3600), "assistant": (30, 60), "default": (int(os.environ.get("RATE_LIMIT_DEFAULT", "240")), 60)}   # the default can be raised for load tests


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


PERSISTENT = ("auth", "upload", "assistant")   # counted in the database; the general limit stays in memory (cheap, and losing it on restart does no harm)


def _deny(window: int, retry: int) -> None:
    raise HTTPException(429, f"Too many requests. Try again in {retry} seconds.", headers={"Retry-After": str(retry)})


def rate_limit(request: Request, bucket: str = "default") -> None:
    n, window = LIMITS[bucket]; ip = client_ip(request)
    if bucket in PERSISTENT:
        try:   # fixed windows: a burst across a window edge can reach twice the limit
            start = int(time.time()) // window
            row = appdb.run("INSERT INTO app.rate_hit (bucket, ip, window_start, n) VALUES (%s,%s,%s,1) ON CONFLICT (bucket, ip, window_start) DO UPDATE SET n = app.rate_hit.n + 1 RETURNING n",
                            (bucket, ip, start), "one")
            if secrets.randbelow(100) == 0: appdb.run("DELETE FROM app.rate_hit WHERE bucket = %s AND window_start < %s", (bucket, start - 2), "none")
            if row["n"] > n: _deny(window, window - int(time.time()) % window)
            return
        except HTTPException: raise
        except Exception: pass  # noqa: BLE001 - database trouble: fall back to the in-memory count below
    key = (bucket, ip); now = time.monotonic()
    with _lock:
        q = _hits[key]
        while q and now - q[0] > window: q.popleft()
        if len(q) >= n: _deny(window, int(window - (now - q[0])) + 1)
        q.append(now)


def limit(bucket: str):
    def dep(request: Request) -> None:
        rate_limit(request, bucket)
    return dep


def reset_limits() -> None:
    with _lock: _hits.clear()
    try: appdb.run("DELETE FROM app.rate_hit", None, "none")
    except Exception: pass  # noqa: BLE001,S110


# ---- audit ----
def audit(action: str, user_id: int | None = None, target: str | None = None, ip: str | None = None, **detail: Any) -> None:
    import json
    appdb.run("INSERT INTO app.audit (user_id, action, target, ip, detail) VALUES (%s,%s,%s,%s,%s)", (user_id, action, target, ip, json.dumps(detail)), "none")


# ---- sessions ----
def start_session(response: Response, request: Request, user_id: int) -> str:
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
    exp = datetime.now(UTC) + timedelta(days=SESSION_DAYS)
    appdb.run("INSERT INTO app.session (user_id, token_hash, csrf_token, expires_at, ip, user_agent) VALUES (%s,%s,%s,%s,%s,%s)",
              (user_id, sha(token), csrf, exp, client_ip(request), (request.headers.get("user-agent") or "")[:200]), "none")
    age, secure = SESSION_DAYS * 86400, production()
    response.set_cookie(COOKIE, token, httponly=True, max_age=age, path="/", samesite="lax", secure=secure)
    response.set_cookie(CSRF_COOKIE, csrf, httponly=False, max_age=age, path="/", samesite="lax", secure=secure)
    return csrf


def end_session(response: Response, request: Request) -> None:
    t = request.cookies.get(COOKIE)
    if t: appdb.run("DELETE FROM app.session WHERE token_hash = %s", (sha(t),), "none")
    response.delete_cookie(COOKIE, path="/"); response.delete_cookie(CSRF_COOKIE, path="/")


class User(dict):
    @property
    def id(self) -> int: return self["user_id"]
    @property
    def role(self) -> str: return self["role"]


def current_user(request: Request) -> User | None:
    t = request.cookies.get(COOKIE)
    if not t: return None
    row = appdb.run("""SELECT a.user_id, a.email, a.role, a.email_verified, s.csrf_token, s.session_id FROM app.session s JOIN app.account a USING (user_id)
                       WHERE s.token_hash = %s AND s.expires_at > now() AND NOT a.disabled""", (sha(t),), "one")
    return User(row) if row else None


def check_csrf(request: Request, user: User | None) -> None:
    if request.method in ("GET", "HEAD", "OPTIONS") or user is None: return
    sent = request.headers.get("x-csrf-token", "")
    if not sent or not hmac.compare_digest(sent, user["csrf_token"]):
        raise HTTPException(403, "Missing or wrong CSRF token. Reload the page and try again.")


def require_user(request: Request) -> User:
    u = current_user(request)
    if u is None: raise HTTPException(401, "Sign in to use this.")
    check_csrf(request, u)
    return u


def require_role(*roles: str):
    def dep(request: Request) -> User:
        u = require_user(request)
        if u.role not in roles: raise HTTPException(403, "Your account does not have access to this.")
        return u
    return dep


Signed = Annotated[User, Depends(require_user)]
Admin = Annotated[User, Depends(require_role("administrator"))]
ResearcherUp = Annotated[User, Depends(require_role("researcher", "administrator"))]


def security_headers(response: Response) -> None:
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("Cache-Control", "no-store") if response.headers.get("content-type", "").startswith("application/json") else None


def too_many(_: Request, e: HTTPException) -> JSONResponse:
    return JSONResponse({"detail": e.detail}, e.status_code, headers=getattr(e, "headers", None))
