"""R-041 OSM power features and Mapillary utility-pole detections become observations with licence."""

from gridtrust.sources.external.mapillary import MAPILLARY_LICENCE, MapillaryAdapter
from gridtrust.sources.external.osm import OSM_LICENCE, OSMAdapter
from gridtrust.sources.models import Observation


def test_r041_osm_power_features_adapter():
    adapter = OSMAdapter()
    assert adapter.source.id == "osm"
    assert adapter.source.synthetic is False

    overpass_mock = {
        "elements": [
            {
                "type": "node",
                "id": 1234567,
                "lat": 44.4308,
                "lon": 26.1025,
                "tags": {"power": "pole", "material": "concrete", "check_date": "2026-06-01"},
            },
            {
                "type": "node",
                "id": 7654321,
                "lat": 44.4305,
                "lon": 26.1021,
                "tags": {"power": "transformer", "check_date": "2026-06-01"},
            },
        ]
    }

    obs_list = adapter.parse_overpass_json(overpass_mock)
    assert len(obs_list) == 2

    for obs in obs_list:
        assert isinstance(obs, Observation)
        assert obs.source_id == "osm"
        assert obs.claim == "exists"
        assert obs.geom is not None
        # Must note licence
        assert OSM_LICENCE in obs.raw_ref.snippet
        assert obs.value["licence"] == OSM_LICENCE


def test_r041_mapillary_detections_adapter():
    adapter = MapillaryAdapter()
    assert adapter.source.id == "mapillary"
    assert adapter.source.synthetic is False

    geojson_mock = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [26.1025, 44.4308]},
                "properties": {
                    "id": "det_987654321",
                    "value": "object--support--utility-pole",
                    "score": 0.91,
                    "first_seen_at": "2026-07-20T14:30:00Z",
                },
            }
        ],
    }

    obs_list = adapter.parse_detections_geojson(geojson_mock)
    assert len(obs_list) == 1

    obs = obs_list[0]
    assert isinstance(obs, Observation)
    assert obs.source_id == "mapillary"
    assert obs.extractor_confidence == 0.91
    # Must note licence
    assert MAPILLARY_LICENCE in obs.raw_ref.snippet
    assert obs.value["licence"] == MAPILLARY_LICENCE
