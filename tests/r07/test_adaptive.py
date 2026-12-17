import json

import pytest

from adagraph_nest.r07.adaptive import FEATURE_KEYS, Action, Policy


COLD = Action("D0", 5, False, 2.0)
WARM = Action("D0", 5, True, 2.0)
OTHER = Action("D6", 5, False, 2.0)
CONTEXT = {"n": 4, "seconds_remaining": 12, "available_source_n": 4}


def test_static_control_and_rule_choose_from_same_mask():
    jump = Action("D6", 7, False, 2.0)
    menu = (jump, COLD, WARM)
    static = Policy("E0", 1)
    rules = Policy("E1", 1)
    assert static.choose(menu, CONTEXT).action == jump
    assert rules.choose(menu, CONTEXT).action == WARM
    cold_context = {**CONTEXT, "available_source_n": None}
    assert rules.choose(menu, cold_context).action == COLD
    assert rules.choose((jump, COLD), CONTEXT).action == COLD
    assert rules.choose((jump,), CONTEXT).action == jump
    with pytest.raises(ValueError, match="empty"):
        rules.choose((), CONTEXT)


def test_rules_diversify_only_after_observed_action_and_use_remaining_time():
    rules = Policy("E1", 1)
    short = Action("D0", 5, False, 1.0)
    tight = {**CONTEXT, "seconds_remaining": 2}
    menu = (COLD, short, OTHER)
    decision = rules.choose(menu, tight)
    assert decision.action == short
    assert rules.choose(menu, tight) == decision
    rules.observe(decision, gain=0, seconds=0.5, censored=True)
    assert rules.choose(menu, tight).action == OTHER
    assert rules.choose(menu, {**tight, "n": 3}).action == short


def test_e2_has_seeded_full_support_and_marginal_propensity():
    menu = (COLD, WARM, OTHER, WARM)
    first = Policy("E2", 100)
    second = Policy("E2", 100)
    sampled = [first.choose(menu, CONTEXT) for _ in range(80)]
    assert sampled == [second.choose(menu, CONTEXT) for _ in sampled]
    assert {decision.action for decision in sampled} == {COLD, WARM, OTHER}
    explored_greedy = False
    for decision in sampled:
        assert decision.propensity == pytest.approx(0.25 / 3 + 0.75 * (decision.action == WARM))
        if decision.action == WARM and decision.reason == "e2_explore":
            explored_greedy = True
    assert explored_greedy
    assert first.choose((OTHER,), CONTEXT).propensity == 1.0


def test_e2_reward_uses_verified_gain_and_cost_with_context():
    policy = Policy("E2", 0)
    observation = dict(CONTEXT, available_source_n=None)
    cold = policy.choose((COLD,), observation)
    other = policy.choose((OTHER,), observation)
    policy.observe(cold, gain=2, seconds=4.0, censored=False)
    policy.observe(other, gain=1, seconds=0.8, censored=True)
    assert policy.choose((COLD, OTHER), observation).action == OTHER
    # Zero censored gain must leave the previously observed rate intact.
    policy.observe(policy.choose((OTHER,), observation), gain=0, seconds=10.0, censored=True)
    assert policy.choose((COLD, OTHER), observation).action == OTHER
    # An uncensored zero with the same duration does add observed cost.
    policy.observe(policy.choose((OTHER,), observation), gain=0, seconds=10.0, censored=False)
    assert policy.choose((COLD, OTHER), observation).action == COLD


@pytest.mark.parametrize("profile,rate", [("E0", 1.0), ("E1", 0.5), ("E2", 0.5)])
def test_deliberate_exploration_is_reproducible_with_joint_menu_support(profile, rate):
    distinct = (COLD, WARM, OTHER, Action("D0", 6, False, 2.0), Action("D0", 5, False, 1.0))
    menu = distinct + (WARM,)
    first = Policy(profile, 23, exploration_rate=rate)
    second = Policy(profile, 23, exploration_rate=rate)
    n = len(distinct)
    greedy = COLD if profile == "E0" else WARM
    base_epsilon = 0.25 if profile == "E2" else 0.0
    expected = tuple(rate / n + (1 - rate) * (
        base_epsilon / n + (1 - base_epsilon) * (action == greedy)
    ) for action in distinct)
    decisions = [first.choose(menu, CONTEXT) for _ in range(160)]
    assert decisions == [second.choose(menu, CONTEXT) for _ in decisions]
    assert {decision.action for decision in decisions if decision.exploration_selected} == set(distinct)
    for decision in decisions:
        assert decision.action_probabilities == pytest.approx(expected)
        assert decision.propensity == pytest.approx(expected[distinct.index(decision.action)])
        assert (decision.reason == "deliberate_exploration") is decision.exploration_selected
    assert first.choose((WARM, WARM), CONTEXT).propensity == 1.0


