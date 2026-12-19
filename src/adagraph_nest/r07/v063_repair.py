"""Bounded next-kit repair for callers that retain an independently admitted incumbent."""

from collections import Counter
from dataclasses import asdict, replace
from fractions import Fraction
from itertools import chain, islice, zip_longest
from math import isfinite, pi, radians, tau
from random import Random
from time import monotonic

from .finite import _Deadline, _check_time, build_repair_graph, solve_d5_fixed_pool
from .graph_profiles import GraphMetrics, GraphWorkspace, _ProfileGeometry, _SpatialIndex
from .problem import ContractError, Pose, Problem
from .repair import _anchors, solve_d4_fixed_pool
from .search_geometry import SearchGeometry
from .state import GeometryPolicy
from .v061_factorial import _geometry_angles
from .v062_repair import _compact_to_frontier, _pool as _a2_pool
from .v063_geometry import (
    GAP, GeometryIssue, audit_layout, contact_neighbors, free_rectangles, inside_repair_band, nudge_walls,
    project_clearance, wall_issue,
)
from .v063_state import read_verified_wire, reconstruct_seed

_ENGINES = {"D4": solve_d4_fixed_pool, "D5": solve_d5_fixed_pool}
_CARDINAL = (0.0, pi / 2, pi, 3 * pi / 2)
_MAX_REMOVED = 2  # Same removal allowance as A2, including source trims.
_OLD_OPTIONS = 12


def _issue_counts(issues):
    return dict(Counter(
        f"{'wall' if item.second is None else 'gap'}:{item.verdict}:{item.category}"
        for item in issues
    ))


def _trim_indices(issues: tuple[GeometryIssue, ...], limit: int) -> frozenset[int] | None:
    """Cover every unresolved strict edge using at most limit released slots."""
    walls = frozenset(issue.first for issue in issues if issue.second is None)
    edges = tuple((issue.first, issue.second) for issue in issues if issue.second is not None)

    def cover(removed):
        if len(removed) > limit:
            return None
        for i, j in edges:
            if i not in removed and j not in removed:
                for end in (i, j):
                    chosen = cover(removed | {end})
                    if chosen is not None:
                        return chosen
                return None
        return removed

    return cover(walls)


def _fits(region, shape_box):
    return (shape_box[2] - shape_box[0] <= region[2] - region[0]
            and shape_box[3] - shape_box[1] <= region[3] - region[1])


def _nonconvex(vertices):
    if vertices is None:
        return False
    return any((b[0] - a[0]) * (c[1] - b[1]) < (b[1] - a[1]) * (c[0] - b[0])
               for a, b, c in zip(vertices, vertices[1:] + vertices[:1], vertices[2:] + vertices[:2]))


