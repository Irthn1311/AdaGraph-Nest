from collections import Counter
from dataclasses import replace
import json
import logging
import math
from time import monotonic

import pytest

from adagraph_nest.r07 import construction
from adagraph_nest.r07.construction import run_d0, run_d1
from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.search_geometry import SearchGeometry
from adagraph_nest.r07.state import GeometryPolicy
from adagraph_nest.r07.verifier import verify_bytes


def _problem(*pieces, length=6000, width=1500):
    parsed = parse(json.dumps({"L": 6000, "W": 1500, "pieces": pieces}).encode())
    # The smaller sheets are unit geometries, outside the official input format.
    return replace(parsed, L=length, W=width)


def _disk(name, quantity=1):
    return {"id": name, "quantity": quantity, "radius": 1}


def _assert_valid(problem, poses, k):
    assert Counter(pose.type_index for pose in poses) == {
        index: k * piece.quantity for index, piece in enumerate(problem.pieces)
    }
    assert len({pose.uid for pose in poses}) == len(poses)
    geometry = SearchGeometry(problem, GeometryPolicy("sheet", (0, 0, problem.L, problem.W)))
    shapes = [geometry.transformed(pose) for pose in poses]
    for index, shape in enumerate(shapes):
        assert geometry.wall(shape) == "COMPATIBLE"
        assert all(geometry.relation(shape, other) == "COMPATIBLE" for other in shapes[:index])
    verified = verify_bytes(problem, serialize(problem, poses))
    assert verified.verdict == "VALID"
    assert verified.n == k


def test_d0_samples_noncardinal_pose_of_noncentered_polygon():
    # A 12 x 1 polygon can only fit diagonally in this 10 x 10 sheet.
    problem = _problem(
        {"id": "asymmetric", "quantity": 1, "vertices": [[5, 3], [17, 3], [16, 4], [5, 4]]},
        length=10, width=10,
    )
    poses = run_d0(problem, target_k=1, deadline=monotonic() + 2, seed=7)
    _assert_valid(problem, poses, 1)
    assert not math.isclose(poses[0].theta_rad % (math.pi / 2), 0.0)


def test_d0_contacts_find_exact_centerline_in_concave_pocket():
    problem = _problem(
        {"id": "u", "quantity": 1, "vertices": [
            [0, 0], [12, 0], [12, 10], [6, 10], [6, 4], [2, 4], [2, 10], [0, 10],
        ]},
        _disk("insert"),
        length=12, width=10,
    )
    bracket = Pose("u", 0, 0.0, 0.0, 0.0, "test")
    poses = run_d0(problem, target_k=1, deadline=monotonic() + 2, seed=2, source=(bracket,))
    _assert_valid(problem, poses, 1)
    assert poses[0] == bracket
    assert poses[1].anchor_x_mm == 4.0
    assert 6.0 <= poses[1].anchor_y_mm <= 9.0


@pytest.mark.parametrize("run", [run_d0, run_d1])
def test_constructor_revalidates_source_and_preserves_exact_quotas(run):
    problem = _problem(_disk("a"), _disk("b"))
    first = Pose("seed", 0, 1.0, 1.0, 0.0, "test")
    extra = Pose("extra", 0, 4.0, 1.0, 0.0, "test")
    conflict = Pose("conflict", 1, 1.0, 1.0, 0.0, "test")
    from_valid = run(problem, target_k=1, deadline=monotonic() + 2, seed=1, source=(first, extra))
    from_invalid = run(problem, target_k=1, deadline=monotonic() + 2, seed=1, source=(first, conflict))
    _assert_valid(problem, from_valid, 1)
    _assert_valid(problem, from_invalid, 1)
    assert first in from_valid
    assert all(pose.uid not in {"seed", "conflict"} for pose in from_invalid)


@pytest.mark.parametrize("run", [run_d0, run_d1])
@pytest.mark.parametrize("predicate", ["wall", "relation"])
def test_constructor_never_admits_unknown_and_obeys_expired_deadline(monkeypatch, run, predicate):
    problem = _problem(_disk("a", 2), length=10, width=3)
    monkeypatch.setattr(SearchGeometry, predicate, lambda *args: "UNKNOWN")
    assert run(problem, target_k=1, deadline=monotonic() + 2, seed=1) == ()
    assert run(problem, target_k=1, deadline=monotonic() - 1, seed=1) == ()


def test_t07_d1_discovers_and_repeats_pair_on_finite_lattice(caplog):
    problem = _problem(
        {"id": "bracket", "quantity": 1, "vertices": [
            [9, 4], [16, 4], [16, 5], [10, 5], [10, 8], [9, 8],
        ]},
        _disk("insert"),
        length=5, width=25,
    )
    with caplog.at_level(logging.DEBUG, logger=construction.__name__):
        poses = run_d1(problem, target_k=2, deadline=monotonic() + 3, seed=2)
    _assert_valid(problem, poses, 2)
    assert all(pose.provenance == "d1-motif" for pose in poses)
    assert all(pose.theta_rad != 0.0 for pose in poses if pose.type_index == 0)
    assert "'motifs_placed': 2" in caplog.text
    assert "'motifs_repeated': 1" in caplog.text
    assert "'lattice_copies': 1" in caplog.text


def test_t07_d1_breaks_motif_and_replenishes_separate_pockets(caplog):
    problem = _problem(_disk("block"), _disk("dots", 2), length=10, width=2)
    block = Pose("block", 0, 5.0, 1.0, 0.0, "test")
    # The intended pair needs centers about 3 mm apart. Neither pocket has
    # room for both, and the blocker requires at least 6 mm across pockets.
    with caplog.at_level(logging.DEBUG, logger=construction.__name__):
        poses = run_d1(problem, target_k=1, deadline=monotonic() + 2, seed=3, source=(block,))
    _assert_valid(problem, poses, 1)
    assert poses[0] == block
    left, right = sorted(pose.anchor_x_mm for pose in poses[1:])
    assert left <= 2 and right >= 8
    assert "'motifs_discovered': 1" in caplog.text
    assert "'motif_fallback_singles': 1" in caplog.text
