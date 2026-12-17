"""Fixed-domain graph ablation checks against the exhaustive ternary oracle."""

import json
from functools import partial
from itertools import combinations
from time import monotonic

import pytest

from adagraph_nest.r07.finite import build_repair_graph, solve_d5_fixed_pool
from adagraph_nest.r07.graph_diagnostics import profile_graph_fixture
from adagraph_nest.r07.graph_profiles import GRAPH_MODES, GraphMetrics, GraphWorkspace
from adagraph_nest.r07.problem import Pose, parse
from adagraph_nest.r07.repair import solve_d4_fixed_pool
from adagraph_nest.r07.search_geometry import SearchGeometry
from adagraph_nest.r07.state import GeometryPolicy

PROBLEM = parse(
    b'{"L":6000,"W":1500,"pieces":[{"id":"disk","radius":2,"quantity":1},'
    b'{"id":"poly","vertices":[[0,0],[4,0],[4,4],[0,4]],"quantity":1}]}'
)
POLICY = GeometryPolicy("sheet", (0, 0, PROBLEM.L, PROBLEM.W))
COMPACT = partial(solve_d5_fixed_pool, search_strategy="compact")
SOLVERS = (solve_d4_fixed_pool, solve_d5_fixed_pool, partial(solve_d5_fixed_pool, search_strategy="quorum"), COMPACT)


def _pose(uid, x, y=12, kind=0, angle=0):
    return Pose(uid, kind, x, y, angle, "fixture")


def _build(workspace=None, *, problem=PROBLEM, policy=POLICY, target_k=1, **kwargs):
    graph = build_repair_graph(
        problem, policy, target_k=target_k, deadline=monotonic() + 3, workspace=workspace, **kwargs,
    )
    assert graph is not None
    return graph


def _solve(solve, graph, budget=0, metrics=None):
    result = solve(graph, max_removed=budget, deadline=monotonic() + 3, metrics=metrics)
    assert result.reason != "deadline"
    return result


def _oracle(fixed, old, pool, budget):
    geometry = SearchGeometry(PROBLEM, POLICY)
    unknown = False
    certain_losses = []
    for chosen in combinations(old + pool, 2 - len(fixed)):
        poses = fixed + chosen
        if {p.type_index for p in poses} != {0, 1}:
            continue
        loss = len(set(old) - set(chosen))
        if loss > budget:
            continue
        shapes = tuple(map(geometry.transformed, poses))
        verdicts = {geometry.wall(shape) for shape in shapes}
        verdicts.update(geometry.relation(a, b) for a, b in combinations(shapes, 2))
        if "CONFLICT" not in verdicts:
            if "UNKNOWN" in verdicts:
                unknown = True
            else:
                certain_losses.append(loss)
    if certain_losses:
        return "SAT", min(certain_losses)
    return ("UNKNOWN" if unknown else "UNSAT"), None


@pytest.mark.parametrize("mode", GRAPH_MODES)
def test_graph_profiles_exhaustive_real_geometry(mode):
    workspace = GraphWorkspace(mode, max_entries=7)
    disk = _pose("old-disk", 5)
    outside = _pose("outside", 1)
    distant = _pose("distant", 32)
    clash = _pose("clash", 7, kind=1)
    touch = _pose("touch", 8, kind=1)
    undecided = _pose("undecided", 8, kind=1, angle=1e-36)
    # At x=8, the exact unrotated gap to the old disk is 1 mm. The tiny
    # rotation widens the predicate enclosure around that equality.
    geometry = SearchGeometry(PROBLEM, POLICY)
    assert geometry.relation(geometry.transformed(disk), geometry.transformed(undecided)) == "UNKNOWN"
    members = (outside, distant, clash, touch, undecided)
    observed = set()
    for size in range(len(members) + 1):
        for pool in combinations(members, size):
            for fixed, old in (((), ()), ((disk,), ()), ((), (disk,))):
                domain = {"fixed": fixed, "old": old, "candidates": pool}
                baseline = _build(**domain)
                candidate = _build(workspace, **domain)
                assert baseline.digest == candidate.digest and baseline.candidates == candidate.candidates
                for budget in (0, 1):
                    expected, loss = _oracle(fixed, old, pool, budget)
                    observed.add(expected)
                    for solver in SOLVERS:
                        result = _solve(solver, candidate, budget)
                        assert result.status == expected
                        if expected == "SAT":
                            assert len(result.removed_old) == loss
    assert observed == {"SAT", "UNSAT", "UNKNOWN"}


