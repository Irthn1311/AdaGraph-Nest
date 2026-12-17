"""D6 fixed-sheet search with a floating-point objective and strict proposals."""

from collections.abc import Iterator
from dataclasses import dataclass, replace
import math
from random import Random
from time import monotonic
from typing import TYPE_CHECKING

from shapely.errors import GEOSException
from shapely.geometry import Point, Polygon

from . import search_geometry
from .problem import Pose, Problem
from .state import GeometryPolicy

if TYPE_CHECKING:
    from .d6_ils import D6Profile


# A small proxy buffer gives the search a gradient at uncertain boundaries.
# The proposal check still uses the strict 1 mm gap and zero wall margin.
_PAD = 0.0001
_GAP = 1.0 + _PAD
_Vertices = tuple[tuple[float, float], ...]


class _Expired(Exception):
    pass


def _check_time(deadline: float) -> None:
    if monotonic() >= deadline:
        raise _Expired


@dataclass(frozen=True, slots=True)
class _Footprint:
    shape: Point | Polygon
    bounds: tuple[float, float, float, float]
    radius: int


def _footprint(pose: Pose, vertices: _Vertices, radius: int) -> _Footprint:
    x, y = pose.anchor_x_mm, pose.anchor_y_mm
    if radius:
        return _Footprint(Point(x, y), (x - radius, y - radius, x + radius, y + radius), radius)
    c, s = math.cos(pose.theta_rad), math.sin(pose.theta_rad)
    polygon = Polygon([(x + c * dx - s * dy, y + s * dx + c * dy) for dx, dy in vertices])
    return _Footprint(polygon, polygon.bounds, 0)


def _pair_penalty(first: _Footprint, second: _Footprint) -> float:
    a, b, c, d = first.bounds
    e, f, g, h = second.bounds
    dx = max(0.0, a - g, e - c)
    dy = max(0.0, b - h, f - d)
    if dx * dx + dy * dy >= _GAP**2:
        return 0.0

    distance = first.shape.distance(second.shape)
    if first.radius and second.radius:
        # Signed clearance supplies a gradient even when disks overlap.
        distance -= first.radius + second.radius
    elif first.radius or second.radius:
        disk, polygon = (first, second) if first.radius else (second, first)
        if distance == 0.0:
            distance = -disk.shape.distance(polygon.shape.boundary)
        distance -= disk.radius
    overlap = 0.0
    if not (first.radius or second.radius) and distance == 0.0:
        try:
            overlap = first.shape.intersection(second.shape).area
        except GEOSException:
            # A floating-point overlay can fail on nearly degenerate polygons.
            overlap = max(0.0, min(c, g) - max(a, e)) * max(0.0, min(d, h) - max(b, f))
    return max(0.0, _GAP - distance)**2 + overlap


def _wall_penalty(shape: _Footprint, problem: Problem) -> float:
    left, bottom, right, top = shape.bounds
    return sum(max(0.0, value)**2 for value in (
        _PAD - left, _PAD - bottom, right - problem.L + _PAD, top - problem.W + _PAD,
    ))


def _fit_shift(low: float, high: float, limit: int) -> float:
    lower, upper = _PAD - low, limit - _PAD - high
    if lower > upper:
        # Center an oversize projection so rotations can still improve it.
        return (lower + upper) / 2
    return max(lower, min(0.0, upper))


