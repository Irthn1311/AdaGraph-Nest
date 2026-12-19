from collections import Counter
import json
from pathlib import Path
import sys

import pytest

from test_v06_registry import INPUT, PROBLEM, case_record, make_row, write_ledger

CHECKOUT = Path(__file__).resolve().parents[2]
SCRIPTS = CHECKOUT / "scripts/r07"
sys.path.insert(0, str(SCRIPTS))
try:
    import v063_select_cases as selection
finally:
    sys.path.remove(str(SCRIPTS))


@pytest.fixture
def register():
    path = CHECKOUT / "experiments/V063/A3-A4/CASE_REGISTRY.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_frozen_cohorts_reproduce_with_same_historical_facts(register):
    cases = {case["input"]: case for case in register["cases"]}
    expected = register["cohorts"]
    for pool in (cases, dict(reversed(list(cases.items())))):
        selected = selection.choose_cohorts(pool)
        for group in ("C1", "C2", "C3"):
            state, _, names = selected[group]
            assert state == "frozen"
            assert sorted(names) == expected[group]["cases"]
    assert len(cases) == 44
    assert [len(expected[group]["cases"]) for group in ("C1", "C2", "C3")] == [15, 20, 32]
    assert expected["C4"]["state"] == expected["C5"]["state"] == "proposed"
    assert all(case["split"] == "development" and case["input"] == case["id"] + ".json" for case in cases.values())
    assert set(expected["C1"]["cases"]) >= set(selection.C1_ANCHORS)
    assert set(expected["C2"]["strata"].values()) == {2}
    assert Counter(expected["C3"]["strata"].values()) == {3: 8, 4: 2}
    assert expected["C3"]["indexed_exposure"]["no-A1 / no-B2"] == 16
    assert all(sorted(set(expected[a]["cases"]) & set(expected[b]["cases"])) == names
               for pair, names in register["overlap"].items() for a, b in [pair.split("/")])


def test_join_uses_original_digest_and_official_filename(tmp_path):
    case = case_record(tmp_path, "set_000001", INPUT)
    case["metadata"]["problem_digest"] = PROBLEM.problem_digest
    _, row = make_row(tmp_path, case, selection.REFERENCE, 1, n=1)
    row["source_input_path"] = str(tmp_path / case["input"])
    pool = {case["input"]: dict(case, id="agn-archived-id")}
    for case_id in ("set_000001", "agn-archived-id"):
        assert list(selection.join([dict(row, case_id=case_id)], pool, phase="horizon120"))[0][0] == case["input"]
    with pytest.raises(ValueError, match="mismatched"):
        list(selection.join([dict(row, source_input_path="set_000002.json")], pool, phase="horizon120"))
    with pytest.raises(ValueError, match="duplicate"):
        list(selection.join([row, row], pool, phase="horizon120"))


@pytest.mark.parametrize("requested", [["heldout.json"], ["set_000001.json", "set_000001.json"]])
def test_refs_reject_out_of_pool_or_duplicate_before_opening_source(tmp_path, monkeypatch, requested):
    pool = {"set_000001.json": {"input": "must-not-open.json"}}
    monkeypatch.setattr(selection, "read_pool", lambda workspace: (pool, {}))
    registry = {"version": 1, "split": "development", "cohorts": {"C1": {"cases": requested}}}
    with pytest.raises(ValueError, match="outside the locked pool"):
        selection.case_references(tmp_path, registry, "C1")


@pytest.fixture
def archived_retry(tmp_path):
    root = tmp_path / "a2"
    case = case_record(tmp_path, "set_000001", INPUT)
    stage, row = make_row(root, case, selection.REFERENCE, 1, n=2, retry=True)
    stdout = stage / "stdout.bin"
    stdout.write_bytes((stage / "verify-0001/candidate.json").read_bytes())
    row.update(attempt=2, stdout_path=str(stdout))
    write_ledger(root / "runs.jsonl", [row])
    return root, row


def test_replay_ref_uses_exact_original_stdout_and_final_retry(tmp_path, archived_retry):
    root, row = archived_retry
    ref = selection.replay_ref(tmp_path, "b2-team", root, row, PROBLEM, 120)
    assert ref["attempt"] == 2 and ref["n"] == 2
    assert ref["stdout"] == "a2/runs/000001/attempt-02/stdout.bin"
    assert ref["staged_input"] == "a2/runs/000001/attempt-02/input.json"
    assert (tmp_path / ref["stdout"]).read_bytes() == (tmp_path / ref["candidate"]).read_bytes()
    assert ref["candidate_sha256"] == row["output_sha256"]


@pytest.mark.parametrize("filename,match", [
    ("stdout.bin", "original stdout"), ("verify-0001/token.json", "token.json SHA-256"),
    ("input.json", "staged input SHA-256"),
])
def test_replay_ref_rejects_changed_bytes(tmp_path, archived_retry, filename, match):
    root, row = archived_retry
    path = Path(row["input_path"]).parent / filename
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match=match):
        selection.replay_ref(tmp_path, "b2-team", root, row, PROBLEM, 120)


def test_historical_fallback_does_not_read_holdout_phase(tmp_path):
    witness = {"phase": "V06/heldout-qualification", "source": "historical_landscape_receipt"}
    with pytest.raises(ValueError, match="unsupported historical witness"):
        selection.historical_ref(tmp_path, witness, PROBLEM, {})
