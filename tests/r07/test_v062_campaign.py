from collections import Counter
from pathlib import Path
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts/r07"
sys.path.insert(0, str(SCRIPTS))
try:
    import v062_campaign as campaign
finally:
    sys.path.remove(str(SCRIPTS))


def test_selection_keeps_exposures_strata_and_roles():
    cases = {}
    exposure = {}
    for index in range(44):
        alias = f"case-{index}"
        cases[alias] = {"id": alias, "metadata": {"stratum": f"stratum-{index % 10}",
                                                "role": "diagnostic" if index % 3 == 0 else "stratified"}}
        exposure[alias] = "new_to_a1" if index < 32 else "a1_long"
    selected = campaign.choose_cases(cases, exposure)
    assert selected == campaign.choose_cases(dict(reversed(list(cases.items()))), exposure)
    assert len({row["id"] for row in selected}) == 24
    assert Counter(row["metadata"]["a1_exposure"] for row in selected) == {"new_to_a1": 16, "a1_long": 8}
    assert len({row["metadata"]["stratum"] for row in selected}) == 10
    assert len({row["metadata"]["role"] for row in selected}) == 2


def test_exposure_joins_bytes_even_if_a1_uses_an_official_id():
    cases = {"alternate-label": {"sha256": "digest"}}
    ledger = [{"case_id": "official-id", "input_sha256": "digest"}]
    assert campaign.exposures([("factorial12", ledger)], cases) == {"alternate-label": "a1_short_only"}
    assert campaign.exposures([("horizon300", ledger)], cases) == {"alternate-label": "a1_long"}


def test_challenger_uses_controller_flags_and_fails_for_two_target_policies(tmp_path):
    arm = campaign.challenger_arm("angle-adaptive=shape,adaptive,near-bound", tmp_path / "p.exe")
    assert arm["argv"][-6:] == ["--reserve", "shape", "--angle-policy", "adaptive", "--target-policy", "near-bound"]
    with pytest.raises(ValueError, match="challenger must be"):
        campaign.challenger_arm("bad=shape,near-bound,linear", tmp_path / "p.exe")


def test_private_output_refuses_source_archive(tmp_path):
    with pytest.raises(ValueError, match="private manifests"):
        campaign.private_output(tmp_path, tmp_path / "experiments/V061/A0-A1/CASE_MANIFEST.json")
