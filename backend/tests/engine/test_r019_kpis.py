from datetime import UTC, datetime
from pathlib import Path

from gridtrust.contracts.evidence import AssetTrust, FakeTrustProvider
from gridtrust.contracts.network import load_network
from gridtrust.db import connect
from gridtrust.engine.kpis import changes, kpis, snapshot

NOW = datetime(2026, 11, 14, tzinfo=UTC)
NET = load_network(str(Path(__file__).resolve().parents[3] / "data/fixtures/mini"))


class Verified(FakeTrustProvider):
    def trust_for(self, asset_ids):
        out = super().trust_for(asset_ids)
        for i, a in enumerate(asset_ids):
            if i < 2:
                out[a] = AssetTrust(
                    asset_id=a, score=70, band="amber", last_verified="2026-06-01T00:00:00+00:00"
                )
            elif i == 2:
                out[a] = AssetTrust(
                    asset_id=a, score=70, band="amber", last_verified="2024-01-01T00:00:00+00:00"
                )
        return out


def _disc(conn, i, kind, status):
    conn.execute(
        "insert into gold.discrepancies (id, kind, confidence, lane, status) values (%s,%s,0.7,'desk',%s)",
        (f"D-{i}", kind, status),
    )


def test_R019_kpis(testdb):
    with connect(testdb) as conn:
        for i, (k, s) in enumerate(
            [
                ("moved", "open"),
                ("moved", "field_check"),
                ("missing_in_gis", "auto_candidate"),
                ("moved", "approved"),
                ("stale", "open"),
                ("stale", "open"),
            ]
        ):
            _disc(conn, i, k, s)
    k = kpis(NET, Verified(), NOW, testdb)
    n = len(NET.nodes()) + len(NET.edges())
    zones = {a.zone_id for a in [*NET.nodes(), *NET.edges()] if a.zone_id}
    assert k["n_assets"] == n and k["n_zones"] == len(zones)
    assert k["zones_by_band"] == {"green": 0, "amber": len(zones), "red": 0, "grey": 0}
    assert k["open_discrepancies"] == 3
    assert k["by_kind"] == {"moved": 2, "missing_in_gis": 1, "stale": 2}
    assert abs(k["pct_verified_365d"] - 2 / n) < 1e-3
    assert set(k) == {
        "n_assets",
        "n_zones",
        "zones_by_band",
        "open_discrepancies",
        "by_kind",
        "pct_verified_365d",
    }


def test_R019_changes_and_snapshot(testdb):
    with connect(testdb) as conn:
        conn.execute(
            "insert into gold.events (ts,type,text,assets_changed) values ('2026-11-01','decision','old',1)"
        )
        conn.execute(
            "insert into gold.events (ts,type,text,assets_changed) values ('2026-11-02','rescore','new',5)"
        )
    snapshot(NET, FakeTrustProvider(), testdb)
    snapshot(NET, FakeTrustProvider(), testdb)
    c = changes(1, testdb)
    assert [e["text"] for e in c["feed"]] == ["new"]
    assert c["feed"][0]["assets_changed"] == 5 and c["feed"][0]["type"] == "rescore"
    c = changes(database=testdb)
    assert [e["text"] for e in c["feed"]] == ["new", "old"]
    assert len(c["snapshots"]) == 2
    assert c["snapshots"][0]["avg_trust"] == 70.0
    assert c["snapshots"][0]["ts"] <= c["snapshots"][1]["ts"]
    assert sum(c["snapshots"][0]["zones_by_band"].values()) > 0
