"""Blocker-driven fixed-neighborhood repair and standalone D4/D5 candidates."""

from fractions import Fraction
from itertools import combinations, islice, zip_longest
from math import floor, pi
from random import Random
from typing import Callable, Iterator

from .finite import (
    RepairGraph, RepairResult, _Deadline, _Node, _PairView, _check_time,
    _old_surplus, _pool_options, _scope, _search, _selection, build_repair_graph,
)
from .graph_profiles import GraphMetrics, GraphWorkspace, phase
from .problem import ContractError, Pose, Problem
from .search_geometry import Box, SearchGeometry
from .state import GeometryPolicy, snapshot

__all__ = ("solve_d4_fixed_pool", "run_d4")


def solve_d4_fixed_pool(
    graph: RepairGraph, *, max_removed: int, deadline: float, metrics: GraphMetrics | None = None,
) -> RepairResult:
    """Branch by final old-position releases, then jointly fill exact deficits.

    A branch keeps its other old positions fixed. Every possible restoration
    of an exact old position is covered by a branch that retains it.
    """
    with phase(metrics):
        return _solve_d4_fixed_pool(graph, max_removed, deadline, metrics)


def _solve_d4_fixed_pool(
    graph: RepairGraph, max_removed: int, deadline: float, metrics: GraphMetrics | None,
) -> RepairResult:
    scope = _scope(graph, "D4", max_removed, False)
    try:
        _check_time(deadline)
        if graph.reference != "COMPATIBLE":
            return RepairResult(scope, "UNKNOWN", "reference_not_clean")
        lower = _old_surplus(graph)
        if any(n < 0 for n in graph.deficits) or lower > max_removed:
            return RepairResult(scope, "UNSAT", "quota_or_old_budget")
        old_count = len(graph.old)
        new_options = tuple(tuple(i for i in pool if i >= old_count) for pool in _pool_options(graph))
        view = _PairView(graph, deadline, metrics)
        unknown = False
        for loss in range(lower, min(max_removed, old_count) + 1):
            for release in combinations(range(old_count), loss):
                _check_time(deadline)
                released = set(release)
                release_uids = {graph.old[i].uid for i in released}
                kept = tuple(i for i in range(old_count) if i not in released)
                deficits = list(graph.deficits)
                for i in kept:
                    deficits[graph.old[i].type_index] -= 1
                if any(need < 0 for need in deficits):
                    continue
                options = tuple(
                    tuple(i for i in pool if graph.candidates[i].blockers <= release_uids) if need else ()
                    for pool, need in zip(new_options, deficits)
                )
                start = _Node(kept, tuple(deficits), options, len(kept), "COMPATIBLE")
                status, selected = _search(view, start, min_kept=len(kept))
                if status == "SAT":
                    return _selection(graph, scope, selected, deadline)
                unknown |= status == "UNKNOWN"
        _check_time(deadline)
        if unknown:
            return RepairResult(scope, "UNKNOWN", "unresolved_geometry")
        return RepairResult(scope, "UNSAT", "exhausted_pool")
    except _Deadline:
        return RepairResult(scope, "UNKNOWN", "deadline")


