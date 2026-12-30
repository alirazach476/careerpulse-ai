"""Source registry: configuration + permission gate. Nothing runs unless explicitly approved."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field

PermissionStatus = Literal["approved", "pending", "blocked", "unverified"]


class SourceConfig(BaseModel):
    source_id: str
    name: str
    url: str
    connector: str | None = None  # key in connectors.CONNECTORS; None = not implemented yet
    collection_method: str
    permission_status: PermissionStatus
    permission_notes: str
    license_notes: str = ""
    redistribution_restrictions: str = ""
    attribution: str | None = None
    rate_limit_notes: str = ""
    min_request_interval_s: float = 1.0
    min_hours_between_runs: float = 0.0
    geographic_coverage: str = ""
    respect_robots: bool = False
    verified_on: str | None = None
    options: dict[str, Any] = Field(default_factory=dict)


class SourceNotPermitted(RuntimeError):
    pass


def load_registry(path: str | Path = "configs/sources.yaml") -> dict[str, SourceConfig]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    sources = [SourceConfig(**s) for s in data["sources"]]
    ids = [s.source_id for s in sources]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate source_id in registry")
    return {s.source_id: s for s in sources}


def require_runnable(src: SourceConfig) -> None:
    if src.permission_status != "approved":
        raise SourceNotPermitted(
            f"{src.source_id}: permission_status={src.permission_status!r} - {src.permission_notes}"
        )
    if src.connector is None:
        raise SourceNotPermitted(f"{src.source_id}: no connector implemented")
