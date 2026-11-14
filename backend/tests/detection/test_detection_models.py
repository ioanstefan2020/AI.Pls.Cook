"""Tests for detection contracts, models and bearing calculations (T-80, CONTRACTS 5)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from gridtrust.detection.detector import Detection2D, ImageRecord, compute_bearing


def test_detection2d_valid_model():
    det = Detection2D(
        id="det:mly:1234567890:0",
        image_id="mly:1234567890",
        label="utility_pole",
        score=0.82,
        bbox_px=[512, 140, 548, 700],
        detector="IDEA-Research/grounding-dino-tiny",
        bearing_deg=86.1,
    )
    assert det.id == "det:mly:1234567890:0"
    assert det.label == "utility_pole"
    assert det.score == 0.82
    assert det.bbox_px == [512, 140, 548, 700]
    assert det.bearing_deg == 86.1


def test_detection2d_invalid_label():
    with pytest.raises(ValidationError):
        Detection2D(
            id="det:test:0",
            image_id="test",
            label="car",  # type: ignore # Not in allowed contract labels
            score=0.9,
            bbox_px=[0, 0, 10, 10],
            bearing_deg=0.0,
        )


def test_detection2d_score_bounds():
    with pytest.raises(ValidationError):
        Detection2D(
            id="det:test:0",
            image_id="test",
            label="utility_pole",
            score=1.5,  # Score must be <= 1.0
            bbox_px=[0, 0, 10, 10],
            bearing_deg=0.0,
        )


def test_image_record_contract():
    rec = ImageRecord(
        id="mly:1234567890",
        source="mapillary",
        captured_at="2025-08-14T09:12:00Z",
        lon=26.06512,
        lat=44.28051,
        compass_deg=83.4,
        camera_type="perspective",
        hfov_deg=72.5,
        width=1024,
        height=768,
        thumb_path="data/lake/bronze/imagery/mapillary/thumbs/mly:1234567890.jpg",
        sequence_id="seq-abc",
        licence="CC BY-SA 4.0",
        attribution="Mapillary contributors",
        link="https://www.mapillary.com/app/?pKey=1234567890",
    )
    assert rec.id == "mly:1234567890"
    assert rec.camera_type == "perspective"
    assert rec.compass_deg == 83.4


def test_compute_bearing_center_perspective():
    # Box center is at the middle column -> bearing must equal camera compass
    bearing = compute_bearing(cx=512, width=1024, compass_deg=90.0, camera_type="perspective", hfov_deg=70.0)
    assert bearing == 90.0


def test_compute_bearing_right_perspective():
    # Box center at 3/4 width: offset = (0.75 - 0.5) * 80 = +20 deg -> bearing 90 + 20 = 110 deg
    bearing = compute_bearing(cx=768, width=1024, compass_deg=90.0, camera_type="perspective", hfov_deg=80.0)
    assert bearing == 110.0


def test_compute_bearing_left_perspective_wraparound():
    # Box center at 1/4 width: offset = (0.25 - 0.5) * 80 = -20 deg -> bearing 10 - 20 = -10 deg -> 350 deg
    bearing = compute_bearing(cx=256, width=1024, compass_deg=10.0, camera_type="perspective", hfov_deg=80.0)
    assert bearing == 350.0


def test_compute_bearing_spherical():
    # Spherical image: 360 degree FOV
    # cx at 3/4 width: offset = +0.25 * 360 = +90 deg -> bearing 180 + 90 = 270 deg
    bearing = compute_bearing(cx=768, width=1024, compass_deg=180.0, camera_type="spherical")
    assert bearing == 270.0
