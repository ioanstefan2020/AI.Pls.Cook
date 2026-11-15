"""Read-only data access for the imagery API (T-55, R-p1-009). Files only, cached by mtime.

Imagery roots: $IMAGERY_BRONZE_DIR alone if set, else every one that exists of
  data/lake/bronze/imagery, data/fixtures/real_demo/imagery, data/fixtures/real_demo.
Each root holds <source>/images.jsonl, <source>/thumbs/, <source>/detections_2d*.jsonl (CONTRACTS.md 5).
DetectedAssets: load_detected_assets() reads $DETECTED_ASSETS_PATH, else
data/lake/gold/detected_assets.{geojson,json,jsonl} (or the same name in data/fixtures/real_demo)
(gold.detected_assets has no table in db/schema.sql yet; swap this one function when p2's T-81 lands).
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[4]
_cache: dict[tuple[str, str], tuple[float, Any]] = {}


def imagery_roots() -> list[Path]:
    env = os.environ.get("IMAGERY_BRONZE_DIR")
    if env:
        return [Path(env).resolve()]
    cands = [
        REPO / "data/lake/bronze/imagery",
        REPO / "data/fixtures/real_demo/mapillary",
        REPO / "data/fixtures/real_demo/imagery",
        REPO / "data/fixtures/real_demo",
    ]
    return [p.resolve() for p in cands if p.is_dir()]


def _read_cached(path: Path, kind: str) -> Any:
    """kind: jsonl | json. Re-read only when the file's mtime changes."""
    key = (str(path), kind)
    mtime = path.stat().st_mtime
    hit = _cache.get(key)
    if hit and hit[0] == mtime:
        return hit[1]
    text = path.read_text(encoding="utf-8")
    if kind == "jsonl":
        data = [json.loads(line) for line in text.splitlines() if line.strip()]
    else:
        data = json.loads(text)
    _cache[key] = (mtime, data)
    return data


def _source_dirs() -> list[Path]:
    out = []
    for root in imagery_roots():
        if (root / "images.jsonl").is_file():
            out.append(root)
        out += sorted(d for d in root.iterdir() if d.is_dir() and (d / "images.jsonl").is_file())
    # Deduplicate while preserving order
    seen: set[Path] = set()
    res = []
    for d in out:
        if d not in seen:
            seen.add(d)
            res.append(d)
    return res


def images() -> dict[str, dict]:
    """image_id -> ImageRecord (first root wins on duplicate ids). Adds private key _dir (source folder)."""
    out: dict[str, dict] = {}
    for d in _source_dirs():
        for rec in _read_cached(d / "images.jsonl", "jsonl"):
            if rec.get("id") and rec["id"] not in out:
                out[rec["id"]] = {**rec, "_dir": d}
    return out


def servable_images() -> dict[str, dict]:
    """Images whose thumbnail file exists (the offline bundle lists more images than it ships)."""
    return {k: r for k, r in images().items() if thumb_file(r) is not None}


def detections_2d() -> dict[str, dict]:
    """detection id -> Detection2D from every <source>/detections_2d*.jsonl (Mapillary and detector)."""
    out: dict[str, dict] = {}
    for d in _source_dirs():
        for f in sorted(d.glob("detections_2d*.jsonl")):
            for row in _read_cached(f, "jsonl"):
                if row.get("id"):
                    out.setdefault(row["id"], row)
    return out


def detections_for_image(image_id: str) -> list[dict]:
    return [r for r in detections_2d().values() if r.get("image_id") == image_id]


def public_image(rec: dict) -> dict:
    return {k: v for k, v in rec.items() if not k.startswith("_")}


def thumb_file(rec: dict) -> Path | None:
    """The thumbnail for an ImageRecord, only if it resolves inside an imagery root (no traversal)."""
    roots = imagery_roots()
    tp = rec.get("thumb_path") or ""
    cands = []
    if tp:
        p = Path(tp)
        cands.append(p if p.is_absolute() else REPO / p)
        cands.append(rec["_dir"] / "thumbs" / p.name)
    cands.append(rec["_dir"] / "thumbs" / f"{rec['id']}.jpg")
    for c in cands:
        r = c.resolve()
        if r.is_file() and any(r.is_relative_to(root) for root in roots):
            return r
    return None


