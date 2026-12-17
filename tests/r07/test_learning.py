import json
import os
import subprocess
import sys
from hashlib import sha256

import pytest

from adagraph_nest.r07.adaptive import Action, Policy
from adagraph_nest.r07.learning import _actions, _digest, fit_model, load_model


def _features(engine="D0", horizon=3.0, prefer_source=False):
    return {
        "engine": engine, "target_k": 2, "prefer_source": prefer_source,
        "slice_seconds": horizon, "target_gap": 1, "n": 1, "upper": None,
        "gap_to_bound": None, "kit_area_fraction": 0.16, "piece_types": 3,
        "kit_pieces": 6, "circle_fraction": 0.25, "vertex_count": 15,
        "seconds_remaining": 4, "elapsed_fraction": 0.25, "available_source_n": None,
    }


def _wrap(event, action_id, elapsed):
    return {
        "stderr_line": 1, "action_id": action_id, "outer_elapsed_seconds": 1 + elapsed,
        "action_elapsed_seconds": elapsed, "solver_elapsed_seconds": event.get("elapsed_seconds"),
        "reported": event,
    }


def _action(action_id, *, seconds, gain=0, gain_at=None, engine="D0",
            prefer_source=False, reported_censor=False, finish=True):
    at = 100 + action_id * 10
    staging = 0.02
    dispatch = {
        "event": "dispatch", "engine": engine, "action_id": action_id, "target_k": 2,
        "policy_features": _features(engine, prefer_source=prefer_source),
        "selected_at": at, "at": at + staging, "policy_profile": "E2", "propensity": 0.25,
        "eligible_action_count": 4,
    }
    events = [_wrap(dispatch, action_id, 0)]
    if gain_at is not None:
        verification = {
            "event": "verification", "header": {"action_id": action_id},
            "outcome": "committed", "b_before": 1, "b_after": 1 + gain,
            "at": at + gain_at, "elapsed_seconds": gain_at + 1,
        }
        events.append(_wrap(verification, action_id, gain_at - staging))
    if finish:
        outcome = {
            "event": "action_outcome", "action_id": action_id, "gain": gain,
            "seconds": seconds, "censored": reported_censor, "time_to_gain": gain_at,
        }
        events.append(_wrap(outcome, action_id, seconds - staging))
    return events


def _jsonl(rows):
    return b"".join(json.dumps(row).encode() + b"\n" for row in rows)


def _run(root, number, family, rows=None, *, split="development"):
    case_id = f"synthetic-case-{number}"
    record = {
        "run": number, "family": family, "split": split, "mode": "anytime",
        "status": "valid", "trace_gain_chain": "consistent", "trace_truncated": False,
        "case_id": case_id, "arm_id": "E2", "seed": 11,
        "input_sha256": sha256(case_id.encode()).hexdigest(), "problem_digest": case_id,
    }
    if rows is not None:
        path = root / "runs" / f"{number:06d}" / "timeline.jsonl"
        path.parent.mkdir(parents=True)
        raw = _jsonl(rows)
        path.write_bytes(raw)
        record["timeline_sha256"] = sha256(raw).hexdigest()
        record["timeline_path"] = "/original/machine/absent/timeline.jsonl"
    with (root / "runs.jsonl").open("ab") as ledger:
        ledger.write(_jsonl([record]))
    return record


@pytest.fixture
def campaign(tmp_path):
    root = tmp_path / "harness"
    root.mkdir()
    _run(root, 1, "train-family", [
        *_action(1, seconds=1.8, gain=2, gain_at=0.65),
        *_action(2, seconds=3.25),
        *_action(3, seconds=0.18, reported_censor=True),
        *_action(4, seconds=1.0, finish=False),
        *_action(5, seconds=0.9, engine="D2"),
    ])
    _run(root, 2, "cal-family", [
        *_action(1, seconds=0.45, gain=1, gain_at=0.41),
        *_action(2, seconds=6),
        *_action(3, seconds=1, engine="D4"),
    ])
    _run(root, 3, "hold-family", split="heldout")
    family_path = tmp_path / "families.json"
    family_path.write_text(json.dumps({
        "version": 1,
        "families": {"train-family": "train", "cal-family": "calibration", "hold-family": "heldout"},
    }))
    return root, family_path


