from fractions import Fraction
from pathlib import Path
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts/r07"
sys.path.insert(0, str(SCRIPTS))
try:
    import v062_evidence as evidence
finally:
    sys.path.remove(str(SCRIPTS))


def score(case, arm, n, status="valid"):
    area = 9_000_000 - n * 10
    return {"case": case, "seed": 106101, "arm": arm, "n": n, "status": status,
            "wa": (Fraction(area), Fraction(area)), "wall_seconds": 2.0,
            "gain_seconds": None, "working_set_bytes": None}


def test_pairs_keep_empty_and_penalty_distinct_and_exact():
    result = evidence.group_scores([score("a", "first", 1), score("b", "first", 0),
                                    score("a", "second", 0, "timeout"), score("b", "second", 0)], {
        "first": "arm-01", "second": "arm-02"})
    assert result["arms"]["arm-02"]["penalties"] == 1
    assert result["arms"]["arm-02"]["valid_empty"] == 1
    pair, = result["paired"]
    assert (pair["wins"], pair["ties"], pair["losses"]) == (1, 1, 0)
    assert pair["wa_upper_endpoint_delta_mm2"] == "-10"


def test_public_group_rejects_missing_pair():
    with pytest.raises(ValueError, match="not paired"):
        evidence.group_scores([score("a", "first", 1)], {"first": "arm-01", "second": "arm-02"})


def test_only_fresh_terminal_budgets_count_and_equal_witness_is_retained():
    before = evidence.bks_overlay(["a"], [{"alias": "a", "budget_seconds": 15, "n": 3},
                                         {"alias": "a", "budget_seconds": 120, "n": 5, "origin": "old"}])
    after = evidence.bks_overlay(["a"], [{"alias": "a", "budget_seconds": 120, "n": 5, "origin": "new"},
                                        {"alias": "a", "budget_seconds": 300, "n": 9}], incumbent=before)
    row = after["a"]
    assert row["fresh_120s"]["origin"] == row["terminal_le_120s"]["origin"] == "old"
    assert row["terminal_gt_120s"]["n"] == 9
    assert row["short_le_15s"]["n"] == 3
