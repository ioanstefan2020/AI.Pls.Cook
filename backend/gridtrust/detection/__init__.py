"""Detection and triangulation from street-level imagery (T-80, T-81, CONTRACTS 5)."""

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
from gridtrust.detection.triangulate import (
    DetectedAsset,
    from_3844,
    intersect_rays_2d,
    save_detected_assets,
    to_3844,
    triangulate_detections,
)

__all__ = [
    "DetectedAsset",
    "Detection2D",
    "GroundingDinoDetector",
    "ImageRecord",
    "compute_bearing",
    "detect_batch",
    "detect_image",
    "from_3844",
    "intersect_rays_2d",
    "load_detected_assets",
    "load_detection_config",
    "save_detected_assets",
    "to_3844",
    "triangulate_detections",
]
