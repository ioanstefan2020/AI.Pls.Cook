"""Evaluation API router (T-42, CONTRACTS.md).

GET /api/eval -> {seed, generated_at, per_kind, trust_auc, reliability, synthetic: true}
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter

router = APIRouter(tags=["eval"])
REPO = Path(__file__).resolve().parents[4]
REPORT_PATH = REPO / "data" / "lake" / "eval" / "report.json"
REPORT_REAL_PATH = REPO / "data" / "lake" / "eval" / "report_real.json"


@router.get("/eval")
def get_eval() -> dict[str, Any]:
    # If real evaluation is available, return it along with synthetic baseline
    real_data = None
    if REPORT_REAL_PATH.exists():
        try:
            real_data = json.loads(REPORT_REAL_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass

    if REPORT_PATH.exists():
        try:
            data = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
            seed = data.get("seed", 42) if "seed" in data else data.get("seeds", [42])[0]
            gen_at = data.get("generated_at")
            res = {
                "seed": seed,
                "generated_at": gen_at,
                "per_kind": data.get("per_kind", {}),
                "trust_auc": data.get("trust_auc", 0.0),
                "reliability": data.get("reliability", {"default_err": 0.0, "learned_err": 0.0}),
                "synthetic": True,
            }
            if real_data:
                res["real_evaluation"] = real_data
            return res
        except Exception:
            pass

    # Default missing metrics per CONTRACTS.md without triggering synchronous heavy run
    res = {
        "seed": 42,
        "generated_at": None,
        "per_kind": {},
        "trust_auc": 0.0,
        "reliability": {"default_err": 0.0, "learned_err": 0.0},
        "synthetic": True,
    }
    if real_data:
        res["real_evaluation"] = real_data
    return res
