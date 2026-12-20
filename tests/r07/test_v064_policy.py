from dataclasses import replace
import json

import pytest

from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.v064_policy import (
    Action, Context, Geometry, OnlineEvidence, Policy, PolicyConfig, geometry_features,
)


def test_fixed_profiles_use_direct_and_cold_team_in_the_offered_menu():
    direct = Action("direct", 4, 8)
    team = Action("team", 4, 8)
    warm_team = Action("team", 4, 8, "full")
    nestcore = Action("nestcore", 4, 8)
    context = Context(3, 9, 50)
    menu = (direct, warm_team, nestcore, team)

    assert Policy("P0", 14).choose(menu, context).action is direct
    chosen = Policy("P1", 14).choose(menu, context)
    assert chosen.action is team
    assert chosen.action_probabilities == (0.0, 0.0, 0.0, 1.0)
    fallback = Policy("P1", 14).choose(menu[:-1], context)
    assert fallback.action is direct
    assert fallback.reason == "cold_team_unavailable_static"


def test_fixed_split_moves_from_direct_to_cold_team_and_back_on_wall_clock():
    policy = Policy("P2", 5, config=PolicyConfig(team_start_fraction=0.25, team_end_fraction=0.75))
    direct = Action("direct", 2, 8)
    team = Action("team", 2, 8)
    menu = (direct, Action("team", 2, 8, "selective"), team)

    first = policy.choose(menu, Context(1, 9, 100))
    assert (first.action, first.reason) == (direct, "split_first_direct")
    policy.observe(first, gain=0, seconds=4, censored=False)
    at_start = policy.choose(menu, Context(1, 9, 75))
    assert at_start.state.elapsed_seconds == 25
    assert at_start.state.occupied_seconds == 4
    assert (at_start.action, at_start.reason) == (team, "split_cold_team")
    policy.observe(at_start, gain=0, seconds=6, censored=True)
    team_unavailable = policy.choose(menu[:-1], Context(1, 9, 26))
    assert (team_unavailable.action, team_unavailable.reason) == (direct, "cold_team_unavailable_static")
    policy.abandon(team_unavailable)
    at_end = policy.choose(menu, Context(1, 9, 25))
    assert (at_end.action, at_end.reason) == (direct, "split_final_direct")


def test_stagnation_uses_completed_adjacent_direct_misses_and_resets_on_gain():
    policy = Policy("P3", 2)
    jump = Action("direct", 6, 10)
    direct = Action("direct", 5, 10)
    warm = Action("warm", 5, 10, "destroy")
    team = Action("team", 5, 10)
    menu = (direct, Action("repair", 6, 10, "selective"), warm, team)

    chosen = policy.choose((jump, warm), Context(4, 9, 120))
    policy.observe(chosen, gain=0, seconds=10, censored=False)
    chosen = policy.choose(menu, Context(4, 9, 110))
    policy.observe(chosen, gain=0, seconds=3, censored=True)
    for left in (107, 104):
        chosen = policy.choose(menu, Context(4, 9, left))
        assert chosen.action is direct
        policy.observe(chosen, gain=0, seconds=3, censored=False)

    switched = policy.choose(menu, Context(4, 9, 101))
    assert (switched.state.direct_misses, switched.state.stagnant_seconds) == (2, 19)
    assert (switched.action, switched.reason) == (warm, "stagnation_switch")
    policy.observe(switched, gain=0, seconds=5, censored=True)
    continued = policy.choose(menu, Context(4, 9, 96))
    assert continued.action is direct
    policy.observe(continued, gain=0, seconds=1, censored=False)
    next_switch = policy.choose(menu, Context(4, 9, 95))
    assert next_switch.action is team
    policy.observe(next_switch, gain=1, seconds=1, censored=False, time_to_gain=0.8)

    advanced = policy.choose((jump,), Context(5, 9, 94))
    assert advanced.action is jump
    assert advanced.state.direct_misses == advanced.state.stagnant_seconds == 0