def test_fit_freezes_support_and_exact_exposure(campaign, tmp_path):
    root, families = campaign
    output = tmp_path / "frozen.json"
    model = fit_model([root], families, output)
    trace = json.loads(output.read_bytes())["evidence"]
    assert {t["family"] for t in trace["timelines"]} == {"train-family", "cal-family"}
    assert trace["development"]["train"] == {
        "actions": 4, "verified_gains": 1, "reported_censor_flags": 1,
        "min_propensity": 0.25, "likelihood_events": 1, "likelihood_actions": 4,
        "likelihood_exposure_seconds": pytest.approx(0.65 + 3 + 0.18 + 0.9),
    }
    cal = trace["development"]["calibration"]
    assert cal["actions"] == 3 and cal["likelihood_actions"] == 2
    assert cal["likelihood_exposure_seconds"] == pytest.approx(0.41 + 3)
    loaded = load_model(output, expected_evidence_digest=model.evidence_digest)
    assert loaded == model
    p = loaded(_features(horizon=0.7))
    assert 0 < p < loaded(_features(horizon=1.4)) < 1
    assert loaded.expected_gain(_features(horizon=0.7)) == pytest.approx(2 * p)
    assert loaded.expected_gain(_features("D2", horizon=0.85)) is None
    for phase, forecast in (
        ("before", -__import__("math").expm1(__import__("math").log1p(-loaded(_features())) / loaded.calibration)),
        ("after", loaded(_features())),
    ):
        metrics = trace["calibration_metrics"][phase]
        assert metrics["events"] == 1 and metrics["at_risk_actions"] == 2
        assert metrics["requested_horizon_observable_actions"] == 2
        assert metrics["requested_horizon_exclusions"] == {"unsupported_horizon_or_source": 1}
        assert metrics["observable_only_brier_score"] == pytest.approx(
            ((1 - forecast) ** 2 + forecast ** 2) / 2
        )
        assert metrics["observable_only_reliability"][0]["mean_prediction"] == pytest.approx(forecast)
    for unsupported in (_features("D4"), _features(horizon=3.26), _features(prefer_source=True)):
        with pytest.raises(ValueError):
            loaded(unsupported)
    with pytest.raises(ValueError, match="shared adaptive feature"):
        loaded({**_features(), "case_id": "not a model feature"})
    data = output.read_bytes()
    with pytest.raises(FileExistsError):
        fit_model([root], families, output)
    assert output.read_bytes() == data


def test_frozen_pins_detect_tampering(campaign, tmp_path):
    root, families = campaign
    output = tmp_path / "model.json"
    fit_model([root], families, output)
    with pytest.raises(ValueError, match="evidence digest"):
        load_model(output, expected_evidence_digest="0" * 64)
    artifact = json.loads(output.read_bytes())
    artifact["model"]["calibration"] = 99
    output.write_text(json.dumps(artifact))
    with pytest.raises(ValueError, match="model digest"):
        load_model(output)


def test_heldout_content_does_not_change_model(campaign, tmp_path):
    root, families = campaign
    before = fit_model([root], families, tmp_path / "before.json")
    path = root / "runs" / "000003" / "timeline.jsonl"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"invalid data that must never be read")
    after = fit_model([root], families, tmp_path / "after.json")
    assert after == before
    ledger = root / "runs.jsonl"
    rows = [json.loads(line) for line in ledger.read_bytes().splitlines()]
    rows[2]["problem_digest"] = rows[0]["problem_digest"]
    ledger.write_bytes(_jsonl(rows))
    with pytest.raises(ValueError, match="crosses the heldout split"):
        fit_model([root], families, tmp_path / "duplicate.json")


def test_harness_digest_and_family_overlap_are_checked(campaign, tmp_path):
    root, families = campaign
    output = tmp_path / "model.json"
    path = root / "runs" / "000001" / "timeline.jsonl"
    raw = path.read_bytes()
    path.write_bytes(raw + b"\n")
    with pytest.raises(ValueError, match="timeline digest mismatch"):
        fit_model([root], families, output)
    path.write_bytes(raw)
    ledger = root / "runs.jsonl"
    rows = [json.loads(line) for line in ledger.read_bytes().splitlines()]
    rows[1]["problem_digest"] = rows[0]["problem_digest"]
    ledger.write_bytes(_jsonl(rows))
    with pytest.raises(ValueError, match="multiple families"):
        fit_model([root], families, output)
    assert not output.exists()


def test_positive_label_requires_originating_committed_verification():
    rows = _action(2, seconds=2, gain=1)
    with pytest.raises(ValueError, match="differs from first committed"):
        list(_actions(_jsonl(rows)))
    rows = _action(2, seconds=2, gain=1, gain_at=1)
    rows[1]["reported"]["header"]["action_id"] = 1
    with pytest.raises(ValueError, match="inconsistent timeline action ID"):
        list(_actions(_jsonl(rows)))


