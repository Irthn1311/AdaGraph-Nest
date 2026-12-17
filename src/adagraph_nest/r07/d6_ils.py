"""Opt-in directed iterated local search and D6 diagnostics."""

from collections import Counter
from dataclasses import replace
import math
from random import Random
from time import perf_counter_ns

from . import continuous
from .continuous import (
    _Expired, _Footprint, _GAP, _Layout, _PAD, _check_time,
    _fit_shift, _footprint, _import_source, _initialize, _neighbors, _proposal, _wall_penalty,
)
from .problem import Pose, Problem


class D6Profile:
    """Per-action counters and wall times. Incident times are nested in other phases."""

    def __init__(self) -> None:
        self._counts: Counter[str] = Counter()
        self._calls: Counter[str] = Counter()
        self._wall_ns: Counter[str] = Counter()

    def as_dict(self) -> dict:
        return {
            "counts": dict(self._counts),
            "phases": {
                name: {"calls": self._calls[name], "wall_ns": wall_ns}
                for name, wall_ns in self._wall_ns.items()
            },
        }

    def count(self, name: str, value: int = 1) -> None:
        self._counts[name] += value

    def measure(self, name, fn, *args):
        start = perf_counter_ns()
        try:
            return fn(*args)
        finally:
            self._wall_ns[name] += perf_counter_ns() - start
            self._calls[name] += 1

    def layout(self, problem, poses, vertices, deadline):
        return self.measure("layout_build", _ProfiledLayout, problem, poses, vertices, deadline, self)

    def proposal(self, geometry, layout, deadline):
        return self.measure("proposal_gate", _proposal, geometry, layout, deadline)


class _ProfiledLayout(_Layout):
    def __init__(self, problem, poses, vertices, deadline, profile):
        self.profile = profile
        super().__init__(problem, poses, vertices, deadline)

    def incident(self, i, shape, deadline):
        result = self.profile.measure("incident", super().incident, i, shape, deadline)
        # Count completed scans only. The phase time includes interrupted scans.
        self.profile.count("proxy_pairs_scanned", len(self.shapes) - (i < len(self.shapes)))
        self.profile.count("proxy_pairs_positive", len(result))
        return result

    def move(self, i, pose, shape, wall, pairs, deadline):
        super().move(i, pose, shape, wall, pairs, deadline)
        self.profile.count("accepted_moves")

    def near(self, deadline):
        near = super().near(deadline)
        if near:
            self.profile.count("strict_checks_started")
        return near


_Bounds = tuple[float, float, float, float]


def _translated(pose: Pose, dx: float, dy: float) -> Pose:
    return replace(pose, anchor_x_mm=pose.anchor_x_mm + dx, anchor_y_mm=pose.anchor_y_mm + dy, provenance="D6")


def _shift_options(bounds: _Bounds, space: _Bounds, problem: Problem, gap: float):
    """Translations along faces of a blocker or outside of the source envelope."""
    a, b, c, d = bounds
    left, bottom, right, top = space
    for dx, dy in ((left - gap - c, 0.0), (right + gap - a, 0.0),
                   (0.0, bottom - gap - d), (0.0, top + gap - b)):
        yield dx + _fit_shift(a + dx, c + dx, problem.L), dy + _fit_shift(b + dy, d + dy, problem.W)


def _slack_options(bounds: _Bounds, problem: Problem, envelope: _Bounds | None):
    a, b, c, d = bounds
    if envelope is not None:
        yield from _shift_options(bounds, envelope, problem, _GAP + _PAD)
    # Keep all four corners available in cold starts and in fragmented warm starts.
    for dx in (_PAD - a, problem.L - _PAD - c):
        for dy in (_PAD - b, problem.W - _PAD - d):
            yield dx + _fit_shift(a + dx, c + dx, problem.L), dy + _fit_shift(b + dy, d + dy, problem.W)


def _severity(layout: _Layout, i: int) -> float:
    return 2 * layout.walls[i] + sum(layout.pairs[i].values())


def _violation_order(layout: _Layout, frozen: int, deadline: float) -> list[int]:
    active = []
    for i in range(frozen, len(layout.poses)):
        _check_time(deadline)
        if pressure := _severity(layout, i):
            active.append((-pressure, i))
    return [i for _, i in sorted(active)]