def test_stagnation_needs_the_time_trigger_even_after_enough_clean_misses():
    policy = Policy("P3", 7, config=PolicyConfig(miss_trigger=1, stagnation_seconds=16))
    direct = Action("direct", 3, 5)
    adapter = Action("nestcore", 3, 5)
    menu = (direct, adapter)
    first = policy.choose(menu, Context(2, 8, 100))
    policy.observe(first, gain=0, seconds=3, censored=False)
    premature = policy.choose(menu, Context(2, 8, 97))
    assert premature.action is direct
    policy.abandon(premature)
    assert policy.choose(menu, Context(2, 8, 84)).action is adapter


def test_cardinal_fit_widens_once_per_target_before_stagnation():
    policy = Policy("P4", 1)
    geometry = Geometry(4, 0.5, 8, 1)
    direct = Action("direct", 1, 8)
    widen = Action("widen", 1, 8)
    menu = (direct, Action("widen", 2, 8), widen, Action("widen", 1, 8, "full"))
    first = policy.choose(menu, Context(0, 9, 80, geometry))
    assert (first.action, first.reason) == (widen, "cardinal_fit_widen")
    policy.observe(first, gain=0, seconds=2, censored=True)
    fallback = policy.choose(menu, Context(0, 9, 78, geometry))
    assert fallback.action is direct
    assert fallback.state.direct_misses == 0


@pytest.mark.parametrize(("geometry", "expected"), [
    (Geometry(3, 0.5, 8), "geometry"),
    (Geometry(40, 0.5, 8), "team"),
    (Geometry(3, 0.0, 300), "team"),
    (Geometry(3, 1.0), "warm"),
    (None, "widen"),
])
def test_geometry_policy_changes_only_the_ranking_of_feasible_switches(geometry, expected):
    config = PolicyConfig(miss_trigger=1, stagnation_seconds=0)
    policy = Policy("P4", 5, config=config)
    menu = tuple(Action(operator, 4, 8) for operator in ("direct", "widen", "warm", "geometry", "team", "repair"))
    first = policy.choose(menu, Context(3, 9, 80, geometry))
    assert first.action.operator == "direct"
    policy.observe(first, gain=0, seconds=1, censored=False)
    assert policy.choose(menu, Context(3, 9, 79, geometry)).action.operator == expected


@pytest.mark.parametrize("profile", ["P3", "P4", "P5"])
def test_late_guard_reserves_the_tail_even_for_an_otherwise_preferred_switch(profile):
    config = PolicyConfig(miss_trigger=1, stagnation_seconds=0, exploration_rate=1, late_guard_seconds=12)
    policy = Policy(profile, 5, config=config)
    direct = Action("direct", 1, 7)
    widen = Action("widen", 1, 9)
    menu = (direct, widen)
    first = policy.choose((direct,), Context(0, 9, 25))
    policy.observe(first, gain=0, seconds=5, censored=False)
    guarded = policy.choose(menu, Context(0, 9, 20, Geometry(4, 0, 16, 1)))
    assert guarded.menu == menu
    assert guarded.action is direct
    assert guarded.eligible_indices == (0,)
    assert guarded.action_probabilities == (1.0, 0.0)
    assert guarded.reason == "late_guard_static"


def test_off_and_unsupported_learning_use_a_deterministic_static_choice():
    baseline = Action("direct", 4, 8)
    menu = (baseline, Action("widen", 4, 8), Action("team", 4, 8), Action("nestcore", 4, 8))
    context = Context(3, 9, 60, Geometry(4, 0, 16, 1))
    cases = (
        (Policy("P4", 5, config=PolicyConfig(enabled=False, exploration_rate=1)), "disabled_static"),
        (Policy("P6", 5, config=PolicyConfig(exploration_rate=1)), "learning_unsupported_static"),
    )
    for policy, reason in cases:
        decision = policy.choose(menu, context)
        assert (decision.action, decision.propensity, decision.reason) == (baseline, 1.0, reason)
        assert decision.probe_indices == decision.scores == ()


