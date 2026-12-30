"""Optional email. Nothing is sent unless SMTP_HOST is set in the environment (SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM, SMTP_SECURITY=starttls|ssl|none).
The outbox row records what happened. Sending runs in a thread so a slow mail server cannot slow the request or reveal whether an address exists."""
from __future__ import annotations

import os
import smtplib
import threading
from email.message import EmailMessage

from . import appdb

BASE = lambda: os.environ.get("APP_BASE_URL", "http://127.0.0.1:3000").rstrip("/")  # noqa: E731


def enabled() -> bool:
    return bool(os.environ.get("SMTP_HOST"))


def _message(to: str, purpose: str, token: str) -> EmailMessage:
    m = EmailMessage(); m["To"] = to; m["From"] = os.environ.get("SMTP_FROM", "careerpulse@localhost")
    if purpose == "verify":
        m["Subject"] = "Confirm your CareerPulse AI email"
        m.set_content(f"Open this link to confirm your email address:\n{BASE()}/verify?token={token}\n\nIf the link does not work, paste this one-time code on that page: {token}\nIt works once and expires in 24 hours. If you did not create an account, ignore this message.")
    else:
        m["Subject"] = "Reset your CareerPulse AI password"
        m.set_content(f"Open this link to choose a new password:\n{BASE()}/reset?token={token}\n\nOr paste this one-time code on the reset page: {token}\nIt works once and expires in 30 minutes. If you did not ask for this, ignore this message; your password has not changed.")
    return m


def _send(outbox_id: int, to: str, purpose: str, token: str) -> None:
    note = "sent"
    try:
        sec = os.environ.get("SMTP_SECURITY", "starttls"); port = int(os.environ.get("SMTP_PORT", "465" if sec == "ssl" else "587" if sec == "starttls" else "25"))
        cls = smtplib.SMTP_SSL if sec == "ssl" else smtplib.SMTP
        with cls(os.environ["SMTP_HOST"], port, timeout=15) as s:
            if sec == "starttls": s.starttls()
            if os.environ.get("SMTP_USER"): s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
            s.send_message(_message(to, purpose, token))
    except Exception as e:  # noqa: BLE001 - recorded, never raised into the request
        note = f"failed: {type(e).__name__}"
    try: appdb.run("UPDATE app.outbox SET note=%s WHERE outbox_id=%s", (note, outbox_id), "none")
    except Exception: pass  # noqa: BLE001,S110


def queue(outbox_id: int, user_id: int, purpose: str, token: str) -> bool:
    """True when a send was started. The token is never stored in the outbox."""
    if not enabled(): return False
    row = appdb.run("SELECT email FROM app.account WHERE user_id=%s", (user_id,), "one")
    if not row: return False
    threading.Thread(target=_send, args=(outbox_id, row["email"], purpose, token), daemon=True).start()
    return True
