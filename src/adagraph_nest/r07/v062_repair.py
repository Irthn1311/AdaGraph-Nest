"""Opt-in frontier repair of exact next-quota proposals from one incumbent."""

from collections import Counter
from dataclasses import replace
from fractions import Fraction
from itertools import islice
from math import atan2, pi, tau
from random import Random

from .continuous import run_d6
from .finite import (
    _Deadline, _check_time, build_repair_graph, run_d5, solve_d5_fixed_pool,
)
from .graph_profiles import GraphWorkspace
from .problem import Pose, parse_output
from .repair import _anchors, run_d4, solve_d4_fixed_pool
from .search_geometry import SearchGeometry
from .state import GeometryPolicy


_ENGINES = {"D4": run_d4, "D5": run_d5, "D6": run_d6}
_MARGIN = Fraction(1, 4)


def recover_source(problem, raw: bytes) -> tuple[Pose, ...]:
    """Reconstruct an initial pose from a caller-verified wire layout.

    Wire bytes remain the identity of the incumbent. Reconstructed poses can
    differ slightly and are rechecked by the destination search geometry.
    """
    poses = []
    for slot, placement in enumerate(parse_output(problem, raw)):
        piece = problem.pieces[placement.type_index]
        if piece.vertices is None:
            x, y = placement.center
            angle = 0.0
        else:
            x, y = placement.vertices[0]
            a, b = piece.vertices[0]
            original = tuple((c - a, d - b) for c, d in piece.vertices)
            j = max(range(1, len(original)), key=lambda i: sum(v * v for v in original[i]))
            c, d = original[j]
            qx, qy = placement.vertices[j]
            angle = (atan2(qy - y, qx - x) - atan2(d, c)) % tau
            if angle >= tau:
                angle = 0.0
        poses.append(Pose(f"archive:{slot}", placement.type_index, float(x), float(y), angle, "wire-recovery"))
    return tuple(poses)


def _boxes(geometry, poses, deadline):
    result = []
    for pose in poses:
        _check_time(deadline)
        result.append(geometry.transformed(pose).bbox)
    return tuple(result)


def _frontier_regions(policy, boxes):
    left, bottom, right, top = policy.bounds_mm
    if not boxes:
        return (policy.bounds_mm,)
    x0 = min(box[0] for box in boxes)
    y0 = min(box[1] for box in boxes)
    x1 = max(box[2] for box in boxes)
    y1 = max(box[3] for box in boxes)
    pad = policy.gap_mm + _MARGIN
    regions = ((left, bottom, x0 - pad, top), (x1 + pad, bottom, right, top),
               (left, bottom, right, y0 - pad), (left, y1 + pad, right, top))
    return tuple(sorted(
        (box for box in regions if box[2] > box[0] and box[3] > box[1]),
        key=lambda box: -(box[2] - box[0]) * (box[3] - box[1]),
    ))


def _compact_to_frontier(policy, poses, boxes):
    """Move the entire cluster toward the largest attainable full-span strip."""
    if not boxes:
        return poses
    left, bottom, right, top = policy.bounds_mm
    x0 = min(box[0] for box in boxes)
    y0 = min(box[1] for box in boxes)
    x1 = max(box[2] for box in boxes)
    y1 = max(box[3] for box in boxes)
    dx, dy = left + _MARGIN - x0, bottom + _MARGIN - y0
    free_x = right - (x1 + dx)
    free_y = top - (y1 + dy)
    if free_x * (top - bottom) >= free_y * (right - left):
        dy = 0
        if free_x < _MARGIN:
            dx = 0
    else:
        dx = 0
        if free_y < _MARGIN:
            dy = 0
    return tuple(replace(pose, anchor_x_mm=pose.anchor_x_mm + float(dx),
                         anchor_y_mm=pose.anchor_y_mm + float(dy)) for pose in poses)


def _pool(problem, policy, geometry, source, boxes, deadline, seed):
    regions = _frontier_regions(policy, boxes)
    rng = Random(seed)
    pose_angles = Counter((p.type_index, p.theta_rad) for p in source)
    contacts = tuple(sorted(boxes, key=lambda box: -box[2])[:12])
    pool = []
    for kind, piece in enumerate(problem.pieces):
        angles = (0.0,) if piece.radius is not None else (0.0, pi / 2, pi, 3 * pi / 2)
        if piece.radius is None:
            frequent = tuple(angle for (index, angle), _ in pose_angles.most_common() if index == kind)[:2]
            angles = tuple(dict.fromkeys((*angles, *frequent)))
        for angle in angles:
            _check_time(deadline)
            origin = Pose("probe", kind, 0.0, 0.0, angle, "frontier")
            offset = geometry.transformed(origin).bbox
            valid_regions = (*regions[:2], policy.bounds_mm)
            seen = set()
            # Keep frontier candidates and general blocker contacts in separate
            # allocations so one wide strip cannot consume the entire pool.
            for region in valid_regions:
                for x, y in islice(_anchors(region, offset, contacts, policy.gap_mm, rng), 14):
                    _check_time(deadline)
                    if (x, y) not in seen:
                        seen.add((x, y))
                        pool.append(Pose(f"frontier:{len(pool)}", kind, x, y, angle, "frontier"))
    return tuple(pool)


