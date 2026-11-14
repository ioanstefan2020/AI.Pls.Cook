"""ATR and PIF evidence generator and SourceAdapter (T-41, R-030).

ATR = as-designed (prior 0.65)
PIF = as-built (prior 0.85)
Both share lineage_id = project_id per CONTRACTS.md.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from gridtrust.sources.models import Observation, RawRef, Source


class ATRAdapter:
    def __init__(self) -> None:
        self.source = Source(
            id="atr",
            kind="atr",
            label="Aviz Tehnic de Racordare (ATR)",
            synthetic=True,
            prior=0.65,
            alpha=6.5,
            beta=3.5,
            half_life_days=365,
            position_sigma_m=10.0,
        )

    def generate_for_project(
        self,
        project_id: str,
        client_code: str,
        target_asset_id: str,
        bronze_dir: Path | str,
        prosumer_kw: float = 5.0,
    ) -> Observation:
        bdir = Path(bronze_dir)
        bdir.mkdir(parents=True, exist_ok=True)
        doc_path = bdir / f"{project_id}-ATR.txt"
        snippet = (
            f"Racordare prosumator {client_code} la firida {target_asset_id}, "
            f"putere aprobata {prosumer_kw} kW"
        )
        doc_content = (
            f"AVIZ TEHNIC DE RACORDARE (ATR)\n"
            f"Proiect: {project_id}\n"
            f"Beneficiar: {client_code}\n"
            f"Target Asset: {target_asset_id}\n"
            f"Descriere: {snippet}\n"
        )
        doc_path.write_text(doc_content, encoding="utf-8")

        return Observation(
            id=f"OBS-ATR-{project_id}",
            source_id="atr",
            lineage_id=project_id,
            observed_at="2026-01-15T10:00:00+02:00",
            target_asset_id=target_asset_id,
            claim="attribute",
            value={"type": "prosumer", "pv_kw": prosumer_kw},
            extractor_confidence=0.98,
            raw_ref=RawRef(uri=str(doc_path), page=1, snippet=snippet),
        )

    def read(self, bronze_path: str) -> Iterable[Observation]:
        return []


class PIFAdapter:
    def __init__(self) -> None:
        self.source = Source(
            id="pif",
            kind="pif",
            label="Proces Verbal Punere in Functiune (PIF)",
            synthetic=True,
            prior=0.85,
            alpha=8.5,
            beta=1.5,
            half_life_days=1095,
            position_sigma_m=5.0,
        )

    def generate_for_project(
        self,
        project_id: str,
        client_code: str,
        target_asset_id: str,
        bronze_dir: Path | str,
        prosumer_kw: float = 5.0,
    ) -> Observation:
        bdir = Path(bronze_dir)
        bdir.mkdir(parents=True, exist_ok=True)
        doc_path = bdir / f"{project_id}-PIF.txt"
        snippet = (
            f"Instalatie fotovoltaica {prosumer_kw} kW montata si pusa sub tensiune la {target_asset_id}"
        )
        doc_content = (
            f"PROCES-VERBAL DE PUNERE IN FUNCTIUNE (PIF)\n"
            f"Proiect referinta: {project_id}\n"
            f"Beneficiar: {client_code}\n"
            f"Target Asset: {target_asset_id}\n"
            f"Descriere: {snippet}\n"
        )
        doc_path.write_text(doc_content, encoding="utf-8")

        return Observation(
            id=f"OBS-PIF-{project_id}",
            source_id="pif",
            lineage_id=project_id,
            observed_at="2026-04-10T11:00:00+03:00",
            target_asset_id=target_asset_id,
            claim="attribute",
            value={"type": "prosumer", "pv_kw": prosumer_kw, "status": "commissioned"},
            extractor_confidence=0.99,
            raw_ref=RawRef(uri=str(doc_path), page=1, snippet=snippet),
        )

    def read(self, bronze_path: str) -> Iterable[Observation]:
        return []
