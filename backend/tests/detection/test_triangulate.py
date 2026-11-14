"""Unit tests for triangulation, clustering and DetectedAsset persistence (T-81, R-p1-005)."""

from __future__ import annotations

import math

from gridtrust.detection.detector import Detection2D, ImageRecord, load_detected_assets
from gridtrust.detection.triangulate import (
    DetectedAsset,
    from_3844,
    intersect_rays_2d,
    save_detected_assets,
    to_3844,
    triangulate_detections,
)


def test_ray_intersection_exact():
    # Camera 1 at (0, 0) looking East (90 deg)
    # Camera 2 at (20, -20) looking North (0 deg)
    # They should intersect exactly at (20, 0) with t1 = 20, t2 = 20
    res = intersect_rays_2d(
        p1=(0.0, 0.0),
        bearing1_deg=90.0,
        p2=(20.0, -20.0),
        bearing2_deg=0.0,
    )
    assert res is not None
    x_int, y_int, t1, t2 = res
    assert math.isclose(x_int, 20.0, abs_tol=1e-3)
    assert math.isclose(y_int, 0.0, abs_tol=1e-3)
    assert math.isclose(t1, 20.0, abs_tol=1e-3)
    assert math.isclose(t2, 20.0, abs_tol=1e-3)


def test_ray_intersection_parallel_rejected():
    # Both rays pointing North (0 deg) -> angle is 0 deg -> rejected
    res = intersect_rays_2d((0.0, 0.0), 0.0, (10.0, 0.0), 0.0)
    assert res is None


def test_ray_intersection_behind_camera_rejected():
    # Ray 1 pointing North (0 deg) from (0, 0)
    # Ray 2 pointing North (0 deg) from (10, 10)
    # Intersection behind camera 2 -> t2 < 0 -> rejected
    res = intersect_rays_2d((0.0, 0.0), 45.0, (20.0, 0.0), 180.0)
    # Ray 2 pointing South from (20, 0), Ray 1 pointing NE from (0, 0)
    # They would intersect at y < 0, which is behind camera 1 (t1 < 0)
    assert res is None


def test_triangulate_two_views_utility_pole():
    # Camera 1 at lon=26.0650, lat=44.2800
    # Camera 2 at lon=26.0653, lat=44.2800 (about 24m East)
    p1 = to_3844(26.0650, 44.2800)
    p2 = to_3844(26.0653, 44.2800)

    # Place a target 15m North of midpoint
    target_x = (p1[0] + p2[0]) / 2.0
    target_y = p1[1] + 15.0
    target_lon, target_lat = from_3844(target_x, target_y)

    # Compute exact bearings from cameras to target
    b1 = math.degrees(math.atan2(target_x - p1[0], target_y - p1[1])) % 360.0
    b2 = math.degrees(math.atan2(target_x - p2[0], target_y - p2[1])) % 360.0

    img1 = ImageRecord(
        id="mly:img1",
        captured_at="2025-05-10T10:00:00Z",
        lon=26.0650,
        lat=44.2800,
        compass_deg=0.0,
        thumb_path="dummy1.jpg",
    )
    img2 = ImageRecord(
        id="mly:img2",
        captured_at="2025-06-12T11:00:00Z",
        lon=26.0653,
        lat=44.2800,
        compass_deg=0.0,
        thumb_path="dummy2.jpg",
    )

    det1 = Detection2D(
        id="det:img1:0",
        image_id="mly:img1",
        label="utility_pole",
        score=0.88,
        bbox_px=[500, 100, 520, 400],
        bearing_deg=b1,
    )
    det2 = Detection2D(
        id="det:img2:0",
        image_id="mly:img2",
        label="utility_pole",
        score=0.82,
        bbox_px=[480, 110, 510, 410],
        bearing_deg=b2,
    )

    assets = triangulate_detections([det1, det2], [img1, img2])
    assert len(assets) == 1
    asset = assets[0]
    assert asset.kind == "pole"
    assert asset.has_transformer is False
    assert asset.method == "triangulated"
    assert asset.n_images == 2
    assert "det:img1:0" in asset.detections
    assert "det:img2:0" in asset.detections
    assert math.isclose(asset.geom_m[0], target_x, abs_tol=0.5)
    assert math.isclose(asset.geom_m[1], target_y, abs_tol=0.5)
    assert asset.first_seen == "2025-05-10"
    assert asset.last_seen == "2025-06-12"


