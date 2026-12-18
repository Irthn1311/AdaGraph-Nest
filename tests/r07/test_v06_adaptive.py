import json

import pytest

from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.v06_adaptive import Action, Context, Policy, geometry_features, outcome_at_horizon
from adagraph_nest.r07.v06_adapt_fit import fit_model, load_model


D6 = Action("D6", 1, 2, variant="ils")
PACKING = Action("Packing", 1, 2, variant="v05-fixed")
START = Context(0, 10, 8)


def test_learned_online_requires_a_completed_label_and_resets_between_invocations():
    class Frozen:
        def score(self, action, context):
            return 0.2 if action == D6 else 0.19

    policy = Policy("learned-online", 3, model=Frozen())
    first = policy.choose((D6, PACKING), START)
    assert first.action == D6
    policy.observe(first, gain=0, seconds=1, censored=True)
    second = policy.choose((D6, PACKING), START)
    assert second.action == D6
    policy.observe(second, gain=0, seconds=2, censored=False)
    assert policy.choose((D6, PACKING), START).action == PACKING
    assert Policy("learned-online", 3, model=Frozen()).choose((D6, PACKING), START).action == D6


def test_geometry_features_only_use_input_shape_and_quantity():
    problem = parse(b'{"L":6000,"W":1500,"pieces":[{"id":"secret","quantity":2,"radius":1},'
                    b'{"id":"poly","quantity":1,"vertices":[[0,0],[1,0],[1,1],[0,1]]}]}')
    geometry = geometry_features(problem)
    assert geometry.kit_pieces == 3
    assert geometry.piece_types == 2
    assert geometry.circle_fraction == pytest.approx(2 / 3)
    assert geometry.vertex_count == 4
    assert geometry.sheet_aspect == 4
    decision = Policy("static", 0).choose((D6,), Context(0, 8, 4, geometry, 512 << 20))
    assert "secret" not in json.dumps(decision.as_dict())
    assert problem.problem_digest not in json.dumps(decision.as_dict())


@pytest.mark.parametrize("context, option", [
    (Context(1, 10, 8), D6),
    (Context(0, 0, 8), PACKING),
    (Context(0, 10, 1), D6),
])
def test_policy_rejects_an_invalid_parent_menu(context, option):
    with pytest.raises(ValueError, match="mask"):
        Policy("static", 0).choose((option,), context)


def test_static_preserves_preference_and_policy_enforces_chronology():
    static = Policy("static", 3)
    choice = static.choose((PACKING, D6, PACKING), START)
    assert choice.action == PACKING
    assert choice.action_probabilities == (1, 0)
    with pytest.raises(ValueError, match="serial"):
        static.choose((D6,), START)
    static.observe(choice, gain=1, seconds=1, censored=False, time_to_gain=0.5)
    with pytest.raises(ValueError, match="exactly once"):
        static.observe(choice, gain=1, seconds=1, censored=False, time_to_gain=0.5)
    with pytest.raises(ValueError, match="incumbent"):
        static.choose((D6,), START)


def test_bandit_samples_distinct_actions_with_exact_seeded_marginals():
    def draws(seed):
        policy = Policy("bandit", seed, exploration_rate=0.3)
        history = []
        for _ in range(12):
            decision = policy.choose((D6, D6, PACKING), START)
            assert decision.action_probabilities[decision.preferred_index] == pytest.approx(0.85)
            assert decision.action_probabilities[1 - decision.preferred_index] == pytest.approx(0.15)
            assert decision.propensity == decision.action_probabilities[decision.selected_index]
            history.append(decision.action)
            policy.observe(decision, gain=0, seconds=1, censored=True)
        return history

    assert draws(17) == draws(17)
    assert set(draws(17)) == {D6, PACKING}
    assert Policy("bandit", 17).choose((D6, PACKING), START).action == D6


@pytest.mark.parametrize("gain,seconds,censored,at,label", [
    (0, 0.5, True, None, None),
    (0, 2, True, None, 0),
    (0, 0.5, False, None, 0),
    (2, 1.5, True, 1, 2),
    (2, 2.25, False, 2.25, 0),
])
def test_censoring_and_verified_attribution_at_horizon(gain, seconds, censored, at, label):
    assert outcome_at_horizon(D6, gain=gain, seconds=seconds, censored=censored, time_to_gain=at) == label


def _attempt(action, *, n=0, start=0, stop=1.5, censored=False, commits=()):
    context = Context(n, 10, 8)
    menu = (action, PACKING if action.engine == "D6" else D6)
    decision = Policy("static", 0).choose(menu, context)
    return {
        "decision": decision.as_dict(),
        "started_at": start,
        "ended_at": stop,
        "censored": censored,
        "commits": [{"at": at, "n": kits} for at, kits in commits],
    }


def _run(run_id, family, job, attempt, *, n=0):
    return {
        "run_id": run_id, "family": family, "job": job,
        "split": "development", "verified_n": n, "attempts": [attempt],
    }


