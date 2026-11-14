import pytest

from gridtrust.engine.explain import explain_line

CASES = {
    "gis_prior": {"date": "2020-01-02"},
    "supports": {"source_label": "PIF", "lineage_id": "L-1", "claim": "exists"},
    "contradicts": {"source_label": "PIF", "lineage_id": "L-1", "claim": "position"},
    "refuted": {},
    "accepted": {},
    "discrepancy_moved": {"max_offset_m": 12.34},
    "discrepancy_missing": {},
    "discrepancy_ghost": {},
    "discrepancy_attribute": {"attribute": "material", "gis_value": "Al", "evidence_value": "Cu"},
    "discrepancy_connectivity": {"gis_parent": "A", "evidence_parent": "B"},
    "discrepancy_stale": {"years": 6},
    "imagery_detected": {"n_images": 3, "confidence": 0.88},
    "imagery_absent": {"n_cameras": 2},
    "band": {"band": "green"},
}


@pytest.mark.parametrize("kind,fields", CASES.items())
@pytest.mark.parametrize("lang", ["ro", "en"])
def test_R044_all_kinds_render(kind, fields, lang):
    text = explain_line(kind, lang, **fields)
    assert text and "{" not in text and "}" not in text
    if lang == "ro":
        assert not any(letter in text for letter in "şŞţŢ")


@pytest.mark.parametrize(
    "claim,ro,en",
    [
        ("exists", "existența", "existence"),
        ("position", "poziția", "position"),
        ("connectivity", "conexiunea", "connectivity"),
        ("attribute", "atributele", "attributes"),
    ],
)
@pytest.mark.parametrize("kind", ["supports", "contradicts"])
def test_R044_translates_claims_and_keeps_provenance(kind, claim, ro, en):
    fields = {"source_label": "PIF", "lineage_id": "L-1", "claim": claim}
    assert all(part in explain_line(kind, "ro", **fields) for part in (ro, "PIF", "L-1"))
    assert all(part in explain_line(kind, "en", **fields) for part in (en, "PIF", "L-1"))


@pytest.mark.parametrize("band", ["green", "amber", "red", "grey"])
def test_R044_bands_and_language_fallback(band):
    assert explain_line("band", "ro", band=band)
    assert explain_line("band", "xx", band=band) == explain_line("band", "en", band=band)


def test_R044_unknown_date_and_distance():
    assert "necunoscută" in explain_line("gis_prior", "ro", date=None)
    assert "unknown" in explain_line("gis_prior", "en", date=None)
    for lang in ("ro", "en"):
        assert "12.3 m" in explain_line("discrepancy_moved", lang, max_offset_m=12.34)


@pytest.mark.parametrize("kind,fields", [(kind, fields) for kind, fields in CASES.items() if fields])
def test_R044_missing_required_field_raises(kind, fields):
    for field in fields:
        with pytest.raises(KeyError):
            explain_line(kind, "en", **{key: value for key, value in fields.items() if key != field})
