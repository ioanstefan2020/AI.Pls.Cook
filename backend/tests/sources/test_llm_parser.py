"""R-036 Romanian documents parsed by LLM into observations with confidence and snippet; cached; replay."""

from pathlib import Path

import pytest

from gridtrust.sources.llm_parser import RomanianDocParser
from gridtrust.sources.models import Observation

REPO = Path(__file__).resolve().parents[3]
DOCS_DIR = REPO / "data" / "fixtures" / "mini" / "docs"
CACHE_DIR = REPO / "data" / "cache" / "llm"


def test_r036_llm_parser_replay_mode():
    parser = RomanianDocParser(cache_dir=CACHE_DIR, mode="replay")
    assert parser.mode == "replay"

    # 1. Parse WO-2291
    wo_path = DOCS_DIR / "WO-2291.txt"
    obs_wo = parser.parse_document(wo_path, source_id="work_order")
    assert isinstance(obs_wo, Observation)
    assert obs_wo.target_asset_id == "E-0451"
    assert obs_wo.claim == "position"
    assert obs_wo.value.get("offset_m") == 14.2
    assert "cablu LES mutat" in obs_wo.raw_ref.snippet
    assert obs_wo.extractor_confidence >= 0.90

    # 2. Parse ATR-1044
    atr_path = DOCS_DIR / "ATR-1044.txt"
    obs_atr = parser.parse_document(atr_path, source_id="atr")
    assert obs_atr.target_asset_id == "N-CD-0031"
    assert obs_atr.claim == "attribute"
    assert obs_atr.value.get("pv_kw") == 5.0
    assert obs_atr.value.get("project") == "PRJ-1044"
    assert "prosumator" in obs_atr.raw_ref.snippet

    # 3. Parse PIF-1044
    pif_path = DOCS_DIR / "PIF-1044.txt"
    obs_pif = parser.parse_document(pif_path, source_id="pif")
    assert obs_pif.target_asset_id == "N-SP-0123"
    assert obs_pif.value.get("status") == "commissioned"


def test_r036_replay_missing_cache_raises(tmp_path):
    # Empty cache directory should fail in replay mode
    parser = RomanianDocParser(cache_dir=tmp_path, mode="replay")
    doc_path = DOCS_DIR / "WO-2291.txt"

    with pytest.raises(RuntimeError) as exc_info:
        parser.parse_document(doc_path)

    assert "LLM_MODE=replay but cache miss" in str(exc_info.value)