def _neighbors(
    pose: Pose, shape: _Footprint, vertices: _Vertices,
    problem: Problem, step: float, angle_step: float, rng: Random,
) -> Iterator[tuple[Pose, _Footprint]]:
    left, bottom, right, top = shape.bounds
    x, y = pose.anchor_x_mm, pose.anchor_y_mm
    directions = [(step, 0), (-step, 0), (0, step), (0, -step)]
    direction = rng.uniform(0.0, math.tau)
    directions.append((step * math.cos(direction), step * math.sin(direction)))
    directions.append((_fit_shift(left, right, problem.L), _fit_shift(bottom, top, problem.W)))
    for dx, dy in directions:
        if dx or dy:
            moved = replace(pose, anchor_x_mm=x + dx, anchor_y_mm=y + dy, provenance="D6")
            yield moved, _footprint(moved, vertices, shape.radius)
    if shape.radius:
        return
    for offset in (angle_step, -angle_step, rng.uniform(-angle_step, angle_step)):
        theta = (pose.theta_rad + offset) % math.tau
        rotated = replace(pose, theta_rad=theta if theta < math.tau else 0.0, provenance="D6")
        a, b, c, d = _footprint(rotated, vertices, 0).bounds
        # Rotate around the current box center, then give the walls room.
        dx, dy = (left + right - a - c) / 2, (bottom + top - b - d) / 2
        dx += _fit_shift(a + dx, c + dx, problem.L)
        dy += _fit_shift(b + dy, d + dy, problem.W)
        rotated = replace(rotated, anchor_x_mm=x + dx, anchor_y_mm=y + dy)
        yield rotated, _footprint(rotated, vertices, 0)


class _Layout:
    """Current proxy scores, with sparse symmetric incident penalties."""

    def __init__(self, problem: Problem, poses: list[Pose], vertices: list[_Vertices], deadline: float):
        self.poses = poses
        self.shapes: list[_Footprint] = []
        self.walls: list[float] = []
        self.pairs: list[dict[int, float]] = []
        self.weights: dict[tuple[int, int], float] = {}
        for i, pose in enumerate(poses):
            _check_time(deadline)
            piece = problem.pieces[pose.type_index]
            shape = _footprint(pose, vertices[pose.type_index], piece.radius or 0)
            self.pairs.append(self.incident(i, shape, deadline))
            for j, penalty in self.pairs[i].items():
                self.pairs[j][i] = penalty
            self.shapes.append(shape)
            self.walls.append(_wall_penalty(shape, problem))

    def incident(self, i: int, shape: _Footprint, deadline: float) -> dict[int, float]:
        result = {}
        for j, other in enumerate(self.shapes):
            _check_time(deadline)
            if j != i:
                penalty = _pair_penalty(shape, other)
                if penalty:
                    result[j] = penalty
        return result

    def score(self, i: int, wall: float, pairs: dict[int, float], deadline: float) -> float:
        score = 2.0 * wall
        for j, penalty in pairs.items():
            _check_time(deadline)
            score += penalty * self.weights.get((min(i, j), max(i, j)), 1.0)
        return score

    def move(
        self, i: int, pose: Pose, shape: _Footprint, wall: float,
        pairs: dict[int, float], deadline: float,
    ) -> None:
        for j in self.pairs[i]:
            _check_time(deadline)
            del self.pairs[j][i]
        for j, penalty in pairs.items():
            _check_time(deadline)
            self.pairs[j][i] = penalty
        self.poses[i], self.shapes[i], self.walls[i], self.pairs[i] = pose, shape, wall, pairs

    def reweight(self, deadline: float) -> None:
        weights = {}
        for i, pairs in enumerate(self.pairs):
            _check_time(deadline)
            for j in pairs:
                _check_time(deadline)
                if j > i:
                    weights[i, j] = min(8.0, self.weights.get((i, j), 1.0) * 1.5)
        self.weights = weights

    def near(self, deadline: float) -> bool:
        for wall, pairs in zip(self.walls, self.pairs):
            _check_time(deadline)
            if wall > 2.01 * _PAD**2:
                return False
            for penalty in pairs.values():
                _check_time(deadline)
                if penalty > 1.01 * _PAD**2:
                    return False
        return True


def _proposal(
    geometry: search_geometry.SearchGeometry, layout: _Layout, deadline: float,
) -> tuple[Pose, ...]:
    if not layout.near(deadline):
        return ()
    shapes = []
    for pose in layout.poses:
        _check_time(deadline)
        shape = geometry.transformed(pose)
        _check_time(deadline)
        if geometry.wall(shape) != "COMPATIBLE":
            return ()
        for other in shapes:
            _check_time(deadline)
            if geometry.relation(other, shape) != "COMPATIBLE":
                return ()
        shapes.append(shape)
    poses = tuple(layout.poses)
    _check_time(deadline)
    return poses


