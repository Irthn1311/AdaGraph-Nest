from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import json
from math import isclose, pi
from time import monotonic

import pytest

from adagraph_nest.r07.problem import ContractError, Pose, empty_output, parse, serialize
from adagraph_nest.r07.search_geometry import SearchGeometry
from adagraph_nest.r07.state import GeometryPolicy
from adagraph_nest.r07.v062_repair import recover_source, run_repair as run_a2_repair
from adagraph_nest.r07.v063_geometry import (
    GeometryIssue, audit_layout, contact_neighbors, free_rectangles, nudge_walls,
    project_clearance, translated_shape,
)
from adagraph_nest.r07.v063_repair import _trim_indices, run_repair
from adagraph_nest.r07.v063_state import read_verified_wire, reconstruct_seed
from adagraph_nest.r07.verifier import verify_bytes


def _problem(*pieces):
    return parse(json.dumps({"L": 6000, "W": 1500, "pieces": pieces}).encode())


def _disk(radius=100):
    return {"id": "disk", "radius": radius, "quantity": 1}


def _poly():
    return {"id": "polygon", "quantity": 1,
            "vertices": [[100, 200], [500, 200], [500, 410], [100, 410]]}


def _pose(uid, kind, x, y, theta=0):
    return Pose(uid, kind, x, y, theta, "fixture")


def _geometry(problem):
    return SearchGeometry(problem, GeometryPolicy("sheet", (0, 0, problem.L, problem.W)))


def _seed(problem, raw, geometry):
    assert verify_bytes(problem, raw).verdict == "VALID"
    return reconstruct_seed(problem, read_verified_wire(problem, raw), geometry, deadline=monotonic() + 4)


@pytest.mark.parametrize("angle", [0.0, pi / 2, 3.31, 2 * pi - 1e-9])
def test_pose_fit_round_trip_uses_ordered_vertices_and_disk_center(angle):
    problem = _problem(_poly(), _disk())
    original = (_pose("p", 0, 700, 500, angle), _pose("d", 1, 1600, 500))
    raw = serialize(problem, original)
    geometry = _geometry(problem)
    seed = _seed(problem, raw, geometry)
    assert seed.wire.raw is raw
    assert seed.wire.n == 1 and seed.wire.sha256 == sha256(raw).hexdigest()
    polygon, disk = seed.poses
    assert isclose(polygon.theta_rad, angle, abs_tol=1e-12)
    assert isclose(polygon.anchor_x_mm, 700, abs_tol=1e-12)
    assert isclose(polygon.anchor_y_mm, 500, abs_tol=1e-12)
    assert (disk.anchor_x_mm, disk.anchor_y_mm, disk.theta_rad) == (1600, 500, 0)
    assert max(f.fit_to_pose_upper_mm for f in seed.fits) < Fraction(1, 10**9)
    assert verify_bytes(problem, serialize(problem, seed.poses)).n == 1
    for old, shape in zip(seed.poses, seed.shapes):
        moved = replace(old, anchor_x_mm=old.anchor_x_mm + .123, anchor_y_mm=old.anchor_y_mm - .165)
        assert translated_shape(shape, old, moved) == geometry.transformed(moved)


def test_wire_fit_records_vertex_residual_and_rejects_reflection():
    problem = _problem(_poly())
    raw = serialize(problem, (_pose("p", 0, 300, 500, pi / 2),))
    near = json.loads(raw)
    near["placements"][0]["vertices"][0][0] += 5e-7
    seed = _seed(problem, json.dumps(near).encode(), _geometry(problem))
    assert seed.fits[0].wire_to_fit_upper_mm > Fraction(1, 10**7)
    assert seed.fits[0].fit_to_pose_upper_mm < Fraction(1, 10**9)
    assert verify_bytes(problem, serialize(problem, seed.poses)).n == 1

    near["placements"][0]["vertices"].reverse()
    wrong = json.dumps(near).encode()
    assert verify_bytes(problem, wrong).verdict == "INVALID"
    with pytest.raises(ContractError, match="fit_"):
        reconstruct_seed(problem, read_verified_wire(problem, wrong), _geometry(problem), deadline=monotonic() + 2)


