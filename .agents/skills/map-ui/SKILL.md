---
name: map-ui
description: "Use when building map, layers, legend, heatmap, ghost diff, panels or the /field view in React + MapLibre: symbology, trust colours, click-to-panel pattern, mobile breakpoints."
---
Stack: React + TS + Vite + MapLibre GL JS 6.x + TanStack Query + Tailwind. Data from /api via frontend/src/api/ (TanStack Query hooks); until the API lands use frontend/public/mock/*.json in the CONTRACTS.md shapes.
Conventions:
- One GeoJSON source per layer (nodes by kind, lines by kind, zones, discrepancies, ghost). Layer ids `gt-<layer>`.
- Node icons distinct per kind: substation large purple square; transformer_post square red outline; pole_transformer triangle on circle; pole small circle (concrete grey, wood brown, metal black); distribution_box diamond; branch_box small diamond; switch bar (open = hollow); client dot (consumer blue, prosumer green with up/down arrow, producer orange).
- Lines: colour by voltage HV purple, MV red, LV blue; LEA solid, LES dashed (`line-dasharray`, units = line widths); width by section_mm2 (interpolate); service drops thin grey.
- Trust bands: green >= 80, amber 50-79, red < 50 or contradicted; grey = no evidence drawn with a hatch `fill-pattern` (canvas-drawn image, power-of-two size e.g. 16x16, map.addImage).
- Ghost diff: GIS geometry solid, proposed geometry dashed and pulsing (animate line-opacity or dash offset) on top.
- Click any feature -> side panel (attributes, TechSpec, trust gauge + band + coverage, evidence list with snippets/photos, history). Search bar flies to the asset (map.flyTo).
- Synthetic sources show a "synthetic" badge wherever their evidence appears.
- Basemaps: streets (OSM-based style) and satellite (Esri World Imagery, display only, attribution "Esri, Vantor, Earthstar Geographics, and the GIS User Community"), plus a blank style fallback for offline.
- Mapillary-derived features show the Mapillary logo + link; OSM: "(c) OpenStreetMap contributors".
- /field (frontend/src/field/**, p4) is mobile first: < 640 px full-screen map + bottom sheet; tap targets >= 44 px; imports p3 map components read-only.
- Frontend tests sit next to the code (*.test.tsx) inside the owned folder.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
