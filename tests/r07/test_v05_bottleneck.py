from hashlib import sha256
from itertools import combinations
import json
from random import Random
from time import monotonic

import pytest

from adagraph_nest.r07.finite import build_repair_graph, solve_d5_fixed_pool
from adagraph_nest.r07.problem import ContractError, Pose, parse, serialize
from adagraph_nest.r07.repair import solve_d4_fixed_pool
from adagraph_nest.r07.state import GeometryPolicy
from adagraph_nest.r07.v05_bottleneck import (
    diagnose_fixed_pool, diagnose_fixed_source, recommend_action,
)
from adagraph_nest.r07.verifier import verify_bytes


def _deadline():
    return monotonic() + 5


def _problem(*quantities):
    return parse(json.dumps({
        "L": 6000, "W": 1500,
        "pieces": [
            {"id": str(kind), "radius": 2, "quantity": quantity}
            for kind, quantity in enumerate(quantities)
        ],
    }).encode())


def _pose(x, kind=0, uid=None):
    return Pose(uid or f"p{x}", kind, x, 20, 0.0, "test")


def _policy(problem, *, gap=1):
    return GeometryPolicy("sheet", (0, 0, problem.L, problem.W), gap_mm=gap)


def _graph(problem, *, source=(), candidates=(), fixed=(), k=1, revision=0, gap=1, geometry=None):
    graph = build_repair_graph(
        problem, _policy(problem, gap=gap), old=source, fixed=fixed, candidates=candidates,
        target_k=k, revision=revision, deadline=_deadline(), geometry=geometry,
    )
    assert graph is not None
    return graph


def _diagnose(graph, r=0, **kwargs):
    return diagnose_fixed_pool(graph, max_removed=r, deadline=_deadline(), **kwargs)


def _finding(receipt, reason, branch=None):
    return next(f for f in receipt.findings if f.reason == reason and (branch is None or f.branch == branch))


def _canonical_digest(value):
    payload = json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True, allow_nan=False)
    return sha256(payload.encode("ascii")).hexdigest()


def test_matched_count_baseline_exact_old_positions_and_real_byte_verifier():
    problem = _problem(1, 1)
    old = _pose(20, uid="old-A")
    pool = (_pose(21, 1), _pose(45), _pose(20, uid="alias-of-old-A"))
    graph = _graph(problem, source=(old,), candidates=pool)
    blocked = _diagnose(graph)
    assert blocked.reason == "old_release_budget_shortage"
    budget_cut = _finding(blocked, blocked.reason)
    assert budget_cut.finite_certificate_digest
    assert budget_cut.evidence["excluded_by_budget"][0]["old_uids"] == [old.uid]
    assert solve_d5_fixed_pool(graph, max_removed=0, deadline=_deadline()).status == "UNSAT"

    diagnosed = _diagnose(graph, r=1)
    assert diagnosed.count_baseline == blocked.count_baseline
    assert diagnosed.count_baseline["candidate_count"] == 3
    assert diagnosed.count_baseline["keep_all_mrv_order"] == [1]
    assert diagnosed.reason == "exact_old_blockers"
    finding = _finding(diagnosed, diagnosed.reason, "replacement")
    assert finding.evidence["min_total_releases"] == 1
    assert finding.finite_certificate_digest
    assert _finding(diagnosed, "keep_all_candidate_shortage").scope_digest != finding.scope_digest
    action = recommend_action(diagnosed, graph, max_removed=1)
    assert (action.role, action.action, action.type_indices, action.old_uids) == (
        "repair", "try_local_release", (1,), (old.uid,),
    )
    for solver in (solve_d4_fixed_pool, solve_d5_fixed_pool):
        result = solver(graph, max_removed=1, deadline=_deadline())
        assert result.status == "SAT"
        assert result.scope.graph_digest == diagnosed.scope.graph_digest
        assert result.removed_old == action.old_uids
        verified = verify_bytes(problem, serialize(problem, result.poses))
        assert verified.verdict == "VALID" and verified.n == 1

    wrapper = diagnose_fixed_source(
        problem, _policy(problem), source=(old,), candidates=pool,
        target_k=1, max_removed=1, deadline=_deadline(),
    )
    assert wrapper is not None and wrapper.as_dict() == diagnosed.as_dict()


def test_hall_cut_explains_shortage_even_when_counts_and_total_slots_suffice():
    problem = _problem(1, 1, 1)
    pool = (_pose(20), _pose(21, 1), _pose(70, 2), _pose(100, 2))
    graph = _graph(problem, candidates=pool)
    result = _diagnose(graph)
    cut = _finding(result, "clique_capacity_shortage", "keep_all")
    assert result.reason == cut.reason and cut.finite_certificate_digest
    assert result.count_baseline["nonconflicting_keep_all_counts"] == [1, 1, 2]
    assert cut.evidence["demand"] == len(cut.evidence["cliques"]) == 3
    assert cut.evidence["flow"] == cut.evidence["cut_capacity"] == 2
    assert cut.evidence["shortage"] == 1 and cut.evidence["type_indices"] == [0, 1]
    assert result.recommendation.action == "diversify_pool"
    exact = solve_d5_fixed_pool(graph, max_removed=0, deadline=_deadline())
    assert exact.status == "UNSAT" and exact.scope.graph_digest == result.scope.graph_digest

    enlarged = _graph(problem, candidates=(*pool, _pose(200, 1)))
    assert solve_d5_fixed_pool(enlarged, max_removed=0, deadline=_deadline()).status == "SAT"
    with pytest.raises(ContractError, match="scope mismatch"):
        recommend_action(result, enlarged)


