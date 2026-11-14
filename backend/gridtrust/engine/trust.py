"""Trust fusion, bands, coverage, explanations, propagation and zone aggregation (T-22, R-014, R-015).

Maths: docs/ref/MASTER-PLAN.md section 8 as amended by 8.1. Every number comes from config/trust.yaml
(TrustConfig) and config/sources.yaml (Source); nothing is hard-coded here. Everything is in memory.

    p0   = prior_base + prior_gain * exp(-age_days / prior_decay_days)   (no GIS date: prior_unknown_date)
    w_e  = clip(logit(r_s), weight_min, weight_max) * exp(-dt_days / H_s) * q_e,  r_s = alpha / (alpha + beta)
    T_c  = 100 * sigmoid(logit(p0) + sum(y_e * w_e))        y = +1 supports the GIS claim, -1 contradicts
    T    = sum(claim_weights[c] * T_c)                      claims without evidence use the prior

Choices where the spec leaves room (also listed in the T-22 report):
- Which observations count: status active or accepted, matched to an asset (Match.asset_id),
  from a known source. Refuted observations never count (fusion, coverage, explanation).
- Accepted observations count as y = +1 whatever the Match says (the working model adopted them).
- Claim "absent" is evidence on the claim "exists"; its sign comes from the Match.
- Lineage dedup: per (asset, claim) only the observation with the largest |w| of each lineage is fused
  (first one wins a tie). The others stay in the explanation with effect 0.
- Coverage (asset): distinct lineage ids of counting observations observed within coverage_window_days.
  A weight-0 observation (source at r <= 0.5) still counts for coverage: somebody looked.
- Red-by-claim rule counts contradictions even when their weight is zero.
- `verified` is keyed by (asset_id, claim) and re-bases only the affected claim:
  p0 = prior_base + (prior_verified - prior_base) * exp(-days_since_decision / prior_decay_days).
- last_verified: the `verified` timestamp when present, else the newest observed_at among the counting
  observations (matches the CONTRACTS.md example), else None.
- effect_points of an observation = asset score with all evidence minus the asset score without that
  observation (leave-one-out, so the lines do not have to sum to the total: log-odds are not additive in
  points). The GIS prior line carries 0.
- Band thresholds compare values rounded to 1 decimal; AssetTrust.score is rounded to 1 decimal.
- Client connectivity trust = min asset score over network.upstream_path(service point), see path_trust().
- Zone trust = criticality-weighted mean of asset scores over nodes and edges whose zone is that zone
  (edges: mv_edge for MV/HV, lv_edge otherwise). Zone coverage = distinct lineage ids over the zone's
  assets inside the window. Zone band: grey when coverage is 0, else green/amber/red by the thresholds.
  weakest_asset_id = lowest score, ties broken by asset id.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Protocol

from gridtrust.contracts.evidence import AssetTrust, ExplanationLine, Observation, Source, TrustConfig

COUNTING_STATUSES: frozenset[str] = frozenset({"active", "accepted"})

# Wording only (no maths): how a source kind and a claim read in an explanation line.
_KIND_NOUN = {
    "field_report": "Field crew report",
    "pif": "PIF",
    "work_order": "Work order",
    "meter_registry": "Smart-meter record",
    "imagery_check": "Imagery check",
    "outage_inference": "Outage inference",
    "atr": "ATR",
    "mapillary": "Mapillary detection",
    "osm": "OSM feature",
    "citizen_report": "Citizen report",
}
_CLAIM_PHRASE = {
    "exists": "that the asset exists",
    "connectivity": "the connectivity",
    "position": "the position",
    "attribute": "the attribute",
}


class MatchLike(Protocol):
    """The fields of engine.match.Match that trust needs (typed as a protocol: no import cycle)."""

    obs_id: str
    asset_id: str | None
    claim: str
    y: int


# ---------------------------------------------------------------- pure maths


def _logit(p: float) -> float:
    if p <= 0.0:
        return -math.inf
    if p >= 1.0:
        return math.inf
    return math.log(p / (1.0 - p))


def _sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    e = math.exp(x)
    return e / (1.0 + e)


def _parse_ts(value: str) -> datetime:
    """Naive timestamps are UTC; explicit offsets retain their instant."""
    ts = datetime.fromisoformat(value)
    return ts.replace(tzinfo=UTC) if ts.tzinfo is None else ts


def _age_days(value: str, now: datetime) -> float:
    """Days from `value` to `now`, never negative. A date without a time counts whole calendar days."""
    if len(value.strip()) <= 10:
        return float(max((now.date() - date.fromisoformat(value.strip())).days, 0))
    now = now.replace(tzinfo=UTC) if now.tzinfo is None else now
    return max((now - _parse_ts(value)).total_seconds() / 86400.0, 0.0)


def _prior_at(age_days: float, cfg: TrustConfig) -> float:
    return cfg.prior_base + cfg.prior_gain * math.exp(-age_days / cfg.prior_decay_days)


def gis_prior(gis_last_update: str | None, now: datetime, cfg: TrustConfig) -> tuple[float, bool]:
    """(p0, date_unknown). p0 = prior_base + prior_gain * exp(-age_days / prior_decay_days)."""
    if not gis_last_update:
        return cfg.prior_unknown_date, True
    try:
        age = _age_days(gis_last_update, now)
    except ValueError:
        return cfg.prior_unknown_date, True
    return _prior_at(age, cfg), False


def evidence_weight(obs: Observation, source: Source, now: datetime, cfg: TrustConfig) -> float:
    """w_e = clip(logit(r_s), weight_min, weight_max) * exp(-dt / H_s) * q_e, never negative (8.1 item 1)."""
    strength = min(max(_logit(source.mean), cfg.weight_min), cfg.weight_max)
    dt = _age_days(obs.observed_at, now)
    return max(strength * math.exp(-dt / source.half_life_days) * obs.extractor_confidence, 0.0)


def fuse(p0: float, signed_weights: list[float]) -> float:
    """P(GIS claim correct) = sigmoid(logit(p0) + sum(y_e * w_e))."""
    return _sigmoid(_logit(p0) + sum(signed_weights))


def band_for(value: float, cfg: TrustConfig) -> str:
    """green >= band_green_min, amber >= band_red_max, red below (value rounded to 1 decimal)."""
    v = round(value, 1)
    if v >= cfg.band_green_min:
        return "green"
    if v >= cfg.band_red_max:
        return "amber"
    return "red"


# ---------------------------------------------------------------- engine


@dataclass
class _Entry:
    obs: Observation
    source: Source
    lineage: str
    claim: str  # trust claim: exists | connectivity | position | attribute
    y: int
    w: float
    in_window: bool
    kept: bool = True  # False = another observation of the same lineage has a larger |w|
    kept_obs_id: str | None = None


@dataclass
class _AssetState:
    trust: AssetTrust
    claims: dict[str, float]
    lineages: frozenset[str]  # lineage ids inside the coverage window


class TrustEngine:
    """Implements contracts.evidence.TrustProvider over an in-memory network, observations and matches."""

    def __init__(
        self,
        network: Any,
        observations: Iterable[Observation],
        matches: Iterable[MatchLike],
        sources: dict[str, Source],
        cfg: TrustConfig,
        now: datetime,
        verified: dict[tuple[str, str], str] | None = None,
    ) -> None:
        self.network = network
        self.sources = sources
        self.cfg = cfg
        self.now = now
        self.verified = dict(verified or {})
        self._obs = {o.id: o for o in observations if o.id is not None}
        self._matches: dict[str, list[MatchLike]] = {}
        for m in matches:
            if m.asset_id is not None:
                self._matches.setdefault(m.asset_id, []).append(m)
        self._cache: dict[str, _AssetState] = {}

    # --- per asset -------------------------------------------------------------------------
    def _entries(self, asset_id: str) -> list[_Entry]:
        entries: list[_Entry] = []
        seen: set[tuple[str, str]] = set()
        for m in self._matches.get(asset_id, []):
            obs = self._obs.get(m.obs_id)
            claim = "exists" if m.claim == "absent" else m.claim
            if obs is None or obs.status not in COUNTING_STATUSES or claim not in self.cfg.claim_weights:
                continue
            source = self.sources.get(obs.source_id)
            if source is None or (m.obs_id, claim) in seen:
                continue
            seen.add((m.obs_id, claim))
            entries.append(
                _Entry(
                    obs=obs,
                    source=source,
                    lineage=obs.lineage_id or m.obs_id,
                    claim=claim,
                    y=1 if obs.status == "accepted" else m.y,
                    w=evidence_weight(obs, source, self.now, self.cfg),
                    in_window=_age_days(obs.observed_at, self.now) <= self.cfg.coverage_window_days,
                )
            )
        best = self._lineage_winners(entries)
        for e in entries:
            winner = best.get((e.claim, e.lineage))
            e.kept = winner is e
            e.kept_obs_id = winner.obs.id if winner else None
        return entries

    @staticmethod
    def _lineage_winners(entries: list[_Entry], skip: _Entry | None = None) -> dict[tuple[str, str], _Entry]:
        best: dict[tuple[str, str], _Entry] = {}
        for e in entries:
            if e is skip or e.y == 0:
                continue
            cur = best.get((e.claim, e.lineage))
            if cur is None or abs(e.w) > abs(cur.w):
                best[(e.claim, e.lineage)] = e
        return best

    def _prior(self, asset_id: str, asset: Any) -> tuple[dict[str, float], list[ExplanationLine], str | None]:
        p0, unknown = gis_prior(asset.gis_last_update, self.now, self.cfg)
        text = "GIS edit date unknown" if unknown else f"GIS record last edited {asset.gis_last_update[:10]}"
        priors = dict.fromkeys(self.cfg.claim_weights, p0)
        lines = [ExplanationLine(source_id="gis", text=text)]
        timestamps = []
        for claim in priors:
            ts = self.verified.get((asset_id, claim))
            if ts:
                decay = math.exp(-_age_days(ts, self.now) / self.cfg.prior_decay_days)
                priors[claim] = self.cfg.prior_base + (self.cfg.prior_verified - self.cfg.prior_base) * decay
                lines.append(
                    ExplanationLine(
                        source_id="gis", text=f"Verified {claim} by a review decision on {ts[:10]}"
                    )
                )
                timestamps.append(ts)
        return priors, lines, max(timestamps, key=_parse_ts, default=None)

    def _claim_scores(
        self, priors: dict[str, float], entries: list[_Entry], skip: _Entry | None = None
    ) -> dict[str, float]:
        winners = self._lineage_winners(entries, skip).values()
        return {
            c: 100.0 * fuse(priors[c], [e.y * e.w for e in winners if e.claim == c])
            for c in self.cfg.claim_weights
        }

    def _score(self, claims: dict[str, float]) -> float:
        return sum(self.cfg.claim_weights[c] * t for c, t in claims.items())

    def _line(self, e: _Entry, effect: float) -> ExplanationLine:
        noun = _KIND_NOUN.get(e.source.kind, e.source.label)
        ref = f" {e.obs.lineage_id}" if e.obs.lineage_id else ""
        what = _CLAIM_PHRASE.get(e.claim, e.claim)
        if e.claim == "attribute" and e.obs.value.get("attribute"):
            what = f"the attribute {e.obs.value['attribute']}"
        text = f"{noun}{ref} {'supports' if e.y > 0 else 'contradicts'} {what}"
        if e.obs.status == "accepted":
            text += " (accepted by a review decision)"
        if e.y == 0:
            text = f"{noun}{ref} is undecidable about {what}"
        elif not e.kept:
            text += f" (same lineage as {e.kept_obs_id}, counted once)"
        elif e.w <= 0:
            text += " (no weight: source reliability at or below 50%)"
        return ExplanationLine(
            obs_id=e.obs.id, source_id=e.source.id, effect_points=round(effect, 1) + 0.0, text=text
        )

    def _state(self, asset_id: str) -> _AssetState | None:
        if asset_id in self._cache:
            return self._cache[asset_id]
        asset = self.network.get(asset_id)
        if asset is None:
            return None
        cfg = self.cfg
        entries = self._entries(asset_id)
        p0, prior_lines, verified_ts = self._prior(asset_id, asset)
        claims = self._claim_scores(p0, entries)
        score = self._score(claims)
        lineages = frozenset(e.lineage for e in entries if e.in_window)

        red_by_claim = any(
            round(claims[c], 1) <= cfg.band_red_max and any(e.claim == c and e.y < 0 for e in entries)
            for c in ("exists", "connectivity")
            if c in claims
        )
        if not lineages:
            band = "grey"
        elif red_by_claim:
            band = "red"
        else:
            band = band_for(score, cfg)

        lines = [
            self._line(e, score - self._score(self._claim_scores(p0, entries, skip=e)) if e.kept else 0.0)
            for e in entries
        ]
        lines.sort(key=lambda ln: (-abs(ln.effect_points), ln.obs_id or ""))
        last_verified = verified_ts or max((e.obs.observed_at for e in entries), key=_parse_ts, default=None)
        state = _AssetState(
            trust=AssetTrust(
                asset_id=asset_id,
                score=round(score, 1),
                band=band,
                coverage=len(lineages),
                last_verified=last_verified,
                explanation=[*lines, *prior_lines],
            ),
            claims=claims,
            lineages=lineages,
        )
        self._cache[asset_id] = state
        return state

    # --- TrustProvider ---------------------------------------------------------------------
    def trust_for(self, asset_ids: Iterable[str]) -> dict[str, AssetTrust]:
        """AssetTrust per known asset id (ids that are not in the network are left out)."""
        out: dict[str, AssetTrust] = {}
        for a in asset_ids:
            st = self._state(a)
            if st is not None:
                out[a] = st.trust
        return out

    def claim_trust(self, asset_id: str, claim: str) -> float:
        """T_c in 0..100 (not rounded). Claim "absent" reads the "exists" claim."""
        st = self._state(asset_id)
        if st is None:
            raise KeyError(asset_id)
        return st.claims["exists" if claim == "absent" else claim]

    def path_trust(self, asset_id: str) -> float | None:
        """Min asset score over network.upstream_path(asset): a client's connectivity trust (R-015)."""
        ids = self.network.upstream_path(asset_id) or [asset_id]
        scores = [t.score for t in self.trust_for(ids).values()]
        return min(scores) if scores else None

    def client_trust(self, client_code: str) -> float | None:
        """Connectivity trust of a client = path_trust of its service point; None if it has none."""
        for c in self.network.clients():
            if c.code == client_code:
                return self.path_trust(c.node_id) if c.node_id else None
        return None

    def _criticality(self, asset: Any) -> float:
        if hasattr(asset, "from_node"):
            key = "mv_edge" if asset.voltage in ("MV", "HV") else "lv_edge"
        else:
            key = asset.kind
        return self.cfg.criticality.get(key, 0.0)

    def zone_trust(self, zone_ids: list[str] | None = None) -> dict[str, dict[str, Any]]:
        """{zone_id: {trust, coverage, band, weakest_asset_id}}; None = every zone of the network."""
        members: dict[str, list[Any]] = {}
        for asset in [*self.network.nodes(), *self.network.edges()]:
            z = self.network.zone_of(asset.id)
            if z is not None:
                members.setdefault(z, []).append(asset)
        out: dict[str, dict[str, Any]] = {}
        for z in zone_ids if zone_ids is not None else sorted(members):
            total = weight_sum = 0.0
            lineages: set[str] = set()
            weakest: tuple[float, str] | None = None
            for asset in members.get(z, []):
                st = self._state(asset.id)
                if st is None:
                    continue
                w = self._criticality(asset)
                total += w * st.trust.score
                weight_sum += w
                lineages |= st.lineages
                if weakest is None or (st.trust.score, asset.id) < weakest:
                    weakest = (st.trust.score, asset.id)
            trust = round(total / weight_sum, 1) if weight_sum > 0 else None
            out[z] = {
                "trust": trust,
                "coverage": len(lineages),
                "band": "grey" if not lineages or trust is None else band_for(trust, self.cfg),
                "weakest_asset_id": weakest[1] if weakest else None,
            }
        return out
