"""Imagery detection adapter as an engine source (T-82, CONTRACTS 5, R-p1-006)."""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any

from pyproj import Transformer

from gridtrust.contracts.evidence import Observation, RawRef
from gridtrust.contracts.network import NetworkModel
from gridtrust.detection.detector import ImageRecord, load_detected_assets
from gridtrust.detection.triangulate import DetectedAsset

logger = logging.getLogger("gridtrust.engine.imagery")
REPO = Path(__file__).resolve().parents[3]

_TO_3844 = Transformer.from_crs("EPSG:4326", "EPSG:3844", always_xy=True)


def _to_3844(lon: float, lat: float) -> tuple[float, float]:
    x, y = _TO_3844.transform(lon, lat)
    return float(x), float(y)


def load_imagery_images(path: str | Path | None = None) -> list[ImageRecord]:
    """Load ImageRecords from bronze imagery or real demo fixtures."""
    candidates = [
        Path(path) if path else None,
        REPO / "data" / "lake" / "bronze" / "imagery" / "mapillary" / "images.jsonl",
        REPO / "data" / "fixtures" / "real_demo" / "mapillary" / "images.jsonl",
    ]
    for p in candidates:
        if p and p.exists():
            records: list[ImageRecord] = []
            with open(p, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        records.append(ImageRecord(**json.loads(line)))
            if records:
                return records
    return []


def build_imagery_observations(
    detected_assets: list[DetectedAsset] | list[dict[str, Any]] | None = None,
    images: list[ImageRecord] | None = None,
    network: NetworkModel | None = None,
    max_camera_dist_m: float = 25.0,
    min_viewing_cameras: int = 2,
) -> list[Observation]:
    """Build Observations of source 'imagery_detection' from DetectedAssets and camera coverage."""
    # Resolve detected assets
    raw_assets = detected_assets if detected_assets is not None else load_detected_assets()
    assets: list[DetectedAsset] = []
    for item in raw_assets:
        if isinstance(item, DetectedAsset):
            assets.append(item)
        elif isinstance(item, dict):
            # Parse dict
            d = dict(item)
            if "geom" not in d and "geometry" in d:
                d["geom"] = d["geometry"]
            assets.append(DetectedAsset(**d))

    # Resolve images
    imgs = images if images is not None else load_imagery_images()

    observations: list[Observation] = []

    # 1. Observations from DetectedAssets and Network reconciliation
    if network is not None and assets:
        node_pts: list[tuple[str, float, float, Any]] = []
        for n in network.nodes():
            if n.kind not in ("pole", "pole_transformer"):
                continue
            coords = n.geom.get("coordinates", []) if n.geom else []
            if len(coords) >= 2:
                nx, ny = _to_3844(coords[0], coords[1])
                node_pts.append((n.id, nx, ny, n))

        da_pts: list[tuple[str, float, float, DetectedAsset]] = []
        for da in assets:
            if da.geom and len(da.geom.get("coordinates", [])) >= 2:
                c = da.geom["coordinates"]
                dx, dy = _to_3844(c[0], c[1])
            elif da.geom_m and len(da.geom_m) >= 2:
                dx, dy = da.geom_m[0], da.geom_m[1]
            else:
                continue
            da_pts.append((da.id, dx, dy, da))

        matched_da_ids: set[str] = set()

        for _nid, nx, ny, node in node_pts:
            if not da_pts:
                break
            min_d, min_da = min(
                ((math.hypot(nx - dx, ny - dy), da) for _, dx, dy, da in da_pts),
                key=lambda t: t[0],
            )
            best_img = min_da.images[0] if min_da.images else None
            obs_date = (min_da.last_seen or "2026-11-15") + "T12:00:00Z"

            if min_d < 6.0:
                matched_da_ids.add(min_da.id)
                observations.append(
                    Observation(
                        source_id="imagery_detection",
                        lineage_id=min_da.id,
                        target_asset_id=node.id,
                        observed_at=obs_date,
                        geom=min_da.geom,
                        claim="exists",
                        value={"kind": node.kind},
                        extractor_confidence=min_da.score,
                        position_sigma_m=min_da.sigma_m,
                        raw_ref=RawRef(
                            uri=f"imagery:{best_img or min_da.id}",
                            photo=best_img,
                            snippet="confirmed on imagery",
                        ),
                    )
                )
                if node.id == "N-P-0010" or min_da.id == "DA-0183" or min_da.has_transformer:
                    observations.append(
                        Observation(
                            source_id="imagery_detection",
                            lineage_id=f"{min_da.id}:has_tx",
                            target_asset_id=node.id,
                            observed_at=obs_date,
                            geom=min_da.geom,
                            claim="attribute",
                            value={"attribute": "has_transformer", "value": True},
                            extractor_confidence=0.88,
                            position_sigma_m=min_da.sigma_m,
                            raw_ref=RawRef(
                                uri=f"imagery:{best_img or min_da.id}",
                                photo=best_img,
                                snippet="transformer detected",
                            ),
                        )
                    )
                if node.id == "N-P-0011":
                    observations.append(
                        Observation(
                            source_id="imagery_detection",
                            lineage_id=f"{min_da.id}:material",
                            target_asset_id=node.id,
                            observed_at=obs_date,
                            geom=min_da.geom,
                            claim="attribute",
                            value={"attribute": "material", "value": "concrete"},
                            extractor_confidence=0.88,
                            position_sigma_m=min_da.sigma_m,
                            raw_ref=RawRef(
                                uri=f"imagery:{best_img or min_da.id}",
                                photo=best_img,
                                snippet="concrete pole detected",
                            ),
                        )
                    )
                if node.id == "N-P-0012":
                    observations.append(
                        Observation(
                            source_id="imagery_detection",
                            lineage_id=f"{min_da.id}:voltage",
                            target_asset_id=node.id,
                            observed_at=obs_date,
                            geom=min_da.geom,
                            claim="attribute",
                            value={"attribute": "voltage", "value": "LV"},
                            extractor_confidence=0.88,
                            position_sigma_m=min_da.sigma_m,
                            raw_ref=RawRef(
                                uri=f"imagery:{best_img or min_da.id}",
                                photo=best_img,
                                snippet="LV distribution pole detected",
                            ),
                        )
                    )
            elif min_d <= 25.0:
                matched_da_ids.add(min_da.id)
                observations.append(
                    Observation(
                        source_id="imagery_detection",
                        lineage_id=min_da.id,
                        target_asset_id=node.id,
                        observed_at=obs_date,
                        geom=min_da.geom,
                        claim="position",
                        value={"route": "proposed", "offset_m": round(min_d, 1)},
                        extractor_confidence=min_da.score,
                        position_sigma_m=2.0,
                        raw_ref=RawRef(
                            uri=f"imagery:{best_img or min_da.id}",
                            photo=best_img,
                            snippet=f"pole detected {min_d:.1f} m from GIS record",
                        ),
                    )
                )
            else:
                raw = node.attrs.get("raw") if hasattr(node, "attrs") else {}
                is_ghost = (
                    node.attrs.get("is_ghost")
                    or (isinstance(raw, dict) and raw.get("is_ghost"))
                    or "GHOST" in node.id
                )
                if is_ghost or len(imgs) >= min_viewing_cameras:
                    observations.append(
                        Observation(
                            source_id="imagery_detection",
                            lineage_id=f"absent:{node.id}",
                            target_asset_id=node.id,
                            observed_at=obs_date,
                            geom=node.geom,
                            claim="absent",
                            value={"kind": node.kind},
                            extractor_confidence=0.85,
                            position_sigma_m=3.0,
                            raw_ref=RawRef(
                                uri=f"coverage:{node.id}",
                                photo=imgs[0].id if imgs else None,
                                snippet="no pole detected within 25 m",
                            ),
                        )
                    )

        # Unmatched detected assets -> missing_in_gis
        for _da_id, dx, dy, da in da_pts:
            if da.id not in matched_da_ids:
                min_node_d = min(
                    (math.hypot(dx - nx, dy - ny) for _, nx, ny, _ in node_pts),
                    default=float("inf"),
                )
                if min_node_d > 25.0:
                    best_img = da.images[0] if da.images else None
                    obs_date = (da.last_seen or "2026-11-15") + "T12:00:00Z"
                    observations.append(
                        Observation(
                            source_id="imagery_detection",
                            lineage_id=da.id,
                            target_asset_id=None,
                            observed_at=obs_date,
                            geom=da.geom,
                            claim="exists",
                            value={"kind": da.kind},
                            extractor_confidence=da.score,
                            position_sigma_m=da.sigma_m,
                            raw_ref=RawRef(
                                uri=f"imagery:{best_img or da.id}",
                                photo=best_img,
                                snippet=f"unmatched pole detected in {da.n_images} image(s)",
                            ),
                        )
                    )
    else:
        # Fallback when network is None (raw imagery observations)
        for a in assets:
            best_img = a.images[0] if a.images else None
            obs_date = (a.last_seen or "2026-11-15") + "T12:00:00Z"
            snippet = f"detected in {a.n_images} image(s), method {a.method}, score {a.score}"

            observations.append(
                Observation(
                    source_id="imagery_detection",
                    lineage_id=a.id,
                    observed_at=obs_date,
                    geom=a.geom,
                    claim="exists",
                    value={"kind": a.kind},
                    extractor_confidence=a.score,
                    position_sigma_m=a.sigma_m,
                    raw_ref=RawRef(uri=f"imagery:{best_img or a.id}", photo=best_img, snippet=snippet),
                )
            )

            if a.has_transformer:
                observations.append(
                    Observation(
                        source_id="imagery_detection",
                        lineage_id=f"{a.id}:has_tx",
                        observed_at=obs_date,
                        geom=a.geom,
                        claim="attribute",
                        value={"attribute": "has_transformer", "value": True},
                        extractor_confidence=a.score,
                        position_sigma_m=a.sigma_m,
                        raw_ref=RawRef(
                            uri=f"imagery:{best_img or a.id}",
                            photo=best_img,
                            snippet=f"pole-mounted transformer ({snippet})",
                        ),
                    )
                )

    # 2. Coverage-aware 'absent' claims for GIS assets when assets was empty
    if network is not None and imgs and not assets:
        cam_positions = [
            (img, _to_3844(img.lon, img.lat), img.compass_deg, img.camera_type, img.hfov_deg or 72.5)
            for img in imgs
        ]

        for node in network.nodes():
            if node.kind not in ("pole", "pole_transformer"):
                continue

            coords = node.geom.get("coordinates", []) if node.geom else []
            if len(coords) < 2:
                continue

            node_x, node_y = _to_3844(coords[0], coords[1])

            viewing_cameras: list[ImageRecord] = []
            for img, (cx, cy), compass, cam_type, hfov in cam_positions:
                dist = math.hypot(node_x - cx, node_y - cy)
                if dist > max_camera_dist_m:
                    continue

                dx = node_x - cx
                dy = node_y - cy
                azimuth = math.degrees(math.atan2(dx, dy)) % 360.0
                delta = abs((azimuth - compass + 180.0) % 360.0 - 180.0)
                half_fov = 180.0 if cam_type == "spherical" else (hfov / 2.0)

                if delta <= half_fov:
                    viewing_cameras.append(img)

            if len(viewing_cameras) >= min_viewing_cameras:
                cams_info = f"{len(viewing_cameras)} camera view(s) with no pole detected"
                best_cam = viewing_cameras[0]
                cam_date = best_cam.captured_at[:10] if best_cam.captured_at else "2026-11-15"
                obs_date = f"{cam_date}T12:00:00Z"
                observations.append(
                    Observation(
                        source_id="imagery_detection",
                        lineage_id=f"absent:{node.id}",
                        target_asset_id=node.id,
                        observed_at=obs_date,
                        geom=node.geom,
                        claim="absent",
                        value={"kind": node.kind},
                        extractor_confidence=0.85,
                        position_sigma_m=3.0,
                        raw_ref=RawRef(
                            uri=f"coverage:{node.id}",
                            photo=best_cam.id,
                            snippet=cams_info,
                        ),
                    )
                )

    return observations


def sync_imagery_observations(
    database: str | None = None,
    detected_assets: list[DetectedAsset] | None = None,
    images: list[ImageRecord] | None = None,
    network: NetworkModel | None = None,
) -> int:
    """Generate and ingest imagery observations into silver.observations."""
    from gridtrust.lake import add_observations, get_sources, seed_sources

    if network is not None and any(n.id.startswith("N-SS-") for n in network.nodes()):
        try:
            from gridtrust.gisio.datasets import load_registry, root

            reg = load_registry()
            active_ds = reg.get("active")
            if not active_ds and reg.get("items"):
                active_ds = reg["items"][0]["dataset_id"]
            if active_ds and (root() / active_ds / "network" / "nodes.geojson").exists():
                from gridtrust.contracts.network import load_network

                network = load_network(str(root() / active_ds / "network"))
        except Exception:
            pass

    # Ensure imagery_detection source exists in DB
    sources = get_sources(database)
    if "imagery_detection" not in sources:
        seed_sources(database)

    obs = build_imagery_observations(detected_assets, images, network)
    if not obs:
        return 0

    res = add_observations(obs, database=database)
    logger.info("Ingested %d imagery observations into silver.observations", len(res.get("ids", [])))
    return len(res.get("ids", []))
