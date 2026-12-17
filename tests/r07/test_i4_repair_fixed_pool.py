import json
from functools import partial
from itertools import combinations, product
from random import Random
from time import monotonic

import pytest

from adagraph_nest.r07 import finite, repair
from adagraph_nest.r07.graph_profiles import GraphMetrics
from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.state import GeometryPolicy
from adagraph_nest.r07.verifier import verify_bytes


OK, NO, MAYBE = "COMPATIBLE", "CONFLICT", "UNKNOWN"


class TableGeometry:
    def __init__(self, *, walls=None, pairs=None):
        self.walls = walls or {}
        self.pairs = pairs or {}

    def transformed(self, pose):
        return pose.anchor_x_mm

    def wall(self, shape):
        return self.walls.get(shape, OK)

    def relation(self, first, second):
        return self.pairs.get(frozenset((first, second)), OK)


def _pose(x, kind=0, uid=None):
    return Pose(uid or f"p{x}", kind, x, 10, 0.0, "test")


def _problem(*quantities):
    return parse(json.dumps({
        "L": 6000, "W": 1500,
        "pieces": [
            {"id": str(i), "radius": 2, "quantity": quantity}
            for i, quantity in enumerate(quantities)
        ],
    }).encode())


def _graph(problem, geometry, *, old=(), candidates=(), fixed=(), k=1, policy=None):
    graph = finite.build_repair_graph(
        problem, policy or GeometryPolicy("sheet", (0, 0, problem.L, problem.W)),
        target_k=k, deadline=monotonic() + 5,
        fixed=fixed, old=old, candidates=candidates, geometry=geometry,
    )
    assert graph is not None
    return graph


QUORUM = partial(finite.solve_d5_fixed_pool, search_strategy="quorum")
COMPACT = partial(finite.solve_d5_fixed_pool, search_strategy="compact")
SOLVERS = (repair.solve_d4_fixed_pool, finite.solve_d5_fixed_pool, QUORUM, COMPACT)


def _solve(solver, graph, budget, **kwargs):
    return solver(graph, max_removed=budget, deadline=monotonic() + 5, **kwargs)


@pytest.mark.parametrize("solver", SOLVERS)
def test_i4_zero_one_many_budget_and_joint_admissions(solver):
    a, b, c = _pose(1), _pose(2), _pose(3)
    joint = (_pose(4, 1), _pose(5), _pose(6))
    aliases = (_pose(1, uid="same-old"), _pose(1, uid="same-old"))
    problem = _problem(3, 1)
    direct_graph = _graph(problem, TableGeometry(), old=(a, b, c), candidates=(joint[0],))
    assert _solve(solver, direct_graph, 0).removed_old == ()
    single_graph = _graph(
        problem, TableGeometry(pairs={frozenset((2, 4)): NO}),
        old=(a, b, c), candidates=(joint[0], joint[1]),
    )
    assert _solve(solver, single_graph, 0).status == "UNSAT"
    assert _solve(solver, single_graph, 1).removed_old == (b.uid,)
    graph = _graph(
        problem, TableGeometry(pairs={frozenset((2, 4)): NO, frozenset((3, 4)): NO,
                                      frozenset((2, 5)): NO}),
        old=(a, b, c), candidates=(*aliases, *joint),
    )
    assert graph.candidates[0].aliases == (a, *aliases)
    assert graph.candidates[3].blockers == {b.uid, c.uid}
    assert not graph.candidates[3].direct
    assert _solve(solver, graph, 1).status == "UNSAT"
    result = _solve(solver, graph, 2)
    assert result.status == "SAT"
    assert set(result.poses) == {a, *joint}
    assert result.removed_old == (b.uid, c.uid)
    assert serialize(problem, result.poses)


@pytest.mark.parametrize("solver", SOLVERS)
def test_i4_unresolved_branch_and_expansion_change_scope(solver):
    problem = _problem(1, 1)
    a, b, c, d = _pose(1), _pose(2, 1), _pose(3, 1), _pose(4, 1)
    geo = TableGeometry(pairs={frozenset((1, 2)): NO, frozenset((1, 3)): MAYBE})
    graph = _graph(problem, geo, old=(a,), candidates=(b, c))
    assert graph.candidates[2].unresolved == {a.uid}
    assert not graph.candidates[2].direct
    assert graph.relation(0, 1, deadline=monotonic() + 5) == NO
    assert graph.relation(2, 0, deadline=monotonic() + 5) == MAYBE
    result = _solve(solver, graph, 0)
    assert result.status == "UNKNOWN"
    assert not result.poses
    expanded = _graph(problem, geo, old=(a,), candidates=(b, c, d))
    result2 = _solve(solver, expanded, 0)
    assert result2.status == "SAT"
    assert result2.scope.target_k == 1 and result2.scope.deficits == (1, 1)
    assert result2.poses == (a, d)
    assert result.scope.digest != result2.scope.digest
    assert _solve(solver, expanded, 1).scope.digest != result2.scope.digest


