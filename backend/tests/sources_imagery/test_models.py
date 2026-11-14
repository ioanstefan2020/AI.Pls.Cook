"""Tests for bronze imagery models (ImageRecord, Detection2D, MapFeature)."""

import pytest
from pydantic import ValidationError

from gridtrust.sources.imagery.models import Detection2D, ImageRecord, MapFeature


def test_image_record_valid():
    record = ImageRecord(
        id="mly:12345",
        source="mapillary",
        captured_at="2026-06-23T09:18:23Z",
        lon=26.0601,
        lat=44.2856,
        compass_deg=180.5,
        camera_type="perspective",
        hfov_deg=72.5,
        width=1024,
        height=768,
        thumb_path="data/lake/bronze/imagery/mapillary/thumbs/mly:12345.jpg",
    )
    assert record.id == "mly:12345"
    assert record.compass_deg == 180.5
    assert record.camera_type == "perspective"
    assert record.hfov_deg == 72.5
    assert record.licence == "CC BY-SA 4.0"
    assert record.attribution == "Mapillary contributors"


def test_image_record_invalid_source():
    with pytest.raises(ValidationError):
        ImageRecord(
            id="bad:123",
            source="unknown_source",  # type: ignore[arg-type]
            captured_at="2026-06-23T09:18:23Z",
            lon=26.0,
            lat=44.0,
            compass_deg=0.0,
            thumb_path="thumb.jpg",
        )


def test_detection_2d_valid():
    det = Detection2D(
        id="det:mly:123:0",
        image_id="mly:123",
        label="utility_pole",
        score=0.92,
        bbox_px=[100, 200, 150, 400],
        detector="mapillary",
        bearing_deg=182.4,
    )
    assert det.label == "utility_pole"
    assert det.score == 0.92
    assert det.bearing_deg == 182.4
    assert len(det.bbox_px) == 4


def test_detection_2d_score_range():
    with pytest.raises(ValidationError):
        Detection2D(
            id="det:1",
            image_id="mly:1",
            label="utility_pole",
            score=1.5,  # Out of range 0..1
            bbox_px=[0, 0, 10, 10],
            detector="mapillary",
            bearing_deg=0.0,
        )


def test_map_feature_to_geojson():
    feat = MapFeature(
        id="mly:feat:99999",
        object_value="object--support--utility-pole",
        geom={"type": "Point", "coordinates": [26.061, 44.281]},
        first_seen_at="2026-01-01T00:00:00Z",
        last_seen_at="2026-06-01T00:00:00Z",
        image_ids=["mly:101", "mly:102"],
    )
    geojson = feat.to_geojson_feature()
    assert geojson["type"] == "Feature"
    assert geojson["geometry"]["type"] == "Point"
    assert geojson["geometry"]["coordinates"] == [26.061, 44.281]
    assert geojson["properties"]["id"] == "mly:feat:99999"
    assert geojson["properties"]["object_value"] == "object--support--utility-pole"
    assert len(geojson["properties"]["image_ids"]) == 2
