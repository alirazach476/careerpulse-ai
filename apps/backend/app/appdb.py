"""Read-write connections for the `app` schema (accounts, resumes, saved jobs). The analytics pool in db.py stays read-only; this one can write, and only the
routers that need it use it. Every query takes the signed-in user's id from the session, never from the request body."""
from __future__ import annotations

import os
import re
from typing import Any

from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

_pool: ConnectionPool | None = None


def open_pool() -> None:
    global _pool
    load_dotenv()
    url = re.sub(r"^postgresql\+\w+://", "postgresql://", os.environ["DATABASE_URL"])
    _pool = ConnectionPool(url, min_size=2, max_size=12, open=False, timeout=10, kwargs={"row_factory": dict_row, "options": "-c statement_timeout=15000"})
    _pool.open(wait=False)


def close_pool() -> None:
    global _pool
    if _pool:
        _pool.close()
    _pool = None


def run(sql: str, args: dict[str, Any] | tuple | None = None, fetch: str = "all") -> Any:
    """One statement in its own transaction. fetch: all | one | none."""
    if _pool is None:
        raise RuntimeError("database pool is not open")
    with _pool.connection() as c:
        cur = c.execute(sql, args)  # type: ignore[arg-type]
        if fetch == "none" or cur.description is None:
            return None
        return cur.fetchone() if fetch == "one" else cur.fetchall()