def test_exploration_is_seeded_and_logs_the_joint_marginal_on_the_distinct_menu():
    options = tuple(Action(operator, 1, 6) for operator in ("direct", "nestcore", "repair"))
    config = PolicyConfig(exploration_rate=0.3, max_probes=16, probe_budget_seconds=80)

    def run(seed):
        policy = Policy("P5", seed, config=config)
        trace = []
        for step in range(15):
            chosen = policy.choose((*options, options[1]), Context(0, 8, 100 - step))
            assert chosen.menu == options
            assert chosen.eligible_indices == chosen.probe_indices == (0, 1, 2)
            assert chosen.action_probabilities == pytest.approx((0.8, 0.1, 0.1))
            assert chosen.propensity == chosen.action_probabilities[chosen.selected_index]
            assert sum(chosen.action_probabilities) == pytest.approx(1)
            event = json.loads(json.dumps(chosen.as_dict(), allow_nan=False))
            assert event["menu"][event["selected_index"]]["operator"] == chosen.action.operator
            assert event["propensity"] == chosen.propensity
            trace.append((chosen.selected_index, chosen.explored))
            policy.observe(chosen, gain=0, seconds=1, censored=True)
        return trace

    assert run(7) == run(7)
    assert run(7) != run(19)


def test_probe_budget_reserves_the_slice_and_charges_actual_cost_even_when_censored():
    config = PolicyConfig(exploration_rate=1, max_probes=5, probe_budget_seconds=5)
    policy = Policy("P5", 42, config=config)
    direct = Action("direct", 2, 9)
    warm = Action("warm", 2, 4, "persistent")
    menu = (direct, warm)

    first = policy.choose(menu, Context(1, 9, 100))
    assert first.action_probabilities == (0.0, 1.0)
    policy.observe(first, gain=0, seconds=1, censored=True)
    second = policy.choose(menu, Context(1, 9, 99))
    assert second.action is warm
    assert second.state.probe_seconds == 1
    policy.observe(second, gain=0, seconds=1.5, censored=False)
    spent = policy.choose(menu, Context(1, 9, 97.5))
    assert spent.action is direct
    assert spent.probe_indices == ()
    assert (spent.state.probes, spent.state.probe_seconds, spent.state.occupied_seconds) == (2, 2.5, 2.5)
    assert spent.online_evidence[1] == OnlineEvidence(2, 1, 0, 2.5)
    assert spent.scores == (None, 0.0)


def test_exploitation_ranks_verified_kit_rate_by_actual_cost_and_exact_action_scope():
    policy = Policy("P5", 4, config=PolicyConfig(exploration_rate=0))
    first = policy.choose((Action("direct", 1, 8),), Context(0, 9, 100))
    policy.observe(first, gain=1, seconds=4, censored=False, time_to_gain=2)
    second = policy.choose((Action("team", 2, 8),), Context(1, 9, 96))
    policy.observe(second, gain=1, seconds=2, censored=True, time_to_gain=1)
    direct = Action("direct", 3, 8)
    team = Action("team", 3, 8)
    menu = (direct, team, Action("team", 3, 7), Action("team", 4, 8), Action("team", 3, 8, "full"))
    chosen = policy.choose(menu, Context(2, 9, 94))
    assert chosen.scores == (0.25, 0.5, None, None, None)
    assert (chosen.action, chosen.reason) == (team, "observed_verified_kits_per_second")
    fresh = Policy("P5", 4, config=PolicyConfig(exploration_rate=0)).choose(menu, chosen.context)
    assert fresh.scores == (None,) * len(menu)
    assert fresh.action is direct


def test_probe_count_cap_switches_to_exploitation_after_an_independently_reported_gain():
    config = PolicyConfig(exploration_rate=1, max_probes=1, probe_budget_seconds=7)
    policy = Policy("P5", 4, config=config)
    menu = (Action("direct", 1, 8), Action("warm", 1, 5, "selective"))
    trial = policy.choose(menu, Context(0, 9, 100))
    assert trial.explored and trial.action == menu[1]
    policy.observe(trial, gain=1, seconds=2.5, censored=False, time_to_gain=2)
    next_menu = tuple(replace(action, target_k=2) for action in menu)
    chosen = policy.choose(next_menu, Context(1, 9, 97.5))
    assert (chosen.state.probes, chosen.state.probe_seconds) == (1, 2.5)
    assert chosen.probe_indices == ()
    assert chosen.selected_index == chosen.preferred_index == 1


