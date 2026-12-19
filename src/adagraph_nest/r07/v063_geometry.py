"""Strict layout diagnostics and bounded geometry cues for next-kit repair."""

from dataclasses import dataclass, replace
from fractions import Fraction
from math import hypot

from .finite import _check_time
from .graph_profiles import _pose_key
from .problem import Point, Pose, Problem
from .search_geometry import Box, Relation, SearchGeometry, TransformedShape
from .v063_state import MutableSeed
from .verifier import (
    _EPS, _contains, _distance_sq, _edge_boxes, _edges, _segments_intersect, _sqrt_bounds,
)

GAP = Fraction(1)
# These are move sizes and scouting radii; admission uses SearchGeometry.
_GUARD = Fraction(1, 50_000)
_NEAR = 4 * _GUARD
_MAX_SHIFT_MM = 0.01


@dataclass(frozen=True, slots=True)
class Clearance:
    lower_mm: Fraction
    upper_mm: Fraction
    normal: tuple[float, float] | None = None  # First body toward second.


@dataclass(frozen=True, slots=True)
class GeometryIssue:
    first: int
    second: int | None  # None denotes a wall.
    verdict: Relation
    category: str
    clearance: Clearance | None


@dataclass(frozen=True, slots=True)
class WorkingLayout:
    poses: tuple[Pose, ...]
    shapes: tuple[TransformedShape, ...]
    issues: tuple[GeometryIssue, ...]
    pair_checks: int

    @property
    def strict_clean(self) -> bool:
        return not self.issues


def _nearby(shapes: tuple[TransformedShape, ...], distance: Fraction, deadline: float):
    """Yield original slots whose outward boxes are less than distance apart."""
    order = sorted(range(len(shapes)), key=lambda i: shapes[i].bbox[0])
    active = []
    squared = distance * distance
    for i in order:
        _check_time(deadline)
        box = shapes[i].bbox
        active = [j for j in active if shapes[j].bbox[2] + distance > box[0]]
        for j in active:
            _check_time(deadline)
            previous = shapes[j].bbox
            dy = max(0, previous[1] - box[3], box[1] - previous[3])
            if dy >= distance:
                continue
            dx = max(0, box[0] - previous[2])
            # Sweep order already ruled out separation by distance on x.
            if not dx or not dy or dx * dx + dy * dy < squared:
                yield j, i
        active.append(i)


def _project(point: Point, a: Point, b: Point) -> Point:
    x, y = b[0] - a[0], b[1] - a[1]
    u = ((point[0] - a[0]) * x + (point[1] - a[1]) * y) / (x * x + y * y)
    u = min(1, max(0, u))
    return a[0] + u * x, a[1] + u * y


def _point_witness(point: Point, polygon: tuple[Point, ...], deadline: float) -> Point:
    edges = _edges(polygon)
    if _contains(point, edges):
        return point
    best, distance = polygon[0], _distance_sq(point, polygon[0])
    for a, b in edges:
        _check_time(deadline)
        candidate = _project(point, a, b)
        value = _distance_sq(point, candidate)
        if value < distance:
            best, distance = candidate, value
    return best


def _polygon_witness(first, second, limit, deadline):
    edges1, edges2 = _edges(first), _edges(second)
    if _contains(first[0], edges2) or _contains(second[0], edges1):
        return first[0], first[0]  # Intersecting solids have set distance zero.
    best, distance = None, limit**2
    boxes2 = sorted(_edge_boxes(edges2, Fraction(0)), key=lambda box: box[2])
    for a, b, left, bottom, right, top in _edge_boxes(edges1, limit):
        _check_time(deadline)
        for c, d, x0, y0, x1, y1 in boxes2:
            if x0 >= right:
                break
            if x1 <= left or y0 >= top or y1 <= bottom:
                continue
            _check_time(deadline)
            if _segments_intersect(a, b, c, d):
                return a, a
            witnesses = ((a, _project(a, c, d)), (b, _project(b, c, d)),
                         (_project(c, a, b), c), (_project(d, a, b), d))
            for u, v in witnesses:
                value = _distance_sq(u, v)
                if value < distance:
                    best, distance = (u, v), value
    return best


