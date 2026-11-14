"""Mapillary imagery fetcher and bronze storage integration for GridTrust."""

from gridtrust.sources.imagery.fetcher import MapillaryFetcher
from gridtrust.sources.imagery.geometry import (
    compute_bearing,
    compute_hfov,
    decode_b64_polygon_to_bbox,
    lonlat_to_tile,
    tile_to_lonlat,
    tiles_for_bbox,
)
from gridtrust.sources.imagery.models import Detection2D, ImageRecord, MapFeature
from gridtrust.sources.imagery.photos import (
    extract_exif,
    handle_photo_upload,
    import_photo_folder,
)

__all__ = [
    "MapillaryFetcher",
    "compute_bearing",
    "compute_hfov",
    "decode_b64_polygon_to_bbox",
    "extract_exif",
    "handle_photo_upload",
    "import_photo_folder",
    "lonlat_to_tile",
    "tile_to_lonlat",
    "tiles_for_bbox",
    "Detection2D",
    "ImageRecord",
    "MapFeature",
]
