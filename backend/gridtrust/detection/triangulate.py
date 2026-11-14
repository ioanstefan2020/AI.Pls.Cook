"""Triangulation and clustering of 2D detections into 3D/map DetectedAssets (T-81, CONTRACTS 5)."""

from __future__ import annotations

import json
import logging
import math
import os
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field
from pyproj import Transformer

from gridtrust.detection.detector import Detection2D, ImageRecord

logger = logging.getLogger("gridtrust.detection.triangulate")
REPO = Path(__file__).resolve().parents[3]

_TO_3844 = Transformer.from_crs("EPSG:4326", "EPSG:3844", always_xy=True)
_FROM_3844 = Transformer.from_crs("EPSG:3844", "EPSG:4326", always_xy=True)


def to_3844(lon: float, lat: float) -> tuple[float, float]:
    """Convert EPSG:4326 lon, lat to EPSG:3844 x, y (Stereo 70 metres)."""
    x, y = _TO_3844.transform(lon, lat)
    return float(x), float(y)


def from_3844(x: float, y: float) -> tuple[float, float]:
    """Convert EPSG:3844 x, y metres to EPSG:4326 lon, lat."""
    lon, lat = _FROM_3844.transform(x, y)
    return float(lon), float(lat)


class DetectedAsset(BaseModel):
    """Triangulated or single-view detected infrastructure asset (CONTRACTS.md section 5)."""

    id: str  # e.g. "DA-0042"
    kind: Literal["pole", "street_light", "distribution_box"]
    has_transformer: bool = False
    geom: dict[str, Any]  # GeoJSON Point {"type": "Point", "coordinates": [lon, lat]}
    geom_m: list[float]  # [x, y] in EPSG:3844 metres
    sigma_m: float  # e.g. 2.8 m
    score: float  # e.g. 0.79
    n_images: int
    method: Literal["triangulated", "mapillary_feature", "single_view"]
    detections: list[str] = Field(default_factory=list)
    images: list[str] = Field(default_factory=list)
    first_seen: str | None = None
    last_seen: str | None = None

    def to_geojson_feature(self) -> dict[str, Any]:
        """Format as GeoJSON Feature for GIS export or map layer."""
        return {
            "type": "Feature",
            "geometry": self.geom,
            "properties": {
                "id": self.id,
                "kind": self.kind,
                "has_transformer": self.has_transformer,
                "geom_m": self.geom_m,
                "sigma_m": self.sigma_m,
                "score": self.score,
                "n_images": self.n_images,
                "method": self.method,
                "detections": self.detections,
                "images": self.images,
                "first_seen": self.first_seen,
                "last_seen": self.last_seen,
                "source": "imagery",
            },
        }


def intersect_rays_2d(
    p1: tuple[float, float],
    bearing1_deg: float,
    p2: tuple[float, float],
    bearing2_deg: float,
    min_angle_deg: float = 15.0,
    max_angle_deg: float = 165.0,
    min_dist_m: float = 0.5,
    max_dist_m: float = 50.0,
) -> tuple[float, float, float, float] | None:
    """Intersect two horizontal bearing rays in metres.

    Bearing is clockwise from North (+y). Returns (x_int, y_int, t1, t2) or None if invalid.
    """
    rad1 = math.radians(bearing1_deg)
    rad2 = math.radians(bearing2_deg)
    v1x, v1y = math.sin(rad1), math.cos(rad1)
    v2x, v2y = math.sin(rad2), math.cos(rad2)

    # Determinant = sin(bearing2 - bearing1)
    det = v1y * v2x - v1x * v2y
    if abs(det) < 1e-6:
        return None

    # Check angle between rays
    delta_angle = abs((bearing2_deg - bearing1_deg + 180.0) % 360.0 - 180.0)
    if delta_angle < min_angle_deg or delta_angle > max_angle_deg:
        return None

    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]

    t1 = (-dx * v2y + dy * v2x) / det
    t2 = (v1x * dy - v1y * dx) / det

    if t1 < min_dist_m or t2 < min_dist_m or t1 > max_dist_m or t2 > max_dist_m:
        return None

    x_int = p1[0] + t1 * v1x
    y_int = p1[1] + t1 * v1y
    return (x_int, y_int, t1, t2)


