"""Read-only connections to the warehouse and a small time-limited cache."""
from __future__ import annotations

import os
import re
import threading
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

CACHE_SECONDS = 600
_cache: dict[tuple, tuple[float, Any]] = {}
_lock = threading.Lock()
_pool: ConnectionPool | None = None


def open_pool() -> None:
    global _pool
    load_dotenv()
    url = re.sub(r"^postgresql\+\w+://", "postgresql://", os.environ["DATABASE_URL"])
    # read-only and time-limited: a request can neither change data nor run for minutes
    _pool = ConnectionPool(url, min_size=2, max_size=12, open=False, timeout=10,
                           kwargs={"row_factory": dict_row, "options": "-c default_transaction_read_only=on -c statement_timeout=15000"})
    _pool.open(wait=False)


def close_pool() -> None:
    global _pool
    if _pool:
        _pool.close()
    _pool = None
    _cache.clear()


def rows(sql: str, args: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    if _pool is None:
        raise RuntimeError("database pool is not open")
    with _pool.connection() as c:
        return c.execute(sql, args or {}).fetchall()  # type: ignore[arg-type]


def one(sql: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    return rows(sql, args)[0]


def cached(fn: Callable) -> Callable:
    """keeps the answer for some minutes; the data only changes when a pipeline runs"""

    @wraps(fn)
    def inner(*args: Any) -> Any:
        key = (fn.__name__, *args)
        hit = _cache.get(key)
        if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
            return hit[1]
        value = fn(*args)
        with _lock:
            if len(_cache) > 500:
                _cache.clear()
            _cache[key] = (time.monotonic(), value)
        return value

    return inner