def _import_source(
    problem: Problem, quotas: tuple[int, ...], source: tuple[Pose, ...],
    deadline: float,
) -> tuple[list[Pose], list[int], set[str]]:
    poses = []
    remaining = list(quotas)
    used = set()
    for pose in source:
        _check_time(deadline)
        i = pose.type_index
        values = (pose.anchor_x_mm, pose.anchor_y_mm, pose.theta_rad)
        if (
            type(i) is not int or not 0 <= i < len(remaining) or remaining[i] == 0
            or not isinstance(pose.uid, str) or not pose.uid or pose.uid in used
            or not isinstance(pose.provenance, str)
            or any(type(value) not in (int, float) or not -math.inf < value < math.inf for value in values)
            or not 0 <= pose.theta_rad < math.tau
            or (problem.pieces[i].radius is not None and pose.theta_rad != 0)
        ):
            continue
        # Keep distant imports numerically useful to the wall penalty.
        x = min(2 * problem.L, max(-problem.L, pose.anchor_x_mm))
        y = min(2 * problem.W, max(-problem.W, pose.anchor_y_mm))
        if (x, y) != (pose.anchor_x_mm, pose.anchor_y_mm):
            pose = replace(pose, anchor_x_mm=x, anchor_y_mm=y, provenance="D6")
        poses.append(pose)
        used.add(pose.uid)
        remaining[i] -= 1
    return poses, remaining, used


def _initialize(
    problem: Problem, quotas: tuple[int, ...], source: tuple[Pose, ...],
    rng: Random, restart: int, deadline: float,
) -> list[Pose]:
    poses, remaining, used = _import_source(problem, quotas, source, deadline)

    warm = bool(poses)
    total = sum(quotas)
    columns = min(total, math.ceil(math.sqrt(total * problem.L / problem.W)))
    rows = math.ceil(total / columns)
    serial = 0
    for i, count in enumerate(remaining):
        for _ in range(count):
            _check_time(deadline)
            while f"d6:{serial}" in used:
                _check_time(deadline)
                serial += 1
            slot = len(poses)
            col, row = slot % columns, slot // columns
            if restart or warm:
                x, y = rng.uniform(0, problem.L), rng.uniform(0, problem.W)
            else:
                x = (col + 0.5) * problem.L / columns
                y = (row + 0.5) * problem.W / rows
            theta = rng.random() * math.tau if restart and problem.pieces[i].vertices else 0.0
            poses.append(Pose(f"d6:{serial}", i, x, y, theta, "D6"))
            serial += 1
    return poses


def _improve_sweep(
    layout: _Layout, order: list[int], problem: Problem, vertices: list[_Vertices],
    step: float, angle_step: float, rng: Random, deadline: float,
) -> bool:
    _check_time(deadline)
    rng.shuffle(order)
    changed = False
    for i in order:
        _check_time(deadline)
        best_score = layout.score(i, layout.walls[i], layout.pairs[i], deadline)
        if not best_score:
            continue
        pose = layout.poses[i]
        best = None
        for moved, shape in _neighbors(
            pose, layout.shapes[i], vertices[pose.type_index], problem, step, angle_step, rng,
        ):
            _check_time(deadline)
            pairs = layout.incident(i, shape, deadline)
            wall = _wall_penalty(shape, problem)
            score = layout.score(i, wall, pairs, deadline)
            if score < best_score:
                best_score, best = score, (moved, shape, wall, pairs)
        if best is not None:
            layout.move(i, *best, deadline=deadline)
            changed = True
    return changed


