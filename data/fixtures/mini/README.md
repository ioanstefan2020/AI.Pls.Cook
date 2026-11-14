# Mini Town Fixture (data/fixtures/mini)

Synthetic standard fixture for GridTrust integration tests and fallback demo.

## Topology Summary
- **Substation**: 1 HV/MV substation (`N-SS-0001` Statie 110/20kV Obor)
- **MV Feeder**: Connects Substation to 3 Transformer Posts (`N-PT-0012`, `N-PT-0013`, `N-PT-0014`)
- **PTs (Zones)**:
  - `Z-N-PT-0012`: PT 1234 Str. Florilor (400 kVA)
  - `Z-N-PT-0013`: PT 1235 Str. Teilor (630 kVA)
  - `Z-N-PT-0014`: PT 1236 Str. Morii (250 kVA)
- **Nodes count**: 122
  - Poles: 60 (20 per zone)
  - Distribution Boxes: 12
  - Branch Boxes: 6
  - Service Points: 40
- **Edges count**: 124
  - LEA (overhead_line): 62
  - LES (underground_cable): 22
  - Service Drops: 40
- **Clients**: 40 (32 consumers, 8 prosumers with PV)
- **TechSpecs**: 8 edge specifications

## Associated Documents (docs/)
- `WO-2291.txt`: Closed work order describing rerouted LES cable `E-0451` on Str. Florilor.
- `WO-2292.txt`: Closed work order describing pole replacement `N-P-0205` on Str. Teilor.
- `ATR-1044.txt`: Aviz Tehnic de Racordare for prosumer `C-000123` (Lineage: PRJ-1044).
- `PIF-1044.txt`: Proces-Verbal de Punere in Functiune confirming installation (Lineage: PRJ-1044).