@pytest.mark.parametrize("solver", SOLVERS)
def test_i4_surplus_and_reference_validation(solver):
    problem = _problem(1)
    a, b = _pose(1), _pose(2)
    graph = _graph(problem, TableGeometry(), old=(a, b), candidates=(_pose(1, uid="alias"),))
    assert _solve(solver, graph, 0).status == "UNSAT"
    result = _solve(solver, graph, 1)
    assert result.status == "SAT" and len(result.removed_old) == len(result.poses) == 1
    fixed = _graph(problem, TableGeometry(), fixed=(a, b))
    assert _solve(solver, fixed, 10).status == "UNSAT"
    for geometry in (TableGeometry(walls={1: MAYBE}), TableGeometry(pairs={frozenset((1, 2)): NO})):
        invalid = _graph(problem, geometry, old=(a, b))
        assert _solve(solver, invalid, 2).status == "UNKNOWN"
    duplicate = _graph(problem, TableGeometry(), old=(a, _pose(1, uid="duplicate")))
    assert _solve(solver, duplicate, 2).status == "UNKNOWN"
    assert solver(graph, max_removed=1, deadline=monotonic()).reason == "deadline"


def _subsets_oracle(problem, geometry, fixed, old, new, k, budget):
    pool = tuple(dict.fromkeys((*old, *new)))
    demand = tuple(k * p.quantity for p in problem.pieces)
    target_size = sum(demand) - len(fixed)
    possible = []
    for chosen in combinations(pool, target_size):
        selected = (*fixed, *chosen)
        if tuple(sum(p.type_index == i for p in selected) for i in range(len(demand))) != demand:
            continue
        loss = len(set(old) - set(chosen))
        if loss > budget:
            continue
        coordinates = [p.anchor_x_mm for p in selected]
        verdicts = [geometry.wall(x) for x in coordinates]
        verdicts.extend(geometry.relation(x, y) for x, y in combinations(coordinates, 2))
        if NO not in verdicts:
            possible.append((MAYBE in verdicts, loss))
    certain = [loss for unresolved, loss in possible if not unresolved]
    if certain:
        return "SAT", min(certain)
    return ("UNKNOWN" if possible else "UNSAT"), None


def test_i4_matched_solvers_against_exhaustive_ternary_oracle():
    rng = Random(1873)
    runs = [(solver, {}) for solver in SOLVERS]
    runs.extend((solver, {"use_capacity": True}) for solver in SOLVERS[1:])
    for k, quantities in ((1, (2, 1)), (2, (1, 1))):
        problem = _problem(*quantities)
        core, old, new = (_pose(1),), (_pose(2), _pose(3, 1)), (
            _pose(4), _pose(5), _pose(6, 1), _pose(7, 1),
        )
        for _ in range(24):
            geo = TableGeometry(
                walls={p.anchor_x_mm: rng.choice((OK, OK, OK, MAYBE, NO)) for p in new},
                pairs={
                    frozenset((p.anchor_x_mm, q.anchor_x_mm)): rng.choice((OK, OK, OK, MAYBE, NO))
                    for p, q in combinations((*core, *old, *new), 2) if q in new
                },
            )
            graph = _graph(problem, geo, fixed=core, old=old, candidates=new, k=k)
            for budget in (0, 1, 2):
                expected, loss = _subsets_oracle(problem, geo, core, old, new, k, budget)
                for solver, kwargs in runs:
                    result = _solve(solver, graph, budget, **kwargs)
                    assert result.status == expected
                    if result.status == "SAT":
                        assert len(result.removed_old) == loss
                        assert len({p.uid for p in result.poses}) == len(result.poses)
                        assert serialize(problem, result.poses)
                        coordinates = [p.anchor_x_mm for p in result.poses]
                        assert all(geo.wall(x) == OK for x in coordinates)
                        assert all(geo.relation(x, y) == OK for x, y in combinations(coordinates, 2))


def test_i6_exhaustive_ternary_domains_match_scope_and_minimum_loss():
    problem = _problem(1, 1)
    old, new = (_pose(1), _pose(2, 1)), (_pose(3), _pose(4, 1))
    edges = tuple(frozenset((a, b)) for a, b in ((1, 4), (2, 3), (3, 4)))
    for wall_a, wall_b, *pairs in product((OK, NO, MAYBE), repeat=5):
        geo = TableGeometry(walls={3: wall_a, 4: wall_b}, pairs=dict(zip(edges, pairs)))
        # A fixed pose or absent old position forces additions and makes some
        # relaxed completions compete with certified ones.
        for fixed in ((), (_pose(5, 1),)):
            source = old[:1] if fixed else old[1:]
            graph = _graph(problem, geo, fixed=fixed, old=source, candidates=new)
            for budget in (0, 1):
                expected, loss = _subsets_oracle(problem, geo, fixed, source, new, 1, budget)
                ordered = _solve(finite.solve_d5_fixed_pool, graph, budget)
                for strategy in (QUORUM, COMPACT):
                    result = _solve(strategy, graph, budget)
                    assert result.scope.digest == ordered.scope.digest
                    assert result.status == ordered.status == expected
                    if expected == "SAT":
                        assert len(result.removed_old) == len(ordered.removed_old) == loss
                        assert _subsets_oracle(problem, geo, result.poses, (), (), 1, 0) == ("SAT", 0)
                    else:
                        assert not result.poses


