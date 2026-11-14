import pytest

from gridtrust.contracts.evidence import load_sources, load_trust_config
from gridtrust.db import connect, migrate
from gridtrust.engine.reliability import agreement_for, apply, beta_update
from gridtrust.lake.registry import get_sources, seed_sources

CFG = load_trust_config()
SRC = load_sources()


def _mean(src, d):
    da, db = d.get(src.id, (0, 0))
    return (src.alpha + da) / (src.alpha + da + src.beta + db)


def test_R018_desk_half_field_full():
    assert beta_update(SRC, ["work_order"], [], "desk", CFG) == {"work_order": (0.5, 0.0)}
    assert beta_update(SRC, [], ["work_order"], "field", CFG) == {"work_order": (0.0, 1.0)}


def test_R018_mapillary_after_desk_reject():
    agree, dis = agreement_for("reject", ["mapillary"], [])
    d = beta_update(SRC, agree, dis, "desk", CFG)
    assert (SRC["mapillary"].alpha, SRC["mapillary"].beta) == (6, 4)
    assert _mean(SRC["mapillary"], d) == pytest.approx(6 / 10.5)
    assert round(_mean(SRC["mapillary"], d), 3) == 0.571


def test_R018_work_order_after_desk_approve():
    agree, dis = agreement_for("approve", ["work_order"], [])
    d = beta_update(SRC, agree, dis, "desk", CFG)
    assert _mean(SRC["work_order"], d) == pytest.approx(8 / 10.5)
    assert round(_mean(SRC["work_order"], d), 4) == 0.7619


def test_R018_field_check_changes_nothing():
    agree, dis = agreement_for("field_check", ["work_order"], ["mapillary"])
    assert (agree, dis) == ([], [])
    assert beta_update(SRC, agree, dis, "desk", CFG) == {}


def test_R018_agreement_sides():
    assert agreement_for("approve", ["a"], ["b"]) == (["a"], ["b"])
    assert agreement_for("reject", ["a"], ["b"]) == (["b"], ["a"])


def test_R018_unknown_source_and_both_sides():
    with pytest.raises(ValueError):
        beta_update(SRC, ["nope"], [], "desk", CFG)
    assert beta_update(SRC, ["work_order"], ["work_order"], "desk", CFG) == {"work_order": (0.5, 0.5)}


def test_R018_apply_persists_and_survives_migrate(testdb):
    seed_sources(testdb)
    with connect(testdb) as conn:
        apply(conn, beta_update(SRC, ["work_order"], ["mapillary"], "field", CFG))
    migrate(testdb)
    s = get_sources(testdb)
    assert s["work_order"].alpha == pytest.approx(SRC["work_order"].alpha + 1.0)
    assert s["mapillary"].beta == pytest.approx(SRC["mapillary"].beta + 1.0)


def test_R018_source_learns_once_per_decision_even_with_many_observations():
    from gridtrust.contracts.evidence import load_sources, load_trust_config
    from gridtrust.engine.reliability import beta_update

    d = beta_update(load_sources(), ["work_order", "work_order", "atr"], [], "desk", load_trust_config())
    assert d == {"work_order": (0.5, 0.0), "atr": (0.5, 0.0)}
