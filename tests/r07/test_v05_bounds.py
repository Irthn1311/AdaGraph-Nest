import json
from fractions import Fraction
from math import atan2

import pytest

from adagraph_nest.r07.bounds import EPS_MM, JUDGE_GAP_MM, judge_model_bounds
from adagraph_nest.r07.problem import ContractError, Pose, parse, serialize
from adagraph_nest.r07.state import GeometryPolicy
from adagraph_nest.r07.v05_bounds import certified_bounds, finite_capacity_cut
from adagraph_nest.r07.verifier import MODEL_ID, verify_bytes


def _input(*pieces):
    return parse(json.dumps({"L": 6000, "W": 1500, "pieces": pieces}).encode())


def _rectangle(length, width):
    return _input({"id": "rectangle", "quantity": 1, "vertices": [
        [0, 0], [length, 0], [length, width], [0, width],
    ]})


def _pose(i, x, y, theta=0, piece=0):
    return Pose(str(i), piece, x, y, theta, "test")


def test_orp_disk_projection_reaches_verified_upper_at_wall_and_gap_equality():
    problem = _input({"id": "p01", "quantity": 1, "radius": 705})
    raw = b"""{"placements":[
        {"set_id":1,"piece_id":"p01","center":[704.999999,704.999999]},
        {"set_id":2,"piece_id":"p01","center":[2115.999998,704.999999]},
        {"set_id":3,"piece_id":"p01","center":[3526.999997,704.999999]},
        {"set_id":4,"piece_id":"p01","center":[4937.999996,704.999999]}]}"""
    result = verify_bytes(problem, raw)
    bound = certified_bounds(problem)
    projection = next(item for item in bound.certificates if item.method == "equal_disk_projection")
    params = dict(projection.parameters)
    assert result.verdict == "VALID"
    assert result.n == projection.upper == bound.upper == 4
    assert bound.problem_digest == result.problem_digest
    assert bound.policy_id == result.model_id == MODEL_ID
    assert judge_model_bounds(problem).upper == 5
    assert params["bands"] == "1"
    assert Fraction(params["projected_separation_squared_mm2"]) == (
        (1410 + JUDGE_GAP_MM)**2 - (90 + 2 * EPS_MM)**2
    )


def test_disk_projection_counts_equal_radii_across_types_and_can_ignore_other_pieces():
    problem = _input(
        {"id": "A", "quantity": 2, "radius": 705},
        {"id": "B", "quantity": 1, "radius": 705},
        {"id": "tiny", "quantity": 1, "radius": 1},
        {"id": "polygon", "quantity": 1, "vertices": [[0, 0], [5, 0], [0, 5]]},
    )
    projection = next(item for item in certified_bounds(problem).certificates
                      if item.method == "equal_disk_projection" and item.piece_ids == ("A", "B"))
    assert int(dict(projection.parameters)["disk_capacity"]) == 4
    assert projection.upper == 1


def test_closed_projection_equality_keeps_both_end_centers():
    problem = _input({"id": "A", "quantity": 1, "radius": 750})
    poses = tuple(_pose(i, x, 750) for i, x in enumerate((750, 2251, 3752)))
    result = verify_bytes(problem, serialize(problem, poses))
    assert result.verdict == "VALID"
    assert certified_bounds(problem).upper == result.n == 3
    oversized = _input({"id": "A", "quantity": 1, "radius": 751})
    assert certified_bounds(oversized).upper == 0


def test_polygon_containment_covers_both_quadrants_with_strict_witnesses():
    # Each separate axis span can be small, but no shared angle fits.
    problem = _rectangle(6170, 120)
    bound = certified_bounds(problem)
    assert judge_model_bounds(problem).upper > 0
    assert bound.upper == 0
    certificate = next(item for item in bound.certificates if item.method == "polygon_containment")
    for swapped in (False, True):
        intervals = sorted(
            (cell.t_low, cell.t_high) for cell in certificate.angle_exclusions if cell.quarter_turn == swapped
        )
        assert intervals[0][0] == 0 and intervals[-1][1] == 1
        assert all(first[1] == second[0] for first, second in zip(intervals, intervals[1:]))
    assert all(cell.projection_lower_mm > cell.wall_span_mm for cell in certificate.angle_exclusions)


@pytest.mark.parametrize(("length", "width", "x", "y", "theta"), [
    (6000, 1500, 0, 0, 0),
    (6100, 10, 10, 0, atan2(9, 40)),
])
def test_containment_preserves_verified_exact_wall_or_nonaxis_fit(length, width, x, y, theta):
    problem = _rectangle(length, width)
    token = verify_bytes(problem, serialize(problem, (_pose(1, x, y, theta),)))
    assert token.verdict == "VALID"
    bound = certified_bounds(problem)
    assert bound.upper >= token.n == 1
    assert all(certificate.method != "polygon_containment" for certificate in bound.certificates)


def test_finite_geometric_cut_cannot_lower_global_bound():
    problem = _input({"id": "A", "quantity": 1, "radius": 100},
                     {"id": "B", "quantity": 1, "radius": 100})
    policy = GeometryPolicy("sheet", (0, 0, 6000, 1500))
    pool = (_pose(0, 110, 110), _pose(1, 115, 110, piece=1))
    cut = finite_capacity_cut(problem, policy, (), pool, ((0, 1),), target_k=1)
    assert cut.scope.problem_digest == problem.problem_digest
    assert cut.scope.policy_digest == policy.digest
    assert cut.excluded_target == 1 and cut.result.cut_capacity == 1
    assert certified_bounds(problem).upper > cut.excluded_target
    unknown = finite_capacity_cut(problem, policy, (), pool, ((0, 1),), target_k=1, augmentation_limit=0)
    assert unknown.result.status == "UNKNOWN" and unknown.excluded_target is None
    saturated = finite_capacity_cut(problem, policy, (), pool, ((0,), (1,)), target_k=1)
    assert saturated.result.status == "SATURATED" and saturated.excluded_target is None


def test_finite_cut_requires_fixed_compatibility_and_real_clique_edges():
    problem = _input({"id": "A", "quantity": 2, "radius": 100})
    policy = GeometryPolicy("sheet", (0, 0, 6000, 1500))
    left = _pose(1, 200, 200)
    right = _pose(2, 401, 200)  # Equality is compatible.
    with pytest.raises(ContractError, match="certified pairwise conflict"):
        finite_capacity_cut(problem, policy, (), (left, right), ((0, 1),), target_k=1)
    with pytest.raises(ContractError, match="fixed layout"):
        finite_capacity_cut(problem, policy, (left,), (_pose(3, 201, 200),), ((0,),), target_k=1)
    proof = finite_capacity_cut(problem, policy, (left,), (), (), target_k=1)
    assert proof.scope.deficits == (1,)
    assert proof.excluded_target == 1
