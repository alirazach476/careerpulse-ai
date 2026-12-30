"""CLI: python -m ingestion.run [--source ID ...] [--limit N] [--force]"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
import uuid
from pathlib import Path
from typing import Any

import structlog
from pydantic import ValidationError

from .connectors import CONNECTORS
from .core.http import ThrottledClient
from .core.registry import SourceConfig, SourceNotPermitted, load_registry, require_runnable
from .core.storage import LakeWriter, StateStore, utcnow

log = structlog.get_logger()


async def run_source(
    cfg: SourceConfig,
    data_dir: Path,
    user_agent: str,
    limit: int | None = None,
    force: bool = False,
    transport: Any = None,
    client_kwargs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    require_runnable(cfg)
    now = utcnow()
    state = StateStore(data_dir, cfg.source_id)
    since = state.hours_since_success(now)
    if not force and since is not None and since < cfg.min_hours_between_runs:
        log.info("skipped_rate_limit", source=cfg.source_id, hours_since_success=round(since, 2))
        return {"source_id": cfg.source_id, "status": "skipped_rate_limit"}

    run_id = f"{now:%H%M%S}-{uuid.uuid4().hex[:6]}"
    summary: dict[str, Any] = {"source_id": cfg.source_id, "run_id": run_id,
                               "started_at": now.isoformat()}
    client = ThrottledClient(user_agent, cfg.min_request_interval_s,
                             respect_robots=cfg.respect_robots, transport=transport,
                             **(client_kwargs or {}))
    connector = CONNECTORS[cfg.connector or ""](cfg, client)
    connector.checkpoint = dict(state.data.get("checkpoint") or {})
    try:
        raws, seen = [], set()
        async for r in connector.fetch():
            if r.external_id in seen:
                continue
            seen.add(r.external_id)
            raws.append(r)
            if limit and len(raws) >= limit:
                connector.complete = False
                break

        if connector.errors and not raws:  # every board/request failed: an outage, not 'partial'
            raise RuntimeError("all requests failed: " + "; ".join(connector.errors)[:400])

        counts = {"new": 0, "changed": 0, "unchanged": 0}
        to_store, jobs, quarantined = [], [], []
        touches: list[tuple[str, str]] = []
        for r in raws:
            try:
                job = connector.normalize(r, now)
            except (ValidationError, KeyError, TypeError, ValueError) as e:
                quarantined.append({"external_id": r.external_id, "error": str(e)[:500],
                                    "parser_version": r.parser_version, "payload": r.payload})
                continue
            kind = state.classify(r.external_id, job.content_hash)
            counts[kind] += 1
            touches.append((r.external_id, job.content_hash))
            if kind != "unchanged":  # unchanged records are not reprocessed
                to_store.append(r)
                jobs.append(job)

        w = LakeWriter(data_dir, cfg.source_id, run_id, now)
        w.write_bronze(to_store)
        w.write_silver(jobs)
        w.write_quarantine(quarantined)
        w.write_seen(touches)
        summary.update(
            status="partial" if (connector.errors or not connector.complete) else "success",
            feed_complete=connector.complete,
            fetched=len(raws), requests=client.request_count, quarantined=len(quarantined),
            partial_errors=connector.errors, parser_version=connector.parser_version,
            request_urls=sorted({r.request_url for r in raws}), **counts,
        )
        w.write_manifest(summary)
        state.data["checkpoint"] = connector.checkpoint
        for ext_id, h in touches:  # checkpoint only after files are safely written
            state.touch(ext_id, h, now)
        state.record_run(summary, ok=True, now=now)
    except Exception as e:  # noqa: BLE001  source isolation: record and report, never crash other sources
        summary.update(status="failed", error=f"{type(e).__name__}: {e}")
        state.record_run(summary, ok=False, now=now)
        log.error("source_failed", source=cfg.source_id, error=str(e))
    finally:
        await client.aclose()
    log.info("run_complete", **{k: v for k, v in summary.items() if k != "request_urls"})
    return summary


async def main_async(args: argparse.Namespace) -> int:
    registry = load_registry(args.registry)
    ids = args.source or [s for s, c in registry.items()
                          if c.permission_status == "approved" and c.connector]
    ua = os.environ.get("INGEST_USER_AGENT", "CareerPulseBot/0.1 (research project)")
    results = []
    for sid in ids:
        if sid not in registry:
            print(f"unknown source: {sid}", file=sys.stderr)
            return 2
        try:
            while True:
                res = await run_source(registry[sid], Path(args.data_dir), ua, args.limit, args.force)
                # resumable paged feeds: keep going until the whole feed has been read in one cycle
                if not (args.until_complete and res.get("status") == "partial"
                        and res.get("feed_complete") is False and not res.get("partial_errors")):
                    break
                print({"progress": sid, "fetched_this_run": res.get("fetched")}, flush=True)
            results.append(res)
        except SourceNotPermitted as e:
            print(f"REFUSED {e}", file=sys.stderr)
            results.append({"source_id": sid, "status": "refused"})
    for r in results:
        print({k: r.get(k) for k in ("source_id", "status", "fetched", "new", "changed",
                                      "unchanged", "quarantined", "requests")})
    return 1 if any(r["status"] in ("failed", "refused") for r in results) else 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", action="append")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--force", action="store_true", help="ignore min_hours_between_runs")
    ap.add_argument("--until-complete", action="store_true")
    ap.add_argument("--registry", default="configs/sources.yaml")
    ap.add_argument("--data-dir", default=os.environ.get("DATA_DIR", "data"))
    sys.exit(asyncio.run(main_async(ap.parse_args())))


if __name__ == "__main__":
    main()