def _strict_seed(geometry, poses, gap, deadline, limit):
    """Drop at most limit old poses to build a strict tentative reference."""
    shapes = []
    for pose in poses:
        _check_time(deadline)
        shapes.append(geometry.transformed(pose))
    dropped = set()
    for index, shape in enumerate(shapes):
        _check_time(deadline)
        if geometry.wall(shape) != "COMPATIBLE":
            dropped.add(index)
            if len(dropped) > limit:
                return None
    edges = []
    active = []
    disjoint = set()
    for index in sorted(set(range(len(shapes))) - dropped, key=lambda i: shapes[i].bbox[0]):
        _check_time(deadline)
        shape = shapes[index]
        active = [other for other in active if shapes[other].bbox[2] + gap > shape.bbox[0]]
        for other in active:
            _check_time(deadline)
            if geometry.relation(shape, shapes[other]) != "COMPATIBLE":
                edges.append((index, other))
                if index not in disjoint and other not in disjoint:
                    disjoint.update((index, other))
                    if len(disjoint) // 2 > limit - len(dropped):
                        return None
        active.append(index)
    while edges:
        _check_time(deadline)
        if len(dropped) == limit:
            return None
        degree = Counter(index for edge in edges for index in edge)
        worst = max(degree, key=lambda index: (degree[index], -index))
        dropped.add(worst)
        edges = [edge for edge in edges if worst not in edge]
    kept = tuple(i for i in range(len(poses)) if i not in dropped)
    return tuple(poses[i] for i in kept), tuple(shapes[i].bbox for i in kept), len(dropped)


def run_repair(problem, *, target_k, deadline, seed, source=(), engine="D4", operator="frontier",
               diagnostic=None):
    """Return an exact-quota search proposal; an empty result carries no proof."""
    if (engine not in _ENGINES or operator not in ("baseline", "frontier", "frontier-clean")
            or (operator == "frontier-clean" and engine == "D6")):
        raise ValueError("unknown repair engine or operator")
    search = _ENGINES[engine]
    if operator == "baseline" or not source:
        settings = {"variant": "ils"} if engine == "D6" else {}
        return search(problem, target_k=target_k, deadline=deadline, seed=seed, source=source, **settings)
    if type(target_k) is not int or target_k < 1:
        return ()
    source = tuple(source)
    policy = GeometryPolicy("sheet", (0, 0, problem.L, problem.W))
    geometry = SearchGeometry(problem, policy)
    try:
        original = _boxes(geometry, source, deadline)
        shifted = _compact_to_frontier(policy, source, original)
        if diagnostic is not None:
            diagnostic["rigid_source_changed"] = shifted != source
        if engine == "D6":
            return search(problem, target_k=target_k, deadline=deadline, seed=seed,
                          source=shifted, variant="ils")
        removed = 0
        if operator == "frontier-clean":
            retained = _strict_seed(geometry, shifted, policy.gap_mm, deadline, limit=2)
            if retained is None:
                if diagnostic is not None:
                    diagnostic.update(result="UNKNOWN", reason="reference_trim_limit")
                return ()
            shifted, boxes, removed = retained
            if diagnostic is not None:
                diagnostic["trimmed_reference_poses"] = removed
        else:
            boxes = _boxes(geometry, shifted, deadline)
        pool = _pool(problem, policy, geometry, shifted, boxes, deadline, seed)
        if diagnostic is not None:
            diagnostic["pool_poses"] = len(pool)
        graph = build_repair_graph(
            problem, policy, target_k=target_k, deadline=deadline, old=shifted,
            candidates=pool, workspace=GraphWorkspace("compact"),
        )
        if graph is None:
            if diagnostic is not None:
                diagnostic["result"] = "graph_deadline"
            return ()
        if diagnostic is not None:
            diagnostic["reference"] = graph.reference
        solve = solve_d4_fixed_pool if engine == "D4" else solve_d5_fixed_pool
        result = solve(graph, max_removed=2 - removed, deadline=deadline)
        if diagnostic is not None:
            diagnostic.update(result=result.status, reason=result.reason)
        _check_time(deadline)
        return result.poses if result.status == "SAT" else ()
    except _Deadline:
        if diagnostic is not None:
            diagnostic.setdefault("result", "deadline")
        return ()