def _pair_clearance(first: TransformedShape, second: TransformedShape, limit: Fraction,
                    deadline: float) -> Clearance | None:
    """Enclose proxy clearance for a nearby pair and recover a move direction."""
    error = first.error_mm + second.error_mm
    if first.radius and second.radius:
        a, b = first.points[0], second.points[0]
    elif first.radius:
        a = first.points[0]
        b = _point_witness(a, second.points, deadline)
    elif second.radius:
        b = second.points[0]
        a = _point_witness(b, first.points, deadline)
    else:
        pair = _polygon_witness(first.points, second.points, limit + error, deadline)
        if pair is None:
            return None
        a, b = pair
    lo, hi = _sqrt_bounds(_distance_sq(a, b))
    radii = first.radius + second.radius
    if lo - radii - error >= limit:
        return None
    dx, dy = float(b[0] - a[0]), float(b[1] - a[1])
    distance = hypot(dx, dy)
    normal = (dx / distance, dy / distance) if distance else None
    return Clearance(lo - radii - error, hi - radii + error, normal)


def _category(verdict, clearance, threshold, fit_error):
    if clearance is None:
        return "clearance_unresolved"
    if verdict == "UNKNOWN":
        return "strict_enclosure"
    if clearance.lower_mm >= threshold - _EPS:
        return "wire_epsilon_band"
    if clearance.upper_mm + fit_error >= threshold - _EPS:
        return "reconstruction_band"
    return "outside_wire_band"


def translated_shape(shape: TransformedShape, old: Pose, moved: Pose) -> TransformedShape:
    """Reuse an exact transformed proxy after a translation of its binary anchors."""
    if old.type_index != moved.type_index or old.theta_rad != moved.theta_rad:
        raise ValueError("translation requires the same type and angle")
    if old == moved:
        return shape
    dx = Fraction(moved.anchor_x_mm) - Fraction(old.anchor_x_mm)
    dy = Fraction(moved.anchor_y_mm) - Fraction(old.anchor_y_mm)

    def shifted(box):
        x0, y0, x1, y1 = box
        return x0 + dx, y0 + dy, x1 + dx, y1 + dy

    return replace(shape, points=tuple((x + dx, y + dy) for x, y in shape.points),
                   bbox=shifted(shape.bbox), _extrema_witness=shifted(shape._extrema_witness))


def wall_issue(problem: Problem, geometry: SearchGeometry, shape: TransformedShape, i: int,
               fit_error: Fraction = Fraction(0)) -> GeometryIssue | None:
    verdict = geometry.wall(shape)
    if verdict == "COMPATIBLE":
        return None
    x0, y0, x1, y1 = shape.bbox
    low = min(x0, y0, problem.L - x1, problem.W - y1)
    interval = Clearance(low, low + 2 * shape.error_mm)
    return GeometryIssue(i, None, verdict, _category(verdict, interval, 0, fit_error), interval)