def test_delayed_commit_and_selection_staging_use_the_correct_clock():
    first = _action(1, seconds=2, gain=1, gain_at=1)
    second = _action(2, seconds=0.2)
    rows = [first[0], *second, *first[1:]]
    assert [a.seconds for a in _actions(_jsonl(rows))] == [1, 0.2]
    first[0]["reported"].pop("selected_at")
    assert [a.seconds for a in _actions(_jsonl(rows))] == [1, 0.2]
    first[-1]["reported"]["time_to_gain"] = 0.5
    with pytest.raises(ValueError, match="outcome and verification clocks disagree"):
        list(_actions(_jsonl(rows)))


def test_cli_loadable_artifact_and_finite_predictions(campaign, tmp_path):
    root, families = campaign
    output = tmp_path / "from-cli.json"
    result = subprocess.run([
        sys.executable, "-m", "adagraph_nest.r07.learning",
        "--harness-dir", os.fspath(root), "--families", os.fspath(families),
        "--output", os.fspath(output), "--bin-seconds", "0.25", "--max-seconds", "4",
    ], capture_output=True, check=True)
    pins = json.loads(result.stdout)
    model = load_model(output, expected_evidence_digest=pins["evidence_digest"])
    assert model.model_digest == pins["model_digest"]
    assert 0.0 < model(_features()) <= 1.0


def test_decision_guard_counts_gains_by_query_horizon_and_preserves_source_modes(campaign, tmp_path):
    root, families = campaign
    train = [
        _action(1, seconds=0.5, gain=1, gain_at=0.25, prefer_source=True),
        _action(2, seconds=1.1, gain=3, gain_at=0.9, prefer_source=True),
        _action(3, seconds=2, prefer_source=True),
        _action(4, seconds=0.1, reported_censor=True, prefer_source=True),
        _action(5, seconds=2.2, gain=4, gain_at=2.1, prefer_source=True),
    ]
    cal = [_action(1, seconds=0.35, prefer_source=True)]
    for rows in train + cal:
        rows[0]["reported"]["policy_features"].update(source_mode="shared", slice_seconds=2.0)
    _run(root, 4, "train-family", [row for rows in train for row in rows])
    _run(root, 5, "cal-family", cal[0])
    output = tmp_path / "frozen.json"
    fit_model([root], families, output)
    model = load_model(output)
    features = {**_features(horizon=1.0, prefer_source=True), "source_mode": "shared"}
    estimate = model.decision_estimate(features)
    assert estimate["training_gains"] == 2 and estimate["known_training_outcomes"] == 4
    assert estimate["conditional_mean_gain"] == 2.0
    assert estimate["conditional_gain_standard_error"] == 1.0
    assert estimate["expected_gain_per_second"] == pytest.approx(2 * model(features))
    low, high = estimate["probability_hazard_sensitivity_interval"]
    assert low < model(features) < high
    with pytest.raises(ValueError, match="insufficient observed outcomes"):
        model.decision_estimate({**features, "slice_seconds": 0.5})
    with pytest.raises(ValueError, match="lack training exposure"):
        model.decision_estimate({**features, "source_mode": "own"})
    with pytest.raises(ValueError, match="target gap"):
        model.decision_estimate({**features, "target_gap": 2, "target_k": 3})
    with pytest.raises(ValueError, match="exceeds observed training exposure"):
        model.decision_estimate({**features, "slice_seconds": 2.1})
    decision = Policy("E3", 1, model).choose((Action("D0", 2, True, 1.0, "shared"),), features)
    assert decision.model_estimate["expected_gain_per_second"] == estimate["expected_gain_per_second"]
    evidence = json.loads(output.read_bytes())["evidence"]
    assert evidence["calibration_metrics"]["after"]["requested_horizon_exclusions"] == {
        "unsupported_horizon_or_source": 1, "censored_before_horizon": 1,
    }


def test_exploration_trace_checks_chosen_probability_against_offered_menu():
    rows = _action(1, seconds=2)
    dispatch = rows[0]["reported"]
    chosen = {"engine": "D0", "target_k": 2, "prefer_source": False, "slice_seconds": 3.0}
    dispatch.update(
        offered_actions=[chosen, {**chosen, "engine": "D2"}, chosen],
        exploration_rate=0.5, exploration_selected=True, action_probabilities=[0.25, 0.75],
    )
    assert list(_actions(_jsonl(rows)))[0].explored
    dispatch["action_probabilities"].reverse()
    with pytest.raises(ValueError, match="chosen propensity disagrees"):
        list(_actions(_jsonl(rows)))


