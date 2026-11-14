"""Discrepancy detection and lanes (R-013). MASTER-PLAN section 8 + 8.1 (8.1 wins).

Kinds:
- missing_in_gis: active `exists` observations with method "none"; observations of a compatible kind
  within max(min_move_m, sigma_factor * sigma) of each other form one discrepancy.
  Confidence = 1 - fuse(prior_missing_in_gis, [-w ...]).
- ghost_in_gis: an asset with at least one active matched `absent` observation.
- moved: the consensus position observation (active, largest weight w_e) contradicts the GIS position,
  i.e. distance_3844 > max(min_move_m, sigma_factor * sigma_eff). Smaller moves are never discrepancies.
- attribute_mismatch: per (asset, attribute) with at least one active contradicting observation.
- connectivity_mismatch: per asset with at least one active contradicting `{"parent": id}` observation.
- stale: gis_last_update older than stale_days and coverage 0 (no active lineage matched to the asset
  within coverage_window_days). Confidence = 1 - p0, lane field, no supporting observation needed.

Confidence (other kinds) = 1 - fuse(p0, signed weights) = P(GIS claim wrong), p0 = gis_prior of the asset,
signed weights = y * w_e of the active observations on that claim, max |w| per lineage.
Lanes: stale -> field; field if confidence < field_max_conf or strong disagreement (two opposite y both
w >= strong_weight); batch if confidence >= batch_min_conf, >= batch_min_lineages distinct supporting
lineages and not (MV/HV connectivity or a switch); else desk.
impact_clients: exact count of clients whose upstream path (to the PT) contains the asset.
Ambiguous matches produce no discrepancy (their candidates stay on the Match for review).
Ids: "D-%04d" in the order (kind, asset id, first supporting obs id).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from gridtrust.contracts.evidence import Discrepancy, Observation, Source, TrustConfig
from gridtrust.engine.match import Match, geom_distance_m, move_threshold_m, obs_key, sigma_eff, to_3844
from gridtrust.engine.trust import evidence_weight, gis_prior
from gridtrust.engine.trust import fuse as _default_fuse

FuseFn = Callable[[float, list[float]], float]


def _ts(s: str) -> datetime:
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=UTC)


class _Ev:
    """One active observation with its match and weight."""

    __slots__ = ("obs", "m", "w", "lineage")

    def __init__(self, obs: Observation, m: Match, w: float) -> None:
        self.obs, self.m, self.w = obs, m, w
        self.lineage = obs.lineage_id or m.obs_id


def _dedupe_signed(evs: list[_Ev]) -> list[float]:
    """Signed weights y*w, keeping only the max |w| per lineage."""
    best: dict[str, _Ev] = {}
    for e in evs:
        if e.m.y == 0:
            continue
        cur = best.get(e.lineage)
        if cur is None or e.w > cur.w:
            best[e.lineage] = e
    return [e.m.y * e.w for e in best.values()]


def _strong_disagreement(evs: list[_Ev], cfg: TrustConfig) -> bool:
    pos = any(e.m.y > 0 and e.w >= cfg.strong_weight for e in evs)
    neg = any(e.m.y < 0 and e.w >= cfg.strong_weight for e in evs)
    return pos and neg


def _lane(conf: float, supporting: list[_Ev], evs: list[_Ev], no_batch: bool, cfg: TrustConfig) -> str:
    # High-uncertainty imagery detections (sigma > 5m, e.g. single-view) require field check (T-83)
    if any((e.obs.position_sigma_m or 0.0) > 5.0 for e in supporting):
        return "field"
    if conf < cfg.field_max_conf or _strong_disagreement(evs, cfg):
        return "field"
    lineages = {e.lineage for e in supporting}
    if conf >= cfg.batch_min_conf and len(lineages) >= cfg.batch_min_lineages and not no_batch:
        return "batch"
    return "desk"


def _ids(evs: list[_Ev]) -> list[str]:
    return sorted(e.m.obs_id for e in evs)


def _feature(geom: dict[str, Any] | None, diff: dict[str, Any]) -> dict[str, Any]:
    return {"type": "Feature", "geometry": geom, "properties": {"diff": diff}}


def _impact(network) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for c in network.clients():
        if c.node_id:
            for a in set(network.upstream_path(c.node_id)):
                counts[a] += 1
    return counts


def detect(
    network,
    observations: list[Observation],
    matches: list[Match],
    sources: dict[str, Source],
    cfg: TrustConfig,
    now: datetime,
    fuse: FuseFn | None = None,
) -> list[Discrepancy]:
    fuse_fn = fuse or _default_fuse
    by_id = {obs_key(o, i): o for i, o in enumerate(observations)}
    impact = _impact(network)

    evs: list[_Ev] = []
    for m in matches:
        o = by_id.get(m.obs_id)
        src = sources.get(o.source_id) if o else None
        if o is None or src is None or o.status != "active":
            continue
        evs.append(_Ev(o, m, evidence_weight(o, src, now, cfg)))

    per_asset: dict[str, list[_Ev]] = defaultdict(list)
    for e in evs:
        if e.m.asset_id is not None:
            per_asset[e.m.asset_id].append(e)

    out: list[tuple[tuple[str, str, str], dict[str, Any]]] = []

    def add(kind: str, asset_id: str | None, conf: float, lane: str, supporting, contradicting, change):
        sup, con = _ids(supporting), _ids(contradicting)
        asset = network.get(asset_id) if asset_id else None
        zone_id = network.zone_of(asset_id) if asset_id else change.pop("_zone", None)
        if zone_id is None and not any(network.zone_of(n.id) for n in network.nodes()):
            zone_id = _area_zone_id()
        row = {
            "kind": kind,
            "asset_id": asset_id,
            "zone_id": zone_id,
            "proposed_change": change.get("feature") if change else None,
            "supporting": sup,
            "contradicting": con,
            "confidence": round(min(1.0, max(0.0, conf)), 6),
            "lane": lane,
            "impact_clients": impact.get(asset_id, 0) if asset is not None else 0,
        }
        out.append(((kind, asset_id or "", sup[0] if sup else ""), row))

    def p0_of(asset_id: str) -> float:
        return gis_prior(network.get(asset_id).gis_last_update, now, cfg)[0]

    def claim_disc(kind: str, asset_id: str, group: list[_Ev], change: dict[str, Any], no_batch=False):
        supporting = [e for e in group if e.m.y < 0]
        if not supporting:
            return
        contradicting = [e for e in group if e.m.y > 0]
        conf = 1 - fuse_fn(p0_of(asset_id), _dedupe_signed(group))
        add(
            kind,
            asset_id,
            conf,
            _lane(conf, supporting, group, no_batch, cfg),
            supporting,
            contradicting,
            change,
        )

    for asset_id in sorted(per_asset):
        group = per_asset[asset_id]
        asset = network.get(asset_id)
        if asset is None:
            continue
        geom = asset.geom

        # ghost_in_gis: exists claim, absent observations contradict it
        ex = [e for e in group if e.m.claim in ("exists", "absent")]
        if any(e.m.claim == "absent" and e.m.y < 0 for e in ex):
            claim_disc("ghost_in_gis", asset_id, ex, {"feature": _feature(geom, {"remove": True})})

        # moved: decided by the consensus observation
        pos = [e for e in group if e.m.claim == "position" and e.m.y != 0 and e.obs.geom]
        if pos:
            consensus = max(pos, key=lambda e: (e.w, e.m.obs_id))
            if consensus.m.y < 0:
                sig = sigma_eff(consensus.obs, sources)
                dist = consensus.m.distance_m
                if sig is not None and dist is not None and dist > move_threshold_m(sig, cfg):
                    is_line = consensus.obs.geom.get("type") == "LineString"
                    diff = {"geom": "rerouted" if is_line else "moved", "max_offset_m": round(dist, 1)}
                    claim_disc("moved", asset_id, pos, {"feature": _feature(consensus.obs.geom, diff)})

        # attribute_mismatch per attribute name
        attrs: dict[str, list[_Ev]] = defaultdict(list)
        for e in group:
            if e.m.claim == "attribute" and e.obs.value.get("attribute"):
                attrs[e.obs.value["attribute"]].append(e)
        for name in sorted(attrs):
            g = attrs[name]
            neg = [e for e in g if e.m.y < 0]
            if not neg:
                continue
            top = max(neg, key=lambda e: (e.w, e.m.obs_id))
            gis_val = (
                asset.attrs.get(name)
                if name in asset.attrs
                else (
                    asset.attrs.get("raw", {}).get(name) if isinstance(asset.attrs.get("raw"), dict) else None
                )
            )
            diff = {"attribute": name, "gis": gis_val, "proposed": top.obs.value.get("value")}
            claim_disc("attribute_mismatch", asset_id, g, {"feature": _feature(geom, diff)})

        # connectivity_mismatch
        conn = [e for e in group if e.m.claim == "connectivity"]
        neg = [e for e in conn if e.m.y < 0]
        if neg:
            top = max(neg, key=lambda e: (e.w, e.m.obs_id))
            path = network.upstream_path(asset_id)
            diff = {"parent": top.obs.value.get("parent"), "gis_parent": path[-1] if path else None}
            no_batch = asset.voltage in ("MV", "HV") or asset.kind == "switch"
            claim_disc("connectivity_mismatch", asset_id, conn, {"feature": _feature(geom, diff)}, no_batch)

    # missing_in_gis: cluster unmatched exists observations
    missing = sorted(
        (e for e in evs if e.m.claim == "exists" and e.m.method == "none" and e.obs.geom),
        key=lambda e: e.m.obs_id,
    )
    clusters: list[list[_Ev]] = []
    for e in missing:
        g = to_3844(e.obs.geom)
        kind = e.obs.value.get("kind")
        for cl in clusters:
            head = cl[0]
            sig = max(sigma_eff(head.obs, sources) or 0.0, sigma_eff(e.obs, sources) or 0.0)
            same_kind = head.obs.value.get("kind") == kind
            if same_kind and geom_distance_m(to_3844(head.obs.geom), g) <= move_threshold_m(sig, cfg):
                cl.append(e)
                break
        else:
            clusters.append([e])
    nodes = network.nodes()
    for cl in clusters:
        consensus = max(cl, key=lambda e: (e.w, e.m.obs_id))
        conf = 1 - fuse_fn(cfg.prior_missing_in_gis, [-w for w in _dedupe_weights(cl)])
        g = to_3844(consensus.obs.geom)
        nearest = min(nodes, key=lambda n: geom_distance_m(g, to_3844(n.geom)), default=None)
        zone = network.zone_of(nearest.id) if nearest else None
        diff = {"add": consensus.obs.value.get("kind") or "asset"}
        change = {"feature": _feature(consensus.obs.geom, diff), "_zone": zone}
        add("missing_in_gis", None, conf, _lane(conf, cl, cl, False, cfg), cl, [], change)

    # stale: old GIS record and no counting observation in the coverage window
    covered_assets: set[str] = set()
    for m in matches:
        o = by_id.get(m.obs_id)
        if m.asset_id and o and o.status in ("active", "accepted"):
            if 0 <= (now - _ts(o.observed_at)).total_seconds() / 86400 <= cfg.coverage_window_days:
                covered_assets.add(m.asset_id)
    for asset in sorted([*network.nodes(), *network.edges()], key=lambda a: a.id):
        if not asset.gis_last_update:
            continue
        age_days = (now - _ts(asset.gis_last_update)).total_seconds() / 86400
        if age_days <= cfg.stale_days:
            continue
        if asset.id in covered_assets:
            continue
        add("stale", asset.id, 1 - p0_of(asset.id), "field", [], [], {})

    out.sort(key=lambda t: t[0])
    return [Discrepancy(id=f"D-{i:04d}", **row) for i, (_, row) in enumerate(out, start=1)]


def _dedupe_weights(evs: list[_Ev]) -> list[float]:
    best: dict[str, float] = {}
    for e in evs:
        best[e.lineage] = max(best.get(e.lineage, 0.0), e.w)
    return list(best.values())


def _area_zone_id() -> str:
    """One zone for a network without transformer zones (e.g. a point-only legacy file): the demo area."""
    from gridtrust.api.config import area

    return "Z-" + str(area()["name"]).replace(" ", "-")