def test_residual_return_path_through_sink_and_unsupported_incidence():
    disk = _problem(1)
    graph = _graph(disk, candidates=(_pose(20), _pose(40)))
    receipt = _diagnose(graph)
    residual = _finding(receipt, "residual_support")
    assert residual.finite_certificate_digest
    assert residual.evidence["assigned"] == [[0, 0]]
    assert residual.evidence["unsupported"] == []
    assert residual.evidence["return_paths"] == [[0, 1, [3, 4, 2, 1]]]
    assert residual.evidence["node_layout"]["sink"] == 4
    assert receipt.reason == "no_proven_bottleneck"

    mixed = _problem(1, 1)
    alternate = _graph(mixed, candidates=(_pose(20), _pose(21, 1), _pose(40)))
    limited = _diagnose(alternate)
    witness = _finding(limited, "residual_support")
    assert witness.evidence["unsupported"] == [[0, 0]]
    assert witness.evidence["assigned"] == [[0, 1], [1, 0]]
    assert limited.recommendation.action == "prioritize_supported"
    assert solve_d5_fixed_pool(alternate, max_removed=0, deadline=_deadline()).status == "SAT"


class _TableGeometry:
    def __init__(self, *, walls=None, pairs=None):
        self.walls = walls or {}
        self.pairs = pairs or {}

    def transformed(self, pose):
        return pose.anchor_x_mm

    def wall(self, shape):
        return self.walls.get(shape, "COMPATIBLE")

    def relation(self, first, second):
        return self.pairs.get(frozenset((first, second)), "COMPATIBLE")


def test_unknown_is_optimistic_for_cuts_and_never_a_release_witness():
    problem = _problem(1, 1)
    old, blocked, unresolved, alternative = _pose(20), _pose(21, 1), _pose(26, 1), _pose(40)
    geo = _TableGeometry(
        walls={21: "UNKNOWN"},
        pairs={frozenset((20, 21)): "CONFLICT", frozenset((20, 26)): "UNKNOWN"},
    )
    graph = _graph(problem, source=(old,), candidates=(blocked, unresolved, alternative), geometry=geo)
    receipt = _diagnose(graph, r=1)
    assert receipt.reason == "unresolved_geometry"
    assert receipt.count_baseline["nonconflicting_keep_all_counts"] == [1, 1]
    assert not any(item.reason in ("candidate_pool_shortage", "exact_old_blockers") for item in receipt.findings)
    assert _finding(receipt, "unresolved_geometry").finite_certificate_digest is None
    assert solve_d5_fixed_pool(graph, max_removed=0, deadline=_deadline()).status == "UNKNOWN"
    assert solve_d5_fixed_pool(graph, max_removed=1, deadline=_deadline()).status == "SAT"


def test_scope_expires_after_pool_order_target_revision_policy_source_or_budget_change():
    problem = _problem(1)
    fixed = (_pose(20),)
    pool = (_pose(45), _pose(70))
    first = _graph(problem, fixed=fixed, candidates=pool, k=2)
    receipt = _diagnose(first)
    for changed in (
        _graph(problem, fixed=fixed, candidates=pool[::-1], k=2),
        _graph(problem, fixed=fixed, candidates=pool, k=1),
        _graph(problem, fixed=fixed, candidates=pool, k=2, revision=1),
        _graph(problem, fixed=fixed, candidates=pool, k=2, gap=2),
        _graph(problem, fixed=(_pose(30),), candidates=pool, k=2),
        _graph(problem, source=fixed, candidates=pool, k=2),
    ):
        with pytest.raises(ContractError, match="scope mismatch"):
            recommend_action(receipt, changed)
        assert _diagnose(changed).scope.digest != receipt.scope.digest
    with pytest.raises(ContractError, match="scope mismatch"):
        recommend_action(receipt, first, max_removed=1)


