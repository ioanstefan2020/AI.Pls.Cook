"""Write network parts in the folder format `gridtrust.contracts.network.load_network` reads (T-10)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

SPEC_COLUMNS = ["spec_code", "material", "length_m", "section_mm2", "updated_at"]


def _fc(items, geom_key: str = "geom") -> dict:
    feats = []
    for it in items:
        props = it.model_dump(exclude={geom_key})
        feats.append({"type": "Feature", "geometry": getattr(it, geom_key), "properties": props})
    return {"type": "FeatureCollection", "features": feats}


def write_network(folder: str | Path, parts: dict) -> None:
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    for name in ("nodes", "edges", "clients"):
        text = json.dumps(_fc(parts.get(name, [])), ensure_ascii=False)
        (out / f"{name}.geojson").write_text(text, encoding="utf-8")
    with (out / "techspec.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SPEC_COLUMNS)
        w.writeheader()
        for ts in parts.get("techspecs", []):
            w.writerow({k: "" if v is None else v for k, v in ts.model_dump().items()})
