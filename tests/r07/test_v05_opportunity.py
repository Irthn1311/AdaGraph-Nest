import json
from random import Random
from time import monotonic

import pytest

from adagraph_nest.r07 import continuous, d6_ils, search_geometry, v05_opportunity
from adagraph_nest.r07.d6_ils import D6Profile
from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.verifier import verify_bytes


def _disk_problem(quantity):
    return parse(json.dumps({
        "L": 6000, "W": 1500, "pieces": [{"id": "disk", "quantity": quantity, "radius": 10}],
    }).encode())


def _pose(i, x, y):
    return Pose(str(i), 0, x, y, 0.0, "test")


@pytest.mark.parametrize(("variant", "enabled"), [
    ("ils", set()),
    ("opportunity", {"opportunity_enabled"}),
    ("guided", {"guided_enabled"}),
    ("restart", {"restart_enabled"}),
    ("combined", {"opportunity_enabled", "guided_enabled", "restart_enabled"}),
])
def test_variant_flags_and_verified_warm_proposal(variant, enabled):
    problem = _disk_problem(2)
    source = (_pose(0, 10, 10), _pose(1, 30.5, 10))
    profile = D6Profile()
    kwargs = dict(target_k=1, seed=17, source=source, variant=variant)
    result = continuous.run_d6(problem, deadline=monotonic() + 3, profile=profile, **kwargs)
    verification = verify_bytes(problem, serialize(problem, result))
    assert (verification.verdict, verification.n) == ("VALID", 1)
    assert {p.uid for p in result} == {p.uid for p in source}
    assert result == continuous.run_d6(problem, deadline=monotonic() + 3, **kwargs)
    assert {key for key in profile.as_dict()["counts"] if key.endswith("_enabled")} == enabled


@pytest.mark.parametrize("clear_alternative", [True, False])
def test_opportunity_preserves_site_on_tie_and_preserves_rng(monkeypatch, clear_alternative):
    problem = _disk_problem(3)
    initial = [_pose(i, 100, 100) for i in range(3)]
    blocks_corner = _pose(1, 10.001, 10.001)
    leaves_corner = _pose(1, 203, 150 if clear_alternative else 9)
    deadline = monotonic() + 3

    def candidates(layout, i, problem, offsets, step, angle_step, rng, slack, blocker=None):
        if i == 1:
            yield blocks_corner, continuous._footprint(blocks_corner, (), 10)
            rng.random()
            yield leaves_corner, continuous._footprint(leaves_corner, (), 10)

    monkeypatch.setattr(d6_ils, "_candidates", candidates)
    profile = D6Profile()
    variants = (("ils", None), ("opportunity", v05_opportunity.MECHANISMS["opportunity"]))
    outcomes = {}
    for name, mechanisms in variants:
        layout = continuous._Layout(problem, initial.copy(), [()], deadline)
        focused_rng = Random(17)
        assert d6_ils._directed_sweep(
            layout, 1, problem, [()], 2, 0.2, focused_rng, None, deadline, mechanisms, profile,
        )
        assert layout.poses[0] == initial[0]  # frozen
        outcomes[name] = (layout.poses[1], layout.score(1, layout.walls[1], layout.pairs[1], deadline),
                          focused_rng.getstate())
    assert outcomes["ils"][:2] == (blocks_corner, 0)
    expected = leaves_corner if clear_alternative else blocks_corner
    assert outcomes["opportunity"] == (expected, 0, outcomes["ils"][2])
    stats = profile.as_dict()
    assert stats["counts"].get("opportunity_move_changes", 0) == int(clear_alternative)
    assert stats["phases"]["opportunity_lookahead"]["calls"] == 1
    assert stats["phases"]["opportunity_sample"]["calls"] == 1


def test_opportunity_only_counts_sites_available_if_mover_removed():
    probes = v05_opportunity.InsertionOpportunities([
        v05_opportunity.InsertionProbe(0, (0, 0, 10, 10), set()),
        v05_opportunity.InsertionProbe(1, (0, 0, 10, 10), {0}),
        v05_opportunity.InsertionProbe(1, (20, 0, 30, 10), {0, 2}),
        v05_opportunity.InsertionProbe(1, (40, 0, 50, 10), set()),
        v05_opportunity.InsertionProbe(2, (60, 0, 70, 10), set()),
    ])
    deadline = monotonic() + 3
    available = probes.available_after_removal(0, deadline)
    assert available == [
        ((0, 0, 10, 10), 0.5), ((40, 0, 50, 10), 0.5), ((60, 0, 70, 10), 1.0),
    ]
    assert v05_opportunity.blocker_risk((21, 0, 24, 10), available, deadline) == 0
    assert v05_opportunity.blocker_risk((41, 0, 44, 10), available, deadline) == 0.5
    assert v05_opportunity.blocker_risk((61, 0, 64, 10), available, deadline) == 1
    probes.update(0, (61, 0, 64, 10), deadline)
    assert [probe.blockers for probe in probes.probes] == [set(), set(), {2}, set(), {0}]


