"""Models for bronze street-level imagery and detections (T-70, CONTRACTS.md section 5)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ImageRecord(BaseModel):
    """Metadata for one street-level image (Mapillary or team capture)."""

    id: str  # "mly:<id>" or "own:<sha1>"
    source: Literal["mapillary", "own_photo"] = "mapillary"
    captured_at: str  # ISO 8601 UTC
    lon: float
    lat: float
    compass_deg: float  # 0..360 clockwise from north
    camera_type: Literal["perspective", "spherical", "fisheye"] = "perspective"
    hfov_deg: float | None = None  # None for spherical (360)
    width: int = 1024
    height: int = 768
    thumb_path: str  # local path to cached thumbnail JPEG
    sequence_id: str | None = None
    licence: str = "CC BY-SA 4.0"
    attribution: str = "Mapillary contributors"
    link: str | None = None


class Detection2D(BaseModel):
    """2D bounding box detection on a street-level thumbnail."""

    id: str  # "det:mly:<img_id>:<idx>" or "det:own:<img_id>:<idx>"
    image_id: str  # matches ImageRecord.id
    label: Literal["utility_pole", "pole_transformer", "street_light", "distribution_box"]
    score: float = Field(ge=0.0, le=1.0)
    bbox_px: list[int]  # [x0, y0, x1, y1] in thumbnail pixels
    detector: str = "mapillary"
    bearing_deg: float  # 0..360 azimuth from camera to box center


class MapFeature(BaseModel):
    """Triangulated point feature from Mapillary map_feature vector layer."""

    id: str  # "mly:feat:<id>"
    object_value: str  # e.g. "object--support--utility-pole"
    geom: dict[str, Any]  # GeoJSON Point {"type": "Point", "coordinates": [lon, lat]}
    first_seen_at: str | None = None
    last_seen_at: str | None = None
    image_ids: list[str] = Field(default_factory=list)

    def to_geojson_feature(self) -> dict[str, Any]:
        return {
            "type": "Feature",
            "geometry": self.geom,
            "properties": {
                "id": self.id,
                "object_value": self.object_value,
                "first_seen_at": self.first_seen_at,
                "last_seen_at": self.last_seen_at,
                "image_ids": self.image_ids,
            },
        }
