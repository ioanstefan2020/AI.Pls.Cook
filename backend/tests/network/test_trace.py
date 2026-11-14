"""R-033 trace: client -> its PT with path, length, path trust; low trust -> top-3 candidates."""

from pathlib import Path

from gridtrust.contracts.evidence import AssetTrust, FakeTrustProvider
from gridtrust.contracts.network import load_network
from gridtrust.network.trace import trace

MINI = str(Path(__file__).resolve().parents[3] / "data" / "fixtures" / "mini")


class LowOn:
    """Trust 30 for one asset, 90 elsewhere."""

    def __init__(self, low: str):
        self.low = low

    def trust_for(self, ids):
        return {
            a: AssetTrust(
                asset_id=a, score=30.0 if a == self.low else 90.0, band="red" if a == self.low else "green"
            )
            for a in ids
        }

    def zone_trust(self, zone_ids=None):
        return {}


def test_r033_trace_path_length_and_trust():
    r = trace(load_network(MINI), FakeTrustProvider(), "N-SP-0123")
    assert r["path"] == ["N-SP-0123", "E-0901", "N-CD-0031", "E-0451", "N-PT-0012"]
    assert r["pt_id"] == "N-PT-0012" and r["path_trust"] == 70.0 and r["candidates"] == []
    assert 50 < r["length_m"] < 150
    assert r["geom"]["type"] == "LineString" and r["geom"]["coordinates"][0] == [26.10275, 44.4311]
    assert r["nav_url"].startswith("https://www.google.com/maps/dir/?api=1&destination=44.4305")


def test_r033_low_path_trust_gives_candidates_with_reasons():
    r = trace(load_network(MINI), LowOn("E-0451"), "N-SP-0123")
    assert r["path_trust"] == 30.0
    assert [c["rank"] for c in r["candidates"]] == [1, 2]  # only 2 other PTs exist in the fixture town
    assert all(
        c["pt_id"] != "N-PT-0012" and c["reasons"] and "destination=" in c["nav_url"] for c in r["candidates"]
    )


def test_r033_unknown_asset_is_none():
    assert trace(load_network(MINI), FakeTrustProvider(), "NOPE") is None