def _anchors(
    bounds: Box, offset: Box, source_boxes: tuple[Box, ...], gap: Fraction, rng: Random,
) -> Iterator[tuple[float, float]]:
    left, bottom, right, top = bounds
    x0, y0, x1, y1 = offset
    margin = Fraction(1, 4)
    pad_x = min(margin, (right - left - (x1 - x0)) / 2)
    pad_y = min(margin, (top - bottom - (y1 - y0)) / 2)
    if min(pad_x, pad_y) < 0:
        return
    lo_x, hi_x = left - x0 + pad_x, right - x1 - pad_x
    lo_y, hi_y = bottom - y0 + pad_y, top - y1 - pad_y
    x_step, y_step = x1 - x0 + gap + margin, y1 - y0 + gap + margin
    nx, ny = floor((hi_x - lo_x) / x_step) + 1, floor((hi_y - lo_y) / y_step) + 1
    for x, y in ((lo_x, lo_y), (hi_x, lo_y), (lo_x, hi_y), (hi_x, hi_y)):
        yield float(x), float(y)
    grid = (
        (float(lo_x + (slot % nx) * x_step), float(lo_y + (slot // nx) * y_step))
        for slot in range(min(128, nx * ny))
    )
    contacts = []
    for l, b, r, t in source_boxes:
        for x, y in (
            (l - x1 - gap - margin, b - y0), (r - x0 + gap + margin, b - y0),
            (l - x0, b - y1 - gap - margin), (l - x0, t - y0 + gap + margin),
        ):
            if lo_x <= x <= hi_x and lo_y <= y <= hi_y:
                contacts.append((float(x), float(y)))
    for lattice, contact in zip_longest(grid, contacts):
        if lattice is not None:
            yield lattice
        if contact is not None:
            yield contact
        yield rng.uniform(float(lo_x), float(hi_x)), rng.uniform(float(lo_y), float(hi_y))
    while True:
        yield rng.uniform(float(lo_x), float(hi_x)), rng.uniform(float(lo_y), float(hi_y))


def _generated_pool(
    problem: Problem, policy: GeometryPolicy, geometry: SearchGeometry, source: tuple[Pose, ...],
    target_k: int, deadline: float, seed: int,
) -> tuple[Pose, ...]:
    rng = Random(seed)
    source_boxes = []
    for pose in source:
        _check_time(deadline)
        source_boxes.append(geometry.transformed(pose).bbox)
    rng.shuffle(source_boxes)
    boxes = tuple(source_boxes[:16])
    poses = []
    for kind, piece in enumerate(problem.pieces):
        angles = (0.0,) if piece.radius is not None else (0.0, pi / 2, pi, 3 * pi / 2)
        for angle in angles:
            _check_time(deadline)
            probe = Pose("origin", kind, 0.0, 0.0, angle, "repair-pool")
            offset = geometry.transformed(probe).bbox
            # Bound the reference pool per orientation, independently of the sheet area.
            limit = min(192, max(24, 4 * target_k * piece.quantity))
            contact = _anchors(policy.bounds_mm, offset, boxes, policy.gap_mm, rng)
            for slot, (x, y) in enumerate(islice(contact, limit)):
                _check_time(deadline)
                uid = f"repair-pool:{kind}:{angle.hex()}:{slot}"
                poses.append(Pose(uid, kind, x, y, angle, "repair-pool"))
    return tuple(poses)


def _run(
    problem: Problem, target_k: int, deadline: float, seed: int, source: tuple[Pose, ...],
    solve: Callable[..., RepairResult], *, workspace: GraphWorkspace | None = None,
    build_metrics: GraphMetrics | None = None,
) -> tuple[Pose, ...]:
    try:
        _check_time(deadline)
        source = tuple(source)
        policy = GeometryPolicy("sheet", (0, 0, problem.L, problem.W))
        try:
            ref = snapshot(problem, policy, source, target_k=target_k, action_id="repair-source")
        except ContractError:
            return ()
        geometry = SearchGeometry(problem, policy)
        graph_geometry = geometry if workspace is None else None
        if not any(ref.deficits) and not any(ref.surplus):
            graph = build_repair_graph(
                problem, policy, target_k=target_k, deadline=deadline, old=source, geometry=graph_geometry,
                workspace=workspace, metrics=build_metrics,
            )
            _check_time(deadline)
            return source if graph is not None and graph.reference == "COMPATIBLE" else ()
        pool = _generated_pool(problem, policy, geometry, source, target_k, deadline, seed)
        graph = build_repair_graph(
            problem, policy, target_k=target_k, deadline=deadline,
            old=source, candidates=pool, geometry=graph_geometry, workspace=workspace, metrics=build_metrics,
        )
        if graph is None:
            return ()
        result = solve(graph, max_removed=2, deadline=deadline)
        _check_time(deadline)
        return result.poses if result.status == "SAT" else ()
    except _Deadline:
        return ()


def run_d4(
    problem: Problem, *, target_k: int, deadline: float, seed: int, source: tuple[Pose, ...] = (),
) -> tuple[Pose, ...]:
    """Return an exact-target search candidate, or an empty tuple."""
    return _run(problem, target_k, deadline, seed, source, solve_d4_fixed_pool)
