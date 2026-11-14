"""Observation -> GIS asset matching (R-012). MASTER-PLAN section 8 + 8.1 (8.1 wins).

Order per observation:
1. by ID: `target_asset_id` is a node or edge id, or a client code / POD (mapped to the client's node).
2. spatial: nearest asset of a compatible kind within SEARCH_SIGMAS * sigma_eff (EPSG:3844), where
   sigma_eff = obs.position_sigma_m, else the source's position_sigma_m (None: no spatial match).
   Two or more candidates whose distances are within AMBIGUITY_RATIO of the nearest one -> "ambiguous"
   (asset_id None, candidates filled; never merged automatically).
3. topological: an ambiguous spatial match is resolved when the observation carries a `{"parent": id}`
   hint (non-connectivity claims only, so a connectivity claim never confirms itself) and exactly one
   candidate has that parent in its upstream path or as a graph neighbour.
Nothing found -> "none" (an `exists` claim then is a missing_in_gis candidate).

y per claim (+1 supports the GIS claim, -1 contradicts it, 0 not decidable):
- exists: matched -> +1; unmatched (method none) -> -1 (contradicts "the GIS is complete here").
- absent: matched -> -1 (contradicts the asset's exists claim).
- position: moved iff distance_3844 > max(cfg.min_move_m, cfg.sigma_factor * sigma_eff) -> -1, else +1.
  Point vs point: euclidean distance. Line vs line: Hausdorff distance (= max offset either way).
  Mixed point/line: shortest distance.
- attribute: `{"attribute": name, "value": v}` vs node/edge attrs, then the TechSpec row of the edge's
  spec_code -> +1 equal, -1 different, 0 attribute unknown.
- connectivity: `{"parent": id}` vs the asset's upstream path to its PT (or a graph neighbour) -> +1 / -1.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from pyproj import Transformer
from shapely.geometry import shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform
from shapely.strtree import STRtree

from gridtrust.contracts.evidence import Observation, Source, TrustConfig

# Matching geometry parameters given by the T-21 task spec (not trust weights; config/trust.yaml has no keys).
SEARCH_SIGMAS = 3.0  # spatial search radius = SEARCH_SIGMAS * sigma_eff
AMBIGUITY_RATIO = 1.2  # a second candidate within 20 % of the nearest distance -> ambiguous

# Kinds an observation's value {"kind": ...} may match besides itself.
_KIND_COMPAT: dict[str, frozenset[str]] = {
    "pole": frozenset({"pole", "pole_transformer"}),
    "pole_transformer": frozenset({"pole", "pole_transformer"}),
    "transformer_post": frozenset({"transformer_post", "pole_transformer"}),
}

_TO_3844 = Transformer.from_crs(4326, 3844, always_xy=True)


@dataclass(frozen=True)
class Match:
    obs_id: str
    asset_id: str | None  # None = no GIS asset matches (candidate missing_in_gis)
    claim: str  # the observation's claim
    y: int  # +1 supports the GIS claim, -1 contradicts it, 0 = not decidable
    method: str  # "id" | "spatial" | "topological" | "ambiguous" | "none"
    distance_m: float | None  # observation geometry to the matched asset, EPSG:3844
    candidates: tuple[str, ...] = ()  # other asset ids when ambiguous


def to_3844(geom: dict[str, Any] | None) -> BaseGeometry | None:
    if not geom:
        return None
    return transform(_TO_3844.transform, shape(geom))


def geom_distance_m(a: BaseGeometry, b: BaseGeometry) -> float:
    """Point-point euclidean, line-line Hausdorff (max offset), otherwise shortest distance."""
    if a.geom_type == "LineString" and b.geom_type == "LineString":
        return float(a.hausdorff_distance(b))
    return float(a.distance(b))


def obs_key(obs: Observation, index: int) -> str:
    return obs.id or f"OBS-IDX-{index}"


def sigma_eff(obs: Observation, sources: dict[str, Source]) -> float | None:
    if obs.position_sigma_m is not None:
        return obs.position_sigma_m
    src = sources.get(obs.source_id)
    return src.position_sigma_m if src else None


def move_threshold_m(sigma: float, cfg: TrustConfig) -> float:
    return max(cfg.min_move_m, cfg.sigma_factor * sigma)


class _Index:
    """Per-network lookup: assets by id, client code/POD -> node, 3844 geometries and an STRtree."""

    def __init__(self, network) -> None:
        self.network = network
        self.assets: dict[str, Any] = {}
        for n in network.nodes():
            self.assets[n.id] = n
        for e in network.edges():
            self.assets[e.id] = e
        self.client_node: dict[str, str] = {}
        for c in network.clients():
            if c.node_id:
                self.client_node[c.code] = c.node_id
                if c.pod:
                    self.client_node[c.pod] = c.node_id
        self.ids = sorted(self.assets)
        self.geoms = [to_3844(self.assets[i].geom) for i in self.ids]
        self.tree = STRtree(self.geoms)
        self.geom_of = dict(zip(self.ids, self.geoms, strict=True))
        self.graph = network.graph()
        self.specs = network.techspecs()

    def resolve_id(self, target: str | None) -> str | None:
        if not target:
            return None
        if target in self.assets:
            return target
        node = self.client_node.get(target)
        return node if node in self.assets else None

    def compatible(self, asset_id: str, obs: Observation, geom: BaseGeometry) -> bool:
        a = self.assets[asset_id]
        kind = obs.value.get("kind")
        if kind:
            return a.kind in _KIND_COMPAT.get(kind, frozenset({kind}))
        is_edge = hasattr(a, "from_node")
        return is_edge if geom.geom_type == "LineString" else not is_edge

    def has_parent(self, asset_id: str, parent: str) -> bool:
        if parent == asset_id:
            return False
        if parent in self.network.upstream_path(asset_id):
            return True
        a = self.assets[asset_id]
        if hasattr(a, "from_node"):
            return parent in (a.from_node, a.to_node)
        return asset_id in self.graph and parent in self.graph and self.graph.has_edge(asset_id, parent)


def _values_equal(gis: Any, obs_value: Any) -> bool:
    if isinstance(gis, bool) or isinstance(obs_value, bool):
        return str(gis).lower() == str(obs_value).lower()
    try:
        return math.isclose(float(gis), float(obs_value), rel_tol=1e-6, abs_tol=1e-9)
    except (TypeError, ValueError):
        return str(gis).strip().lower() == str(obs_value).strip().lower()


def _gis_attribute(idx: _Index, asset_id: str, name: str) -> tuple[bool, Any]:
    a = idx.assets[asset_id]
    if name in a.attrs:
        return True, a.attrs[name]
    raw = a.attrs.get("raw")
    if isinstance(raw, dict) and name in raw:
        return True, raw[name]
    spec_code = getattr(a, "spec_code", None)
    spec = idx.specs.get(spec_code) if spec_code else None
    if spec is not None and name in type(spec).model_fields and name != "spec_code":
        v = getattr(spec, name)
        if v is not None:
            return True, v
    return False, None


def _y(
    idx: _Index,
    obs: Observation,
    asset_id: str | None,
    dist: float | None,
    sources: dict[str, Source],
    cfg: TrustConfig,
) -> int:
    claim = obs.claim
    if asset_id is None:
        return -1 if claim == "exists" else 0
    if claim == "exists":
        return 1
    if claim == "absent":
        return -1
    if claim == "position":
        sig = sigma_eff(obs, sources)
        if dist is None or sig is None:
            return 0
        return -1 if dist > move_threshold_m(sig, cfg) else 1
    if claim == "attribute":
        name = obs.value.get("attribute")
        if not name or "value" not in obs.value:
            return 0
        known, gis = _gis_attribute(idx, asset_id, name)
        if not known:
            return 0
        return 1 if _values_equal(gis, obs.value["value"]) else -1
    if claim == "connectivity":
        parent = obs.value.get("parent")
        if not parent:
            return 0
        return 1 if idx.has_parent(asset_id, parent) else -1
    return 0


def _match_one(
    idx: _Index, obs: Observation, oid: str, sources: dict[str, Source], cfg: TrustConfig
) -> Match:
    geom = to_3844(obs.geom)

    def dist_to(asset_id: str) -> float | None:
        g = idx.geom_of.get(asset_id)
        return None if geom is None or g is None else geom_distance_m(geom, g)

    def done(asset_id: str | None, method: str, dist: float | None, cands: tuple[str, ...] = ()) -> Match:
        y = 0 if method == "ambiguous" else _y(idx, obs, asset_id, dist, sources, cfg)
        d = None if dist is None else round(dist, 3)
        return Match(oid, asset_id, obs.claim, y, method, d, cands)

    # 1. by ID
    aid = idx.resolve_id(obs.target_asset_id)
    if aid is not None:
        return done(aid, "id", dist_to(aid))

    # 2. spatial
    sig = sigma_eff(obs, sources)
    if geom is None or sig is None:
        return done(None, "none", None)
    radius = SEARCH_SIGMAS * sig
    hits = idx.tree.query(geom, predicate="dwithin", distance=radius)
    cands = sorted(
        (geom_distance_m(geom, idx.geoms[i]), idx.ids[i])
        for i in hits
        if idx.compatible(idx.ids[i], obs, geom)
    )
    cands = [(d, a) for d, a in cands if d <= radius]
    if not cands:
        return done(None, "none", None)
    best_d, best = cands[0]
    close = [a for d, a in cands if d <= best_d * AMBIGUITY_RATIO]
    if len(close) == 1:
        return done(best, "spatial", best_d)

    # 3. topological disambiguation by a parent hint
    parent = obs.value.get("parent")
    if parent and obs.claim != "connectivity":
        fits = [a for a in close if idx.has_parent(a, parent)]
        if len(fits) == 1:
            return done(fits[0], "topological", dist_to(fits[0]))
    return done(None, "ambiguous", None, tuple(close))


def match_observations(network, observations, sources, cfg) -> list[Match]:
    """One Match per observation, in input order. Observation ids missing -> "OBS-IDX-<i>"."""
    idx = _Index(network)
    return [_match_one(idx, o, obs_key(o, i), sources, cfg) for i, o in enumerate(observations)]