def test_wall_band_is_repaired_by_a_real_translation():
    problem = _problem(_disk())
    raw = b'{"placements":[{"set_id":7,"piece_id":"disk","center":[99.9999995,500]}]}'
    geometry = _geometry(problem)
    seed = _seed(problem, raw, geometry)
    start = audit_layout(problem, geometry, seed.poses, deadline=monotonic() + 2, seed=seed)
    issue, = start.issues
    assert issue.second is None
    assert (issue.verdict, issue.category) == ("CONFLICT", "wire_epsilon_band")
    assert -Fraction(1, 10**6) < issue.clearance.lower_mm < 0
    nudged = nudge_walls(problem, geometry, seed, seed.poses, deadline=monotonic() + 2)
    assert nudged[0].anchor_x_mm > 100
    assert audit_layout(problem, geometry, nudged, deadline=monotonic() + 2).strict_clean
    assert verify_bytes(problem, serialize(problem, nudged)).n == 1
    assert seed.wire.raw == raw


@pytest.mark.parametrize("family", ["disk-disk", "polygon-polygon", "polygon-disk"])
def test_pair_clearance_projects_actual_gap_without_changing_predicates(family):
    pieces = {
        "disk-disk": (_disk(),),
        "polygon-polygon": (_poly(),),
        "polygon-disk": (_poly(), _disk()),
    }[family]
    second_kind = int(len(pieces) == 2)
    x = {"disk-disk": 701, "polygon-polygon": 901, "polygon-disk": 1001}[family]
    problem = _problem(*pieces)
    raw = serialize(problem, (_pose("a", 0, 500, 500), _pose("b", second_kind, x - 5e-7, 600 if second_kind else 500)))
    geometry = _geometry(problem)
    seed = _seed(problem, raw, geometry)
    layout = audit_layout(problem, geometry, seed.poses, deadline=monotonic() + 2, seed=seed)
    issue, = layout.issues
    assert issue.second is not None
    assert (issue.category, issue.verdict) == ("wire_epsilon_band", "CONFLICT")
    assert Fraction("0.999999") < issue.clearance.lower_mm <= issue.clearance.upper_mm < 1
    repaired = project_clearance(problem, geometry, layout, deadline=monotonic() + 2)
    assert repaired.strict_clean
    assert repaired.poses != layout.poses
    assert verify_bytes(problem, serialize(problem, repaired.poses)).n == seed.wire.n
    assert geometry.relation(*layout.shapes) == "CONFLICT"


def test_deep_conflict_remains_outside_repair_band():
    problem = _problem(_disk())
    geometry = _geometry(problem)
    poses = (_pose("a", 0, 100, 400), _pose("b", 0, 102, 400))
    layout = audit_layout(problem, geometry, poses, deadline=monotonic() + 2)
    issue, = layout.issues
    assert issue.category == "outside_wire_band"
    assert project_clearance(problem, geometry, layout, deadline=monotonic() + 2) is layout


def test_box_contacts_rank_regions_even_when_boxes_in_a_concavity_overlap():
    elbow = {"id": "elbow", "quantity": 1,
             "vertices": [[0, 0], [500, 0], [500, 80], [80, 80], [80, 500], [0, 500]]}
    problem = _problem(elbow, _disk(40))
    geometry = _geometry(problem)
    poses = (_pose("a", 0, 200, 200), _pose("b", 1, 420, 420))
    layout = audit_layout(problem, geometry, poses, deadline=monotonic() + 2)
    assert layout.strict_clean
    assert contact_neighbors(layout.shapes, deadline=monotonic() + 2) == ({1}, {0})
    rectangles = free_rectangles(problem, layout.shapes, deadline=monotonic() + 2)
    assert rectangles
    for left, bottom, right, top in rectangles:
        assert 0 <= left < right <= problem.L and 0 <= bottom < top <= problem.W
        for shape in layout.shapes:
            l, b, r, t = shape.bbox
            pad = Fraction(5, 4)
            assert right <= l - pad or left >= r + pad or top <= b - pad or bottom >= t + pad


