"""Network (gold) contracts and the NetworkModel protocol. Shapes: docs/CONTRACTS.md section 1.

`load_network(path)` reads a folder in contract format (the fixture data/fixtures/mini/ or the
ingested sample in data/lake/gold/network/):
  nodes.geojson, edges.geojson, clients.geojson  (EPSG:4326 features, properties = contract fields)
  techspec.csv                                    (optional; columns = TechSpec fields)
Missing geom_m / length_m are computed in EPSG:3844 (Stereo 70).
"""

from __future__ import annotations

import csv
import json
from collections import deque
from pathlib import Path
from typing import Any, Literal, Protocol, runtime_checkable

import networkx as nx
from pydantic import BaseModel, Field
from pyproj import Transformer

NodeKind = Literal[
    "substation",
    "transformer_post",
    "pole_transformer",
    "pole",
    "distribution_box",
    "branch_box",
    "switch",
    "service_point",
]
EdgeKind = Literal["overhead_line", "underground_cable", "service_drop"]
Voltage = Literal["HV", "MV", "LV"]
ClientType = Literal["consumer", "prosumer", "producer"]

# Assets that feed a zone (a zone is the service area of one of these).
FEEDING_KINDS: frozenset[str] = frozenset({"transformer_post", "pole_transformer"})

_TO_3844 = Transformer.from_crs("EPSG:4326", "EPSG:3844", always_xy=True)


class Node(BaseModel):
    id: str
    kind: NodeKind
    voltage: Voltage | None = None
    geom: dict[str, Any]
    geom_m: list[float] | None = None
    code: str | None = None
    name: str | None = None
    attrs: dict[str, Any] = Field(default_factory=dict)
    zone_id: str | None = None
    gis_last_update: str | None = None
    source: str = "gis"


class Edge(BaseModel):
    id: str
    kind: EdgeKind
    voltage: Voltage | None = None
    from_node: str
    to_node: str
    geom: dict[str, Any]
    length_m: float | None = None
    attrs: dict[str, Any] = Field(default_factory=dict)
    spec_code: str | None = None
    zone_id: str | None = None
    gis_last_update: str | None = None


class Client(BaseModel):
    code: str
    pod: str | None = None
    node_id: str | None = None
    type: ClientType = "consumer"
    contracted_kw: float | None = None
    pv_kw: float | None = None
    address: str | None = None
    geom: dict[str, Any] | None = None


class TechSpec(BaseModel):
    spec_code: str
    material: str | None = None
    length_m: float | None = None
    section_mm2: float | None = None
    updated_at: str | None = None


class Zone(BaseModel):
    id: str
    name: str | None = None
    geom: dict[str, Any] | None = None
    n_assets: int = 0
    n_clients: int = 0
    trust: float | None = None
    coverage: int | None = None
    band: str | None = None
    weakest_asset_id: str | None = None


def zone_id_for(pt_node_id: str) -> str:
    return f"Z-{pt_node_id}"


@runtime_checkable
class NetworkModel(Protocol):
    def load(self, path: str) -> None: ...
    def nodes(self) -> list[Node]: ...
    def edges(self) -> list[Edge]: ...
    def clients(self) -> list[Client]: ...
    def techspecs(self) -> dict[str, TechSpec]: ...
    def graph(self) -> nx.Graph: ...
    def upstream_path(self, asset_id: str) -> list[str]: ...
    def zone_of(self, asset_id: str) -> str | None: ...
    def get(self, asset_id: str) -> Node | Edge | None: ...


def to_metric(lon: float, lat: float) -> list[float]:
    x, y = _TO_3844.transform(lon, lat)
    return [round(x, 3), round(y, 3)]


def _line_length_m(coords: list[list[float]]) -> float:
    pts = [_TO_3844.transform(c[0], c[1]) for c in coords]
    return round(
        sum(
            ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 for (x1, y1), (x2, y2) in zip(pts, pts[1:], strict=False)
        ),
        2,
    )