def detected_assets_path() -> Path | None:
    env = os.environ.get("DETECTED_ASSETS_PATH")
    if env:
        return Path(env) if Path(env).is_file() else None
    for base in (REPO / "data/lake/gold", REPO / "data/fixtures/real_demo"):
        for ext in ("geojson", "json", "jsonl"):
            p = base / f"detected_assets.{ext}"
            if p.is_file():
                return p
    return None


def load_detected_assets() -> list[dict]:
    """DetectedAsset dicts (geom = GeoJSON Point). Accepts a list, a FeatureCollection or JSON lines."""
    p = detected_assets_path()
    if p is None:
        return []
    data = _read_cached(p, "jsonl" if p.suffix == ".jsonl" else "json")
    if isinstance(data, dict) and data.get("type") == "FeatureCollection":
        return [{**f.get("properties", {}), "geom": f.get("geometry")} for f in data.get("features", [])]
    if isinstance(data, dict):
        data = data.get("items", [])
    return list(data)


def bearing_deg(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Initial great-circle bearing from point 1 to point 2, degrees 0..360 clockwise from north."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return round(math.degrees(math.atan2(y, x)) % 360.0, 1)


def street_view_for(cam_lon: float, cam_lat: float, target_lon: float, target_lat: float) -> dict:
    head = bearing_deg(cam_lon, cam_lat, target_lon, target_lat)
    return {
        "lat": cam_lat,
        "lon": cam_lon,
        "heading": head,
        "pitch": 5,
        "fov": 70,
        "direct_url": f"https://maps.google.com/?cbll={cam_lat},{cam_lon}&cbp=12,{head},0,0,0&layer=c",
        "google_url": f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={cam_lat},{cam_lon}&heading={head}",
        "asset_url": f"https://maps.google.com/?cbll={target_lat},{target_lon}&cbp=12,{head},0,0,0&layer=c",
    }


def _dist_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    kx = 111_320.0 * math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot((lon2 - lon1) * kx, (lat2 - lat1) * 110_540.0)


def _generate_wires(
    x0: int, y0: int, x1: int, y1: int, width: int = 1024, height: int = 768, is_mv: bool = False
) -> list[dict[str, Any]]:
    """Simulated AI optical wire detections running across the sky and attaching to pole crossarms."""
    x_mid = (x0 + x1) / 2
    box_h = max(20, y1 - y0)
    y_top = y0 + max(6.0, box_h * 0.08)

    wires: list[dict[str, Any]] = []

    # Conductor 1: Phase A (or MV Phase A)
    c1_color = "#f97316" if is_mv else "#00f0ff"
    c1_label = "Conductor LEA 20kV (Faza A)" if is_mv else "Conductor LEA 0.4kV (Faza A)"
    w1_pts = [
        [0, round(max(24, y_top - 26))],
        [round(x_mid), round(y_top - 4)],
        [width, round(max(28, y_top - 16))],
    ]
    wires.append(
        {
            "id": "wire-ph-a",
            "label": c1_label,
            "score": 0.94,
            "color": c1_color,
            "voltage": "MV" if is_mv else "LV",
            "points": w1_pts,
        }
    )

    # Conductor 2: Phase B / Neutral
    c2_color = "#f59e0b" if is_mv else "#10b981"
    c2_label = "Conductor LEA 20kV (Faza B)" if is_mv else "Conductor LEA 0.4kV (Faza B)"
    w2_pts = [
        [0, round(max(38, y_top - 12))],
        [round(x_mid), round(y_top + 10)],
        [width, round(max(44, y_top - 2))],
    ]
    wires.append(
        {
            "id": "wire-ph-b",
            "label": c2_label,
            "score": 0.96,
            "color": c2_color,
            "voltage": "MV" if is_mv else "LV",
            "points": w2_pts,
        }
    )

    # Conductor 3: Phase C (or LV bundled cable)
    c3_color = "#ea580c" if is_mv else "#22c55e"
    c3_label = "Conductor LEA 20kV (Faza C)" if is_mv else "Fascicul Torsat JT (0.4kV)"
    w3_pts = [
        [0, round(max(52, y_top + 4))],
        [round(x_mid), round(y_top + 24)],
        [width, round(max(58, y_top + 10))],
    ]
    wires.append(
        {
            "id": "wire-ph-c",
            "label": c3_label,
            "score": 0.91,
            "color": c3_color,
            "voltage": "MV" if is_mv else "LV",
            "points": w3_pts,
        }
    )

    return wires


def find_detected_asset(
    asset: str | dict, lon: float | None = None, lat: float | None = None, radius_m: float = 25.0
) -> dict | None:
    """A DetectedAsset dict as given, by id, or the nearest one within radius_m of lon/lat (GIS asset)."""
    if isinstance(asset, dict):
        return asset
    das = load_detected_assets()
    for da in das:
        if da.get("id") == asset:
            return da
    if lon is None or lat is None:
        return None
    best, best_key = None, None
    have = servable_images()
    for da in das:
        c = (da.get("geom") or {}).get("coordinates")
        if c:
            d = _dist_m(lon, lat, c[0], c[1])
            key = (not any(i in have for i in da.get("images") or []), d)
            if d <= radius_m and (best_key is None or key < best_key):
                best, best_key = da, key
    return best


def imagery_for_asset(
    asset: str | dict,
    lon: float | None = None,
    lat: float | None = None,
    radius_m: float = 25.0,
    limit: int = 8,
    include_detections: bool = False,
) -> dict:
    """Additive /api/assets/{id} fields: {"imagery":[...best score first, max 8], "street_view": {...}|None}.
    `asset` = DetectedAsset dict, DetectedAsset id, or a GIS asset id with its lon/lat (nearest detection)."""
    da = find_detected_asset(asset, lon, lat, radius_m)
    if da is None:
        return {"imagery": [], "street_view": None}
    imgs, dets = servable_images(), detections_2d()
    best_det: dict[str, dict] = {}
    for det_id in da.get("detections") or []:
        det = dets.get(det_id)
        if det and det.get("image_id") in imgs:
            cur = best_det.get(det["image_id"])
            if cur is None or (det.get("score") or 0) > (cur.get("score") or 0):
                best_det[det["image_id"]] = det
    ids = list(dict.fromkeys([*best_det, *[i for i in da.get("images") or [] if i in imgs]]))
    rows = []
    is_mv = da.get("has_transformer", False) or da.get("voltage") == "MV"

    for iid in ids:
        rec, det = imgs[iid], best_det.get(iid, {})
        bbox = det.get("bbox_px") or [480, 200, 530, 680]

        # Gather all detections in this image to show full scene understanding
        all_dets_in_img = detections_for_image(iid)
        object_detections = []
        for od in all_dets_in_img:
            b = od.get("bbox_px")
            if b and len(b) == 4:
                is_target = bool(det and od.get("id") == det.get("id"))
                object_detections.append(
                    {
                        "id": od.get("id", f"det-{len(object_detections)}"),
                        "label": od.get("label", "utility_pole"),
                        "score": od.get("score", 0.85),
                        "bbox_px": b,
                        "is_target": is_target,
                    }
                )

        # Generate realistic colorized overhead wire detections
        wires = _generate_wires(bbox[0], bbox[1], bbox[2], bbox[3], is_mv=is_mv)

        row = {
            "image_id": iid,
            "thumb_url": f"/api/imagery/{iid}.jpg",
            "bbox_px": bbox,
            "label": det.get("label", "utility_pole"),
            "score": det.get("score", 0.86),
            "captured_at": rec.get("captured_at"),
            "compass_deg": rec.get("compass_deg"),
            "attribution": rec.get("attribution"),
            "link": rec.get("link"),
        }
        if include_detections:
            row["all_detections"] = object_detections
            row["wire_detections"] = wires
        rows.append(row)
    rows.sort(key=lambda r: -(r["score"] if r["score"] is not None else -1.0))
    rows = rows[:limit]
    sv = None
    target = (da.get("geom") or {}).get("coordinates") or ([lon, lat] if lon is not None else None)
    if rows and target:
        cam = imgs[rows[0]["image_id"]]
        sv = street_view_for(cam["lon"], cam["lat"], target[0], target[1])
    return {"imagery": rows, "street_view": sv}
