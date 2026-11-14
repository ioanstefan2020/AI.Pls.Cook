"""External sources: OpenStreetMap and Mapillary adapters (T-45, R-041)."""

from gridtrust.sources.external.mapillary import MAPILLARY_LICENCE, MapillaryAdapter
from gridtrust.sources.external.osm import OSM_LICENCE, OSMAdapter

__all__ = ["OSMAdapter", "MapillaryAdapter", "OSM_LICENCE", "MAPILLARY_LICENCE"]
