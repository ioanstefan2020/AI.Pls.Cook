"""R-003 sample profiling: layers, CRS, fields, null rates, id and date fields (T-01)."""

from pathlib import Path

from gridtrust.ingest.kml import parse_description, read_kml
from gridtrust.ingest.profile import profile_file, to_markdown

KMZ = Path(__file__).with_name("sample_like.kmz")


def test_r003_reads_kmz_folders_and_geometries():
    pms = read_kml(KMZ)
    assert len(pms) == 13
    folders = {p.folder for p in pms}
    assert "Plecare A / serie 6" in folders and "Plecare B / LES" in folders
    les = next(p for p in pms if p.folder == "Plecare B / LES")
    assert les.geometry["type"] == "GeometryCollection" and len(les.geometry["geometries"]) == 6


def test_r003_description_table_parsed():
    html = "<table><tr><td>Tip:</td><td>LEA</td></tr><tr><td>Lungime</td><td></td></tr></table>"
    assert parse_description(html) == {
        "Tip": "LEA",
        "Lungime": "",
    }


def test_r003_profile_counts_fields_nulls_and_lengths():
    layers = profile_file(KMZ)
    lea_a = layers["Plecare A / LEA"]
    assert lea_a.count == 3
    assert lea_a.fields["Lungime"].null_rate == 1 / 3
    assert set(lea_a.fields) == {"Tip", "Sectiune", "Lungime"}
    assert 180 < lea_a.length_m < 195  # 2 x ~80 m + a ~27 m drop, measured in EPSG:3844
    les = layers["Plecare B / LES"]
    assert les.geom_types["Multi(LineStringx6)"] == 1


def test_r003_markdown_reports_crs_and_layers():
    md = to_markdown(str(KMZ), profile_file(KMZ))
    assert "EPSG:4326" in md and "| Plecare A / LEA | 3 |" in md and "null rate" in md