def test_guided_sweep_prioritizes_hub_and_crowded_blocker(monkeypatch):
    problem = _disk_problem(5)
    points = [(100, 100), (101, 100), (118, 100), (137, 100), (118, 119)]
    deadline = monotonic() + 3
    layout = continuous._Layout(problem, [_pose(i, *xy) for i, xy in enumerate(points)], [()], deadline)
    assert max(layout.pairs[0], key=layout.pairs[0].get) == 1
    calls = []

    def candidates(layout, i, problem, offsets, step, angle_step, rng, slack, blocker=None):
        calls.append((i, blocker))
        return ()

    monkeypatch.setattr(d6_ils, "_candidates", candidates)
    profile = D6Profile()
    d6_ils._directed_sweep(layout, 0, problem, [()], 2, 0.2, Random(17), None, deadline)
    assert calls[0] == (1, None)
    calls.clear()
    d6_ils._directed_sweep(layout, 0, problem, [()], 2, 0.2, Random(17), None, deadline,
                           v05_opportunity.MECHANISMS["guided"], profile)
    assert calls[0][0] == 2
    assert (0, 2) in calls
    stats = profile.as_dict()
    assert stats["counts"]["guided_order_changes"] == 1
    assert stats["counts"]["guided_blocker_changes"] >= 1
    assert "opportunity_sample" not in stats["phases"]


def test_restart_advances_on_stall_and_leaves_other_mechanisms_off(monkeypatch):
    problem = _disk_problem(1)
    initialize = d6_ils._initialize
    wall = search_geometry.SearchGeometry.wall
    restarts = []

    def record_initialize(problem, quotas, source, rng, restart, deadline):
        restarts.append(restart)
        return initialize(problem, quotas, source, rng, restart, deadline)

    def temporarily_unknown(self, shape):
        return "UNKNOWN" if restarts[-1] == 0 else wall(self, shape)

    monkeypatch.setattr(d6_ils, "_initialize", record_initialize)
    monkeypatch.setattr(search_geometry.SearchGeometry, "wall", temporarily_unknown)
    results = {}
    for variant in ("ils", "restart"):
        restarts.clear()
        profile = D6Profile()
        result = continuous.run_d6(
            problem, target_k=1, deadline=monotonic() + 3, seed=17, variant=variant, profile=profile,
        )
        assert restarts == [0, 1]
        assert verify_bytes(problem, serialize(problem, result)).verdict == "VALID"
        results[variant] = profile.as_dict()
    phases, counts = results["restart"]["phases"], results["restart"]["counts"]
    assert phases["kick"]["calls"] == 2
    assert phases["sweep"]["calls"] < results["ils"]["phases"]["sweep"]["calls"]
    assert counts["restart_early_kick"] == 2
    assert counts["restart_early_reinitialize"] == 1
    assert counts["restart_levels_skipped"] == 12
    assert "guided_order" not in phases and "opportunity_sample" not in phases


def test_restart_material_progress_resets_stall():
    progress = v05_opportunity.RestartProgress(100.0)
    assert not progress.stalled(99.5)
    assert not progress.stalled(98.0)
    assert not progress.stalled(98.0)
    assert not progress.stalled(97.5)
    assert progress.stalled(97.5)


@pytest.mark.parametrize("variant", ["opportunity", "guided", "restart", "combined"])
def test_opt_in_variants_obey_strict_relation_deadline(monkeypatch, variant):
    problem = _disk_problem(2)
    clock = [1.0]

    def slow_relation(self, first, second):
        clock[0] = 2.0
        return "COMPATIBLE"

    monkeypatch.setattr(continuous, "monotonic", lambda: clock[0])
    monkeypatch.setattr(search_geometry.SearchGeometry, "relation", slow_relation)
    assert continuous.run_d6(problem, target_k=1, deadline=2.0, seed=17, variant=variant) == ()
    assert clock[0] == 2.0
