"""API routers. Each subpackage (network, engine, ...) exposes `router: fastapi.APIRouter` in its
__init__.py; main.py includes every one it finds under /api. No edit of main.py needed to add one."""

import importlib
import logging
import pkgutil

from fastapi import APIRouter

log = logging.getLogger(__name__)


def discover_routers() -> list[APIRouter]:
    routers: list[APIRouter] = []
    for mod in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
        if not mod.ispkg:
            continue
        m = importlib.import_module(f"{__name__}.{mod.name}")
        r = getattr(m, "router", None)
        if isinstance(r, APIRouter):
            routers.append(r)
        else:
            log.warning("api.%s has no `router`; skipped", mod.name)
    return routers