@dataclass
class _CandidateIntersection:
    x: float
    y: float
    det1: Detection2D
    det2: Detection2D
    img1: ImageRecord
    img2: ImageRecord
    kind: str
    has_transformer: bool
    score: float


def _asset_kind_from_labels(labels: set[str]) -> tuple[str, bool]:
    """Determine asset kind and transformer presence from detection labels."""
    has_transformer = "pole_transformer" in labels
    if "pole_transformer" in labels or "utility_pole" in labels:
        return "pole", has_transformer
    if "street_light" in labels:
        return "street_light", False
    if "distribution_box" in labels:
        return "distribution_box", False
    return "pole", has_transformer


def triangulate_detections(
    detections: list[Detection2D],
    images: list[ImageRecord] | dict[str, ImageRecord],
    cluster_radius_m: float = 6.0,
    map_features: list[dict[str, Any]] | None = None,
) -> list[DetectedAsset]:
    """Triangulate 2D detections across images, cluster nearby intersections, and merge map features."""
    img_map: dict[str, ImageRecord] = images if isinstance(images, dict) else {img.id: img for img in images}

    # Filter detections to images with known locations
    valid_dets = [d for d in detections if d.image_id in img_map]

    # Group detections by compatible kind category
    def category_of(label: str) -> str:
        if label in ("utility_pole", "pole_transformer"):
            return "pole"
        return label

    by_category: dict[str, list[Detection2D]] = defaultdict(list)
    for d in valid_dets:
        by_category[category_of(d.label)].append(d)

    intersections: list[_CandidateIntersection] = []
    used_detection_ids: set[str] = set()

    for _cat, cat_dets in by_category.items():
        n = len(cat_dets)
        for i in range(n):
            d1 = cat_dets[i]
            img1 = img_map[d1.image_id]
            p1 = to_3844(img1.lon, img1.lat)

            for j in range(i + 1, n):
                d2 = cat_dets[j]
                if d1.image_id == d2.image_id:
                    continue  # Can only triangulate across distinct camera views

                img2 = img_map[d2.image_id]
                p2 = to_3844(img2.lon, img2.lat)

                res = intersect_rays_2d(p1, d1.bearing_deg, p2, d2.bearing_deg)
                if res is None:
                    continue

                x_int, y_int, _t1, _t2 = res
                kind, has_tx = _asset_kind_from_labels({d1.label, d2.label})
                score = round((d1.score + d2.score) / 2.0, 4)

                intersections.append(
                    _CandidateIntersection(
                        x=x_int,
                        y=y_int,
                        det1=d1,
                        det2=d2,
                        img1=img1,
                        img2=img2,
                        kind=kind,
                        has_transformer=has_tx,
                        score=score,
                    )
                )
                used_detection_ids.add(d1.id)
                used_detection_ids.add(d2.id)

    # Spatial clustering of intersection points
    clusters: list[list[_CandidateIntersection]] = []
    for cand in intersections:
        matched_cluster = None
        for cl in clusters:
            # Check distance to cluster centroid
            cx = sum(c.x for c in cl) / len(cl)
            cy = sum(c.y for c in cl) / len(cl)
            dist = math.hypot(cand.x - cx, cand.y - cy)
            if dist <= cluster_radius_m and cl[0].kind == cand.kind:
                matched_cluster = cl
                break
        if matched_cluster is not None:
            matched_cluster.append(cand)
        else:
            clusters.append([cand])

    detected_assets: list[DetectedAsset] = []
    counter = 1

    for cl in clusters:
        xs = [c.x for c in cl]
        ys = [c.y for c in cl]
        mean_x = sum(xs) / len(xs)
        mean_y = sum(ys) / len(ys)

        if len(xs) > 1:
            sq_err = sum((x - mean_x) ** 2 + (y - mean_y) ** 2 for x, y in zip(xs, ys, strict=False))
            var = sq_err / (len(xs) - 1)
            sigma_m = max(1.5, round(math.sqrt(var), 2))
        else:
            sigma_m = 2.5

        det_ids = sorted({c.det1.id for c in cl} | {c.det2.id for c in cl})
        image_ids = sorted({c.img1.id for c in cl} | {c.img2.id for c in cl})
        all_labels = {c.det1.label for c in cl} | {c.det2.label for c in cl}
        kind, has_tx = _asset_kind_from_labels(all_labels)

        scores = [c.score for c in cl]
        avg_score = round(sum(scores) / len(scores), 2)

        dates = [c.img1.captured_at[:10] for c in cl if c.img1.captured_at] + [
            c.img2.captured_at[:10] for c in cl if c.img2.captured_at
        ]
        first_seen = min(dates) if dates else None
        last_seen = max(dates) if dates else None

        lon, lat = from_3844(mean_x, mean_y)
        aid = f"DA-{counter:04d}"
        counter += 1

        detected_assets.append(
            DetectedAsset(
                id=aid,
                kind=kind,  # type: ignore
                has_transformer=has_tx,
                geom={"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
                geom_m=[round(mean_x, 2), round(mean_y, 2)],
                sigma_m=sigma_m,
                score=avg_score,
                n_images=len(image_ids),
                method="triangulated",
                detections=det_ids,
                images=image_ids,
                first_seen=first_seen,
                last_seen=last_seen,
            )
        )

    # Single-view fallback for detections that did not participate in any intersection
    for d in valid_dets:
        if d.id in used_detection_ids:
            continue
        img = img_map[d.image_id]
        p_cam = to_3844(img.lon, img.lat)
        # Place 10 m along bearing
        rad = math.radians(d.bearing_deg)
        x_proj = p_cam[0] + 10.0 * math.sin(rad)
        y_proj = p_cam[1] + 10.0 * math.cos(rad)
        lon_proj, lat_proj = from_3844(x_proj, y_proj)

        kind, has_tx = _asset_kind_from_labels({d.label})
        aid = f"DA-{counter:04d}"
        counter += 1

        detected_assets.append(
            DetectedAsset(
                id=aid,
                kind=kind,  # type: ignore
                has_transformer=has_tx,
                geom={"type": "Point", "coordinates": [round(lon_proj, 6), round(lat_proj, 6)]},
                geom_m=[round(x_proj, 2), round(y_proj, 2)],
                sigma_m=15.0,  # High uncertainty for single view
                score=round(d.score, 2),
                n_images=1,
                method="single_view",
                detections=[d.id],
                images=[img.id],
                first_seen=img.captured_at[:10] if img.captured_at else None,
                last_seen=img.captured_at[:10] if img.captured_at else None,
            )
        )

    # Merge Mapillary point features if supplied
    if map_features:
        for feat in map_features:
            geom = feat.get("geometry", {})
            coords = geom.get("coordinates", [])
            if len(coords) < 2:
                continue
            flon, flat = coords[0], coords[1]
            fx, fy = to_3844(flon, flat)
            obj_val = feat.get("properties", {}).get("object_value", "")
            fkind = "pole" if "pole" in obj_val else "street_light"

            # Check if an existing asset is within 6.0 m
            matched = False
            for da in detected_assets:
                if da.kind == fkind:
                    dist = math.hypot(da.geom_m[0] - fx, da.geom_m[1] - fy)
                    if dist <= cluster_radius_m:
                        matched = True
                        feat_imgs = feat.get("properties", {}).get("image_ids", [])
                        for fi in feat_imgs:
                            if fi not in da.images:
                                da.images.append(fi)
                        da.n_images = len(da.images)
                        break

            if not matched:
                aid = f"DA-{counter:04d}"
                counter += 1
                f_imgs = feat.get("properties", {}).get("image_ids", [])
                detected_assets.append(
                    DetectedAsset(
                        id=aid,
                        kind=fkind,  # type: ignore
                        has_transformer=False,
                        geom={"type": "Point", "coordinates": [round(flon, 6), round(flat, 6)]},
                        geom_m=[round(fx, 2), round(fy, 2)],
                        sigma_m=3.5,
                        score=0.80,
                        n_images=max(1, len(f_imgs)),
                        method="mapillary_feature",
                        detections=[],
                        images=f_imgs,
                        first_seen=feat.get("properties", {}).get("first_seen_at", "")[:10] or None,
                        last_seen=feat.get("properties", {}).get("last_seen_at", "")[:10] or None,
                    )
                )

    return detected_assets


def save_detected_assets(
    assets: list[DetectedAsset],
    out_path: str | Path | None = None,
    database: str | None = None,
) -> Path:
    """Save DetectedAssets to GeoJSON FeatureCollection file and optionally Postgres database."""
    target_path = Path(
        out_path
        or os.getenv("DETECTED_ASSETS_PATH")
        or (REPO / "data" / "lake" / "gold" / "detected_assets.geojson")
    )
    target_path.parent.mkdir(parents=True, exist_ok=True)

    fc = {
        "type": "FeatureCollection",
        "features": [a.to_geojson_feature() for a in assets],
    }
    with open(target_path, "w", encoding="utf-8") as f:
        json.dump(fc, f, indent=2)
    logger.info("Saved %d detected assets to %s", len(assets), target_path)

    # Attempt PostgreSQL persistence if DB is available
    try:
        from gridtrust.db import connect

        with connect(database) as conn:
            conn.execute(
                """
                create table if not exists gold.detected_assets (
                    id text primary key,
                    kind text not null,
                    has_transformer boolean not null default false,
                    geom_geojson jsonb not null,
                    geom_m jsonb not null,
                    sigma_m double precision not null,
                    score double precision not null,
                    n_images integer not null,
                    method text not null,
                    detections jsonb not null,
                    images jsonb not null,
                    first_seen text,
                    last_seen text,
                    created_at timestamptz not null default now()
                );
                """
            )
            for a in assets:
                conn.execute(
                    """
                    insert into gold.detected_assets (
                        id, kind, has_transformer, geom_geojson, geom_m, sigma_m,
                        score, n_images, method, detections, images, first_seen, last_seen
                    ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    on conflict (id) do update set
                        kind = excluded.kind,
                        has_transformer = excluded.has_transformer,
                        geom_geojson = excluded.geom_geojson,
                        geom_m = excluded.geom_m,
                        sigma_m = excluded.sigma_m,
                        score = excluded.score,
                        n_images = excluded.n_images,
                        method = excluded.method,
                        detections = excluded.detections,
                        images = excluded.images,
                        first_seen = excluded.first_seen,
                        last_seen = excluded.last_seen;
                    """,
                    (
                        a.id,
                        a.kind,
                        a.has_transformer,
                        json.dumps(a.geom),
                        json.dumps(a.geom_m),
                        a.sigma_m,
                        a.score,
                        a.n_images,
                        a.method,
                        json.dumps(a.detections),
                        json.dumps(a.images),
                        a.first_seen,
                        a.last_seen,
                    ),
                )
    except Exception as e:
        logger.debug("Database persistence for detected assets skipped: %s", e)

    return target_path


def generate_triangulation_report(assets: list[DetectedAsset], out_path: str | Path | None = None) -> str:
    """Generate markdown report summarizing triangulated detected assets."""
    by_method: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    with_tx = sum(1 for a in assets if a.has_transformer)
    sigmas = [a.sigma_m for a in assets if a.method == "triangulated"]
    avg_sigma = round(sum(sigmas) / len(sigmas), 2) if sigmas else 0.0

    for a in assets:
        by_method[a.method] = by_method.get(a.method, 0) + 1
        by_kind[a.kind] = by_kind.get(a.kind, 0) + 1

    lines = [
        "# Triangulation & Detection Real-Area Report (T-81)",
        "",
        f"- **Total Detected Assets**: {len(assets)}",
        f"- **Assets with Transformers**: {with_tx}",
        f"- **Average Triangulation Uncertainty (sigma)**: {avg_sigma} m",
        "",
        "## Breakdown by Method",
        "",
        "| Method | Count | Description |",
        "|---|---|---|",
        f"| triangulated | {by_method.get('triangulated', 0)} | 2+ ray intersection across images |",
        f"| single_view | {by_method.get('single_view', 0)} | Single view along bearing |",
        f"| mapillary_feature | {by_method.get('mapillary_feature', 0)} | Mapillary vector feature |",
        "",
        "## Breakdown by Asset Kind",
        "",
        "| Kind | Count |",
        "|---|---|",
    ]
    for k, cnt in sorted(by_kind.items()):
        lines.append(f"| {k} | {cnt} |")

    content = "\n".join(lines) + "\n"
    if out_path:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
    return content


def main(argv: list[str] | None = None) -> None:
    """CLI runner: python -m gridtrust.detection.triangulate."""
    import argparse

    parser = argparse.ArgumentParser(description="Triangulate detections into DetectedAssets (T-81)")
    parser.add_argument(
        "--images",
        default="data/fixtures/real_demo/mapillary/images.jsonl",
        help="Path to images.jsonl",
    )
    parser.add_argument(
        "--detections",
        default="data/fixtures/real_demo/mapillary/detections_2d.jsonl",
        help="Path to detections_2d.jsonl",
    )
    parser.add_argument(
        "--features",
        default="data/fixtures/real_demo/mapillary/features.geojson",
        help="Path to Mapillary features.geojson",
    )
    parser.add_argument(
        "--out",
        default="data/lake/gold/detected_assets.geojson",
        help="Path to output detected_assets.geojson",
    )
    parser.add_argument(
        "--report",
        default="docs/research/triangulation-report.md",
        help="Path to output markdown report",
    )
    args = parser.parse_args(argv)

    img_p = Path(args.images)
    if not img_p.is_absolute():
        img_p = REPO / img_p
    det_p = Path(args.detections)
    if not det_p.is_absolute():
        det_p = REPO / det_p
    feat_p = Path(args.features)
    if not feat_p.is_absolute():
        feat_p = REPO / feat_p

    images = []
    if img_p.exists():
        with open(img_p, encoding="utf-8") as f:
            images = [ImageRecord(**json.loads(line)) for line in f if line.strip()]

    detections = []
    if det_p.exists():
        with open(det_p, encoding="utf-8") as f:
            detections = [Detection2D(**json.loads(line)) for line in f if line.strip()]

    features = []
    if feat_p.exists():
        with open(feat_p, encoding="utf-8") as f:
            features = json.load(f).get("features", [])

    print(f"Triangulating {len(detections)} dets from {len(images)} imgs ({len(features)} map features)...")
    assets = triangulate_detections(detections, images, map_features=features)
    out_p = Path(args.out)
    if not out_p.is_absolute():
        out_p = REPO / out_p
    save_detected_assets(assets, out_path=out_p)

    rep_p = Path(args.report)
    if not rep_p.is_absolute():
        rep_p = REPO / rep_p
    rep_text = generate_triangulation_report(assets, out_path=rep_p)
    print(f"Generated {len(assets)} DetectedAssets saved to {out_p}")
    print(f"Report written to {rep_p}:\n{rep_text}")


if __name__ == "__main__":
    main()
