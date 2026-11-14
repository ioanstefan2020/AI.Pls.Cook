---
name: evidence-adapter
description: "Use when adding or changing a data source (work orders, ATR/PIF, meters, field, Mapillary, OSM, LLM docs): one SourceAdapter file, one sources.yaml entry, one contract test."
---
Adding a source is the extension point we pitch: one file + one config entry + one test. Nothing else changes.
1. Adapter file: backend/gridtrust/sources/<name>.py (generators under sources/generators/, external under sources/external/, LLM under sources/llm/). Implement the SourceAdapter protocol from contracts/evidence.py: `source: Source`, `read(bronze_path) -> Iterable[Observation]`.
2. Config: one entry in config/sources.yaml (owner p2; ask p2 with `team.py say --to p2` if you are not p2): id, kind, label, synthetic (true for generated), prior, half_life_days, position_sigma_m, lineage rule (e.g. ATR + PIF of one project share lineage_id = project id).
3. Observation rules: claim in exists|absent|position|attribute|connectivity; geom in EPSG:4326 (convert from 3844 with always_xy=True); extractor_confidence 1.0 for structured rows, model confidence for LLM/detector; raw_ref {uri, page, snippet, photo} always filled with something a reviewer can open; observed_at = when the world was seen, not when ingested.
4. Bronze is immutable: copy the input to data/lake/bronze/<source>/ as received; silver = Observations.
5. Test: backend/tests/sources/test_<name>.py loads a fixture from data/fixtures/ and asserts every Observation round-trips through the Pydantic model, has a source_id in sources.yaml and a non-empty raw_ref. Name the test with the requirement id (e.g. test_R030_...).
6. Licences: OSM "(c) OpenStreetMap contributors" (ODbL); Mapillary logo + link back on derived data; Overpass: cache results, identifying User-Agent, few queries. Google imagery: deep links for humans only, never fetched.
7. LLM sources: gemini-3.8-flash via google-genai, response_json_schema, cache key = sha256(prompt+doc+model); LLM_MODE=replay reads the cache only.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
