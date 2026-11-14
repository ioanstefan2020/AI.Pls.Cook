"""Tests for MapillaryFetcher and offline fixture compatibility."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from gridtrust.sources.imagery.fetcher import MapillaryFetcher, copy_demo_subset
from gridtrust.sources.imagery.models import Detection2D, ImageRecord


def test_real_demo_fixtures_exist_and_validate():
    """Verify that committed real_demo fixtures exist and validate against models."""
    fixture_dir = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "real_demo" / "mapillary"
    assert fixture_dir.exists(), f"{fixture_dir} must exist"

    images_file = fixture_dir / "images.jsonl"
    detections_file = fixture_dir / "detections_2d.jsonl"
    features_file = fixture_dir / "features.geojson"

    assert images_file.exists()
    assert detections_file.exists()
    assert features_file.exists()

    # Validate image records
    images = []
    with images_file.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                data = json.loads(line)
                rec = ImageRecord.model_validate(data)
                images.append(rec)
    assert len(images) > 0

    # Validate detections
    detections = []
    with detections_file.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                data = json.loads(line)
                det = Detection2D.model_validate(data)
                detections.append(det)
    assert len(detections) > 0

    # Validate GeoJSON features
    with features_file.open(encoding="utf-8") as f:
        fc = json.load(f)
    assert fc.get("type") == "FeatureCollection"
    assert len(fc.get("features", [])) > 0


def test_copy_demo_subset(tmp_path):
    """Test copying bronze data to fixture destination."""
    src = tmp_path / "lake" / "bronze" / "imagery"
    src.mkdir(parents=True)
    (src / "thumbs").mkdir(parents=True)

    (src / "images.jsonl").write_text('{"id":"mly:1"}\n', encoding="utf-8")
    (src / "detections_2d.jsonl").write_text('{"id":"det:1"}\n', encoding="utf-8")
    (src / "features.geojson").write_text('{"type":"FeatureCollection","features":[]}', encoding="utf-8")
    (src / "thumbs" / "1.jpg").write_bytes(b"dummy_image")

    dst = tmp_path / "fixtures" / "real_demo" / "mapillary"
    copy_demo_subset(src, dst)

    assert (dst / "images.jsonl").exists()
    assert (dst / "detections_2d.jsonl").exists()
    assert (dst / "features.geojson").exists()
    assert (dst / "thumbs" / "1.jpg").exists()


@patch("urllib.request.urlopen")
def test_mapillary_fetcher_mocked_run(mock_urlopen, tmp_path):
    """Test fetcher logic using mocked network calls."""
    fetcher = MapillaryFetcher(token="dummy_token")

    # Mock empty tile responses to test clean path
    mock_response = MagicMock()
    mock_response.read.return_value = b""
    mock_urlopen.return_value.__enter__.return_value = mock_response

    out_dir = tmp_path / "out"
    stats = fetcher.fetch_all(bbox=[26.0, 44.0, 26.01, 44.01], out_dir=out_dir, limit_images=5)

    assert stats["images"] == 0
    assert (out_dir / "images.jsonl").exists()
    assert (out_dir / "detections_2d.jsonl").exists()
    assert (out_dir / "features.geojson").exists()