def run_d6(
    problem: Problem, *, target_k: int, deadline: float, seed: int, source: tuple[Pose, ...] = (),
    variant: str = "base", profile: "D6Profile | None" = None,
) -> tuple[Pose, ...]:
    """Search for a strict full-quota proposal until the local monotonic deadline.

    The source supplies movable starting poses. Missing copies are added even
    if the result overlaps. An empty return carries no infeasibility claim.
    The parent still needs independent verification of the serialized bytes.
    ``ils`` opts into directed iterated local search with warm-cluster attempts.
    ``grid`` uses the base neighborhoods with a bounding-box broad phase for the proxy.
    ``opportunity``, ``guided``, and ``restart`` enable one ILS mechanism each.
    ``combined`` enables all three. A fresh profile measures phases within the budget.
    """
    if variant not in ("base", "ils", "grid", "opportunity", "guided", "restart", "combined"):
        raise ValueError(f"unknown D6 variant: {variant!r}")
    if type(target_k) is not int or target_k < 1 or not math.isfinite(deadline):
        return ()
    try:
        _check_time(deadline)
        if target_k * problem.a_kit_interval[0] > problem.L * problem.W:
            return ()
        vertices = []
        for piece in problem.pieces:
            _check_time(deadline)
            offsets = ()
            if piece.vertices:
                ax, ay = piece.vertices[0]
                local = tuple((x - ax, y - ay) for x, y in piece.vertices)
                # A shape exceeding the sheet diagonal cannot have a useful proxy.
                if any(x * x + y * y > problem.L**2 + problem.W**2 for x, y in local):
                    return ()
                offsets = tuple((float(x), float(y)) for x, y in local)
            elif 2 * piece.radius > min(problem.L, problem.W):
                return ()
            vertices.append(offsets)

        quotas = tuple(target_k * piece.quantity for piece in problem.pieces)
        policy = GeometryPolicy("sheet", (0, 0, problem.L, problem.W))
        geometry = search_geometry.SearchGeometry(problem, policy)
        base_step = max(2.0, min(problem.L, problem.W) / max(10, 4 * math.sqrt(sum(quotas))))
        if variant in ("ils", "opportunity", "guided", "restart", "combined"):
            from .d6_ils import _run_ils

            mechanisms = None
            if variant != "ils":
                from .v05_opportunity import MECHANISMS

                mechanisms = MECHANISMS[variant]
            return _run_ils(problem, quotas, vertices, geometry, base_step, deadline, seed, source, profile,
                            mechanisms)

        if variant == "grid":
            from .d6_grid import GridLayout

        check = _proposal if profile is None else profile.proposal

        def attempt(initial: tuple[Pose, ...], rng: Random, restart: int, cutoff: float) -> tuple[Pose, ...]:
            if profile is None:
                poses = _initialize(problem, quotas, initial, rng, restart, cutoff)
                layout = (GridLayout if variant == "grid" else _Layout)(problem, poses, vertices, cutoff)
            else:
                profile.count("warm_attempts" if initial else "cold_attempts")
                poses = profile.measure("initialize", _initialize, problem, quotas, initial, rng, restart, cutoff)
                if variant == "grid":
                    layout = profile.measure("layout_build", GridLayout, problem, poses, vertices, cutoff, profile)
                else:
                    layout = profile.layout(problem, poses, vertices, cutoff)
            if proposal := check(geometry, layout, cutoff):
                return proposal
            order = list(range(len(poses)))
            for level in range(9):
                step = base_step / 2**level
                angle_step = (math.pi / 6) / 1.5**level
                for _ in range(3):
                    if profile is None:
                        changed = _improve_sweep(layout, order, problem, vertices, step, angle_step, rng, cutoff)
                    else:
                        changed = profile.measure(
                            "sweep", _improve_sweep, layout, order, problem, vertices, step, angle_step, rng, cutoff,
                        )
                    if changed and (proposal := check(geometry, layout, cutoff)):
                        return proposal
                    if profile is None:
                        layout.reweight(cutoff)
                    else:
                        profile.measure("reweight", layout.reweight, cutoff)
                    if not changed:
                        break
            return ()

        if source:
            now = monotonic()
            # Leave cold search a share of the remaining action budget.
            warm_deadline = now + (deadline - now) / 2
            try:
                if proposal := attempt(source, Random(seed), 0, warm_deadline):
                    return proposal
            except _Expired:
                pass

        rng = Random(seed)
        restart = 0
        while True:
            if proposal := attempt((), rng, restart, deadline):
                return proposal
            restart += 1
    except _Expired:
        return ()