def test_provenance_and_capacity_limits_remain_advisory_and_sidecar_rehashes():
    problem = _problem(1, 1)
    graph = _graph(problem, candidates=(_pose(20), _pose(50, 1)))
    generation = {"seed": 50, "limits_hit": ["angle_cap", "pose_cap"]}
    receipt = _diagnose(graph, generation=generation, max_capacity_candidates=1)
    assert receipt.reason == "candidate_generation_limited"
    assert all(item.finite_certificate_digest is None for item in receipt.findings)
    assert _finding(receipt, "capacity_candidate_limit").evidence == {"limit": 1, "candidate_count": 2}
    assert _finding(receipt, "candidate_generation_limited").evidence["limits_hit"] == generation["limits_hit"]
    assert receipt.count_baseline == _diagnose(graph).count_baseline
    assert receipt.scope.digest == _diagnose(graph).scope.digest
    raw = receipt.as_dict()
    assert raw["generation"] == generation
    digest = raw.pop("receipt_digest")
    assert digest == _canonical_digest(raw) == receipt.receipt_digest == receipt.summary()["receipt_digest"]
    assert "evidence" not in receipt.summary()["findings"][0]
    generation["limits_hit"].append("changed")
    assert receipt.receipt_digest == digest
    with pytest.raises(ContractError, match="generation provenance"):
        _diagnose(graph, generation={"limits_hit": "not-a-list"})


def test_bad_reference_deadline_and_surplus_have_distinct_reasons():
    problem = _problem(1)
    a, b = _pose(20), _pose(21)
    dirty = _graph(problem, source=(a, b))
    result = _diagnose(dirty)
    assert result.reason == "reference_not_clean" and result.findings[0].finite_certificate_digest is None
    late = diagnose_fixed_pool(dirty, max_removed=0, deadline=monotonic())
    assert late.reason == "diagnosis_deadline" and late.findings[0].finite_certificate_digest is None
    assert late.count_baseline == {"status": "not_counted"}
    assert diagnose_fixed_source(
        problem, _policy(problem), source=(a,), candidates=(), target_k=1, max_removed=0, deadline=monotonic(),
    ) is None
    surplus = _diagnose(_graph(problem, fixed=(a, _pose(40))))
    assert surplus.reason == "fixed_quota_surplus" and surplus.findings[0].finite_certificate_digest
    old = _diagnose(_graph(problem, source=(a, _pose(40))))
    assert old.reason == "old_quota_surplus" and old.findings[0].finite_certificate_digest
    assert _diagnose(_graph(problem, source=(a,))).reason == "reference_at_target"


def test_quota_surplus_and_exact_blocker_release_bound_counts_distinct_old_uids():
    problem = _problem(1, 1)
    old = (_pose(20), _pose(40), _pose(60, 1))
    pool = (_pose(61),)
    graph = _graph(problem, source=old, candidates=pool)
    # One A must already be released. Releasing old B for the new A would
    # take one more release, but a replacement using only old poses still fits.
    receipt = _diagnose(graph, r=1)
    assert receipt.reason == "keep_all_quota_surplus"
    assert solve_d5_fixed_pool(graph, max_removed=1, deadline=_deadline()).status == "SAT"
    assert not any(item.reason == "old_release_budget_shortage" for item in receipt.findings)

    problem = _problem(1, 1, 1)
    graph = _graph(problem, source=old, candidates=(_pose(61, 2), _pose(100, 1)))
    receipt = _diagnose(graph, r=1)
    witness = _finding(receipt, "old_release_budget_shortage")
    assert witness.evidence["quota_surplus"] == [1, 0, 0]
    excluded, = witness.evidence["excluded_by_budget"]
    assert excluded["old_uids"] == [old[2].uid] and excluded["min_total_releases"] == 2
    assert _diagnose(graph, r=2).reason == "exact_old_blockers"
    assert solve_d5_fixed_pool(graph, max_removed=2, deadline=_deadline()).status == "SAT"


def test_scoped_impossibility_never_rules_out_optimistic_exhaustive_assignment():
    rng = Random(881)
    problem = _problem(1, 1)
    poses = tuple(_pose(x, kind) for x, kind in ((20, 0), (30, 0), (40, 0), (50, 1), (60, 1)))
    outcomes = ("COMPATIBLE", "CONFLICT", "UNKNOWN")
    for r in (0, 1):
        for _ in range(24):
            geo = _TableGeometry(
                walls={p.anchor_x_mm: rng.choice(outcomes) for p in poses[1:]},
                pairs={frozenset((a.anchor_x_mm, b.anchor_x_mm)): rng.choice(outcomes)
                       for a, b in combinations(poses, 2)},
            )
            graph = _graph(problem, source=poses[:1], candidates=poses[1:], geometry=geo)
            receipt = _diagnose(graph, r=r)
            possible = []
            for a, b in combinations(poses, 2):
                if a.type_index == b.type_index or (r == 0 and a != poses[0]):
                    continue
                x, y = a.anchor_x_mm, b.anchor_x_mm
                if "CONFLICT" not in (geo.wall(x), geo.wall(y), geo.relation(x, y)):
                    possible.append((a, b))
            for item in receipt.findings:
                if item.reason in ("candidate_pool_shortage", "old_release_budget_shortage"):
                    assert item.finite_certificate_digest and not possible
                elif item.reason in ("keep_all_candidate_shortage", "clique_capacity_shortage"):
                    assert item.finite_certificate_digest
                    kept = [chosen for chosen in possible if poses[0] in chosen]
                    assert not (kept if item.branch == "keep_all" else possible)
