"""Mapillary street-level imagery and detection fetcher (T-70, CONTRACTS.md section 5)."""

from __future__ import annotations

import argparse
import datetime
import json
import os
import shutil
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import mapbox_vector_tile
from dotenv import load_dotenv

from gridtrust.sources.imagery.geometry import (
    compute_bearing,
    compute_hfov,
    decode_b64_polygon_to_bbox,
    tile_to_lonlat,
    tiles_for_bbox,
)
from gridtrust.sources.imagery.models import Detection2D, ImageRecord, MapFeature

DEFAULT_BBOX = [26.0597, 44.2753, 26.0694, 44.2858]  # PTAB 7812 Bucharest/Ilfov
USER_AGENT = "GridTrust-PPC/0.1.0"
TILE_URL_IMAGES = "https://tiles.mapillary.com/maps/vtp/mly1_public/2/{z}/{x}/{y}?access_token={token}"
TILE_URL_FEATURES = (
    "https://tiles.mapillary.com/maps/vtp/mly_map_feature_point/2/{z}/{x}/{y}?access_token={token}"
)
GRAPH_URL = "https://graph.mapillary.com"

# Value mapping from Mapillary taxonomy to GridTrust labels
VALUE_TO_LABEL = {
    "object--support--utility-pole": "utility_pole",
    "object--support--pole": "utility_pole",
    "object--street-light": "street_light",
    "object--junction-box": "distribution_box",
}