def test_v1_artifact_and_additive_source_feature_keep_original_probability(tmp_path):
    output = tmp_path / "legacy.json"
    evidence = {"legacy": True}
    payload = {
        "arms": [["D0", False]], "support": [3.0], "gain_means": [2.0],
        "scales": [1.0] * 14, "width": 1.0, "bins": 3, "intercept": 0.0,
        "weights": [0.0] * 32, "calibration": 1.0,
    }
    fmt = "agn.r07.e3.v1"
    pin = _digest(evidence)
    output.write_text(json.dumps({
        "format": fmt, "evidence": evidence, "evidence_digest": pin, "model": payload,
        "model_digest": _digest([fmt, pin, payload]),
    }))
    model = load_model(output, expected_evidence_digest=pin)
    features = _features(horizon=1.0)
    assert model(features) == pytest.approx(0.6321205588)
    assert model({**features, "source_mode": "cold"}) == model(features)
    decision = Policy("E3", 0, model).choose((Action("D0", 2, False, 1.0, "cold"),), features)
    assert decision.prior_probability == model(features)
    assert decision.model_estimate is None



def test_variant_aware_fit_uses_targeted_support_and_preserves_v04_fallback(campaign, tmp_path):
    root, families = campaign
    old_model = fit_model([root], families, tmp_path / "v04.json")
    prior = old_model(_features(horizon=1))
    assert load_model(tmp_path / "v04.json")(_features(horizon=1)) == prior
    variant = Action("D6", 2, False, 1, variant="ils")
    for profile in ("E3", "E4"):
        controller = Policy(profile, 12, old_model, context_actions=True)
        fallback = controller.choose((variant,), {"n": 1})
        assert fallback.reason == f"{profile.lower()}_model_unsupported_e1"
        assert fallback.action == variant and fallback.prior_probability is None

    def trace(number, mode, **kwargs):
        rows = _action(number, engine="D6", **kwargs)
        dispatch = rows[0]["reported"]
        dispatch["variant"] = mode
        dispatch["policy_features"]["variant"] = mode
        dispatch["action_probabilities"] = [0.25, 0.75]
        dispatch["offered_actions"] = [
            {"engine": "D6", "target_k": 2, "prefer_source": False, "slice_seconds": 3.0,
             "source_mode": None, "variant": option} for option in (mode, "grid")
        ]
        return rows

    target = tmp_path / "targeted"
    target.mkdir()
    _run(target, 11, "train-family", [
        *trace(1, "base", seconds=1.4, gain=1, gain_at=0.7),
        *trace(2, "base", seconds=2.7),
        *trace(3, "ils", seconds=1.5, gain=3, gain_at=0.6),
        *trace(4, "ils", seconds=2.7),
        *trace(5, "ils", seconds=0.1, reported_censor=True),
    ])
    _run(target, 12, "cal-family", [
        *trace(1, "base", seconds=1.8),
        *trace(2, "ils", seconds=1.5, gain=2, gain_at=0.7),
    ])

    output = tmp_path / "v05.json"
    fit_model([target], families, output, action_variants=True,
              min_support_actions=2, min_support_gains=1)
    assert json.loads(output.read_bytes())["format"] == "agn.r07.e3.v3"
    model = load_model(output)
    base = {**_features(engine="D6", horizon=1.0), "variant": "base"}
    ils = {**base, "variant": "ils"}
    assert model.decision_estimate(base)["conditional_mean_gain"] == 1.0
    estimate = model.decision_estimate(ils)
    assert estimate["conditional_mean_gain"] == 3.0
    assert estimate["known_training_outcomes"] == 2
    with pytest.raises(ValueError, match="training exposure"):
        model(ils | {"variant": "grid"})
    with pytest.raises(ValueError, match="explicit D6 variant"):
        model(_features(engine="D6", horizon=1))
    with pytest.raises(ValueError, match="feature schema"):
        fit_model([target], families, tmp_path / "ambiguous.json")


def test_variant_outcome_requires_matching_dispatch_and_offered_action():
    rows = _action(1, engine="D6", seconds=2.0)
    dispatch = rows[0]["reported"]
    with pytest.raises(ValueError, match="explicit D6 variant"):
        list(_actions(_jsonl(rows), action_variants=True))
    dispatch["variant"] = "ils"
    dispatch["policy_features"]["variant"] = "base"
    with pytest.raises(ValueError, match="dispatch variant"):
        list(_actions(_jsonl(rows), action_variants=True))
