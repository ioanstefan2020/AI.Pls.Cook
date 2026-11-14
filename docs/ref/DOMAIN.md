# Domain reference: Romanian distribution grid for GridTrust

> For agents and humans with no GIS background. Terms marked (RD) come from the team research doc (`research-blueprint.md`) and are UNVERIFIED against PPC's actual sample. **The real sample's field names win.** Map them in `config/sample_mapping.yaml` (task T-01/T-10).

## 1. Hierarchy (substation → client)
```
HV (IT, 110 kV) lines ── Substation (stație de transformare IT/MT)
                              │ MV (MT, 20 kV or 10 kV) feeders: overhead LEA MT or underground LES MT
                              ├── Transformer post (post de transformare, PT: PTCZ masonry, PTAB prefab/kiosk, PTS underground)
                              └── Pole-mounted transformer (PTA, post de transformare aerian)
                                     │ LV (JT, 0.4 kV) circuits ("plecări JT"), leaving the LV board (TDRI / CD)
                                     ├── Overhead LV (LEA JT): bare conductors or twisted bundle (conductor torsadat, e.g. TYIR) on poles (stâlpi)
                                     ├── Underground LV (LES JT): cables (e.g. ACYABY / NA2XBY types) with joints (manșoane)
                                     ├── Distribution box (cutie de distribuție, firidă de distribuție, CD/FDCP)
                                     ├── Branching box (cutie de ramificație / firidă de branșament)
                                     └── Service drop (branșament) → metering point / POD (punct de delimitare) → client
Client types: consumer (consumator), prosumer (prosumator: consumes AND injects, 2-way), producer (producător).
```
**N-1:** MV feeders on different streets often loop through a normally-open point. In a fault, operators close it and feed from the other side (~60% of load can be taken over, per mentors). LV networks are mostly radial: one PT feeds each client. That is why "which PT feeds this house" has one right answer.

## 2. Contract `kind` values ↔ Romanian terms
| contract kind | Romanian | notes |
|---|---|---|
| substation | stație de transformare (IT/MT) | HV/MV |
| transformer_post | post de transformare (PT, PTCZ, PTAB) | **defines a zone** |
| pole_transformer | post de transformare aerian (PTA) | also defines a zone |
| pole | stâlp (beton/SC, lemn, metalic) | LV poles numbered 1..n per PT; an inserted pole gets a letter suffix: 145 → **145A** (RD) |
| distribution_box | cutie de distribuție / firidă (CD) | LV node |
| branch_box | cutie de ramificație / manșon (joint) | LV node |
| switch | separator / întreruptor / IMS / reanclanșator | MV switching, normally-open points |
| service_point | POD / punct de delimitare / loc de consum | client node |
| overhead_line | LEA (linie electrică aeriană) | display **solid** |
| underground_cable | LES (linie electrică subterană) | display **dashed** |
| service_drop | branșament | thin line |

## 3. Codes and identifiers (RD)
- Transformer posts and switching equipment are coded with a mask like `xy-ijk(l) T` (x = county code, y = network area 0–9, ijk(l) = 3–4 digit number, T = third-party) plus a location name.
- Material codes seen in work orders: e.g. GSC002 (underground LV cable), GSCC020 (insulation-piercing connectors).
- Typical GIS system fields (Esri Utility Network style; **the PPC sample may differ**): OBJECTID, GLOBALID, ASSETGROUP, ASSETTYPE, SUBNETWORKNAME (feeder), PHASESNORMAL, CREATIONDATE, LASTUPDATE, UPDATEDBY.
- **Client code → separate technical database** with conductor material and length (mentors). In our model this is `TechSpec(spec_code)`. Disagreement between TechSpec and GIS is a discrepancy.

## 4. Coordinates
- Romania's national system: **Stereo 70 = EPSG:3844** (metres). Web maps use **EPSG:4326** (lon/lat) and render in 3857.
- Rule: **all distances, buffers and "moved > 1 m" checks in EPSG:3844**; display in 4326. Use `pyproj.Transformer.from_crs(3844, 4326, always_xy=True)`.
- Sanity check: Bucharest is about lon 26.10, lat 44.43. A point that lands in the sea or in Africa means the axis order or the CRS is wrong.
- Some exports use the older Stereo 70 datum shift. If points are off by ~100 m, check the transformation (the geo-qa agent tests this).

## 5. Business documents (the "paperwork" sources)
| document | Romanian | what it proves | source prior |
|---|---|---|---|
| Connection request | cerere de racordare | someone wants a connection at an address | low (intent) |
| Technical connection approval | ATR (aviz tehnic de racordare), fișă/studiu de soluție, schemă monofilară | **as-designed** route and connection point | 0.65 |
| Commissioning / reception report | proces-verbal de recepție / PIF (punere în funcțiune) | **as-built**, signed | 0.85 |
| Connection certificate | certificat de racordare | the connection is live | 0.85 |
| Work order | ordin de lucru (WFM/SAP) | work happened on an asset/PT on a date | 0.75 |
| Outage report / trouble call | sesizare deranjament (OMS, call centre) | clients lost power at a time | inference |
| Overvoltage claim | cerere despăgubire supratensiune | a likely prosumer/phase problem nearby | weak |

## 6. Symbology (what the map must show; skill map-ui)
- Node icons, all clearly different: substation (large square, purple), transformer post (square, red outline), pole transformer (triangle on a circle), pole (small circle; fill by material: concrete grey, wood brown, metal black), distribution box (diamond), branch box (small diamond), switch (bar; open = hollow), client (dot; consumer blue, **prosumer green with ↕**, producer orange).
- Lines: colour by voltage (HV purple, MV red, LV blue), **LEA solid, LES dashed**, width by section (mm²), service drops thin grey.
- Trust overlay: green ≥ 80, amber 50–79, red < 50 or contradicted, **grey hatch = no evidence**. Ghost diff: proposed geometry dashed and pulsing over the GIS solid line.

## 7. Regulation in one paragraph (RD)
ANRE regulates DSOs. The official asset register can't be changed by an AI without an engineer's sign-off and a source document. Outage restoration targets (RD: 4 h county capitals, 6 h towns, 12 h villages) carry automatic compensations (RD: 30 RON per LV client under ANRE Order 46/2021). Slow fault location costs money, and the field-crew "trace to the transformer" feature matters for exactly that reason. **Use these numbers in the pitch only with "according to ANRE Order 46/2021 (to verify)" unless someone checks the order.**