@pytest.mark.parametrize("engine", ["D4", "D5"])
@pytest.mark.parametrize("operator", ["frontier", "blocker"])
def test_bounded_repair_opens_frontier_and_produces_exact_next_quota(engine, operator):
    problem = _problem(_disk(700))
    raw = serialize(problem, (_pose("one", 0, 2050, 750), _pose("two", 0, 3950, 750)))
    assert verify_bytes(problem, raw).n == 2
    diag = {}
    poses = run_repair(problem, raw=raw, target_k=3, deadline=monotonic() + 4, seed=106101,
                       engine=engine, operator=operator, diagnostic=diag)
    assert (diag["status"], diag["reference"]) == ("proposal", "COMPATIBLE")
    assert diag["rigid_translation_mm"] != (0.0, 0.0)
    token = verify_bytes(problem, serialize(problem, poses))
    assert (token.verdict, token.n) == ("VALID", 3)
    assert verify_bytes(problem, raw).n == 2


@pytest.mark.parametrize("engine", ["D4", "D5"])
def test_repaired_epsilon_seed_can_gain_after_historical_reference_rejection(engine):
    problem = _problem(_disk(350))
    raw = serialize(problem, (_pose("one", 0, 1000, 349.9999995),
                              _pose("two", 0, 1700.9999995, 349.9999995)))
    assert verify_bytes(problem, raw).n == 2
    old = {}
    assert not run_a2_repair(problem, source=recover_source(problem, raw), target_k=3,
                             deadline=monotonic() + 4, seed=106101, engine=engine, diagnostic=old)
    assert old["reason"] == "reference_not_clean"
    report = {}
    repaired = run_repair(problem, raw=raw, target_k=3, deadline=monotonic() + 4, seed=106101,
                          engine=engine, diagnostic=report)
    assert report["nudged_poses"] == 2 and report["trimmed_reference_poses"] == 0
    assert report["after_nudge_issues"] and report["residual_issues"] == {}
    token = verify_bytes(problem, serialize(problem, repaired))
    assert (token.verdict, token.n) == ("VALID", 3)


def test_attempt_expiry_parse_failure_and_wrong_target_have_explicit_dispositions():
    problem = _problem(_disk())
    diag = {}
    assert not run_repair(problem, raw=empty_output(), target_k=1, deadline=monotonic() - 1,
                          seed=1, diagnostic=diag)
    assert (diag["status"], diag["reason"]) == ("deadline", "wire")
    assert not run_repair(problem, raw=empty_output(), target_k=2, deadline=monotonic() + 2,
                          seed=1, diagnostic=diag)
    assert (diag["status"], diag["reason"]) == ("import_failed", "target_is_not_next_kit")
    assert not run_repair(problem, raw=b"{}", target_k=1, deadline=monotonic() + 2,
                          seed=1, diagnostic=diag)
    assert (diag["status"], diag["reason"]) == ("import_failed", "wire")


def test_sampled_pool_quota_miss_carries_no_proposal():
    problem = _problem(_disk(751))
    report = {}
    assert not run_repair(problem, raw=empty_output(), target_k=1, deadline=monotonic() + 2,
                          seed=1, diagnostic=report)
    assert (report["status"], report["reason"]) == ("search_miss", "sampled_pool_lacks_quota")
    assert report["uncovered_quota_types"] == [0]


def test_trim_charges_wall_and_pair_releases_to_one_scope():
    def issue(i, j=None):
        return GeometryIssue(i, j, "CONFLICT", "wire_epsilon_band", None)

    assert _trim_indices((issue(0), issue(1, 2), issue(2, 3)), 2) == {0, 2}
    assert _trim_indices((issue(0), issue(1, 2), issue(3, 4)), 2) is None