def _write_fixture(tmp_path, *, group_by="family"):
    train_a = _run("one", "fa", "job-a", _attempt(D6, commits=[(0.5, 2), (1, 3)]), n=3)
    train_b = _run("two", "fa", "job-b", _attempt(D6, censored=True))
    train_c = _run("three", "fa", "job-b", _attempt(D6, stop=2.5, commits=[(2.25, 2)]), n=2)
    train_d = _run("four", "fa", "job-a", _attempt(PACKING))
    train_e = _run("five", "fa", "job-b", _attempt(PACKING))
    cal_family = "fb" if group_by == "family" else "fa"
    calibration = _run("six", cal_family, "job-c", _attempt(D6, commits=[(1, 1)]), n=1)
    heldout = {"split": "heldout", "attempts": "malformed sealed data"}
    runs = [train_a, train_b, train_c, train_d, train_e, calibration, heldout]
    groups = {"fa": "train", "fb": "calibration", "sealed": "heldout"}
    if group_by == "job":
        groups = {"job-a": "train", "job-b": "train", "job-c": "calibration"}
    manifest = tmp_path / "groups.json"
    manifest.write_text(json.dumps({"version": 1, "group_by": group_by, "groups": groups}), encoding="utf8")
    return runs, manifest, tmp_path / "runs.jsonl", tmp_path / "model.json"


def _write_rows(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf8")


@pytest.mark.parametrize("group_by", ["family", "job"])
def test_grouped_fit_verifies_censoring_support_and_integrates(group_by, tmp_path):
    runs, groups, ledger, output = _write_fixture(tmp_path, group_by=group_by)
    _write_rows(ledger, runs)
    envelope = fit_model([ledger], groups, output, min_observed=2)
    artifact = envelope["payload"]
    assert artifact["train"]["gain_by_horizon"] == 1
    assert artifact["train"]["first_gain_after_horizon"] == 1
    assert artifact["train"]["unknown_at_horizon"] == 1
    assert artifact["train"]["without_full_menu_overlap"] == 5
    assert artifact["calibration"]["supported_observed"] == 1
    assert artifact["calibration"]["supported_menus"] == 1
    assert artifact["runs"]["heldout_skipped"] == 1

    # The first action committed 2 kits then 3 total, so its first gain is 2.
    # Equal weight to job-a and job-b gives a one-kit lower mean per 2s slice.
    model = load_model(output, expected_evidence_digest=artifact["evidence_digest"])
    assert model.score(D6, START) == 0.5
    assert model.score(PACKING, START) == 0
    assert model.score(Action("D6", 1, 1, variant="ils"), START) is None
    assert model.score(D6, Context(0, 10, 8, memory_limit_bytes=128 << 20)) is None
    policy = Policy("learned", 1, model=model)
    choice = policy.choose((PACKING, D6), START)
    assert choice.action == D6
    assert choice.reason == "learned"
    policy.observe(choice, gain=0, seconds=1, censored=True)
    choice = policy.choose((PACKING, Action("D6", 1, 1)), START)
    assert choice.action == PACKING
    assert choice.reason == "missing_support_static"

    assert "job-a" not in output.read_text(encoding="utf8")
    _write_rows(ledger, [*reversed(runs[:-1]), {"split": "heldout", "verified_n": "unused"}])
    output_again = output.with_name("again.json")
    fit_model([ledger], groups, output_again, min_observed=2)
    assert output.read_bytes() == output_again.read_bytes()
    with pytest.raises(ValueError, match="digest"):
        load_model(output, expected_evidence_digest="wrong")
    envelope["payload"]["version"] = "tampered"
    output.write_text(json.dumps(envelope), encoding="utf8")
    with pytest.raises(ValueError, match="digest"):
        load_model(output)


def test_insufficient_or_heavily_censored_training_disables_learned_scope(tmp_path):
    runs, groups, ledger, output = _write_fixture(tmp_path)
    _write_rows(ledger, runs)
    fit_model([ledger], groups, output, min_observed=2, max_unknown_fraction=0.2)
    model = load_model(output)
    assert model.score(D6, START) is None
    assert model.score(PACKING, START) == 0


@pytest.mark.parametrize("defect,match", [
    ("overlap", "overlap"),
    ("stale", "stale incumbent"),
    ("future", "outside attributed attempt"),
    ("forged_mass", "propensities"),
    ("duplicate", "duplicate run"),
    ("aliased_job", "multiple families"),
    ("final_discrepancy", "reconcile"),
])
def test_fit_refuses_unreconciled_development_evidence(tmp_path, defect, match):
    runs, groups, ledger, output = _write_fixture(tmp_path)
    first_run = runs[0]
    if defect == "overlap":
        first_run["attempts"].append(_attempt(D6, start=0.8, stop=2))
    elif defect == "stale":
        first_run["attempts"].append(_attempt(D6, start=1.5, stop=2))
    elif defect == "future":
        first_run["attempts"][0]["commits"][-1]["at"] = 5
    elif defect == "forged_mass":
        first_run["attempts"][0]["decision"]["action_probabilities"] = [0.75, 0.25]
    elif defect == "duplicate":
        runs.append(first_run)
    elif defect == "aliased_job":
        runs[-2]["job"] = first_run["job"]
    else:
        first_run["verified_n"] = 2
    _write_rows(ledger, runs)
    with pytest.raises(ValueError, match=match):
        fit_model([ledger], groups, output)
    assert not output.exists()