def test_i6_quorum_prunes_old_combinations_on_same_pool():
    problem = _problem(8, 1)
    old = tuple(_pose(i) for i in range(1, 10))
    new = (_pose(10, 1),)
    geometry = TableGeometry(pairs={frozenset((i, 10)): NO for i in (1, 2)})
    graph = _graph(problem, geometry, old=old, candidates=new)
    ordered_metrics, quorum_metrics = GraphMetrics(), GraphMetrics()
    ordered = _solve(finite.solve_d5_fixed_pool, graph, 1, metrics=ordered_metrics)
    quorum = _solve(QUORUM, graph, 1, metrics=quorum_metrics)
    assert quorum.status == ordered.status == "UNSAT"
    assert quorum.scope == ordered.scope
    assert quorum_metrics.search_keep_rounds == ordered_metrics.search_keep_rounds == 1
    assert quorum_metrics.search_keep_prunes == quorum_metrics.search_branches == 1
    assert quorum_metrics.search_nodes < ordered_metrics.search_nodes
    assert quorum_metrics.search_branches < ordered_metrics.search_branches
    assert quorum_metrics.pair_requests == 0 < ordered_metrics.pair_requests


def test_i6_quorum_replaces_an_unresolved_old_pose_within_budget():
    problem = _problem(2, 1)
    a, b, addition, replacement = _pose(1), _pose(2), _pose(3, 1), _pose(4)
    geometry = TableGeometry(pairs={frozenset((1, 3)): MAYBE})
    graph = _graph(problem, geometry, old=(a, b), candidates=(addition, replacement))
    for solver in SOLVERS:
        assert _solve(solver, graph, 0).status == "UNKNOWN"
        result = _solve(solver, graph, 1)
        assert result.status == "SAT"
        assert result.removed_old == (a.uid,)
        assert set(result.poses) == {b, addition, replacement}


@pytest.mark.parametrize("solver", (finite.solve_d5_fixed_pool, QUORUM))
def test_i6_deadline_during_new_pair_is_unknown(solver, monkeypatch):
    now = 0.0

    class SlowPair(TableGeometry):
        def relation(self, first, second):
            nonlocal now
            now = 2.0
            return OK

    graph = _graph(_problem(2), SlowPair(), candidates=(_pose(1), _pose(2)))
    monkeypatch.setattr(finite, "monotonic", lambda: now)
    result = solver(graph, max_removed=0, deadline=1)
    assert (result.status, result.reason, result.poses) == ("UNKNOWN", "deadline", ())


def test_i4_capacity_certificate_and_scope_identity():
    problem = _problem(1, 1)
    a, b = _pose(1), _pose(2, 1)
    geo = TableGeometry(pairs={frozenset((1, 2)): NO})
    graph = _graph(problem, geo, candidates=(a, b))
    result = _solve(finite.solve_d5_fixed_pool, graph, 0, use_capacity=True)
    assert result.status == "UNSAT"
    assert result.capacity.cut_capacity == 1 < result.capacity.demand == 2
    reordered = _graph(problem, geo, candidates=(b, a))
    reordered_result = _solve(finite.solve_d5_fixed_pool, reordered, 0, use_capacity=True)
    assert reordered_result.capacity.scope_digest != result.capacity.scope_digest
    changed_policy = _graph(problem, geo, candidates=(a, b), policy=GeometryPolicy("local", (0, 0, 100, 100)))
    assert changed_policy.digest != graph.digest


def test_i4_deadline_during_geometry(monkeypatch):
    problem = _problem(1)
    policy = GeometryPolicy("sheet", (0, 0, 6000, 1500))
    now = 0.0

    class SlowGeometry(TableGeometry):
        def wall(self, shape):
            nonlocal now
            now = 2.0
            return OK

    monkeypatch.setattr(finite, "monotonic", lambda: now)
    assert finite.build_repair_graph(
        problem, policy, target_k=1, old=(_pose(1),), deadline=1, geometry=SlowGeometry(),
    ) is None


@pytest.mark.parametrize("run", (
    repair.run_d4, finite.run_d5, partial(finite.run_d5, search_strategy="quorum"),
    partial(finite.run_d5, search_strategy="compact"),
))
def test_i4_standalone_shared_geometry_round_trip(run):
    problem = parse(
        b'{"L":6000,"W":1500,"pieces":[{"id":"disk","radius":2,"quantity":1},'
        b'{"id":"poly","vertices":[[4,5],[14,5],[4,12]],"quantity":1}]}'
    )
    source = (_pose(12),)
    candidate = run(problem, target_k=2, deadline=monotonic() + 5, seed=13, source=source)
    assert len(candidate) == 4 and source[0] in candidate
    result = verify_bytes(problem, serialize(problem, candidate))
    assert result.verdict == "VALID" and result.n == 2
    conflicting = (_pose(12), _pose(12, uid="duplicate"))
    assert run(problem, target_k=2, deadline=monotonic() + 5, seed=13, source=conflicting) == ()
    assert run(problem, target_k=2, deadline=monotonic(), seed=13) == ()