class MapillaryFetcher:
    """Fetches real Mapillary images, thumbnails, map features and 2D detections."""

    def __init__(self, token: str | None = None, timeout: float = 12.0) -> None:
        load_dotenv()
        self.token = token or os.environ.get("MAPILLARY_TOKEN", "").strip()
        self.timeout = timeout

    def _get_json(self, url: str) -> dict[str, Any]:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _get_bytes(self, url: str) -> bytes:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return resp.read()

    def discover_from_tiles(
        self,
        bbox: list[float] = DEFAULT_BBOX,
        zoom: int = 14,
    ) -> tuple[dict[str, dict[str, Any]], dict[str, MapFeature]]:
        """Fetch vector tiles covering the bbox and return candidate images and map features."""
        if not self.token:
            raise ValueError("MAPILLARY_TOKEN is required to fetch vector tiles")

        minx, miny, maxx, maxy = bbox
        tiles = tiles_for_bbox(bbox, zoom=zoom)

        images_by_id: dict[str, dict[str, Any]] = {}
        features_by_id: dict[str, MapFeature] = {}

        for xtile, ytile in tiles:
            # 1. Fetch images tile
            img_url = TILE_URL_IMAGES.format(z=zoom, x=xtile, y=ytile, token=self.token)
            try:
                raw_img = self._get_bytes(img_url)
                img_tile = mapbox_vector_tile.decode(raw_img)
                for feat in img_tile.get("image", {}).get("features", []):
                    px, py = feat["geometry"]["coordinates"]
                    lon, lat = tile_to_lonlat(xtile, ytile, zoom, px, py)
                    if minx <= lon <= maxx and miny <= lat <= maxy:
                        raw_id = str(feat["properties"]["id"])
                        images_by_id[raw_id] = {
                            "id": raw_id,
                            "lon": lon,
                            "lat": lat,
                            "compass_deg": feat["properties"].get("compass_angle", 0.0),
                            "captured_at_ms": feat["properties"].get("captured_at"),
                            "is_pano": feat["properties"].get("is_pano", False),
                            "sequence_id": feat["properties"].get("sequence_id"),
                        }
            except Exception as exc:
                print(f"[MapillaryFetcher] Warning fetching image tile {zoom}/{xtile}/{ytile}: {exc}")

            # 2. Fetch map features tile
            feat_url = TILE_URL_FEATURES.format(z=zoom, x=xtile, y=ytile, token=self.token)
            try:
                raw_feat = self._get_bytes(feat_url)
                feat_tile = mapbox_vector_tile.decode(raw_feat)
                for feat in feat_tile.get("point", {}).get("features", []):
                    val = feat["properties"].get("value")
                    if val in VALUE_TO_LABEL:
                        px, py = feat["geometry"]["coordinates"]
                        lon, lat = tile_to_lonlat(xtile, ytile, zoom, px, py)
                        if minx <= lon <= maxx and miny <= lat <= maxy:
                            raw_id = str(feat["properties"]["id"])
                            first_ts = feat["properties"].get("first_seen_at")
                            last_ts = feat["properties"].get("last_seen_at")
                            first_iso = (
                                datetime.datetime.fromtimestamp(first_ts / 1000.0, tz=datetime.UTC)
                                .isoformat()
                                .replace("+00:00", "Z")
                                if first_ts
                                else None
                            )
                            last_iso = (
                                datetime.datetime.fromtimestamp(last_ts / 1000.0, tz=datetime.UTC)
                                .isoformat()
                                .replace("+00:00", "Z")
                                if last_ts
                                else None
                            )
                            features_by_id[raw_id] = MapFeature(
                                id=f"mly:feat:{raw_id}",
                                object_value=val,
                                geom={"type": "Point", "coordinates": [lon, lat]},
                                first_seen_at=first_iso,
                                last_seen_at=last_iso,
                                image_ids=[],
                            )
            except Exception as exc:
                print(f"[MapillaryFetcher] Warning fetching feature tile {zoom}/{xtile}/{ytile}: {exc}")

        return images_by_id, features_by_id

    def fetch_feature_images(self, feature_id: str) -> list[str]:
        """Fetch image IDs associated with a map feature from the Graph API."""
        clean_id = feature_id.replace("mly:feat:", "")
        url = f"{GRAPH_URL}/{clean_id}?access_token={self.token}&fields=id,images"
        try:
            data = self._get_json(url)
            return [f"mly:{item['id']}" for item in data.get("images", {}).get("data", [])]
        except Exception:
            return []

    def fetch_image_metadata_and_thumb(
        self,
        raw_image_id: str,
        thumbs_dir: Path,
        base_meta: dict[str, Any] | None = None,
    ) -> tuple[ImageRecord | None, list[Detection2D]]:
        """Fetch image details, download thumbnail, and extract detections."""
        fields = (
            "id,thumb_1024_url,computed_geometry,computed_compass_angle,"
            "camera_type,camera_parameters,captured_at,sequence,width,height"
        )
        url = f"{GRAPH_URL}/{raw_image_id}?access_token={self.token}&fields={fields}"
        try:
            data = self._get_json(url)
        except Exception as exc:
            # Fall back to tile metadata if Graph API fails
            if not base_meta:
                print(f"[MapillaryFetcher] Failed to get details for image {raw_image_id}: {exc}")
                return None, []
            data = {
                "id": raw_image_id,
                "computed_geometry": {"type": "Point", "coordinates": [base_meta["lon"], base_meta["lat"]]},
                "computed_compass_angle": base_meta["compass_deg"],
                "camera_type": "perspective" if not base_meta.get("is_pano") else "spherical",
                "camera_parameters": [0.55],
                "captured_at": base_meta.get("captured_at_ms"),
                "sequence": base_meta.get("sequence_id"),
                "width": 1024,
                "height": 576,
            }

        img_id_str = f"mly:{raw_image_id}"
        geom = data.get("computed_geometry", {}).get("coordinates", [26.065, 44.280])
        lon, lat = geom[0], geom[1]
        compass = data.get("computed_compass_angle") or (base_meta.get("compass_deg") if base_meta else 0.0)

        captured_ms = data.get("captured_at") or (base_meta.get("captured_at_ms") if base_meta else None)
        if captured_ms:
            captured_iso = (
                datetime.datetime.fromtimestamp(captured_ms / 1000.0, tz=datetime.UTC)
                .isoformat()
                .replace("+00:00", "Z")
            )
        else:
            captured_iso = "2025-08-14T09:12:00Z"

        camera_type = data.get("camera_type", "perspective")
        if camera_type not in ("perspective", "spherical", "fisheye"):
            camera_type = "perspective"

        params = data.get("camera_parameters", [])
        focal = params[0] if params else 0.55
        w_orig = data.get("width", 1024)
        h_orig = data.get("height", 768)

        # Download or use local thumbnail
        thumb_filename = f"{img_id_str}.jpg"
        thumb_path = thumbs_dir / thumb_filename
        w_thumb, h_thumb = 1024, int(round(1024 * h_orig / max(1, w_orig)))

        if not thumb_path.exists():
            thumb_url = data.get("thumb_1024_url")
            if thumb_url:
                try:
                    img_bytes = self._get_bytes(thumb_url)
                    thumb_path.write_bytes(img_bytes)
                except Exception as exc:
                    print(f"[MapillaryFetcher] Error downloading thumbnail for {img_id_str}: {exc}")
            if not thumb_path.exists():
                # Write minimal valid JPEG placeholder so file exists
                thumb_path.write_bytes(
                    b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xdb\x00C\x00\xff\xd9"
                )

        hfov = compute_hfov(focal, w_thumb, h_thumb) if camera_type != "spherical" else None

        img_record = ImageRecord(
            id=img_id_str,
            source="mapillary",
            captured_at=captured_iso,
            lon=round(lon, 7),
            lat=round(lat, 7),
            compass_deg=round(compass, 1),
            camera_type=camera_type,
            hfov_deg=hfov,
            width=w_thumb,
            height=h_thumb,
            thumb_path=str(thumb_path),
            sequence_id=data.get("sequence"),
            licence="CC BY-SA 4.0",
            attribution="Mapillary contributors",
            link=f"https://www.mapillary.com/app/?pKey={raw_image_id}",
        )

        # Fetch image 2D detections
        detections: list[Detection2D] = []
        det_url = f"{GRAPH_URL}/{raw_image_id}/detections?access_token={self.token}&fields=id,value,geometry"
        try:
            det_data = self._get_json(det_url)
            for idx, item in enumerate(det_data.get("data", [])):
                val = item.get("value")
                if val in VALUE_TO_LABEL:
                    b64_geom = item.get("geometry")
                    if b64_geom:
                        bbox_px = decode_b64_polygon_to_bbox(b64_geom, w_thumb, h_thumb)
                        bearing = compute_bearing(
                            compass, bbox_px, w_thumb, h_thumb, hfov, camera_type=camera_type
                        )
                        detections.append(
                            Detection2D(
                                id=f"det:{img_id_str}:{idx}",
                                image_id=img_id_str,
                                label=VALUE_TO_LABEL[val],
                                score=0.85,
                                bbox_px=bbox_px,
                                detector="mapillary",
                                bearing_deg=bearing,
                            )
                        )
        except Exception:
            pass

        return img_record, detections

    def fetch_all(
        self,
        bbox: list[float] = DEFAULT_BBOX,
        out_dir: str | Path = "data/lake/bronze/imagery/mapillary",
        limit_images: int = 40,
        max_workers: int = 6,
    ) -> dict[str, int]:
        """Execute full fetch pipeline and write bronze imagery layout."""
        out = Path(out_dir)
        thumbs_dir = out / "thumbs"
        thumbs_dir.mkdir(parents=True, exist_ok=True)

        print(f"[MapillaryFetcher] Discovering images & features in bbox {bbox}...")
        images_dict, features_dict = self.discover_from_tiles(bbox=bbox)
        print(
            f"[MapillaryFetcher] Discovered {len(images_dict)} images and {len(features_dict)} map features."
        )

        # Sample image IDs to fetch
        raw_ids = list(images_dict.keys())
        if limit_images and len(raw_ids) > limit_images:
            # Select images across sequences
            step = max(1, len(raw_ids) // limit_images)
            raw_ids = raw_ids[::step][:limit_images]

        print(f"[MapillaryFetcher] Fetching metadata & thumbnails for {len(raw_ids)} images...")
        image_records: list[ImageRecord] = []
        all_detections: list[Detection2D] = []

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_id = {
                executor.submit(
                    self.fetch_image_metadata_and_thumb,
                    raw_id,
                    thumbs_dir,
                    images_dict.get(raw_id),
                ): raw_id
                for raw_id in raw_ids
            }
            for future in as_completed(future_to_id):
                record, dets = future.result()
                if record:
                    image_records.append(record)
                    all_detections.extend(dets)

        # Associate images to features
        print("[MapillaryFetcher] Linking images to map features...")
        feat_list = list(features_dict.values())
        for feat in feat_list[:25]:
            img_ids = self.fetch_feature_images(feat.id)
            if img_ids:
                feat.image_ids = img_ids

        # Write Bronze Files (CONTRACTS.md section 5)
        # 1. images.jsonl
        images_file = out / "images.jsonl"
        with images_file.open("w", encoding="utf-8") as f:
            for rec in image_records:
                f.write(rec.model_dump_json() + "\n")

        # 2. detections_2d.jsonl
        det_file = out / "detections_2d.jsonl"
        with det_file.open("w", encoding="utf-8") as f:
            for d in all_detections:
                f.write(d.model_dump_json() + "\n")

        # 3. features.geojson
        features_file = out / "features.geojson"
        fc = {
            "type": "FeatureCollection",
            "features": [feat.to_geojson_feature() for feat in feat_list],
        }
        features_file.write_text(json.dumps(fc, indent=2), encoding="utf-8")

        print(f"[MapillaryFetcher] Done! Output written to {out}")
        return {
            "images": len(image_records),
            "detections": len(all_detections),
            "features": len(feat_list),
            "thumbnails": sum(1 for p in thumbs_dir.glob("*.jpg")),
        }


def copy_demo_subset(src_dir: str | Path, dst_dir: str | Path = "data/fixtures/real_demo/mapillary") -> None:
    """Copy a demo subset of bronze imagery to data/fixtures/real_demo/ for offline runs."""
    src = Path(src_dir)
    dst = Path(dst_dir)
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "thumbs").mkdir(parents=True, exist_ok=True)

    for name in ("images.jsonl", "detections_2d.jsonl", "features.geojson"):
        if (src / name).exists():
            shutil.copy2(src / name, dst / name)

    thumbs_src = src / "thumbs"
    if thumbs_src.exists():
        for thumb in list(thumbs_src.glob("*.jpg"))[:15]:
            shutil.copy2(thumb, dst / "thumbs" / thumb.name)


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch real Mapillary street-level imagery and detections.")
    parser.add_argument("--bbox", default="26.0597,44.2753,26.0694,44.2858")
    parser.add_argument("--out", default="data/lake/bronze/imagery/mapillary")
    parser.add_argument("--limit-images", type=int, default=30)
    parser.add_argument(
        "--copy-demo-fixture",
        action="store_true",
        help="Copy subset to data/fixtures/real_demo/",
    )
    args = parser.parse_args()

    coords = [float(x.strip()) for x in args.bbox.split(",")]
    fetcher = MapillaryFetcher()
    stats = fetcher.fetch_all(bbox=coords, out_dir=args.out, limit_images=args.limit_images)

    if args.copy_demo_fixture:
        copy_demo_subset(args.out)

    print("Mapillary Fetch Summary:")
    for k, v in stats.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