def audit_layout(problem: Problem, geometry: SearchGeometry, poses: tuple[Pose, ...],
                 *, deadline: float, seed: MutableSeed | None = None, profile=None) -> WorkingLayout:
    """Recheck each possible obstruction under the R0.7 strict sheet policy."""
    if (geometry._problem.problem_digest != problem.problem_digest or geometry._gap != GAP
            or geometry._walls != (0, 0, problem.L, problem.W)):
        raise ValueError("geometry audit requires the exact strict sheet policy")
    original = {} if seed is None else dict(zip(
        (pose.uid for pose in seed.poses), zip(seed.poses, seed.shapes, seed.fits),
    ))
    transformed = []
    fit_errors = []
    issues = []
    for i, pose in enumerate(poses):
        _check_time(deadline)
        known = original.get(pose.uid)
        error = Fraction(0)
        if known is not None and known[0].type_index == pose.type_index and known[0].theta_rad == pose.theta_rad:
            old, shape, fit = known
            shape = translated_shape(shape, old, pose)
            if old == pose:
                error = fit.fit_to_pose_upper_mm
        else:
            shape = geometry.transformed(pose)
        transformed.append(shape)
        fit_errors.append(error)
        issue = wall_issue(problem, geometry, shape, i, error)
        if issue is not None:
            issues.append(issue)
        if profile is not None:
            # Seed the compact graph's action-local primitive cache. Keys
            # carry canonical pose bits, with the existing model/scope.
            cache = profile.workspace._primitives
            key = _pose_key(pose)
            cache.put(("transform", key), shape)
            cache.put(("wall", key), "COMPATIBLE" if issue is None else issue.verdict)
    shapes = tuple(transformed)
    checks = 0
    for i, j in _nearby(shapes, GAP, deadline):
        if profile is None:
            verdict = geometry.relation(shapes[i], shapes[j])
        else:
            verdict = profile.relation(poses[i], poses[j], shapes[i], shapes[j], None)
        checks += 1
        if verdict != "COMPATIBLE":
            interval = _pair_clearance(shapes[i], shapes[j], GAP + _NEAR, deadline)
            errors = fit_errors[i] + fit_errors[j]
            issues.append(GeometryIssue(i, j, verdict, _category(verdict, interval, GAP, errors), interval))
    _check_time(deadline)
    return WorkingLayout(poses, shapes, tuple(issues), checks)


def _movement_window(problem: Problem, shape: TransformedShape, *, failing_only=False):
    x0, y0, x1, y1 = shape.bbox
    axes = []
    for lo, hi in ((-x0, problem.L - x1), (-y0, problem.W - y1)):
        pad = Fraction(0) if failing_only and lo <= 0 <= hi else min(_GUARD, (hi - lo) / 2)
        low = max(-_MAX_SHIFT_MM, float(lo + pad))
        high = min(_MAX_SHIFT_MM, float(hi - pad))
        if lo > hi or low > high:
            return None
        axes.append((low, high))
    return tuple(axes)


def nudge_walls(problem: Problem, geometry: SearchGeometry, seed: MutableSeed, poses: tuple[Pose, ...],
                *, deadline: float) -> tuple[Pose, ...]:
    """Move only poses just outside strict walls into the sheet."""
    nudged = []
    for i, (old, shape, pose, fit) in enumerate(zip(seed.poses, seed.shapes, poses, seed.fits, strict=True)):
        _check_time(deadline)
        shifted = translated_shape(shape, old, pose)
        # A common shift adds at most a rounding error to each binary anchor.
        error = fit.fit_to_pose_upper_mm + Fraction(1, 10**10)
        issue = wall_issue(problem, geometry, shifted, i, error)
        if issue is not None and issue.category != "outside_wire_band":
            window = _movement_window(problem, shifted, failing_only=True)
            if window is not None:
                (x0, x1), (y0, y1) = window
                pose = replace(pose, anchor_x_mm=pose.anchor_x_mm + min(x1, max(0, x0)),
                               anchor_y_mm=pose.anchor_y_mm + min(y1, max(0, y0)))
        nudged.append(pose)
    return tuple(nudged)


def inside_repair_band(issue: GeometryIssue) -> bool:
    threshold = 0 if issue.second is None else GAP
    return issue.clearance is not None and issue.clearance.lower_mm >= threshold - _NEAR