def test_invalid_exploration_rate():
    for rate in (-0.1, 1.1, True, float("nan")):
        with pytest.raises(ValueError, match="exploration_rate"):
            Policy("E1", 1, exploration_rate=rate)


def test_features_are_allowlisted_and_match_the_scorer():
    called = []

    def scorer(features):
        called.append(features.copy())
        features["target_gap"] = -123
        return 0.5

    observation = {
        **CONTEXT, "upper": 8, "gap_to_bound": 4, "kit_area_fraction": 0.125,
        "piece_types": 4, "kit_pieces": 6, "circle_fraction": 0.25,
        "vertex_count": 20, "elapsed_fraction": 0.25,
        "input_path": "private-example", "case_id": "holdout", "hash": "forbidden",
        "b_H": 99, "final_n": 17,
    }
    decision = Policy("E3", 0, scorer).choose((WARM,), observation)
    assert tuple(decision.features) == FEATURE_KEYS
    assert decision.features == {
        key: observation[key] for key in FEATURE_KEYS if key in observation
    } | {
        "engine": "D0", "target_k": 5, "prefer_source": True,
        "slice_seconds": 2.0, "target_gap": 1,
    }
    assert called == [decision.features]
    assert json.loads(json.dumps(decision.features)) == decision.features
    missing = Policy("E0", 0).choose((COLD,), {}).features
    assert missing["n"] == 0 and missing["target_gap"] == 5
    assert missing["upper"] is None and missing["kit_area_fraction"] is None


@pytest.mark.parametrize("profile", ["E3", "E4"])
def test_trained_profiles_require_model_and_label_unsupported_menu(profile):
    with pytest.raises(ValueError, match="trained hazard scorer"):
        Policy(profile, 0)

    def scorer(features):
        if features["prefer_source"]:
            raise ValueError("source mode was unobserved in development data")
        return 0.8

    policy = Policy(profile, 0, scorer)
    decision = policy.choose((COLD, WARM), CONTEXT)
    assert decision.action == WARM
    assert decision.reason == f"{profile.lower()}_model_unsupported_e1"
    assert decision.propensity == 1.0
    assert decision.prior_probability is None
    policy.observe(decision, gain=1, seconds=1.0, censored=False)
    assert policy.choose((COLD,), CONTEXT).reason in {"e3_frozen_hazard", "e4_trained_prior"}


@pytest.mark.parametrize("invalid", [True, -0.1, 1.01, float("nan"), float("inf"), None])
def test_invalid_probability_fails_instead_of_being_used(invalid):
    with pytest.raises(ValueError, match="finite probability"):
        Policy("E3", 1, lambda _: invalid).choose((COLD,), CONTEXT)


def test_e3_is_frozen_and_ranks_probability_per_slice_second():
    short = Action("D0", 5, False, 1.0)
    menu = (OTHER, short)
    policy = Policy("E3", 1, lambda features: 0.4 if features["engine"] == "D6" else 0.3)
    decision = policy.choose(menu, CONTEXT)
    assert decision.action == short
    assert decision.reason == "e3_frozen_hazard"
    assert decision.prior_probability == 0.3
    policy.observe(decision, gain=0, seconds=1.0, censored=False)
    assert policy.choose(menu, CONTEXT) == decision


def test_e4_observed_event_changes_choice_and_new_invocation_resets():
    model = lambda features: 0.30 if features["engine"] == "D6" else 0.28
    e4 = Policy("E4", 1, model)
    fresh = Policy("E4", 1, model)
    menu = (COLD, OTHER)
    prior = e4.choose(menu, CONTEXT)
    assert prior.action == OTHER
    assert prior.reason == "e4_trained_prior"
    probe = e4.choose((COLD,), CONTEXT)
    e4.observe(probe, gain=0, seconds=1.2, censored=True)
    assert e4.choose(menu, CONTEXT) == prior
    e4.observe(e4.choose((COLD,), CONTEXT), gain=1, seconds=1.2, censored=True)
    adapted = e4.choose(menu, CONTEXT)
    assert adapted.action == COLD
    assert adapted.reason == "e4_online_hazard"
    assert adapted.prior_probability == probe.prior_probability
    assert fresh.choose(menu, CONTEXT) == prior
    assert Policy("E3", 1, model).choose(menu, CONTEXT).action == OTHER