def test_lazy_eager_and_spatial_phase_counts():
    old = (_pose("old", 5),)
    pool = (_pose("poly", 12, kind=1), _pose("far-disk", 50), _pose("other-poly", 80, kind=1))
    for mode in ("lazy", "eager", "spatial"):
        preparation, search = GraphMetrics(), GraphMetrics()
        graph = _build(GraphWorkspace(mode, max_entries=2), old=old, candidates=pool, metrics=preparation)
        result = _solve(solve_d5_fixed_pool, graph, metrics=search)
        assert result.status == "SAT"
        assert search.wall_ns == search.non_pair_ns + search.pair_ns
        assert 0 < search.pair_ns <= search.wall_ns and search.graph_relation_hits > 0
        assert preparation.eager_pairs == (2 if mode == "eager" else 0)
        assert preparation.geometry_pair_calls == {"eager": 5, "lazy": 3, "spatial": 0}[mode]
        assert preparation.spatial_index_prunes == (3 if mode == "spatial" else 0)
        assert preparation.compatible_certificates == preparation.geometry_pair_calls + preparation.spatial_index_prunes
    for mode in ("lazy", "eager", "spatial"):
        prep, search = GraphMetrics(), GraphMetrics()
        graph = _build(GraphWorkspace(mode), candidates=pool, metrics=prep)
        assert _solve(solve_d4_fixed_pool, graph, metrics=search).status == "SAT"
        assert search.edge_cache_hits == (1 if mode == "eager" else 0)
        assert search.spatial_certificates == (1 if mode == "spatial" else 0)


def test_incremental_cache_uses_exact_positions_and_policy_partition():
    ws = GraphWorkspace("incremental", max_entries=8)
    old = (_pose("old", 5),)
    first = _pose("first", 8, kind=1)
    domain = {"old": old, "candidates": (first,)}
    base = _build(ws, **domain)
    changed_uid = _pose("renamed", 8, kind=1)
    warm = GraphMetrics()
    revised = _build(ws, old=old, candidates=(changed_uid,), revision=1, metrics=warm)
    assert revised.digest != base.digest
    assert warm.transform_hits == warm.wall_hits == 2 and warm.primitive_pair_hits == 1
    moved = GraphMetrics()
    shifted = _build(ws, old=old, candidates=(_pose("renamed", 7.999999999999999, kind=1),), metrics=moved)
    assert shifted.candidates[1].blockers == frozenset(("old",))
    assert moved.geometry_pair_calls == 1 and moved.primitive_pair_hits == 0
    cold = GraphMetrics()
    stricter = _build(ws, **domain, policy=GeometryPolicy("sheet", POLICY.bounds_mm, gap_mm=2), metrics=cold)
    assert stricter.candidates[1].blockers == frozenset(("old",))
    assert cold.transform_hits == cold.wall_hits == cold.primitive_pair_hits == 0
    other = parse(b'{"L":6000,"W":1500,"pieces":[{"id":"new","radius":3,"quantity":1}]}')
    changed_problem = GraphMetrics()
    _build(ws, problem=other, candidates=old, policy=GeometryPolicy("sheet", POLICY.bounds_mm, gap_mm=2),
           metrics=changed_problem)
    assert changed_problem.transform_hits == 0
    assert len(ws._primitives.entries) <= ws.max_entries


def test_graph_reuse_matches_only_exact_domain_and_bounds_retained_edges():
    pool = (_pose("disk", 5), _pose("poly", 20, kind=1), _pose("other", 40, kind=1))
    ws = GraphWorkspace("reuse", max_entries=1)
    base = _build(ws, candidates=pool)
    initial = GraphMetrics()
    assert _solve(solve_d5_fixed_pool, base, metrics=initial).status == "SAT"
    assert initial.geometry_pair_calls == 1
    prep, search = GraphMetrics(), GraphMetrics()
    warm = _build(ws, candidates=pool, metrics=prep)
    assert warm is base and prep.graph_hits == 1 and prep.transform_calls == 0
    assert _solve(solve_d5_fixed_pool, warm, metrics=search).status == "SAT"
    assert search.edge_cache_hits == 1 and search.geometry_pair_calls == 0
    assert len(warm._edges.entries) == 1
    for kwargs in (
        {"revision": 1}, {"fixed": (pool[0],)}, {"old": (pool[1],)},
        {"candidates": pool[::-1]}, {"candidates": pool[:-1]},
        {"candidates": (_pose("disk", 6), *pool[1:])},
        {"policy": GeometryPolicy("sheet", POLICY.bounds_mm, gap_mm=2)},
    ):
        assert _build(ws, candidates=pool) is ws._graph
        missed = GraphMetrics()
        changed = _build(ws, **({"candidates": pool} | kwargs), metrics=missed)
        assert changed.digest != base.digest and missed.graph_hits == 0
        assert not changed._edges.entries
    expired = GraphMetrics()
    assert build_repair_graph(
        PROBLEM, POLICY, target_k=1, deadline=monotonic(), candidates=pool, workspace=ws, metrics=expired,
    ) is None
    assert expired.graph_hits == 0