def project_clearance(problem: Problem, geometry: SearchGeometry, layout: WorkingLayout,
                      *, deadline: float, seed: MutableSeed | None = None, profile=None) -> WorkingLayout:
    """Project near-contact translation constraints, then audit the actual moved poses."""
    if layout.strict_clean or any(not inside_repair_band(issue) for issue in layout.issues):
        return layout
    windows = tuple(_movement_window(problem, shape) for shape in layout.shapes)
    if any(window is None for window in windows):
        return layout

    def clamp(i, axis, value):
        lo, hi = windows[i][axis]
        return min(hi, max(lo, value))

    edges = []
    for i, j in _nearby(layout.shapes, GAP + _NEAR, deadline):
        interval = _pair_clearance(layout.shapes[i], layout.shapes[j], GAP + _NEAR, deadline)
        if interval is not None and interval.normal is not None:
            edges.append((i, j, *interval.normal, float(GAP + _GUARD - interval.lower_mm)))
    moves = [[clamp(i, 0, 0), clamp(i, 1, 0)] for i in range(len(windows))]
    for _ in range(40):
        changed = False
        for i, j, nx, ny, need in edges:
            _check_time(deadline)
            deficit = need - ((moves[j][0] - moves[i][0]) * nx + (moves[j][1] - moves[i][1]) * ny)
            if deficit <= float(_GUARD) / 8:
                continue
            changed = True
            for axis, component in enumerate((nx, ny)):
                step = deficit * component / 2
                moves[i][axis] = clamp(i, axis, moves[i][axis] - step)
                moves[j][axis] = clamp(j, axis, moves[j][axis] + step)
        if not changed:
            break
    poses = tuple(replace(pose, anchor_x_mm=pose.anchor_x_mm + dx, anchor_y_mm=pose.anchor_y_mm + dy)
                  for pose, (dx, dy) in zip(layout.poses, moves))
    return audit_layout(problem, geometry, poses, deadline=deadline, seed=seed, profile=profile)


def free_rectangles(problem: Problem, shapes: tuple[TransformedShape, ...],
                    *, deadline: float) -> tuple[Box, ...]:
    """Sample exact empty rectangles in the complement of padded outward boxes."""
    if not shapes:
        return ((Fraction(0), Fraction(0), Fraction(problem.L), Fraction(problem.W)),)
    pad = GAP + Fraction(1, 4)
    boxes = tuple((l - pad, b - pad, r + pad, t + pad) for l, b, r, t in
                  (shape.bbox for shape in shapes))
    x0 = max(Fraction(0), min(box[0] for box in boxes))
    x1 = min(Fraction(problem.L), max(box[2] for box in boxes))
    y0 = max(Fraction(0), min(box[1] for box in boxes))
    y1 = min(Fraction(problem.W), max(box[3] for box in boxes))
    regions = [(0, 0, problem.L, y0)] if y0 > 0 else []
    if y1 < problem.W:
        regions.append((0, y1, problem.L, problem.W))
    slabs = [(0, x0), (x1, problem.L)]
    slabs.extend((Fraction(i * problem.L, 12), Fraction((i + 2) * problem.L, 12))
                 for i in range(11))
    by_bottom = sorted(boxes, key=lambda box: box[1])
    for left, right in slabs:
        _check_time(deadline)
        if left >= right:
            continue
        cursor = Fraction(0)
        for x, bottom, r, top in by_bottom:
            _check_time(deadline)
            if r <= left or x >= right:
                continue
            if bottom > cursor:
                regions.append((left, cursor, right, min(problem.W, bottom)))
            cursor = max(cursor, top)
            if cursor >= problem.W:
                break
        if cursor < problem.W:
            regions.append((left, cursor, right, problem.W))
    return tuple(sorted(regions, key=lambda b: (-(b[2] - b[0]) * (b[3] - b[1]), b))[:12])


def contact_neighbors(shapes: tuple[TransformedShape, ...], *, deadline: float):
    """Build a sparse graph of nearby outward boxes for neighborhood selection."""
    edges = [set() for _ in shapes]
    for i, j in _nearby(shapes, GAP + Fraction(1, 4), deadline):
        edges[i].add(j)
        edges[j].add(i)
    return tuple(frozenset(row) for row in edges)