def _pool(problem, policy, geometry, retained, shapes, released, regions, deadline, seed):
    rng = Random(seed)
    source_angles = {}
    for pose in retained:
        source_angles.setdefault(pose.type_index, Counter())[round(pose.theta_rad, 10)] += 1
    boxes = [shape.bbox for shape in shapes]
    # Region endpoints prioritize pieces that border candidate free space.
    edge = regions[0][0] if regions else problem.L
    contacts = tuple(sorted(boxes, key=lambda box: abs(box[2] - edge))[:8])
    diagnostics = []
    streams_by_kind = {}

    for kind, piece in enumerate(problem.pieces):
        _check_time(deadline)
        angles = _CARDINAL if piece.vertices is not None else (0.0,)
        options = []

        def add_angle(angle):
            if any(min(abs(a - angle), tau - abs(a - angle)) < 1e-8 for a, _, _ in options):
                return
            shape = geometry.transformed(Pose("origin", kind, 0.0, 0.0, angle, "v063-pool"))
            if _fits(policy.bounds_mm, shape.bbox):
                options.append((angle, shape.bbox, tuple(b for b in regions if _fits(b, shape.bbox))))

        for angle in angles:
            add_angle(angle)
        cardinal_rooms = sum(bool(rooms) for _, _, rooms in options)
        common = source_angles.get(kind, Counter())
        if piece.vertices is not None:
            for angle, _ in common.most_common(2):
                add_angle(angle % tau)
        widened = []
        if piece.vertices is not None and cardinal_rooms == 0:
            # Try extra edge-aligned angles when cardinal free-rectangle
            # coverage is absent or all cardinal sheet spans are too large.
            angles = _geometry_angles(piece.vertices, problem.L, problem.W)
            for degrees in angles:
                _check_time(deadline)
                if degrees % 90 == 0:
                    continue
                before = len(options)
                add_angle(radians(degrees))
                if len(options) > before:
                    widened.append(degrees)
                if len(widened) == 4:
                    break
        covered = sum(bool(rooms) for _, _, rooms in options)
        diagnostics.append((covered, -piece.quantity, not _nonconvex(piece.vertices), kind, widened))
        streams = []

        def anchors(angle, box, region, touching, skip=0, end=7):
            return ((angle, x, y) for x, y in islice(_anchors(region, box, touching, GAP, rng), skip, end))

        for angle, box, rooms in sorted(options, key=lambda item: not item[2]):
            if rooms:
                streams.append(anchors(angle, box, rooms[0], ()))
            streams.append(anchors(angle, box, policy.bounds_mm, contacts, skip=4, end=19))
            streams.append(anchors(angle, box, policy.bounds_mm, (), end=4))
        streams_by_kind[kind] = streams

    # Exact-position aliases are discarded before graph construction.
    pool = []
    seen = set()

    def add(kind, angle, x, y, label):
        key = kind, angle, x, y
        if key not in seen:
            seen.add(key)
            pool.append(Pose(f"v063:{len(pool)}", kind, x, y, angle, label))

    for pose in released:
        for dx, dy, dtheta in ((-2, 0, 0), (2, 0, 0), (0, -2, 0), (0, 2, 0),
                               (0, 0, pi / 180), (0, 0, -pi / 180)):
            _check_time(deadline)
            add(pose.type_index, (pose.theta_rad + dtheta) % tau if problem.pieces[pose.type_index].vertices
                else 0.0, pose.anchor_x_mm + dx, pose.anchor_y_mm + dy, "v063-reinsert")

    quota = max(20, min(48, 640 // len(problem.pieces)))
    by_difficulty = sorted(diagnostics)
    rounds = []
    for covered, _, _, kind, _ in by_difficulty:
        samples = chain.from_iterable(zip_longest(*streams_by_kind[kind]))
        # Spend a larger share on the difficult types while keeping every type represented.
        count = quota if covered == 0 else quota * 3 // 4
        rounds.append(zip((kind,) * count, islice((sample for sample in samples if sample is not None), count)))
    for item in chain.from_iterable(zip_longest(*rounds)):
        _check_time(deadline)
        if item is not None:
            kind, (angle, x, y) = item
            add(kind, angle, x, y, "v063-frontier")
    features = [{"type_index": kind, "quota": -need, "nonconvex": not convex,
                 "rectangle_supported_angles": covered, "additional_angles_deg": added}
                for covered, need, convex, kind, added in by_difficulty]
    return tuple(pool), features


def _blockers(geometry, shapes, pool, regions, deadline):
    if len(shapes) <= _OLD_OPTIONS:
        return tuple(range(len(shapes))), (), 0
    neighbors = contact_neighbors(shapes, deadline=deadline)
    boxes = [tuple(map(float, shape.bbox)) for shape in shapes]
    votes = Counter()
    for pose in pool[::max(1, (len(pool) + 47) // 48)]:
        _check_time(deadline)
        l, b, r, t = map(float, geometry.transformed(pose).bbox)
        hit = []
        for i, (x, y, right, top) in enumerate(boxes):
            if x - r < 1 and l - right < 1 and y - t < 1 and b - top < 1:
                hit.append(i)
                if len(hit) > _MAX_REMOVED:
                    break
        if 0 < len(hit) <= _MAX_REMOVED:
            for i in hit:
                votes[i] += 3 - len(hit)
    edge = float(regions[0][0]) if regions else 0
    order = sorted(range(len(shapes)), key=lambda i: (-votes[i], abs(boxes[i][2] - edge), i))
    leaders = order[:_OLD_OPTIONS // 2]
    adjacent = set().union(*(neighbors[i] for i in leaders))
    order = [*leaders, *(i for i in order if i in adjacent and i not in leaders),
             *(i for i in order if i not in adjacent and i not in leaders)]
    optional = tuple(order[:_OLD_OPTIONS])
    pair = next(((i, j) for i in optional for j in optional if i != j and j in neighbors[i]), ())
    return optional, pair, len(votes)


def _cluster_candidates(poses, pair, regions):
    if not pair:
        return ()
    cx = sum(poses[i].anchor_x_mm for i in pair) / len(pair)
    # Propose both small coherent translations; the graph tests allowed
    # retention and exact clearance against each other and the fixed core.
    dx = -4 if regions and cx < float(regions[0][0] + regions[0][2]) / 2 else 4
    return tuple(replace(poses[i], uid=f"v063:cluster:{step}:{i}", anchor_x_mm=poses[i].anchor_x_mm + step,
                         provenance="v063-cluster")
                 for step in (dx, -dx) for i in pair)


def _screen_core(problem, profile, core, old, pool, target_k, deadline, report):
    """Keep a capped round of candidates that are strict against the fixed core."""
    started = monotonic()
    scan_deadline = started + (deadline - started) / 2
    shapes = tuple(profile.transformed(pose, None) for pose in core)
    index = _SpatialIndex(shapes, GAP)
    existing = Counter(p.type_index for p in (*core, *old))
    quota = [target_k * piece.quantity - existing[i] for i, piece in enumerate(problem.pieces)]
    admitted = Counter()
    verdicts = Counter()
    kept = []
    for pose in pool:
        if monotonic() >= scan_deadline:
            verdicts["scan_cutoff"] += 1
            break
        kind = pose.type_index
        if admitted[kind] >= 2 * quota[kind] + 4:
            verdicts["type_cap"] += 1
            continue
        shape = profile.transformed(pose, None)
        if profile.wall(pose, shape, None) != "COMPATIBLE":
            verdicts["wall"] += 1
            continue
        for i in index.neighbors(shape, None):
            _check_time(deadline)
            if profile.relation(core[i], pose, shapes[i], shape, None) != "COMPATIBLE":
                verdicts["fixed_core"] += 1
                break
        else:
            admitted[kind] += 1
            kept.append(pose)
    report.update(core_screen=dict(verdicts), kept_pool_poses=len(kept))
    _check_time(deadline)
    uncovered = [i for i, count in enumerate(quota) if count > admitted[i]]
    report["uncovered_quota_types"] = uncovered
    return tuple(kept), not uncovered


def run_repair(problem: Problem, *, raw: bytes, target_k: int, deadline: float, seed: int,
               engine: str = "D4", diagnostic: dict | None = None,
               operator: str = "blocker") -> tuple[Pose, ...]:
    """Propose exactly one more kit from bytes admitted by the caller.

    Run inside a worker with an absolute monotonic search deadline. Serialize
    and verify any returned poses independently before incumbent admission.
    The opt-in frontier operator keeps the A2 pool and removal domain for
    snapshot replay. The default limits it to a geometry-selected neighborhood.
    """
    if engine not in _ENGINES or operator not in ("blocker", "frontier"):
        raise ValueError("unsupported repair engine/operator")
    if type(target_k) is not int or target_k < 1 or not isfinite(deadline):
        raise ValueError("repair requires a positive integer target and finite deadline")
    report = {} if diagnostic is None else diagnostic
    durations = {}
    report.update(engine=engine, operator=operator, phases_seconds=durations)
    phase = "wire"
    phase_start = monotonic()

    def advance(next_phase):
        nonlocal phase, phase_start
        now = monotonic()
        durations[phase] = now - phase_start
        phase, phase_start = next_phase, now

    def stop(status, reason):
        durations[phase] = monotonic() - phase_start
        report.update(status=status, reason=reason)
        return ()

    try:
        _check_time(deadline)
        wire = read_verified_wire(problem, raw)
        report.update(source_n=wire.n, source_sha256=wire.sha256, source_poses=len(wire.placements))
        if target_k != wire.n + 1:
            return stop("import_failed", "target_is_not_next_kit")
        advance("fit")
        policy = GeometryPolicy("sheet", (0, 0, problem.L, problem.W))
        geometry = SearchGeometry(problem, policy)
        workspace = GraphWorkspace("compact")
        workspace._scope_primitives(problem.problem_digest, policy.digest)
        profile = _ProfileGeometry(geometry, workspace, GAP)
        state = reconstruct_seed(problem, wire, geometry, deadline=deadline)
        report.update(
            wire_to_fit_l1_upper_mm=float(max((fit.wire_to_fit_upper_mm for fit in state.fits), default=0)),
            fit_to_pose_upper_mm=float(max((fit.fit_to_pose_upper_mm for fit in state.fits), default=0)),
        )
        advance("seed_audit")
        walls = []
        for i, (shape, fit) in enumerate(zip(state.shapes, state.fits)):
            _check_time(deadline)
            issue = wall_issue(problem, geometry, shape, i, fit.fit_to_pose_upper_mm)
            if issue is not None:
                walls.append(issue)
        report["wire_pose_wall_issues"] = _issue_counts(walls)
        if any(issue.category == "outside_wire_band" for issue in walls):
            return stop("import_failed", "source_wall_outside_fit_enclosure")
        shifted = _compact_to_frontier(policy, state.poses, tuple(shape.bbox for shape in state.shapes))
        report["rigid_translation_mm"] = (
            (shifted[0].anchor_x_mm - state.poses[0].anchor_x_mm,
             shifted[0].anchor_y_mm - state.poses[0].anchor_y_mm) if shifted else (0.0, 0.0)
        )
        nudged = nudge_walls(problem, geometry, state, shifted, deadline=deadline)
        report["nudged_poses"] = sum(a != b for a, b in zip(shifted, nudged))
        layout = audit_layout(problem, geometry, nudged, deadline=deadline, seed=state, profile=profile)
        report.update(after_nudge_issues=_issue_counts(layout.issues), audited_pairs=layout.pair_checks)
        if not layout.strict_clean:
            advance("seed_projection")
            adjusted = project_clearance(problem, geometry, layout, deadline=deadline, seed=state, profile=profile)
            if len(adjusted.issues) < len(layout.issues):
                layout = adjusted
        report["residual_issues"] = _issue_counts(layout.issues)
        if any(not inside_repair_band(issue) for issue in layout.issues):
            return stop("import_failed", "source_clearance_outside_repair_band")
        removed = _trim_indices(layout.issues, _MAX_REMOVED)
        if removed is None:
            return stop("import_failed", "strict_seed_release_limit")
        report["trimmed_reference_poses"] = len(removed)
        report["strict_seed_clean"] = True
        advance("pool")
        retained = tuple(pose for i, pose in enumerate(layout.poses) if i not in removed)
        retained_shapes = tuple(shape for i, shape in enumerate(layout.shapes) if i not in removed)
        released = tuple(layout.poses[i] for i in sorted(removed))
        if operator == "frontier":
            pool = _a2_pool(problem, policy, geometry, retained,
                            tuple(shape.bbox for shape in retained_shapes), deadline, seed)
            core, old = (), retained
        else:
            regions = free_rectangles(problem, retained_shapes, deadline=deadline)
            report.update(sampled_free_rectangles=len(regions), largest_empty_rectangle_mm2=(
                float((regions[0][2] - regions[0][0]) * (regions[0][3] - regions[0][1])) if regions else 0.0
            ))
            pool, features = _pool(problem, policy, geometry, retained, retained_shapes, released,
                                   regions, deadline, seed)
            report["piece_opportunity"] = features
            optional, pair, votes = _blockers(geometry, retained_shapes, pool, regions, deadline)
            choices = set(optional)
            core = tuple(pose for i, pose in enumerate(retained) if i not in choices)
            old = tuple(retained[i] for i in optional)
            report.update(blocker_poses_ranked=votes, contact_cluster_size=len(pair))
            if _MAX_REMOVED - len(removed) >= 2:
                pool += _cluster_candidates(retained, pair, regions)
        report.update(pool_poses=len(pool), optional_old=len(old))
        if operator == "blocker":
            advance("core_screen")
            pool, quota_covered = _screen_core(problem, profile, core, old, pool, target_k, deadline, report)
            if not quota_covered:
                return stop("search_miss", "sampled_pool_lacks_quota")
        advance("graph")
        metrics = GraphMetrics() if diagnostic is not None else None
        graph = build_repair_graph(problem, policy, target_k=target_k, deadline=deadline,
                                   fixed=core, old=old, candidates=pool, workspace=workspace, metrics=metrics)
        if metrics is not None:
            report["graph_metrics"] = asdict(metrics)
        if graph is None:
            return stop("deadline", "graph")
        report["reference"] = graph.reference
        if graph.reference != "COMPATIBLE":
            return stop("import_failed", "reference_not_clean")
        advance("search")
        result = _ENGINES[engine](graph, max_removed=_MAX_REMOVED - len(removed), deadline=deadline,
                                  metrics=metrics)
        if metrics is not None:
            report["graph_metrics"] = asdict(metrics)
        report.update(finite_status=result.status, replaced_old=len(result.removed_old))
        _check_time(deadline)
        if result.status != "SAT":
            return stop("deadline" if result.reason == "deadline" else "search_miss", result.reason)
        stop("proposal", "awaiting_independent_verifier")
        return result.poses
    except _Deadline:
        return stop("deadline", phase)
    except (ContractError, OverflowError) as exc:
        if phase not in ("wire", "fit", "seed_audit", "seed_projection"):
            raise
        report["import_diagnostic"] = str(exc)
        return stop("import_failed", phase)