def _features(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8")).get("features", [])


def _num(v: str | None) -> float | None:
    if v is None or v.strip() == "":
        return None
    return float(v)


class GeoJSONNetworkModel:
    """NetworkModel over a folder in contract format. Used for the fixture and the ingested sample."""

    def __init__(self) -> None:
        self._nodes: dict[str, Node] = {}
        self._edges: dict[str, Edge] = {}
        self._clients: list[Client] = []
        self._specs: dict[str, TechSpec] = {}
        self._graph = nx.Graph()
        self._zone_of: dict[str, str] = {}
        self._path_to_pt: dict[str, list[str]] = {}

    # --- loading -------------------------------------------------------------------------
    def load(self, path: str) -> None:
        root = Path(path)
        for f in _features(root / "nodes.geojson"):
            props = dict(f.get("properties") or {})
            props["geom"] = f["geometry"]
            if props.get("geom_m") is None:
                lon, lat = f["geometry"]["coordinates"][:2]
                props["geom_m"] = to_metric(lon, lat)
            n = Node.model_validate(props)
            self._nodes[n.id] = n
        for f in _features(root / "edges.geojson"):
            props = dict(f.get("properties") or {})
            props["geom"] = f["geometry"]
            if props.get("length_m") is None:
                props["length_m"] = _line_length_m(f["geometry"]["coordinates"])
            e = Edge.model_validate(props)
            self._edges[e.id] = e
        for f in _features(root / "clients.geojson"):
            props = dict(f.get("properties") or {})
            props["geom"] = f.get("geometry")
            self._clients.append(Client.model_validate(props))
        spec_path = root / "techspec.csv"
        if spec_path.exists():
            with spec_path.open(encoding="utf-8") as fh:
                for row in csv.DictReader(fh):
                    ts = TechSpec(
                        spec_code=row["spec_code"],
                        material=row.get("material") or None,
                        length_m=_num(row.get("length_m")),
                        section_mm2=_num(row.get("section_mm2")),
                        updated_at=row.get("updated_at") or None,
                    )
                    self._specs[ts.spec_code] = ts
        self._build_graph()
        self._assign_zones()

    def _build_graph(self) -> None:
        g = nx.Graph()
        for n in self._nodes.values():
            g.add_node(n.id, kind=n.kind, voltage=n.voltage)
        for e in self._edges.values():
            if e.from_node in self._nodes and e.to_node in self._nodes:
                g.add_edge(e.from_node, e.to_node, id=e.id, kind=e.kind, length_m=e.length_m or 0.0)
        self._graph = g

    def _assign_zones(self) -> None:
        """Multi-source BFS over the LV side from every feeding PT; first PT to reach an asset owns it.

        MV edges and nodes are not walked through (a PT feeds downstream on LV only). Explicit zone_id
        values in the data win over the computed ones.
        """
        g = self._graph
        parent: dict[str, str | None] = {}
        owner: dict[str, str] = {}
        q: deque[str] = deque()
        for n in sorted(self._nodes.values(), key=lambda n: n.id):
            if n.kind in FEEDING_KINDS:
                parent[n.id] = None
                owner[n.id] = n.id
                q.append(n.id)
        while q:
            cur = q.popleft()
            for nb in sorted(g.neighbors(cur)):
                if nb in owner:
                    continue
                data = g.edges[cur, nb]
                nb_node = self._nodes[nb]
                if data.get("kind") != "service_drop" and self._edges[data["id"]].voltage in ("MV", "HV"):
                    continue
                if nb_node.voltage in ("MV", "HV") or nb_node.kind in FEEDING_KINDS | {"substation"}:
                    continue
                owner[nb] = owner[cur]
                parent[nb] = cur
                q.append(nb)
        for nid, pt in owner.items():
            self._zone_of[nid] = zone_id_for(pt)
            path: list[str] = [nid]
            cur = nid
            while parent[cur] is not None:
                p = parent[cur]
                path.append(g.edges[cur, p]["id"])
                path.append(p)
                cur = p
            self._path_to_pt[nid] = path
        for e in self._edges.values():
            z = self._zone_of.get(e.to_node) or self._zone_of.get(e.from_node)
            a, b = self._zone_of.get(e.from_node), self._zone_of.get(e.to_node)
            if a and b and a != b:
                z = None  # tie between two zones (or MV feeder): no single zone
            if z:
                self._zone_of[e.id] = z
        for n in self._nodes.values():
            if n.zone_id:
                self._zone_of[n.id] = n.zone_id
            elif n.id in self._zone_of:
                n.zone_id = self._zone_of[n.id]
        for e in self._edges.values():
            if e.zone_id:
                self._zone_of[e.id] = e.zone_id
            elif e.id in self._zone_of:
                e.zone_id = self._zone_of[e.id]

    # --- protocol --------------------------------------------------------------------------
    def nodes(self) -> list[Node]:
        return list(self._nodes.values())

    def edges(self) -> list[Edge]:
        return list(self._edges.values())

    def clients(self) -> list[Client]:
        return list(self._clients)

    def techspecs(self) -> dict[str, TechSpec]:
        return dict(self._specs)

    def graph(self) -> nx.Graph:
        return self._graph

    def upstream_path(self, asset_id: str) -> list[str]:
        if asset_id in self._path_to_pt:
            return list(self._path_to_pt[asset_id])
        e = self._edges.get(asset_id)
        if e is not None:
            # start from whichever endpoint is closer to the PT
            cands = [self._path_to_pt[n] for n in (e.from_node, e.to_node) if n in self._path_to_pt]
            if cands:
                best = min(cands, key=len)
                return [asset_id] + (best if best[0] != asset_id else best[1:])
        return []

    def zone_of(self, asset_id: str) -> str | None:
        return self._zone_of.get(asset_id)

    def get(self, asset_id: str) -> Node | Edge | None:
        return self._nodes.get(asset_id) or self._edges.get(asset_id)


def load_network(path: str) -> NetworkModel:
    m = GeoJSONNetworkModel()
    m.load(path)
    return m
