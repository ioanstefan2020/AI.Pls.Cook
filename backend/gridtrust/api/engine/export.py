"""R-035: export human-approved proposals, never modify the official GIS."""

from fastapi import APIRouter

from gridtrust.db import connect

router = APIRouter()
OPERATIONS = {
    "moved": "update",
    "attribute_mismatch": "update",
    "connectivity_mismatch": "update",
    "missing_in_gis": "insert",
    "ghost_in_gis": "delete",
}


@router.get("/export/changeset")
def get_changeset() -> dict:
    with connect() as conn:
        rows = conn.execute(
            """
            select d.id, d.kind, d.asset_id, d.proposed_change,
                   decision.id as decision_id,
                   coalesce(evidence.provenance, '[]'::jsonb) as provenance
            from gold.discrepancies d
            join lateral (
                select id, outcome, role from gold.decisions
                where discrepancy_id = d.id
                order by seq desc limit 1
            ) decision on decision.outcome = 'approve' and decision.role in ('reviewer', 'field')
            left join lateral (
                select jsonb_agg(jsonb_build_object(
                    'source_id', o.source_id, 'uri', o.raw_ref->'uri', 'snippet', o.raw_ref->'snippet'
                ) order by o.id) as provenance
                from silver.observations o where o.id = any(d.supporting)
            ) evidence on true
            where d.status = 'approved' and d.kind = any(%s)
            order by d.id
            """,
            (list(OPERATIONS),),
        ).fetchall()
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": (
                    None
                    if row["kind"] == "attribute_mismatch"
                    else (row["proposed_change"] or {}).get("geometry")
                ),
                "properties": {
                    "op": OPERATIONS[row["kind"]],
                    "asset_id": row["asset_id"],
                    "discrepancy_id": row["id"],
                    "decision_id": row["decision_id"],
                    "provenance": row["provenance"],
                },
            }
            for row in rows
        ],
    }