def _loss(layout: _Layout, deadline: float) -> float:
    loss = 0.0
    for i, walls in enumerate(layout.walls):
        _check_time(deadline)
        loss += 2 * walls + sum(penalty for j, penalty in layout.pairs[i].items() if j > i)
    return loss


def _candidates(layout, i, problem, offsets, step, angle_step, rng, slack):
    pose, shape = layout.poses[i], layout.shapes[i]
    if layout.pairs[i]:
        blocker = max(layout.pairs[i], key=lambda j: (layout.pairs[i][j], -j))
        bounds = layout.shapes[blocker].bounds
        for dx, dy in _shift_options(shape.bounds, bounds, problem, _GAP + _PAD):
            if dx or dy:
                moved = _translated(pose, dx, dy)
                yield moved, _footprint(moved, offsets, shape.radius)
    if slack is not None:
        for dx, dy in _slack_options(shape.bounds, problem, slack):
            if dx or dy:
                moved = _translated(pose, dx, dy)
                yield moved, _footprint(moved, offsets, shape.radius)
    yield from _neighbors(pose, shape, offsets, problem, step, angle_step, rng)


def _directed_sweep(layout, frozen, problem, vertices, step, angle_step, rng, slack, deadline) -> bool:
    changed = False
    for i in _violation_order(layout, frozen, deadline):
        _check_time(deadline)
        best_score = layout.score(i, layout.walls[i], layout.pairs[i], deadline)
        if not best_score:
            continue
        offsets = vertices[layout.poses[i].type_index]
        seen = set()
        best = None
        for moved, shape in _candidates(layout, i, problem, offsets, step, angle_step, rng, slack):
            _check_time(deadline)
            coordinates = (moved.anchor_x_mm, moved.anchor_y_mm, moved.theta_rad)
            if coordinates in seen:
                continue
            seen.add(coordinates)
            wall = _wall_penalty(shape, problem)
            if 2 * wall >= best_score:
                continue
            pairs = layout.incident(i, shape, deadline)
            score = layout.score(i, wall, pairs, deadline)
            if score < best_score:
                best_score, best = score, (moved, shape, wall, pairs)
                if not best_score:
                    break
        if best is not None:
            layout.move(i, *best, deadline=deadline)
            changed = True
    return changed


def _envelope(shapes: list[_Footprint], count: int, deadline: float) -> _Bounds:
    left, bottom, right, top = shapes[0].bounds
    for i in range(1, count):
        _check_time(deadline)
        a, b, c, d = shapes[i].bounds
        left, bottom, right, top = min(left, a), min(bottom, b), max(right, c), max(top, d)
    return left, bottom, right, top


def _compact_source(layout, count, problem, deadline) -> tuple[Pose, ...]:
    """Slide the entire accepted source toward a wall to open its widest strip."""
    a, b, c, d = _envelope(layout.shapes, count, deadline)
    x_space, y_space = problem.L - (c - a), problem.W - (d - b)
    # Compare free fractions so the long side does not dominate the choice.
    if x_space >= 2 * _PAD and x_space / problem.L >= y_space / problem.W:
        dx = min((_PAD - a, problem.L - _PAD - c), key=abs)
        dy = _fit_shift(b, d, problem.W)
    elif y_space >= 2 * _PAD:
        dx = _fit_shift(a, c, problem.L)
        dy = min((_PAD - b, problem.W - _PAD - d), key=abs)
    else:
        return ()
    if not (dx or dy):
        return ()
    moved = []
    for i in range(count):
        _check_time(deadline)
        moved.append(_translated(layout.poses[i], dx, dy))
    return tuple(moved)


def _kick(problem, layout, frozen, vertices, rng, size, slack, deadline):
    # Select heavily blocked pieces from the saved incumbent, keeping all IDs and quotas.
    poses = layout.poses.copy()
    active = _violation_order(layout, frozen, deadline)
    if not active:
        # A zero proxy loss can still be strict-UNKNOWN.
        active = range(frozen, len(poses))
    population = active[:min(len(active), 6)]
    for i in rng.sample(population, min(size, len(population))):
        _check_time(deadline)
        pose, shape = poses[i], layout.shapes[i]
        if rng.random() < 0.75:
            dx, dy = rng.choice(tuple(_slack_options(shape.bounds, problem, slack)))
            poses[i] = _translated(pose, dx, dy)
        else:
            theta = rng.random() * math.tau if vertices[pose.type_index] else 0.0
            poses[i] = replace(pose, anchor_x_mm=rng.uniform(0, problem.L), anchor_y_mm=rng.uniform(0, problem.W),
                               theta_rad=theta, provenance="D6")
    return poses


