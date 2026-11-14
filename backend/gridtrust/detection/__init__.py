"""Detection package: 2D object detection from street-level imagery (T-80, CONTRACTS 5)."""

from __future__ import annotations

from gridtrust.detection.detector import (
    Detection2D,
    GroundingDinoDetector,
    ImageRecord,
    compute_bearing,
    detect_batch,
    detect_image,
    load_detected_assets,
    load_detection_config,
)

__all__ = [
    "Detection2D",
    "GroundingDinoDetector",
    "ImageRecord",
    "compute_bearing",
    "detect_batch",
    "detect_image",
    "load_detected_assets",
    "load_detection_config",
]