def test_profiles_reject_geometry_injection():
    with pytest.raises(ValueError, match="built-in search geometry"):
        _build(GraphWorkspace("incremental"), geometry=SearchGeometry(PROBLEM, POLICY))


def test_compact_reuses_pair_geometry_across_target_and_revision_only_when_key_matches():
    ws = GraphWorkspace("compact", max_entries=32)
    disk = _pose("disk", 5)
    pool = (disk, _pose("maybe", 8, kind=1, angle=1e-36), _pose("clash", 6, kind=1), _pose("far", 40, kind=1))
    first, warm, changed = GraphMetrics(), GraphMetrics(), GraphMetrics()
    graph = _build(ws, candidates=pool)
    solved = _solve(COMPACT, graph, metrics=first)
    assert solved.status == "SAT"
    assert first.compact_unknown_edges >= 1 and first.compact_conflict_edges >= 1
    assert first.compact_box_prunes == 3
    assert first.compact_search_extensions > 0 and first.compact_mask_bytes > 0
    second_graph = _build(ws, candidates=pool, target_k=2, revision=2)
    second = _solve(COMPACT, second_graph, metrics=warm)
    assert second.status == "UNSAT" and second.scope.digest != solved.scope.digest
    assert warm.compact_cache_hits == 1 and warm.compact_pair_checks == 0
    assert warm.compact_mask_bytes == first.compact_mask_bytes
    assert _solve(COMPACT, _build(ws, candidates=pool[::-1]), metrics=changed).status == "SAT"
    assert changed.compact_cache_hits == 0 and changed.compact_pair_checks > 0
    stricter = GeometryPolicy("sheet", POLICY.bounds_mm, gap_mm=2)
    changed_policy = GraphMetrics()
    assert _solve(COMPACT, _build(ws, policy=stricter, candidates=pool[::-1]), metrics=changed_policy).status == "SAT"
    assert changed_policy.compact_cache_hits == 0


@pytest.mark.parametrize(("limit", "reason"), [
    ({"compact_max_vertices": 2}, "vertex_limit"),
    ({"compact_max_pairs": 1}, "pair_limit"),
])
def test_compact_limits_fall_back_without_caching_partial_rows(limit, reason):
    ws = GraphWorkspace("compact", **limit)
    pool = (_pose("disk", 5), _pose("poly", 6, kind=1), _pose("other", 7, kind=1))
    graph = _build(ws, candidates=pool)
    metrics = GraphMetrics()
    assert _solve(COMPACT, graph, metrics=metrics) == _solve(SOLVERS[2], graph)
    assert metrics.compact_fallbacks == 1 and metrics.compact_fallback_reason == reason
    assert ws._compact is None


def test_graph_diagnostics_reports_fixture_phases_and_byte_verdict():
    pool = (_pose("disk", 5), _pose("conflict", 6, kind=1), _pose("poly", 80, kind=1))
    report = profile_graph_fixture(
        PROBLEM, POLICY, target_k=1, max_removed=0, deadline=monotonic() + 3, candidates=pool,
        workspace=GraphWorkspace("compact"), search_strategy="compact", track_allocations=True,
    )
    assert report["status"] == "SAT" and report["verification"]["verdict"] == "VALID"
    assert report["verification"]["n"] == 1 and report["generation"]["wall_ns"] == 0
    assert report["build"]["transform_calls"] == 3 and report["component_sizes"] == [2, 1]
    assert report["search"]["compact_pair_checks"] == 1 and report["search"]["compact_box_prunes"] == 2
    assert report["python_allocations"]["peak_bytes"] >= report["python_allocations"]["current_bytes"] > 0
    json.dumps(report)
