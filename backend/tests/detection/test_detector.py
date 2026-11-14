"""Tests for GroundingDinoDetector: caching, mock mode, live inference and configuration (T-80, R-p1-004)."""

from __future__ import annotations

import json

import pytest
from PIL import Image

from gridtrust.detection.detector import (
    Detection2D,
    GroundingDinoDetector,
    load_detected_assets,
    load_detection_config,
)


def test_load_detection_config():
    cfg = load_detection_config()
    assert "model" in cfg
    assert cfg["model"]["id"] == "IDEA-Research/grounding-dino-tiny"
    assert "prompt" in cfg
    assert "thresholds" in cfg
    assert "utility pole" in cfg["prompt"]["label_mapping"]


def test_detector_mock_mode(monkeypatch, tmp_path):
    monkeypatch.setenv("MOCK_DETECTOR", "1")
    cache_dir = tmp_path / "cache"
    cfg = load_detection_config()
    cfg["inference"]["cache_dir"] = str(cache_dir)

    detector = GroundingDinoDetector(config=cfg, use_cache=True)
    img = Image.new("RGB", (800, 600), color=(100, 100, 100))

    dets = detector.detect(img, image_id="test_mock_1", compass_deg=45.0)
    assert len(dets) >= 1
    det = dets[0]
    assert det.image_id == "test_mock_1"
    assert det.label == "utility_pole"
    assert 0.0 <= det.score <= 1.0
    assert len(det.bbox_px) == 4

    # Verify cache file was written
    cache_files = list(cache_dir.glob("*.json"))
    assert len(cache_files) == 1

    # Second call should read from cache
    dets_cached = detector.detect(img, image_id="test_mock_1", compass_deg=45.0)
    assert len(dets_cached) == len(dets)
    assert dets_cached[0].id == det.id


def test_detector_label_mapping():
    detector = GroundingDinoDetector()
    assert detector._map_label("utility pole") == "utility_pole"
    assert detector._map_label("pole") == "utility_pole"
    assert detector._map_label("pole mounted transformer") == "pole_transformer"
    assert detector._map_label("street light.") == "street_light"
    assert detector._map_label("distribution box") == "distribution_box"
    assert detector._map_label("unrelated car") is None


def test_detector_caching_behavior(tmp_path):
    cache_dir = tmp_path / "cache"
    cfg = load_detection_config()
    cfg["inference"]["cache_dir"] = str(cache_dir)

    detector = GroundingDinoDetector(config=cfg, use_cache=True)

    # Manually write cached item
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached_payload = [
        {
            "id": "det:cached_img:0",
            "image_id": "cached_img",
            "label": "street_light",
            "score": 0.91,
            "bbox_px": [100, 50, 150, 300],
            "detector": "IDEA-Research/grounding-dino-tiny",
            "bearing_deg": 42.0,
        }
    ]
    with open(cache_dir / "cached_img.json", "w", encoding="utf-8") as f:
        json.dump(cached_payload, f)

    img = Image.new("RGB", (800, 600))
    dets = detector.detect(img, image_id="cached_img")
    assert len(dets) == 1
    assert dets[0].id == "det:cached_img:0"
    assert dets[0].label == "street_light"
    assert dets[0].score == 0.91


def test_load_detected_assets_from_geojson(tmp_path):
    geojson_path = tmp_path / "detected_assets.geojson"
    fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [26.065, 44.280]},
                "properties": {
                    "id": "DA-0001",
                    "kind": "pole",
                    "has_transformer": False,
                    "sigma_m": 2.5,
                    "score": 0.85,
                },
            }
        ],
    }
    with open(geojson_path, "w", encoding="utf-8") as f:
        json.dump(fc, f)

    assets = load_detected_assets(str(geojson_path))
    assert len(assets) == 1
    assert assets[0]["id"] == "DA-0001"
    assert assets[0]["kind"] == "pole"


@pytest.mark.skipif(
    not pytest.importorskip("torch", reason="torch not installed"),
    reason="Live torch test requires torch and transformers",
)
def test_live_detector_inference_on_synthetic_image():
    """Verify live inference runs on CPU with Grounding DINO tiny and outputs Detection2D objects."""
    img = Image.new("RGB", (400, 300), color=(120, 140, 180))
    detector = GroundingDinoDetector(use_cache=False)
    dets = detector.detect(img, image_id="test_live_synth", compass_deg=180.0)
    assert isinstance(dets, list)
    for d in dets:
        assert isinstance(d, Detection2D)
        assert d.image_id == "test_live_synth"
        assert d.label in ("utility_pole", "pole_transformer", "street_light", "distribution_box")
        assert 0.0 <= d.score <= 1.0
        assert 0.0 <= d.bearing_deg < 360.0
