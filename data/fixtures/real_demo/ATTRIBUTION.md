# GridTrust Real Demo Dataset Attribution

## 1. Mapillary Street-Level Imagery & Detections
- **Source**: Mapillary Vector Tiles & Graph API v4.0
- **Area**: PTAB 7812 Distribution Substation Area, Bucharest & Ilfov County, Romania
- **Licence**: Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)
- **Attribution**: Mapillary and contributors (https://www.mapillary.com)
- **Extracted Elements**: 346 utility poles and street lights with 2D detection bounding boxes and azimuth bearings.

## 2. OpenStreetMap (OSM)
- **Source**: OpenStreetMap contributors via Overpass API
- **Licence**: Open Database License (ODbL)
- **Attribution**: © OpenStreetMap contributors (https://www.openstreetmap.org/copyright)

## 3. Legacy GIS Dataset (`legacy.geojson`) & Ground Truth
- **Produced by**: GridTrust Automated Legacy Map Maker (`gridtrust.scenarios.legacy_maker`)
- **Documented Mutations**:
  - 3 moved poles (8 to 18.2 meters offset)
  - 3 missing poles (present in field imagery, omitted from legacy GIS)
  - 2 ghost poles (legacy GIS records without physical asset on terrain)
  - 1 transformer attribute discrepancy (field transformer unrecorded in GIS)
  - 2 technical attribute discrepancies (material and voltage level)
