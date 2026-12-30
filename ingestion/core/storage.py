"""Bronze (immutable raw JSONL.gz), silver (validated Parquet), quarantine, and run state."""
from __future__ import annotations

import gzip
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from .models import NormalizedJob, RawRecord


def _dump(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str, sort_keys=True)


class LakeWriter:
    """Writes one run's files under source=<id>/date=<YYYY-MM-DD>/run=<run_id>/."""

    def __init__(self, root: Path, source_id: str, run_id: str, now: datetime) -> None:
        part = f"source={source_id}/date={now:%Y-%m-%d}/run={run_id}"
        self.bronze = root / "bronze" / part
        self.silver = root / "silver" / part
        self.quarantine = root / "silver" / "_quarantine" / part
        for d in (self.bronze, self.silver, self.quarantine):
            d.mkdir(parents=True, exist_ok=False)  # runs are immutable; never overwrite

    def write_bronze(self, records: list[RawRecord]) -> Path:
        path = self.bronze / "raw.jsonl.gz"
        with gzip.open(path, "wt", encoding="utf-8") as f:
            for r in records:
                f.write(_dump(r.model_dump(mode="json")) + "\n")
        return path

    def write_silver(self, jobs: list[NormalizedJob]) -> Path | None:
        if not jobs:
            return None
        path = self.silver / "jobs.parquet"
        rows = [j.model_dump(mode="json") for j in jobs]
        pq.write_table(pa.Table.from_pylist(rows), path, compression="zstd")
        return path

    def write_seen(self, seen: list[tuple[str, str]]) -> Path:
        """Every job present in this run (incl. unchanged) - enables snapshots and expiry."""
        path = self.silver / "seen.parquet"
        table = pa.table({"external_id": [e for e, _ in seen], "content_hash": [h for _, h in seen]},
                         schema=pa.schema([("external_id", pa.string()),
                                           ("content_hash", pa.string())]))
        pq.write_table(table, path, compression="zstd")
        return path

    def write_quarantine(self, items: list[dict[str, Any]]) -> Path | None:
        if not items:
            return None
        path = self.quarantine / "failed.jsonl"
        path.write_text("\n".join(_dump(i) for i in items) + "\n", encoding="utf-8")
        return path

    def write_manifest(self, manifest: dict[str, Any]) -> Path:
        path = self.bronze / "manifest.json"
        path.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
        return path


class StateStore:
    """Per-source JSON state: seen jobs (change detection) and run health (audit trail)."""

    def __init__(self, root: Path, source_id: str) -> None:
        self.path = root / "_state" / f"{source_id}.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data: dict[str, Any] = (
            json.loads(self.path.read_text(encoding="utf-8"))
            if self.path.exists()
            else {"jobs": {}, "last_success": None, "last_failure": None, "runs": []}
        )

    def classify(self, external_id: str, content_hash: str) -> str:
        prev = self.data["jobs"].get(external_id)
        if prev is None:
            return "new"
        return "unchanged" if prev["content_hash"] == content_hash else "changed"

    def touch(self, external_id: str, content_hash: str, now: datetime) -> None:
        prev = self.data["jobs"].get(external_id)
        iso = now.isoformat()
        self.data["jobs"][external_id] = {
            "content_hash": content_hash,
            "first_seen": prev["first_seen"] if prev else iso,
            "last_seen": iso,
        }

    def hours_since_success(self, now: datetime) -> float | None:
        ts = self.data.get("last_success")
        if not ts:
            return None
        return (now - datetime.fromisoformat(ts)).total_seconds() / 3600

    def record_run(self, summary: dict[str, Any], ok: bool, now: datetime) -> None:
        self.data["last_success" if ok else "last_failure"] = now.isoformat()
        self.data["runs"] = (self.data["runs"] + [summary])[-1000:]
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, default=str), encoding="utf-8")
        tmp.replace(self.path)  # atomic


def utcnow() -> datetime:
    return datetime.now(UTC)
