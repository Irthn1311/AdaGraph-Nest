import json
from time import monotonic

import pytest

from adagraph_nest.r07 import continuous, d6_ils, search_geometry
from adagraph_nest.r07.d6_ils import D6Profile
from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.verifier import verify_bytes


def _problem(*pieces):
    return parse(json.dumps({"L": 6000, "W": 1500, "pieces": pieces}).encode())


def _run(problem, *, variant="ils", target_k=1, source=(), profile=None):
    return continuous.run_d6(
        problem, target_k=target_k, deadline=monotonic() + 3, seed=17,
        source=source, variant=variant, profile=profile,
    )


def _valid(problem, poses, target_k):
    result = verify_bytes(problem, serialize(problem, poses))
    assert (result.verdict, result.n) == ("VALID", target_k), result.diagnostic


def test_warm_next_kit_keeps_entire_mixed_source_at_original_poses():
    problem = _problem(
        {"id": "tri", "quantity": 2, "vertices": [[2, 3], [59, 4], [10, 50]]},
        {"id": "disk", "quantity": 1, "radius": 10},
    )
    source = (
        Pose("d6:0", 0, 200, 200, 0.2, "source"),
        Pose("tri", 0, 400, 220, 0.3, "source"),
        Pose("disk", 1, 450, 300, 0, "source"),
    )
    _valid(problem, source, 1)
    profile = D6Profile()
    poses = _run(problem, source=source, target_k=2, profile=profile)
    _valid(problem, poses, 2)
    assert poses[:3] == source
    assert len({p.uid for p in poses}) == 6
    assert poses == _run(problem, source=source, target_k=2)
    counts = profile.as_dict()["counts"]
    assert counts["imported_poses"] == 3
    assert counts["warm_attempts"] == 1
    assert "movable_source_attempts" not in counts


def test_movable_warm_repairs_tight_blocker_and_preserves_uids():
    problem = _problem({"id": "disk", "quantity": 2, "radius": 10})
    source = (Pose("a", 0, 10, 10, 0, "source"), Pose("b", 0, 30.5, 10, 0, "source"))
    assert verify_bytes(problem, serialize(problem, source)).verdict == "INVALID"
    profile = D6Profile()
    poses = _run(problem, source=source, profile=profile)
    _valid(problem, poses, 1)
    assert [p.uid for p in poses] == ["a", "b"]
    assert profile.as_dict()["counts"]["accepted_moves"] >= 1
    assert profile.as_dict()["counts"]["movable_source_attempts"] == 1


def test_rigid_cluster_releases_a_strip_while_preserving_internal_offsets():
    problem = _problem({"id": "disk", "quantity": 2, "radius": 10})
    source = [Pose("a", 0, 2400, 300, 0, "source"), Pose("b", 0, 2500, 350, 0, "source")]
    deadline = monotonic() + 3
    layout = continuous._Layout(problem, source, [()], deadline)
    shifted = d6_ils._compact_source(layout, 2, problem, deadline)
    _valid(problem, shifted, 1)
    assert shifted[0].anchor_x_mm < 11
    assert shifted[1].anchor_x_mm - shifted[0].anchor_x_mm == pytest.approx(100)
    assert shifted[1].anchor_y_mm - shifted[0].anchor_y_mm == pytest.approx(50)
    assert [(pose.uid, pose.theta_rad) for pose in shifted] == [("a", 0), ("b", 0)]


def test_ils_retries_strict_unknown_and_cold_restarts_deterministically(monkeypatch):
    problem = _problem({"id": "disk", "quantity": 1, "radius": 5})
    original = search_geometry.SearchGeometry.wall
    initialize = d6_ils._initialize
    checked = []
    restarts = []

    def record_restart(problem, quotas, source, rng, restart, deadline):
        restarts.append(restart)
        return initialize(problem, quotas, source, rng, restart, deadline)

    def temporarily_unknown(self, shape):
        checked.append(shape.bbox)
        return "UNKNOWN" if restarts[-1] == 0 else original(self, shape)

    monkeypatch.setattr(d6_ils, "_initialize", record_restart)
    monkeypatch.setattr(search_geometry.SearchGeometry, "wall", temporarily_unknown)
    profile = D6Profile()
    first = _run(problem, profile=profile)
    _valid(problem, first, 1)
    stats = profile.as_dict()
    assert stats["counts"]["cold_attempts"] >= 2
    assert stats["counts"]["strict_checks_started"] >= 4
    assert stats["phases"]["kick"]["calls"] == 2
    first_checks = checked.copy()
    checked.clear()
    restarts.clear()
    assert first == _run(problem)
    assert checked == first_checks


def test_ils_rejects_a_proposal_at_the_final_predicate_deadline(monkeypatch):
    problem = _problem({"id": "disk", "quantity": 2, "radius": 5})
    clock = [1.0]

    def slow_relation(self, first, second):
        clock[0] = 2.0
        return "COMPATIBLE"

    monkeypatch.setattr(continuous, "monotonic", lambda: clock[0])
    monkeypatch.setattr(search_geometry.SearchGeometry, "relation", slow_relation)
    assert continuous.run_d6(problem, target_k=1, deadline=2.0, seed=17, variant="ils") == ()
    assert clock[0] == 2.0


def test_default_base_and_profiled_base_serialize_the_same_bytes():
    problem = _problem({"id": "disk", "quantity": 2, "radius": 10})
    source = (Pose("a", 0, 10, 10, 0, "source"), Pose("b", 0, 30.5, 10, 0, "source"))
    default = continuous.run_d6(problem, target_k=1, deadline=monotonic() + 3, seed=17, source=source)
    profile = D6Profile()
    base = _run(problem, source=source, variant="base", profile=profile)
    assert default and base == default
    assert serialize(problem, base) == serialize(problem, default)
    stats = profile.as_dict()
    assert stats["counts"]["proxy_pairs_scanned"] > 1
    assert stats["counts"]["accepted_moves"] > 0
    assert stats["phases"]["proposal_gate"]["calls"] >= 2
    assert {"initialize", "layout_build", "incident", "sweep"} <= stats["phases"].keys()
    assert json.loads(json.dumps(stats)) == stats


def test_invalid_variant_is_rejected():
    problem = _problem({"id": "disk", "quantity": 1, "radius": 5})
    with pytest.raises(ValueError, match="unknown D6 variant"):
        _run(problem, variant="typo")
