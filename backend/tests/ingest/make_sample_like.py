"""Writes tests/ingest/sample_like.kmz: SYNTHETIC KML shaped like the PPC sample as profiled by p2
(one PTAB, feeders 'Plecare A/B', node folders 'serie 6/7', overhead segments with HTML description
tables, an underground cable drawn as MultiGeometry dash pieces, segment names repeated per folder,
PT a few metres off the feeder origins, no dates, no clients). No real data. Re-run to regenerate."""

import zipfile
from pathlib import Path

PT = (26.10000, 44.43000)


def desc(**kv):
    rows = "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in kv.items())
    return f"<![CDATA[<table>{rows}</table>]]>"


def point(name, lon, lat, **kv):
    return (
        f"<Placemark><name>{name}</name><description>{desc(**kv)}</description>"
        f"<Point><coordinates>{lon},{lat},0</coordinates></Point></Placemark>"
    )


def line(name, coords, **kv):
    c = " ".join(f"{x},{y},0" for x, y in coords)
    return (
        f"<Placemark><name>{name}</name><description>{desc(**kv)}</description>"
        f"<LineString><coordinates>{c}</coordinates></LineString></Placemark>"
    )


def dashed(name, a, b, pieces=6, **kv):
    segs = []
    for i in range(pieces):
        t0, t1 = i / pieces, (i + 0.5) / pieces
        p0 = (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0)
        p1 = (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)
        c = f"{p0[0]},{p0[1]},0 {p1[0]},{p1[1]},0"
        segs.append(f"<LineString><coordinates>{c}</coordinates></LineString>")
    return (
        f"<Placemark><name>{name}</name><description>{desc(**kv)}</description>"
        f"<MultiGeometry>{''.join(segs)}</MultiGeometry></Placemark>"
    )


def folder(name, *items):
    return f"<Folder><name>{name}</name>{''.join(items)}</Folder>"


def build() -> str:
    # feeder A goes east, feeder B goes north; origins ~10 m from the PT (no edge to the PT)
    a0 = (PT[0] + 0.00012, PT[1])
    a1 = (a0[0] + 0.0010, a0[1])
    a2 = (a1[0] + 0.0010, a1[1])
    b0 = (PT[0], PT[1] + 0.00009)
    b1 = (b0[0], b0[1] + 0.0010)
    sp_a = (a2[0] + 0.0002, a2[1] + 0.0002)
    sp_b = (b1[0] + 0.0002, b1[1] + 0.0001)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Retea_JT_PTAB_TEST (DATE FICTIVE)</name>
{folder("PTAB 9999", point("PTAB 9999", *PT, Tip="PTAB", Putere="400 kVA"))}
{
        folder(
            "Plecare A",
            folder("serie 6", point("6/1", *a0), point("6/2", *a1), point("6/3", *a2)),
            folder("serie 7", point("7/1", *sp_a)),
            folder(
                "LEA",
                line("Tronson T-001", [a0, a1], Tip="LEA", Sectiune="3x70+54.6", Lungime="79"),
                line("Tronson T-002", [a1, a2], Tip="LEA", Sectiune="3x70+54.6", Lungime="80"),
                line("Tronson T-003", [a2, sp_a], Tip="Bransament", Sectiune="2x16", Lungime=""),
            ),
        )
    }
{
        folder(
            "Plecare B",
            folder("serie 6", point("6/1", *b0), point("6/2", *b1)),
            folder("serie 7", point("7/1", *sp_b)),
            folder("LES", dashed("Tronson T-001", b0, b1, Tip="LES", Sectiune="3x150+70", Lungime="111")),
            folder("LEA", line("Tronson T-002", [b1, sp_b], Tip="Bransament", Sectiune="2x16", Lungime="18")),
        )
    }
</Document></kml>"""


if __name__ == "__main__":
    out = Path(__file__).with_name("sample_like.kmz")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml", build())
    print(out)
