"""Template-based explanations for trust and discrepancy results."""

TEMPLATES = {
    "ro": {
        "gis_prior": "Ultima actualizare GIS: {date}.",
        "supports": "{source_label} ({lineage_id}) susține {claim} din GIS.",
        "contradicts": "{source_label} ({lineage_id}) contrazice {claim} din GIS.",
        "refuted": "Dovada a fost respinsă și nu mai este luată în calcul.",
        "accepted": "Dovada a fost acceptată.",
        "discrepancy_moved": "Poziția diferă față de GIS cu până la {max_offset_m:.1f} m.",
        "discrepancy_missing": "Elementul apare în dovezi, dar lipsește din GIS.",
        "discrepancy_ghost": "Elementul apare în GIS, dar dovezile indică absența sa.",
        "discrepancy_attribute": (
            "Atributul {attribute} diferă: GIS indică {gis_value}, iar dovada indică {evidence_value}."
        ),
        "discrepancy_connectivity": (
            "Conexiunea diferă: GIS indică {gis_parent}, iar dovada indică {evidence_parent}."
        ),
        "discrepancy_stale": "Datele GIS sunt vechi de {years} ani și nu au dovezi recente.",
        "imagery_detected": "Detectat în imagini ({n_images} cadre, siguranță {confidence:.0%}).",
        "imagery_absent": "Verificat în {n_cameras} cadre stradale; stâlpul nu a fost detectat.",
        "band": "Categoria de încredere este {band}.",
    },
    "en": {
        "gis_prior": "Last GIS update: {date}.",
        "supports": "{source_label} ({lineage_id}) supports the GIS {claim}.",
        "contradicts": "{source_label} ({lineage_id}) contradicts the GIS {claim}.",
        "refuted": "The evidence was refuted and is no longer counted.",
        "accepted": "The evidence was accepted.",
        "discrepancy_moved": "The position differs from GIS by up to {max_offset_m:.1f} m.",
        "discrepancy_missing": "The asset appears in the evidence but is missing from GIS.",
        "discrepancy_ghost": "The asset appears in GIS, but the evidence indicates it is absent.",
        "discrepancy_attribute": (
            "The {attribute} attribute differs: GIS says {gis_value}, "
            "while the evidence says {evidence_value}."
        ),
        "discrepancy_connectivity": (
            "The connection differs: GIS says {gis_parent}, while the evidence says {evidence_parent}."
        ),
        "discrepancy_stale": "The GIS data is {years} years old and has no recent evidence.",
        "imagery_detected": "Detected in imagery ({n_images} frames, confidence {confidence:.0%}).",
        "imagery_absent": "Checked across {n_cameras} street-view frames; pole was not detected.",
        "band": "The trust band is {band}.",
    },
}

CLAIMS = {
    "ro": {
        "exists": "existența",
        "position": "poziția",
        "connectivity": "conexiunea",
        "attribute": "atributele",
    },
    "en": {
        "exists": "existence",
        "position": "position",
        "connectivity": "connectivity",
        "attribute": "attributes",
    },
}
BANDS = {
    "ro": {"green": "verde", "amber": "galbenă", "red": "roșie", "grey": "gri"},
    "en": {"green": "green", "amber": "amber", "red": "red", "grey": "grey"},
}


def explain_line(kind: str, lang: str, **fields: object) -> str:
    """Render one explanation; unknown languages use English."""
    lang = lang if lang in TEMPLATES else "en"
    if kind == "gis_prior" and fields["date"] is None:
        fields["date"] = "necunoscută" if lang == "ro" else "unknown"
    if kind in ("supports", "contradicts"):
        fields["claim"] = CLAIMS[lang][fields["claim"]]
    if kind == "band":
        fields["band"] = BANDS[lang][fields["band"]]
    return TEMPLATES[lang][kind].format(**fields)
