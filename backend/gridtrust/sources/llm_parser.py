"""Romanian utility document parser using structured LLM output and replay cache (T-43, R-036).

Rules (gridtrust-rules #4, evidence-adapter #12):
- Model: gemini-3.8-flash (or google-genai)
- Cache key: sha256(prompt + doc + model)
- Cache location: data/cache/llm/<sha256>.json
- Format: {"model": model, "prompt_hash": sha256(prompt), "response": {...}}
- LLM_MODE=replay (default): reads cache only, never calls live API, needs no key.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from gridtrust.sources.models import Observation, RawRef

DEFAULT_MODEL = "gemini-3.8-flash"

SYSTEM_PROMPT_RO = """Ești un expert în sisteme GIS de distribuție a energiei electrice din România.
Analizează documentul tehnic furnizat (Ordin de Lucru, ATR, PIF) și extrage modificările aduse rețelei.
Răspunde exclusiv în format JSON conform schemei:
{
  "target_asset_id": "identificator activ (ex: E-0451, N-P-0205, N-CD-0031)",
  "claim": "position | attribute | exists | absent | connectivity",
  "value": { proprietăți extrase, ex: traseu, secțiune, material },
  "extractor_confidence": 0.0 - 1.0,
  "snippet": "citat exact din textul documentului care justifică modificarea",
  "observed_at": "YYYY-MM-DDTHH:MM:SS+02:00"
}
"""


class ParsedDocResult(BaseModel):
    target_asset_id: str
    claim: str
    value: dict[str, Any] = Field(default_factory=dict)
    extractor_confidence: float = 0.95
    snippet: str
    observed_at: str = "2026-10-25T10:00:00+03:00"


def compute_cache_key(prompt: str, doc_text: str, model: str = DEFAULT_MODEL) -> str:
    content = f"{prompt}\n---\n{doc_text}\n---\n{model}"
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


class RomanianDocParser:
    def __init__(
        self,
        cache_dir: Path | str | None = None,
        model: str = DEFAULT_MODEL,
        mode: str | None = None,
    ) -> None:
        self.model = model
        self.mode = mode or os.getenv("LLM_MODE", "replay")
        if cache_dir is None:
            # Default to data/cache/llm relative to repo root
            repo_root = Path(__file__).resolve().parents[3]
            self.cache_dir = repo_root / "data" / "cache" / "llm"
        else:
            self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def parse_document(
        self,
        doc_path: Path | str,
        source_id: str = "work_order",
    ) -> Observation:
        p = Path(doc_path)
        doc_text = p.read_text(encoding="utf-8")
        cache_key = compute_cache_key(SYSTEM_PROMPT_RO, doc_text, self.model)
        cache_file = self.cache_dir / f"{cache_key}.json"

        data: dict[str, Any]

        if cache_file.exists():
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            data = cached["response"]
        elif self.mode == "replay":
            raise RuntimeError(
                f"LLM_MODE=replay but cache miss for {p.name} (key: {cache_key}). "
                "In replay mode, missing cache is an error."
            )
        else:
            # Live mode with Gemini API key
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise ValueError("GEMINI_API_KEY required for live mode")
            # In live mode, call API and cache
            data = self._call_live_gemini(doc_text, api_key)
            self._save_cache(cache_key, doc_text, data)

        res = ParsedDocResult.model_validate(data)

        return Observation(
            id=f"OBS-LLM-{p.stem}",
            source_id=source_id,
            lineage_id=p.stem,
            observed_at=res.observed_at,
            target_asset_id=res.target_asset_id,
            claim=res.claim,  # type: ignore
            value=res.value,
            extractor_confidence=res.extractor_confidence,
            position_sigma_m=3.0 if res.claim == "position" else None,
            status="active",
            raw_ref=RawRef(
                uri=str(p),
                page=1,
                snippet=res.snippet,
            ),
        )

    def _call_live_gemini(self, doc_text: str, api_key: str) -> dict[str, Any]:
        # Live calling placeholder if live mode is ever used
        import urllib.request

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={api_key}"
        payload = {
            "contents": [
                {"role": "user", "parts": [{"text": f"{SYSTEM_PROMPT_RO}\n\nDocument:\n{doc_text}"}]}
            ],
            "generationConfig": {"responseMimeType": "application/json"},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            text = body["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)

    def _save_cache(self, cache_key: str, doc_text: str, response: dict[str, Any]) -> None:
        payload = {
            "model": self.model,
            "prompt_hash": hashlib.sha256(SYSTEM_PROMPT_RO.encode("utf-8")).hexdigest(),
            "response": response,
        }
        (self.cache_dir / f"{cache_key}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
