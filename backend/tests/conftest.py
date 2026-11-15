"""Shared pytest isolation fixtures across test suites."""

from __future__ import annotations

import sys

import pytest

from gridtrust.contracts.evidence import get_trust_provider, set_trust_provider
from gridtrust.lake import set_on_ingest


@pytest.fixture(autouse=True)
def _isolate_global_state(monkeypatch):
    """Restore TrustProvider, reset engine service cache, and clear lake ingest hook after each test."""
    monkeypatch.delenv("DATA_MODE", raising=False)
    prev_provider = get_trust_provider()
    yield
    set_trust_provider(prev_provider)
    svc = sys.modules.get("gridtrust.engine.service")
    if svc is not None and hasattr(svc, "reset_state"):
        svc.reset_state()
    set_on_ingest(None)
