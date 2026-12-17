import json
import math
from time import monotonic

import pytest

from adagraph_nest.r07 import continuous, search_geometry
from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.verifier import verify_bytes


def _problem(*pieces):
    return parse(json.dumps({"L": 6000, "W": 1500, "pieces": pieces}).encode())


def _run(problem, *, source=(), target_k=1):
    return continuous.run_d6(problem, target_k=target_k, deadline=monotonic() + 3, seed=17, source=source)


def _check(problem, poses, target_k=1):
    result = verify_bytes(problem, serialize(problem, poses))
    assert result.verdict == "VALID", result.diagnostic
    assert result.n == target_k


def test_d6_moves_overlapping_warm_polygons_apart():
    problem = _problem({"id": "L", "quantity": 2, "vertices": [
        [10, 20], [50, 20], [50, 30], [20, 30], [20, 60], [10, 60],
    ]})
    source = (Pose("a", 0, 100, 100, 0, "warm"), Pose("b", 0, 100, 100, 0, "warm"))
    assert verify_bytes(problem, serialize(problem, source)).verdict == "INVALID"

    poses = _run(problem, source=source)

    _check(problem, poses)
    assert {p.uid for p in poses} == {"a", "b"}
    assert len({(p.anchor_x_mm, p.anchor_y_mm, p.theta_rad) for p in poses}) == 2


def test_d6_corrects_wall_violation_on_warm_disk():
    problem = _problem({"id": "disk", "quantity": 1, "radius": 20})
    source = (Pose("disk-a", 0, -60, 1499, 0, "warm"),)
    assert verify_bytes(problem, serialize(problem, source)).verdict == "INVALID"

    poses = _run(problem, source=source)

    _check(problem, poses)
    assert poses[0].uid == "disk-a"
    assert poses[0].anchor_x_mm >= 20 and poses[0].anchor_y_mm <= 1480
    assert poses[0].theta_rad == 0


def test_d6_accepts_strict_equality_and_repairs_a_gap_deficit():
    problem = _problem({"id": "disk", "quantity": 2, "radius": 10})
    first = Pose("a", 0, 10, 10, 0, "warm")
    exact = (first, Pose("b", 0, 31, 10, 0, "warm"))
    assert _run(problem, source=exact) == exact

    short = (first, Pose("b", 0, 30.5, 10, 0, "warm"))
    assert verify_bytes(problem, serialize(problem, short)).verdict == "INVALID"
    poses = _run(problem, source=short)
    _check(problem, poses)
    assert {p.uid for p in poses} == {"a", "b"}
    first, second = poses
    assert math.dist((first.anchor_x_mm, first.anchor_y_mm), (second.anchor_x_mm, second.anchor_y_mm)) >= 21


def test_d6_rotates_warm_polygon_that_cannot_fit_at_cardinal_angles():
    vertices = [[29, -12], [5529, 1988], [5509, 2048], [9, 48]]
    problem = _problem({"id": "bar", "quantity": 1, "vertices": vertices})
    assert all(max(axis) - min(axis) > problem.W for axis in zip(*vertices))
    source = (Pose("bar-a", 0, 100, 100, 0, "warm"),)
    assert verify_bytes(problem, serialize(problem, source)).verdict == "INVALID"

    poses = _run(problem, source=source)

    _check(problem, poses)
    assert poses[0].uid == "bar-a"
    assert abs(math.remainder(poses[0].theta_rad, math.pi / 2)) > 0.01


def test_d6_cold_and_partial_source_produce_exact_mixed_quotas():
    problem = _problem(
        {"id": "tri", "quantity": 2, "vertices": [[2, 3], [59, 4], [10, 50]]},
        {"id": "disk", "quantity": 1, "radius": 5},
    )
    source = (Pose("d6:0", 1, 200, 200, 0, "warm"),)
    cold = _run(problem, target_k=2)
    warm = _run(problem, target_k=2, source=source)
    _check(problem, cold, 2)
    _check(problem, warm, 2)
    assert source[0] in warm
    assert warm == _run(problem, target_k=2, source=source)


def test_d6_rechecks_source_fields_and_trims_surplus():
    problem = _problem({"id": "disk", "quantity": 1, "radius": 5})
    retained = Pose("retained", 0, 200, 200, 0, "warm")
    source = (
        Pose("bad-type", -1, 400, 100, 0, "warm"),
        Pose("nonfinite", 0, math.inf, 100, 0, "warm"),
        Pose("bad-angle", 0, 400, 100, 0.5, "warm"),
        retained,
        Pose("surplus", 0, 400, 100, 0, "warm"),
    )

    assert _run(problem, source=source) == (retained,)


@pytest.mark.parametrize("predicate", ["wall", "relation"])
def test_d6_restarts_deterministically_after_unknown(monkeypatch, predicate):
    problem = _problem({"id": "disk", "quantity": 2, "radius": 5})
    original = getattr(search_geometry.SearchGeometry, predicate)
    proposals = []

    def reject_first_proposal(self, *shapes):
        proposals.append(shapes[0].bbox)
        return "UNKNOWN" if len(proposals) == 1 else original(self, *shapes)

    monkeypatch.setattr(search_geometry.SearchGeometry, predicate, reject_first_proposal)
    first = _run(problem)
    _check(problem, first)
    assert proposals[0] != proposals[1]
    proposals.clear()
    assert first == _run(problem)


def test_d6_expired_deadline_skips_geometry(monkeypatch):
    problem = _problem({"id": "disk", "quantity": 1, "radius": 5})

    def unexpected_geometry(*args):
        pytest.fail("expired search reached geometry initialization")

    monkeypatch.setattr(search_geometry, "SearchGeometry", unexpected_geometry)
    assert continuous.run_d6(problem, target_k=1, deadline=monotonic() - 1, seed=17) == ()


def test_d6_discards_proposal_when_last_relation_finishes_at_deadline(monkeypatch):
    problem = _problem({"id": "disk", "quantity": 2, "radius": 5})
    clock = [1.0]

    def slow_relation(self, first, second):
        clock[0] = 2.0
        return "COMPATIBLE"

    monkeypatch.setattr(continuous, "monotonic", lambda: clock[0])
    monkeypatch.setattr(search_geometry.SearchGeometry, "relation", slow_relation)

    assert continuous.run_d6(problem, target_k=1, deadline=2.0, seed=17) == ()
    assert clock[0] == 2.0
