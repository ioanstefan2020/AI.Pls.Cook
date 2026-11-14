"""Routing to an asset (T-53, R-p1-008): OSM roads via Overpass, nearest road access point, OSRM route.

Shared bits: the cache dir (ROUTING_CACHE_DIR, default data/lake/routing, gitignored), the offline
switch (ROUTING_OFFLINE=1: no network, cache or fallbacks only) and the HTTP client (tests swap
`_transport` for an httpx.MockTransport).
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import httpx

REPO = Path(__file__).resolve().parents[3]
USER_AGENT = "gridtrust/0.1"
_transport: httpx.BaseTransport | None = None


def cache_dir() -> Path:
    env = os.environ.get("ROUTING_CACHE_DIR", "").strip()
    d = (Path(env) if Path(env).is_absolute() else REPO / env) if env else REPO / "data" / "lake" / "routing"
    d.mkdir(parents=True, exist_ok=True)
    return d


def offline() -> bool:
    return os.environ.get("ROUTING_OFFLINE", "").strip().lower() in ("1", "true", "yes")


def http_client(timeout: float) -> httpx.Client:
    return httpx.Client(transport=_transport, timeout=timeout, headers={"User-Agent": USER_AGENT})


def key(prefix: str, payload: Any) -> Path:
    h = hashlib.sha1(json.dumps(payload).encode()).hexdigest()[:16]
    return cache_dir() / f"{prefix}_{h}.json"


def read_cache(path: Path) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_cache(path: Path, data: Any) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(path)