@pytest.mark.parametrize(("time_to_gain", "labeled", "kits"), [(3, 1, 1), (5.5, 1, 0), (None, 0, 0)])
def test_online_horizon_uses_the_gain_clock_and_retains_full_occupied_cost(time_to_gain, labeled, kits):
    config = PolicyConfig(exploration_rate=0, min_online_observations=2)
    policy = Policy("P5", 2, config=config)
    first = policy.choose((Action("team", 1, 5),), Context(0, 9, 100))
    policy.observe(first, gain=1, seconds=6, censored=True, time_to_gain=time_to_gain)
    next_menu = (Action("direct", 2, 5), Action("team", 2, 5))
    chosen = policy.choose(next_menu, Context(1, 9, 94))
    assert chosen.online_evidence[1] == OnlineEvidence(1, labeled, kits, 6)
    assert chosen.scores == (None, None)
    assert chosen.action is next_menu[0]


def test_serial_observation_reconciles_cost_gain_and_current_incumbent():
    policy = Policy("P5", 2, config=PolicyConfig(exploration_rate=1))
    menu = (Action("direct", 2, 4), Action("team", 2, 4))
    context = Context(1, 3, 50)
    abandoned = policy.choose(menu, context)
    with pytest.raises(ValueError, match="live decision"):
        policy.choose(menu, context)
    with pytest.raises(ValueError, match="live decision"):
        policy.observe(replace(abandoned), gain=0, seconds=0, censored=True)
    policy.abandon(abandoned)
    chosen = policy.choose(menu, context)
    assert chosen.state.probes == chosen.state.occupied_seconds == 0
    assert chosen.online_evidence == (OnlineEvidence(), OnlineEvidence())
    with pytest.raises(ValueError, match="first gain time"):
        policy.observe(chosen, gain=1, seconds=1, censored=False, time_to_gain=2)
    with pytest.raises(ValueError, match="upper bound"):
        policy.observe(chosen, gain=3, seconds=2, censored=False)
    policy.observe(chosen, gain=1, seconds=2, censored=False)
    with pytest.raises(ValueError, match="live decision"):
        policy.abandon(chosen)
    with pytest.raises(ValueError, match="incumbent"):
        policy.choose(menu, Context(1, 3, 48))
    next_menu = (Action("direct", 3, 4),)
    with pytest.raises(ValueError, match="nonincreasing"):
        policy.choose(next_menu, Context(2, 3, 51))
    assert policy.choose(next_menu, Context(2, 3, 48)).context.n == 2


@pytest.mark.parametrize("menu", [(), (Action("direct", 1, 5),), (Action("team", 4, 5),), (Action("warm", 2, 16),)])
def test_bad_menu_options_are_rejected_before_selection(menu):
    with pytest.raises(ValueError, match="menu|time mask"):
        Policy("P5", 5).choose(menu, Context(1, 3, 15))


def test_geometry_and_decision_evidence_do_not_include_input_names_or_hashes():
    def problem(disk_id, polygon_id):
        return parse(json.dumps({"L": 6000, "W": 1500, "pieces": [
            {"id": disk_id, "quantity": 1, "radius": 50},
            {"id": polygon_id, "quantity": 2, "vertices": [[0, 0], [100, 0], [0, 100]]},
        ]}).encode())

    alpha, beta = problem("left-a", "right-a"), problem("left-b", "right-b")
    assert alpha.problem_digest != beta.problem_digest
    assert geometry_features(alpha, cardinal_blocked_types=1) == Geometry(3, 1 / 3, 6, 1)
    menu = (Action("direct", 1, 7), Action("widen", 1, 7))

    def trace(parsed):
        features = geometry_features(parsed, cardinal_blocked_types=1)
        decision = Policy("P4", 9).choose(menu, Context(0, 8, 80, features))
        return json.dumps(decision.as_dict(), allow_nan=False)

    assert trace(alpha) == trace(beta)
    for forbidden in ("left-a", "right-a", alpha.problem_digest, beta.problem_digest):
        assert forbidden not in trace(alpha)
    with pytest.raises(ValueError, match="operator"):
        Action("set_000326.json", 1, 7)
    with pytest.raises(ValueError, match="source mode"):
        Action("warm", 1, 7, alpha.problem_digest)
    with pytest.raises(ValueError, match="cold source"):
        Action("nestcore", 1, 7, "full")