def test_e4_calibration_bounds_after_many_observed_events():
    model = lambda features: 0.30 if features["engine"] == "D6" else 0.55
    policy = Policy("E4", 1, model)
    for _ in range(40):
        policy.observe(policy.choose((OTHER,), CONTEXT), gain=1, seconds=0.1, censored=False)
    # Doubling the cumulative hazard for p=.30 gives p=.51, below p=.55.
    assert policy.choose((COLD, OTHER), CONTEXT).action == COLD
    # Halving the cumulative hazard for p=.55 gives p>.31.
    def model_lower_bound(features):
        return 0.31 if features["engine"] == "D1" else 0.55

    challenger = Action("D1", 5, False, 2.0)
    policy = Policy("E4", 1, model_lower_bound)
    for _ in range(100):
        policy.observe(policy.choose((COLD,), CONTEXT), gain=0, seconds=2.0, censored=False)
    assert policy.choose((challenger, COLD), CONTEXT).action == COLD


def test_trained_magnitude_changes_ranking_and_support_fallback_has_no_prior():
    shared = Action("D6", 5, True, 2.0, source_mode="shared")

    class Model:
        def __call__(self, features):
            return self.decision_estimate(features)["probability"]

        def decision_estimate(self, features):
            if features["target_gap"] != 1:
                raise ValueError("unsupported target gap")
            if features.get("source_mode") == "shared":
                return {"probability": 0.25, "conditional_mean_gain": 2.0}
            return {"probability": 0.40, "conditional_mean_gain": 1.0}

    policy = Policy("E3", 1, Model())
    decision = policy.choose((COLD, shared), CONTEXT)
    assert decision.action == shared and decision.features["source_mode"] == "shared"
    assert decision.prior_probability == 0.25
    assert decision.model_estimate["decision_expected_gain_per_second"] == 0.25
    fallback = policy.choose((COLD, Action("D0", 7, False, 2.0)), CONTEXT)
    assert fallback.reason == "e3_model_unsupported_e1"
    assert fallback.prior_probability is None and fallback.model_estimate is None


def test_e4_does_not_share_updates_across_source_modes_and_ignores_late_gain_as_event():
    shared = Action("D0", 5, True, 2.0, source_mode="shared")
    own = Action("D0", 5, True, 2.0, source_mode="own")

    class Model:
        def __call__(self, features):
            return 0.30

        def decision_estimate(self, features):
            return {"probability": 0.30, "conditional_mean_gain": 1.0}

    policy = Policy("E4", 1, Model())
    policy.observe(policy.choose((shared,), CONTEXT), gain=1, seconds=2.1, censored=False)
    assert policy.choose((shared,), CONTEXT).model_estimate["online_hazard_multiplier"] < 1.0
    assert policy.choose((own,), CONTEXT).model_estimate["online_hazard_multiplier"] == 1.0
    assert Policy("E4", 1, Model()).choose(
        (shared,), CONTEXT
    ).model_estimate["online_hazard_multiplier"] == 1.0



def test_context_rules_change_variant_target_source_and_duration_after_mature_misses():
    short = Action("D6", 5, True, 2.0, source_mode="same_engine", variant="ils")
    full = Action("D6", 5, True, 4.0, source_mode="same_engine", variant="ils")
    cold = Action("D6", 5, False, 4.0, source_mode="cold", variant="ils")
    base = Action("D6", 5, True, 4.0, source_mode="same_engine", variant="base")
    jump = Action("D6", 6, False, 4.0, source_mode="cold", variant="ils")
    menu = (COLD, full, short, base, cold, jump)
    observation = {**CONTEXT, "seconds_remaining": 20}
    rules = Policy("E1", 3, context_actions=True)
    first = rules.choose(menu, observation)
    assert first.action == short and first.reason == "e1_context_actions"

    # Early termination, and a censored wait, do not mature into failed attempts.
    rules.observe(first, gain=0, seconds=0.2, censored=True)
    rules.observe(first, gain=0, seconds=0.2, censored=False)
    assert rules.choose(menu, observation) == first

    rules.observe(first, gain=0, seconds=2.0, censored=False)
    second = rules.choose(menu, observation)
    assert second.action == base
    assert second.rule_context == {"mature_misses_since_gain": 1}
    rules.observe(second, gain=0, seconds=1.5, censored=False, mature=True)
    assert rules.choose(menu, {**observation, "seconds_remaining": 6}).action == cold
    third = rules.choose(menu, observation)
    assert third.action == jump and third.rule_context == {"mature_misses_since_gain": 2}
    rules.observe(third, gain=1, seconds=3.0, time_to_gain=1.0, censored=True)
    next_decision = rules.choose((jump, full), {**observation, "n": 5})
    assert next_decision.action == jump
    assert next_decision.rule_context == {"mature_misses_since_gain": 0}


