"""Detector implementation: Grounding DINO tiny on CPU for street-level imagery (T-80, CONTRACTS 5)."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field

logger = logging.getLogger("gridtrust.detection")
REPO = Path(__file__).resolve().parents[3]

DetectionLabel = Literal["utility_pole", "pole_transformer", "street_light", "distribution_box"]


class Detection2D(BaseModel):
    """2D bounding box detection on a street-level thumbnail (CONTRACTS.md section 5)."""

    id: str  # "det:mly:<img_id>:<idx>" or "det:own:<img_id>:<idx>"
    image_id: str
    label: DetectionLabel
    score: float = Field(ge=0.0, le=1.0)
    bbox_px: list[int]  # [x0, y0, x1, y1] in thumbnail pixels
    detector: str = "IDEA-Research/grounding-dino-tiny"
    bearing_deg: float  # 0..360 azimuth from camera to box center


class ImageRecord(BaseModel):
    """Metadata for one street-level image (CONTRACTS.md section 5)."""

    id: str
    source: Literal["mapillary", "own_photo"] = "mapillary"
    captured_at: str
    lon: float
    lat: float
    compass_deg: float  # 0..360 clockwise from north
    camera_type: Literal["perspective", "spherical", "fisheye"] = "perspective"
    hfov_deg: float | None = 72.5  # None for spherical (360)
    width: int = 1024
    height: int = 768
    thumb_path: str  # local path to cached thumbnail JPEG
    sequence_id: str | None = None
    licence: str = "CC BY-SA 4.0"
    attribution: str = "Mapillary contributors"
    link: str | None = None


def compute_bearing(
    cx: float,
    width: int,
    compass_deg: float,
    camera_type: str = "perspective",
    hfov_deg: float | None = 72.5,
) -> float:
    """Compute bearing from camera to box center in degrees [0, 360).

    perspective: compass + (cx/width - 0.5) * hfov
    spherical: compass + (cx/width - 0.5) * 360
    """
    if width <= 0:
        return round(compass_deg % 360.0, 2)

    offset_fraction = (cx / float(width)) - 0.5
    if camera_type == "spherical":
        angle_offset = offset_fraction * 360.0
    else:
        fov = hfov_deg if hfov_deg is not None else 72.5
        angle_offset = offset_fraction * fov

    bearing = (compass_deg + angle_offset) % 360.0
    return round(bearing, 2)


def load_detection_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load configuration from config/detection.yaml with robust defaults."""
    cfg_path = Path(path) if path else (REPO / "config" / "detection.yaml")
    if cfg_path.exists():
        with open(cfg_path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
    else:
        data = {}

    defaults: dict[str, Any] = {
        "model": {
            "id": "IDEA-Research/grounding-dino-tiny",
            "fallback_id": "google/owlv2-base-patch16-ensemble",
            "device": "cpu",
            "threads": 8,
        },
        "prompt": {
            "text": "utility pole . transformer . street light . distribution box .",
            "label_mapping": {
                "utility pole": "utility_pole",
                "pole": "utility_pole",
                "utility_pole": "utility_pole",
                "transformer": "pole_transformer",
                "pole transformer": "pole_transformer",
                "pole mounted transformer": "pole_transformer",
                "pole_transformer": "pole_transformer",
                "street light": "street_light",
                "lamp post": "street_light",
                "street_light": "street_light",
                "distribution box": "distribution_box",
                "electrical box": "distribution_box",
                "junction box": "distribution_box",
                "distribution_box": "distribution_box",
            },
        },
        "thresholds": {
            "box_threshold": 0.30,
            "text_threshold": 0.25,
        },
        "inference": {
            "max_image_dim": 1024,
            "cache_dir": "data/cache/detections",
        },
    }

    # Deep merge defaults
    for k, v in defaults.items():
        if k not in data:
            data[k] = v
        elif isinstance(v, dict):
            for sub_k, sub_v in v.items():
                data[k].setdefault(sub_k, sub_v)
    return data


def _safe_image_key(image_id: str) -> str:
    """Convert an image id into a safe filename."""
    return re.sub(r"[^\w\-.]", "_", image_id)


class GroundingDinoDetector:
    """Lazy-loaded zero-shot object detector using Grounding DINO tiny on CPU."""

    def __init__(
        self,
        config: dict[str, Any] | None = None,
        model_id: str | None = None,
        device: str = "cpu",
        threads: int | None = None,
        use_cache: bool = True,
    ):
        self.config = config or load_detection_config()
        self.model_id = model_id or self.config["model"]["id"]
        self.device = device or self.config["model"].get("device", "cpu")
        self.threads = threads or self.config["model"].get("threads", 8)
        self.use_cache = use_cache
        self.cache_dir = REPO / self.config["inference"].get("cache_dir", "data/cache/detections")
        self._processor = None
        self._model = None

    def _ensure_model(self):
        """Lazy load processor and model weights."""
        if self._model is not None and self._processor is not None:
            return

        try:
            import torch
            from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
        except ImportError as e:
            raise RuntimeError(
                "Detector requires 'torch' and 'transformers'. Install with [detect] extra."
            ) from e

        if self.threads and hasattr(torch, "set_num_threads"):
            torch.set_num_threads(self.threads)

        logger.info("Loading detector model: %s on %s...", self.model_id, self.device)
        self._processor = AutoProcessor.from_pretrained(self.model_id)
        self._model = AutoModelForZeroShotObjectDetection.from_pretrained(self.model_id).to(self.device)
        self._model.eval()

    def _map_label(self, raw_label: str) -> DetectionLabel | None:
        """Map text label from model output to canonical DetectionLabel."""
        mapping: dict[str, str] = self.config["prompt"].get("label_mapping", {})
        cleaned = raw_label.lower().strip().rstrip(".")
        if cleaned in mapping:
            return mapping[cleaned]  # type: ignore

        # Substring search
        for key, canonical in mapping.items():
            if key in cleaned:
                return canonical  # type: ignore
        return None

    def _get_cache_path(self, image_id: str) -> Path:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        return self.cache_dir / f"{_safe_image_key(image_id)}.json"

    def detect(
        self,
        image: Any,  # PIL.Image.Image | Path | str
        image_record: ImageRecord | dict[str, Any] | None = None,
        image_id: str | None = None,
        compass_deg: float = 0.0,
        camera_type: str = "perspective",
        hfov_deg: float | None = 72.5,
        force_rerun: bool = False,
    ) -> list[Detection2D]:
        """Detect objects in an image with caching."""
        # Normalize image record metadata
        rec_data: dict[str, Any] = {}
        if image_record is not None:
            if isinstance(image_record, ImageRecord):
                rec_data = image_record.model_dump()
            elif isinstance(image_record, dict):
                rec_data = image_record

        img_id = image_id or rec_data.get("id")
        if not img_id:
            if isinstance(image, (str, Path)):
                img_id = Path(image).stem
            else:
                img_id = f"img_{hash(id(image))}"

        compass = rec_data.get("compass_deg", compass_deg)
        cam_type = rec_data.get("camera_type", camera_type)
        hfov = rec_data.get("hfov_deg", hfov_deg)

        cache_path = self._get_cache_path(img_id)
        if self.use_cache and not force_rerun and cache_path.exists():
            try:
                with open(cache_path, encoding="utf-8") as f:
                    cached_list = json.load(f)
                return [Detection2D(**item) for item in cached_list]
            except Exception as e:
                logger.warning("Failed to read cache %s: %s; re-running detection", cache_path, e)

        # Open image if path
        from PIL import Image

        if isinstance(image, (str, Path)):
            pil_img = Image.open(str(image)).convert("RGB")
        elif isinstance(image, Image.Image):
            pil_img = image.convert("RGB")
        else:
            raise ValueError(f"Unsupported image type: {type(image)}")

        width, height = pil_img.size

        # Check for mock detector mode (for fast tests without torch)
        if os.getenv("MOCK_DETECTOR") == "1":
            detections = self._mock_detect(img_id, width, height, compass, cam_type, hfov)
            if self.use_cache:
                with open(cache_path, "w", encoding="utf-8") as f:
                    json.dump([d.model_dump() for d in detections], f, indent=2)
            return detections

        self._ensure_model()
        import torch

        prompt_text = self.config["prompt"].get(
            "text", "utility pole . transformer . street light . distribution box ."
        )
        box_thresh = float(self.config["thresholds"].get("box_threshold", 0.30))
        text_thresh = float(self.config["thresholds"].get("text_threshold", 0.25))

        inputs = self._processor(images=pil_img, text=prompt_text, return_tensors="pt").to(self.device)
        with torch.no_grad():
            outputs = self._model(**inputs)

        res = self._processor.post_process_grounded_object_detection(
            outputs,
            inputs.input_ids,
            threshold=box_thresh,
            text_threshold=text_thresh,
            target_sizes=[(height, width)],
        )[0]

        detections: list[Detection2D] = []
        scores = res.get("scores", [])
        boxes = res.get("boxes", [])
        labels = res.get("text_labels", [])

        for idx, (score_t, box_t, raw_label) in enumerate(zip(scores, boxes, labels, strict=False)):
            canonical_label = self._map_label(raw_label)
            if canonical_label is None:
                continue

            score = round(float(score_t.item()), 4)
            x0, y0, x1, y1 = [int(v.item()) for v in box_t]
            # Ensure within image bounds
            x0 = max(0, min(width, x0))
            x1 = max(0, min(width, x1))
            y0 = max(0, min(height, y0))
            y1 = max(0, min(height, y1))

            cx = (x0 + x1) / 2.0
            bearing = compute_bearing(
                cx=cx,
                width=width,
                compass_deg=compass,
                camera_type=cam_type,
                hfov_deg=hfov,
            )

            det_id = f"det:{img_id}:{idx}"
            detections.append(
                Detection2D(
                    id=det_id,
                    image_id=img_id,
                    label=canonical_label,
                    score=score,
                    bbox_px=[x0, y0, x1, y1],
                    detector=self.model_id,
                    bearing_deg=bearing,
                )
            )

        if self.use_cache:
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump([d.model_dump() for d in detections], f, indent=2)

        return detections

    def _mock_detect(
        self,
        img_id: str,
        width: int,
        height: int,
        compass: float,
        cam_type: str,
        hfov: float | None,
    ) -> list[Detection2D]:
        """Generate deterministic synthetic detections for testing without model inference."""
        _ = int(hashlib.md5(img_id.encode("utf-8")).hexdigest()[:6], 16)
        x0 = int(width * 0.4)
        x1 = int(width * 0.6)
        y0 = int(height * 0.1)
        y1 = int(height * 0.8)
        cx = (x0 + x1) / 2.0
        bearing = compute_bearing(cx, width, compass, cam_type, hfov)
        return [
            Detection2D(
                id=f"det:{img_id}:0",
                image_id=img_id,
                label="utility_pole",
                score=0.85,
                bbox_px=[x0, y0, x1, y1],
                detector=self.model_id,
                bearing_deg=bearing,
            )
        ]


_DEFAULT_DETECTOR: GroundingDinoDetector | None = None


def get_detector() -> GroundingDinoDetector:
    """Return singleton detector instance."""
    global _DEFAULT_DETECTOR
    if _DEFAULT_DETECTOR is None:
        _DEFAULT_DETECTOR = GroundingDinoDetector()
    return _DEFAULT_DETECTOR


def detect_image(
    image: Any,
    image_record: ImageRecord | dict[str, Any] | None = None,
    **kwargs: Any,
) -> list[Detection2D]:
    """Detect objects in a single image using the default detector."""
    return get_detector().detect(image, image_record=image_record, **kwargs)


def detect_batch(
    images: list[ImageRecord | Path | str | dict[str, Any]],
    detector: GroundingDinoDetector | None = None,
) -> list[Detection2D]:
    """Detect objects across a batch of images and return aggregated detections."""
    det = detector or get_detector()
    results: list[Detection2D] = []
    for item in images:
        if isinstance(item, ImageRecord):
            path = item.thumb_path
            rec = item
        elif isinstance(item, dict):
            path = item.get("thumb_path") or item.get("path")
            rec = item
        else:
            path = str(item)
            rec = None
        if path:
            results.extend(det.detect(path, image_record=rec))
    return results


def load_detected_assets(path_or_db: str | None = None) -> list[dict[str, Any]]:
    """Forward loader for T-81 DetectedAssets (table gold.detected_assets or GeoJSON file)."""
    env_path = os.getenv("DETECTED_ASSETS_PATH")
    default_geojson = REPO / "data" / "lake" / "gold" / "detected_assets.geojson"
    target_path = Path(path_or_db or env_path or default_geojson)
    if target_path.exists():
        with open(target_path, encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict) and data.get("type") == "FeatureCollection":
                out = []
                for feat in data.get("features", []):
                    p = dict(feat.get("properties", {}))
                    if "geom" not in p and feat.get("geometry"):
                        p["geom"] = feat["geometry"]
                    out.append(p)
                return out
            if isinstance(data, list):
                return data
    # Fallback to database if available
    try:
        from gridtrust.db import connect

        with connect() as conn:
            rows = conn.execute("select * from gold.detected_assets").fetchall()
            return [dict(r) for r in rows]
    except Exception:
        return []


def main() -> None:
    """CLI entrypoint: make detect / python -m gridtrust.detection.detector."""
    parser = argparse.ArgumentParser(description="GridTrust 2D Object Detection on CPU (T-80)")
    parser.add_argument(
        "--images",
        default="data/fixtures/real_demo/mapillary/images.jsonl",
        help="images.jsonl file or image path",
    )
    parser.add_argument(
        "--out",
        default="data/lake/bronze/imagery/mapillary/detections_2d.jsonl",
        help="Output detections_2d.jsonl file",
    )
    parser.add_argument("--limit", type=int, default=0, help="Max images to process (0 = all)")
    parser.add_argument("--spike", action="store_true", help="Run 20-image CPU benchmark spike")
    args = parser.parse_args()

    input_path = Path(args.images)
    if not input_path.is_absolute():
        input_path = REPO / input_path

    images: list[ImageRecord] = []
    if input_path.suffix == ".jsonl" and input_path.exists():
        with open(input_path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    images.append(ImageRecord(**json.loads(line)))
    elif input_path.is_file():
        # Single image
        images.append(
            ImageRecord(
                id=input_path.stem,
                captured_at="2026-11-15T00:00:00Z",
                lon=26.065,
                lat=44.280,
                compass_deg=90.0,
                thumb_path=str(input_path),
            )
        )
    else:
        # Fallback check under data/fixtures
        fallback = REPO / "data" / "fixtures" / "real_demo" / "mapillary" / "images.jsonl"
        if fallback.exists():
            with open(fallback, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        images.append(ImageRecord(**json.loads(line)))

    if not images:
        print(f"No images found at {input_path}. Please fetch imagery first (T-70).")
        sys.exit(0)

    if args.spike:
        spike_count = min(len(images), 20 if args.limit <= 0 else args.limit)
        spike_set = images[:spike_count]
        print(f"=== Starting T-80 CPU Spike on {len(spike_set)} images ===")
        detector = GroundingDinoDetector(use_cache=False)
        times: list[float] = []
        all_dets: list[Detection2D] = []
        for i, rec in enumerate(spike_set, start=1):
            t0 = time.time()
            img_path = Path(rec.thumb_path)
            if not img_path.is_absolute():
                img_path = REPO / img_path
            if not img_path.exists():
                print(f"[{i}/{len(spike_set)}] Skipping missing thumbnail: {img_path}")
                continue
            dets = detector.detect(img_path, image_record=rec, force_rerun=True)
            elapsed = time.time() - t0
            times.append(elapsed)
            all_dets.extend(dets)
            labels_str = [d.label for d in dets]
            print(f"[{i}/{len(spike_set)}] {rec.id}: {elapsed:.2f}s -> {len(dets)} dets {labels_str}")

        if times:
            avg_t = sum(times) / len(times)
            total_t = sum(times)
            print(f"\nSpike Results: {len(times)} images in {total_t:.2f}s (avg: {avg_t:.2f}s/img)")
        sys.exit(0)

    limit = args.limit if args.limit > 0 else len(images)
    subset = images[:limit]
    print(f"Processing {len(subset)} images with Grounding DINO tiny...")
    detector = GroundingDinoDetector(use_cache=True)
    all_detections: list[Detection2D] = []
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = REPO / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(out_path, "w", encoding="utf-8") as out_f:
        for i, rec in enumerate(subset, start=1):
            img_path = Path(rec.thumb_path)
            if not img_path.is_absolute():
                img_path = REPO / img_path
            if not img_path.exists():
                continue
            dets = detector.detect(img_path, image_record=rec)
            for d in dets:
                out_f.write(json.dumps(d.model_dump()) + "\n")
            all_detections.extend(dets)
            if i % 5 == 0 or i == len(subset):
                print(f"[{i}/{len(subset)}] Total detections: {len(all_detections)}")

    print(f"Done! Saved {len(all_detections)} detections to {out_path}")


if __name__ == "__main__":
    main()
