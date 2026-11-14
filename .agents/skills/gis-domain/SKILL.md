---
name: gis-domain
description: "Use when touching grid data, ingest, network, zones, trace or map symbols: Romanian grid hierarchy, LEA/LES, PT codes, pole numbering, TechSpec, CRS (Stereo 70)."
---
Full reference: docs/ref/DOMAIN.md. The real sample's field names win; map them in config/sample_mapping.yaml.
Hierarchy: substation (IT/MT) -> MV feeder (LEA MT overhead / LES MT underground) -> transformer post (PT: PTCZ, PTAB, PTS) or pole transformer (PTA) -> LV circuits (LEA JT / LES JT) -> poles, distribution boxes (CD/firida), branch boxes (cutie de ramificatie / mansoane) -> service drop (bransament) -> POD -> client (consumer / prosumer / producer).
LV is radial: each client has exactly one feeding PT. MV may loop through a normally-open switch (N-1).
Contract kind <-> Romanian:
| kind | Romanian |
|---|---|
| substation | statie de transformare |
| transformer_post | post de transformare PT/PTCZ/PTAB (defines a zone) |
| pole_transformer | PTA (also defines a zone) |
| pole | stalp (beton, lemn, metalic) |
| distribution_box | cutie de distributie / firida (CD) |
| branch_box | cutie de ramificatie / manson |
| switch | separator / intreruptor / IMS |
| service_point | POD / punct de delimitare |
| overhead_line | LEA (solid) |
| underground_cable | LES (dashed) |
| service_drop | bransament (thin) |
Codes: PT mask `xy-ijk(l) T` (x county, y area 0-9, 3-4 digits, T third party) + place name. LV poles numbered 1..n per PT; an inserted pole gets a letter: 145 -> 145A (do not renumber the others). TechSpec(spec_code) = the separate technical database keyed by client/spec code (material, length_m, section_mm2); TechSpec vs GIS edge disagreement = attribute_mismatch.
Typical GIS fields (may differ): OBJECTID, GLOBALID, ASSETGROUP, ASSETTYPE, SUBNETWORKNAME, CREATIONDATE, LASTUPDATE. No LASTUPDATE -> prior 0.6 + flag "date unknown".
CRS: compare in EPSG:3844, display in 4326. `Transformer.from_crs(3844, 4326, always_xy=True)`. Sanity: Bucharest ~ lon 26.10, lat 44.43; Romania lon 20.2-29.7, lat 43.6-48.3. Off by ~100 m: wrong Stereo 70 datum shift. Off by km or in Africa: axis order.
Symbology: see skill map-ui.
Documents: ATR = as-designed (0.65), PIF/receptie = as-built (0.85), work order (0.75), outage report = inference. ATR and PIF of the same project share one lineage_id.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