def test_variant_is_part_of_joint_action_identity_and_pre_dispatch_features():
    base = Action("D6", 5, False, 2.0, variant="base")
    ils = Action("D6", 5, False, 2.0, variant="ils")
    menu = (base, ils, base)
    policy = Policy("E1", 42, context_actions=True, exploration_rate=0.4)
    decisions = [policy.choose(menu, CONTEXT) for _ in range(30)]
    assert {d.action for d in decisions} == {base, ils}
    for d in decisions:
        assert d.action_probabilities == pytest.approx((0.2, 0.8))
        assert d.propensity == pytest.approx(0.2 if d.action == base else 0.8)
        assert d.features["variant"] == d.action.variant
    assert "variant" not in Policy("E0", 1).choose((OTHER,), CONTEXT).features
    with pytest.raises(ValueError, match="variant"):
        Action("D6", 5, False, 2.0, variant="")


def test_context_e4_counts_only_observed_exposure_and_keeps_variant_updates_local():
    base = Action("D6", 5, False, 2.0, variant="base")
    ils = Action("D6", 5, False, 2.0, variant="ils")
    policy = Policy("E4", 1, lambda _: 0.5, context_actions=True)
    old = policy.choose((ils,), CONTEXT)
    policy.observe(old, gain=0, seconds=0.5, censored=True)
    after = policy.choose((ils,), CONTEXT)
    assert after.reason == "e4_online_hazard"
    assert after.model_estimate["decision_score"] < old.model_estimate["decision_score"]
    assert after.rule_context == {"mature_misses_since_gain": 0}
    assert policy.choose((base,), CONTEXT).model_estimate["decision_score"] == (
        old.model_estimate["decision_score"]
    )
    with pytest.raises(ValueError, match="time_to_gain"):
        policy.observe(after, gain=1, seconds=1.0, time_to_gain=1.1, censored=True)
    policy.observe(after, gain=1, seconds=3.0, time_to_gain=0.5, censored=True)
    assert policy.choose((ils,), CONTEXT).model_estimate["decision_score"] > (
        old.model_estimate["decision_score"]
    )


def test_context_objective_can_compare_whole_slice_expectation_or_rate():
    short = Action("D6", 5, False, 1.0, variant="ils")
    long = Action("D6", 5, False, 4.0, variant="ils")

    def scorer(features):
        return 0.6 if features["slice_seconds"] > 1 else 0.3

    menu = (short, long)
    common = {"profile": "E3", "seed": 19, "model": scorer, "context_actions": True}
    assert Policy(**common).choose(menu, CONTEXT).action == short
    expected = Policy(**common, decision_objective="expected_gain").choose(menu, CONTEXT)
    assert expected.action == long
    assert expected.model_estimate == {"decision_objective": "expected_gain", "decision_score": 0.6}



def test_scoped_s8_intent_prioritizes_only_the_ready_matching_action():
    regular = Action("D6", 5, True, 2.0, variant="ils")
    guided = Action("D5", 5, True, 2.0, variant="guided")
    other_target = Action("D5", 6, True, 2.0, variant="guided")
    unbound_variant = Action("D5", 5, True, 2.0)
    summary = {
        "version": 1, "target_k": 5, "scope_digest": "a" * 64, "receipt_digest": "b" * 64,
        "recommendation": {"role": "repair", "action": "try_local_release",
                           "type_indices": [0], "old_uids": ["old0"]},
    }
    menu = (regular, guided, other_target, unbound_variant)
    policy = Policy("E1", 1, context_actions=True)
    context = {**CONTEXT, "guided_actions": {guided: summary, other_target: summary,
                                             unbound_variant: summary}}
    decision = policy.choose(menu, context)
    assert decision.action == guided
    assert decision.guided_intent == {
        "scope_digest": "a" * 64, "receipt_digest": "b" * 64,
        "role": "repair", "action": "try_local_release",
    }
    assert decision.propensity == 1.0 and decision.action_probabilities == (0, 1, 0, 0)
    assert "old_uids" not in decision.features and "guided_actions" not in decision.features
    assert policy.choose((regular, other_target), context).guided_intent is None
    assert policy.choose((regular, unbound_variant), context).action == regular
    assert Policy("E1", 1).choose(menu, context).guided_intent is None
    corrupt = {**summary, "receipt_digest": "not-a-digest"}
    assert policy.choose(menu, {**context, "guided_actions": {guided: corrupt}}).action == regular
    policy.observe(decision, gain=0, seconds=2.0, censored=True)
    assert policy.choose(menu, context).action == regular
