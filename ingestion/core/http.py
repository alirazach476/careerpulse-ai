"""Polite async HTTP: throttling, timeouts, retries with exponential backoff, robots.txt."""
from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from typing import Any
from urllib import robotparser
from urllib.parse import urlsplit

import httpx
import structlog

log = structlog.get_logger()
RETRY_STATUS = {429, 500, 502, 503, 504}


class FetchError(RuntimeError):
    pass


class RobotsDisallowed(FetchError):
    pass


class ThrottledClient:
    def __init__(
        self,
        user_agent: str,
        min_interval: float = 1.0,
        timeout: float = 30.0,
        max_retries: int = 4,
        backoff_base: float = 1.0,
        respect_robots: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._client = httpx.AsyncClient(
            headers={"User-Agent": user_agent, "Accept": "application/json"},
            timeout=timeout,
            transport=transport,
            follow_redirects=True,
        )
        self.user_agent = user_agent
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.respect_robots = respect_robots
        self._sleep = sleep
        self._last = 0.0
        self._lock = asyncio.Lock()
        self._robots: dict[str, robotparser.RobotFileParser | None] = {}
        self.request_count = 0

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> ThrottledClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def _throttle(self) -> None:
        async with self._lock:
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                await self._sleep(wait)
            self._last = time.monotonic()

    async def _allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            rp = robotparser.RobotFileParser()
            try:
                r = await self._client.get(f"{origin}/robots.txt")
                if r.status_code in (401, 403):
                    rp.disallow_all = True  # type: ignore[attr-defined]
                elif r.status_code >= 400:
                    rp.allow_all = True  # type: ignore[attr-defined]
                else:
                    rp.parse(r.text.splitlines())
                self._robots[origin] = rp
            except httpx.HTTPError:
                self._robots[origin] = None  # unknown -> fail closed below
        rp = self._robots[origin]
        return rp is not None and rp.can_fetch(self.user_agent, url)

    async def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        if self.respect_robots and not await self._allowed(url):
            raise RobotsDisallowed(f"robots.txt disallows {url}")
        last_err: Exception | None = None
        for attempt in range(self.max_retries + 1):
            await self._throttle()
            self.request_count += 1
            try:
                resp = await self._client.get(url, params=params)
            except httpx.TransportError as e:
                last_err = e
            else:
                if resp.status_code == 200:
                    try:
                        return resp.json()
                    except ValueError as e:
                        raise FetchError(f"invalid JSON from {url}") from e
                if resp.status_code not in RETRY_STATUS:
                    raise FetchError(f"HTTP {resp.status_code} for {url}")
                last_err = FetchError(f"HTTP {resp.status_code} for {url}")
                retry_after = resp.headers.get("Retry-After", "")
                if retry_after.isdigit():
                    await self._sleep(min(float(retry_after), 120.0))
            if attempt < self.max_retries:
                delay = self.backoff_base * (2**attempt) * (0.5 + random.random() / 2)
                log.warning("retrying", url=url, attempt=attempt + 1, delay=round(delay, 2))
                await self._sleep(delay)
        raise FetchError(f"giving up on {url}: {last_err}")