def test_triangulate_with_transformer():
    # If one detection is pole_transformer, the asset should have has_transformer = True
    p1 = to_3844(26.0650, 44.2800)
    p2 = to_3844(26.0653, 44.2800)
    target_x = (p1[0] + p2[0]) / 2.0
    target_y = p1[1] + 15.0

    b1 = math.degrees(math.atan2(target_x - p1[0], target_y - p1[1])) % 360.0
    b2 = math.degrees(math.atan2(target_x - p2[0], target_y - p2[1])) % 360.0

    img1 = ImageRecord(
        id="mly:img1",
        captured_at="2025-05-10T10:00:00Z",
        lon=26.0650,
        lat=44.2800,
        compass_deg=0.0,
        thumb_path="dummy1.jpg",
    )
    img2 = ImageRecord(
        id="mly:img2",
        captured_at="2025-06-12T11:00:00Z",
        lon=26.0653,
        lat=44.2800,
        compass_deg=0.0,
        thumb_path="dummy2.jpg",
    )

    det1 = Detection2D(
        id="det:img1:0",
        image_id="mly:img1",
        label="utility_pole",
        score=0.85,
        bbox_px=[500, 100, 520, 400],
        bearing_deg=b1,
    )
    det2 = Detection2D(
        id="det:img2:0",
        image_id="mly:img2",
        label="pole_transformer",
        score=0.79,
        bbox_px=[480, 110, 510, 410],
        bearing_deg=b2,
    )

    assets = triangulate_detections([det1, det2], [img1, img2])
    assert len(assets) == 1
    asset = assets[0]
    assert asset.kind == "pole"
    assert asset.has_transformer is True
    assert asset.method == "triangulated"


def test_single_view_fallback():
    img = ImageRecord(
        id="mly:solo",
        captured_at="2025-07-01T12:00:00Z",
        lon=26.0650,
        lat=44.2800,
        compass_deg=90.0,
        thumb_path="solo.jpg",
    )
    det = Detection2D(
        id="det:solo:0",
        image_id="mly:solo",
        label="distribution_box",
        score=0.75,
        bbox_px=[500, 200, 600, 300],
        bearing_deg=90.0,
    )

    assets = triangulate_detections([det], [img])
    assert len(assets) == 1
    asset = assets[0]
    assert asset.kind == "distribution_box"
    assert asset.method == "single_view"
    assert asset.sigma_m == 15.0
    assert asset.n_images == 1


def test_save_and_load_detected_assets(tmp_path):
    da = DetectedAsset(
        id="DA-0099",
        kind="pole",
        has_transformer=True,
        geom={"type": "Point", "coordinates": [26.0654, 44.2806]},
        geom_m=[583120.4, 301845.2],
        sigma_m=2.8,
        score=0.81,
        n_images=3,
        method="triangulated",
        detections=["det:1", "det:2"],
        images=["img:1", "img:2"],
        first_seen="2025-01-01",
        last_seen="2025-06-01",
    )
    out_file = tmp_path / "detected_assets.geojson"
    save_detected_assets([da], out_path=out_file)

    assert out_file.exists()
    loaded = load_detected_assets(str(out_file))
    assert len(loaded) == 1
    assert loaded[0]["id"] == "DA-0099"
    assert loaded[0]["kind"] == "pole"
    assert loaded[0]["has_transformer"] is True
    assert loaded[0]["method"] == "triangulated"


def test_real_area_triangulation_and_report(tmp_path):
    import json
    from pathlib import Path

    from gridtrust.detection.triangulate import generate_triangulation_report

    repo = Path(__file__).resolve().parents[3]
    demo_dir = repo / "data" / "fixtures" / "real_demo" / "mapillary"
    images_file = demo_dir / "images.jsonl"
    dets_file = demo_dir / "detections_2d.jsonl"
    feats_file = demo_dir / "features.geojson"

    if not images_file.exists() or not dets_file.exists():
        return

    images = []
    with open(images_file, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                images.append(ImageRecord(**json.loads(line)))

    detections = []
    with open(dets_file, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                detections.append(Detection2D(**json.loads(line)))

    features = []
    if feats_file.exists():
        with open(feats_file, encoding="utf-8") as f:
            features = json.load(f).get("features", [])

    assets = triangulate_detections(detections, images, map_features=features)
    assert len(assets) > 0
    report_file = tmp_path / "report.md"
    content = generate_triangulation_report(assets, out_path=report_file)
    assert "Total Detected Assets" in content
    assert report_file.exists()