def _run_ils(problem, quotas, vertices, geometry, base_step, deadline, seed, source, profile):
    rng = Random(seed)
    build = _Layout if profile is None else profile.layout
    check = _proposal if profile is None else profile.proposal

    def measure(name, fn, *args):
        return fn(*args) if profile is None else profile.measure(name, fn, *args)

    def initialize(initial, restart, cutoff):
        if profile is not None:
            profile.count("warm_attempts" if initial else "cold_attempts")
        poses = measure("initialize", _initialize, problem, quotas, initial, rng, restart, cutoff)
        return build(problem, poses, vertices, cutoff)

    def attempt(layout, frozen, cutoff, kicks):
        if proposal := check(geometry, layout, cutoff):
            return proposal, proposal
        if frozen == len(layout.poses):
            return (), tuple(layout.poses)
        slack = _envelope(layout.shapes, frozen, cutoff) if frozen else None
        best_loss = _loss(layout, cutoff)
        # Keep a full incumbent separately from the layout that coordinate moves mutate.
        best_poses = tuple(layout.poses)
        for basin in range(kicks + 1):
            if basin:
                best = build(problem, list(best_poses), vertices, cutoff)
                poses = measure("kick", _kick, problem, best, frozen, vertices, rng, basin, slack, cutoff)
                layout = build(problem, poses, vertices, cutoff)
                if proposal := check(geometry, layout, cutoff):
                    return proposal, proposal
            for level in range(7):
                step = base_step / 2**level
                angle_step = (math.pi / 6) / 1.5**level
                for _ in range(2):
                    changed = measure("sweep", _directed_sweep, layout, frozen, problem, vertices, step,
                                      angle_step, rng, slack if level == 0 else None, cutoff)
                    if changed and (proposal := check(geometry, layout, cutoff)):
                        return proposal, proposal
                    if (loss := _loss(layout, cutoff)) < best_loss:
                        best_poses, best_loss = tuple(layout.poses), loss
                    measure("reweight", layout.reweight, cutoff)
                    if not changed:
                        break
        return (), best_poses

    if source:
        now = continuous.monotonic()
        warm_end = now + (deadline - now) / 2
        # First try inserting with fixed source poses. Then explore one rigid shift
        # before releasing individual blockers. Keep the latter budget even when
        # the fixed attempt uses its entire share.
        protected_end = now + (warm_end - now) * 0.65
        accepted = ()
        warm_start = None
        warm_best = ()
        try:
            imported, _, _ = measure("source_import", _import_source, problem, quotas, source, protected_end)
            accepted = tuple(imported)
            if accepted:
                if profile is not None:
                    profile.count("imported_poses", len(accepted))
                warm_start = initialize(accepted, 0, protected_end)
                proposal, warm_best = attempt(warm_start, len(accepted), protected_end, kicks=0)
                if proposal:
                    return proposal
                compact = _compact_source(warm_start, len(accepted), problem, protected_end)
                if compact:
                    if profile is not None:
                        profile.count("rigid_source_attempts")
                    proposal, _ = attempt(initialize(compact, 0, protected_end), len(compact), protected_end, kicks=0)
                    if proposal:
                        return proposal
        except _Expired:
            pass
        try:
            if accepted:
                if profile is not None:
                    profile.count("movable_source_attempts")
                # Rebuild from a warm state, since interruption can leave incident edges partially updated.
                if warm_best:
                    layout = build(problem, list(warm_best), vertices, warm_end)
                elif warm_start is not None:
                    layout = build(problem, warm_start.poses.copy(), vertices, warm_end)
                else:
                    layout = initialize(accepted, 0, warm_end)
                proposal, _ = attempt(layout, 0, warm_end, kicks=1)
                if proposal:
                    return proposal
        except _Expired:
            pass
        rng = Random(seed)

    restart = 0
    while True:
        proposal, _ = attempt(initialize((), restart, deadline), 0, deadline, kicks=2)
        if proposal:
            return proposal
        restart += 1
