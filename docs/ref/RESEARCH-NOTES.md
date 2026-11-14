# Research notes: what was checked, what is decided, what is still unverified

Checked 2026-11-14 by web search (third-party summaries where marked). Background: `research-blueprint.md` (team research doc).

## A. Checked facts that shaped decisions
1. **Google Maps Platform terms forbid creating content from Google Maps content**, e.g. *tracing or digitizing features from satellite imagery* and *building a location index from Street View imagery*. They also forbid exporting, extracting or scraping content for use outside the services, including bulk Street View downloads. An archived Analytics service-terms page also lists using Maps content to train or improve ML/AI models as prohibited.
   → **D8:** Google imagery is for **human verification only** (deep links / embedded viewing). No automated pole detection on Google imagery.
   Sources: [Map Tiles API Policies](https://developers.google.com/maps/documentation/tile/policies), [ConductAtlas summary: no scraping](https://conductatlas.com/platform/google-maps/google-maps-platform-terms-of-service/no-scraping-or-content-extraction/), [ConductAtlas: AI/ML prohibition](https://conductatlas.com/platform/google-maps/google-maps-platform-terms-of-service/ai-and-ml-training-data-prohibition/), [archived Analytics terms](https://cloud.google.com/archive/terms/maps-platform/maps-analytics-service-terms-20250930).
2. **Google Maps Platform pricing (since March 2025):** per-SKU free caps instead of the $200 credit. 2D Map Tiles and Street View Tiles are listed at 100k free events each (Essentials). The Street View Static API cap was **not confirmed**. Any key needs a billing account.
   → No Google key in the MVP. Navigation and Street View use **deep links** (`google.com/maps/dir/?api=1&destination=lat,lng`, `google.com/maps/@?api=1&map_action=pano&viewpoint=lat,lng`), which need no key.
   Sources: [Google Maps Platform pricing overview](https://developers.google.com/maps/billing-and-pricing/overview), [Woosmap 2026 breakdown (third party)](https://www.woosmap.com/blog/is-google-maps-api-free).
3. **Mapillary API v4** exposes detected map features, including the class `object--support--utility-pole` (≈ OSM `power=pole`), via the graph `map_features` endpoint (bbox) and vector tiles. It needs a free v4 client token. Mapillary itself warns detections can be wrong (e.g. a basketball-hoop pole).
   → **NICE source** with prior 0.60, and the "reject a false pole" demo beat.
   Sources: [Mapillary API docs](https://www.mapillary.com/developer/api-documentation), [API FAQ](https://www.mapillary.com/developer/api-documentation/faq), [v4 getting started](https://blog.mapillary.com/update/2021/06/23/getting-started-with-the-new-mapillary-api-v4.html), [utility-pole vs pole class (Pic4Review issue)](https://framagit.org/Pic4Carto/Pic4Review/-/issues/160), [bbox download gist](https://gist.github.com/cbeddow/28e5d043a46ba34ea91f7b66564307d4).
4. **Gemini API free tier (2026) is narrower than in 2025.** Several third-party sources report Flash/Flash-Lite only (Pro paid since ~April 2026), quota cuts in Dec 2025, and possibly ~20–50 requests/day on Flash. Limits are per project, and Google no longer publishes fixed free numbers (check AI Studio). Sources disagree on model names.
   → **D7:** every LLM call cached; demo in replay mode; one key per teammate; batch documents. The researcher confirms the current model id at kickoff.
   Sources: [Gemini API rate limits forum](https://discuss.ai.google.dev/t/gemini-api-rate-limits-free-tier/125968), [agentdeals: pricing changes April 2026](https://agentdeals.dev/gemini-api-pricing-changes), [apidog: free tier 2026](https://apidog.com/blog/gemini-api-free-tier/).

## B. Method choices (from known literature; no new search needed)
- **Source reliability as Beta–Bernoulli reputation** (Jøsang & Ismail, "The Beta Reputation System", 2002): α/β counts of confirmed/refuted reports, mean α/(α+β), credible interval from the Beta distribution. It works from priors with zero labels and updates in O(1) per decision.
- **Evidence fusion in log-odds** (naive-Bayes independence assumption, the same as occupancy-grid mapping in robotics). Correlated sources are handled by **lineage dedup** (count one lineage once).
- **Truth discovery without labels:** Dawid & Skene (1979) EM estimates each source's error rates from agreement alone. It is the upgrade path once there are many overlapping sources, and goes on the pitch "next steps" slide.
- **Smart-meter topology checks** (RD, CIRED 2025 method): voltage time-series correlation between meters on the same LV phase. Only if voltage series exist. Otherwise use registry counts, reverse flow and outage co-occurrence.
- **Outage → topology:** simultaneous power-off events should form a subtree of one parent. The lowest common ancestor in the GIS graph vs the observed set reveals mis-assigned clients (mentor idea, section G).
- **Subsurface Utility Engineering quality levels (ASCE 38-22, QL-A..QL-D)** (RD): optional badge vocabulary for "how was this position verified". The AI never upgrades a level on its own.

## C. UNVERIFIED: the kickoff researcher checks these (versions/APIs), with date and source
1. Current Gemini free-tier Flash model id and the Python SDK (`google-genai`): structured output with a JSON schema (`response_schema`), image input.
2. DuckDB spatial extension: install/load on Linux/macOS/Windows, GeoParquet read/write.
3. MapLibre GL JS current major version; dashed lines (`line-dasharray`) and pattern fill for the grey hatch.
4. Mapillary v4 `map_features` fields (`object_value`, `geometry`, `first_seen_at`), rate limits, licence wording for the derived data.
5. Overpass API usage policy; OSM tags `power=line|minor_line|cable|pole|tower|transformer|substation`; ODbL attribution.
6. A satellite basemap that can be **displayed** in a prototype with no key (Esri World Imagery terms, or the ANCPI orthophoto WMS). Display only, with attribution.
7. `uv` + Python 3.12 wheels for geopandas/shapely/pyproj/pyogrio on all 4 machines' OSes.
8. Whether the PPC sample has LASTUPDATE / IDs / topology (this comes from T-01 profiling, not the web).

## D. Numbers from the research doc to use carefully in the pitch (verify or cite as "research doc")
Rețele Electrice: ~3.18M clients, ~102k prosumers, ~1.75M smart meters (2024); GIS&Topology tender ~45M RON (April 2026); AADMS+WFM tenders >135M RON; SAIDI 82.1 min / SAIFI 2.35 (2024); LV = 63.5% of technical losses in Muntenia; ANRE compensation 30 RON per LV client past the restoration limit. All **(RD, unverified)**.
