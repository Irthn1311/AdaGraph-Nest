"""Pure V0.6.2 PackingSolver angle and target proposals."""

from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property

from .problem import Problem
from .v061_factorial import _geometry_angles

CARDINAL = (0, 90, 180, 270)
ANGLE_POLICIES = ("fixed-cardinal", "fixed-free", "adaptive")
TARGET_POLICIES = ("locked", "linear", "near-bound", "jump-backfill")


@dataclass(frozen=True, slots=True)
class OrientationConfig:
    angle_policy: str = "fixed-cardinal"
    target_policy: str = "linear"
    cardinal_misses: int = 1
    geometry_misses: int = 1
    skip_blocked_cardinal: bool = True
    near_bound_gap: int = 5
    jump_step: int = 2
    jump_misses: int = 1

    def __post_init__(self):
        if self.angle_policy not in ANGLE_POLICIES or self.target_policy not in TARGET_POLICIES:
            raise ValueError("unsupported angle or target policy")
        if type(self.skip_blocked_cardinal) is not bool:
            raise ValueError("skip_blocked_cardinal must be a boolean")
        for value, minimum in (
            (self.cardinal_misses, 1), (self.geometry_misses, 1),
            (self.near_bound_gap, 1), (self.jump_step, 2), (self.jump_misses, 1),
        ):
            if type(value) is not int or value < minimum:
                raise ValueError("invalid orientation policy threshold")


@dataclass(frozen=True, slots=True)
class AnglePlan:
    stage: str
    domains: tuple[tuple[float, ...] | None, ...]
    reason: str
    cardinal_blocked_types: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class TargetPlan:
    target_k: int
    reason: str


@dataclass(frozen=True, slots=True)
class AttemptPlan:
    target_k: int
    target_reason: str
    angle: AnglePlan


def cardinal_blocked_types(problem: Problem) -> tuple[int, ...]:
    """Find outlines whose exact spans exceed this sheet at every cardinal angle."""
    blocked = []
    for index, piece in enumerate(problem.pieces):
        if piece.vertices is None:
            continue
        xs, ys = zip(*piece.vertices)
        width, height = max(xs) - min(xs), max(ys) - min(ys)
        horizontal = width <= problem.L and height <= problem.W
        vertical = height <= problem.L and width <= problem.W
        if not horizontal and not vertical:
            blocked.append(index)
    return tuple(blocked)


@dataclass(frozen=True)
class PreparedAngles:
    """Reuse immutable angle domains for one pinned problem across serial attempts."""

    problem: Problem

    @cached_property
    def _cardinal(self) -> tuple[tuple[float, ...] | None, ...]:
        return tuple(CARDINAL if piece.vertices is not None else None for piece in self.problem.pieces)

    @cached_property
    def _full(self) -> tuple[None, ...]:
        return (None,) * len(self.problem.pieces)

    @cached_property
    def _blocked(self) -> tuple[int, ...]:
        return cardinal_blocked_types(self.problem)

    def _geometry_for(self, indices: set[int]) -> tuple[tuple[float, ...] | None, ...]:
        return tuple(
            _geometry_angles(piece.vertices, self.problem.L, self.problem.W)
            if index in indices and piece.vertices is not None else self._cardinal[index]
            for index, piece in enumerate(self.problem.pieces)
        )

    @cached_property
    def _geometry(self) -> tuple[tuple[float, ...] | None, ...]:
        return self._geometry_for(set(range(len(self.problem.pieces))))

    @cached_property
    def _geometry_blocked(self) -> tuple[tuple[float, ...] | None, ...]:
        return self._geometry_for(set(self._blocked))

    def select(self, *, target_misses: int, config: OrientationConfig = OrientationConfig()) -> AnglePlan:
        """Select by clean miss count for the current quota and verified incumbent."""
        if type(target_misses) is not int or target_misses < 0:
            raise ValueError("target_misses must be a nonnegative integer")
        if config.angle_policy == "fixed-cardinal":
            return AnglePlan("cardinal", self._cardinal, "fixed_cardinal")
        if config.angle_policy == "fixed-free":
            return AnglePlan("full-range", self._full, "fixed_free")
        if self._cardinal == self._full:
            return AnglePlan("cardinal", self._cardinal, "rotation_invariant_disks")

        blocked = self._blocked
        cardinal_stop = 0 if blocked and config.skip_blocked_cardinal else config.cardinal_misses
        if target_misses < cardinal_stop:
            return AnglePlan("cardinal", self._cardinal, "cardinal_first", blocked)
        if target_misses < cardinal_stop + config.geometry_misses:
            geometry = self._geometry_blocked if cardinal_stop == 0 else self._geometry
            if geometry != self._cardinal:
                reason = "cardinal_wall_span" if cardinal_stop == 0 else "cardinal_search_misses"
                return AnglePlan("geometry-discrete", geometry, reason, blocked)
            return AnglePlan("full-range", self._full, "geometry_adds_no_angles", blocked)
        return AnglePlan("full-range", self._full, "escalation_misses", blocked)


def select_angles(problem: Problem, *, target_misses: int, config: OrientationConfig = OrientationConfig()) -> AnglePlan:
    """Choose a domain in problem.pieces order. Angles are in degrees.

    None means full range for a polygon or leave the native field alone for a
    disk. A serial controller can reuse PreparedAngles(problem).select instead.
    """
    return PreparedAngles(problem).select(target_misses=target_misses, config=config)


def select_target(
    *, n: int, upper: int, misses: Mapping[int, int], locked_target: int | None = None,
    config: OrientationConfig = OrientationConfig(),
) -> TargetPlan | None:
    """Choose an exact quota within the caller's independently certified bound.

    The caller supplies misses at this incumbent and resets them after admission
    of a verified gain. A jump miss redirects the next attempt to the adjacent
    quota for this incumbent. No miss modifies the bound.
    """
    if type(n) is not int or type(upper) is not int or not 0 <= n <= upper:
        raise ValueError("require integer incumbent and upper with 0 <= n <= upper")
    if n == upper:
        return None
    adjacent = n + 1
    if config.target_policy == "linear":
        return TargetPlan(adjacent, "linear_adjacent")
    if config.target_policy == "near-bound" and upper - n <= config.near_bound_gap:
        return TargetPlan(adjacent, "near_bound_adjacent")
    if config.target_policy in ("locked", "near-bound"):
        if type(locked_target) is not int or not adjacent <= locked_target <= upper:
            raise ValueError("a legal locked target is required for this quota policy")
        return TargetPlan(locked_target, "locked_target")

    jump = min(upper, n + config.jump_step)
    if jump == adjacent:
        return TargetPlan(adjacent, "only_adjacent_available")
    if misses.get(jump, 0) >= config.jump_misses:
        return TargetPlan(adjacent, "backfill_after_jump_miss")
    return TargetPlan(jump, "jump_probe")


def select_attempt(
    problem: Problem, *, n: int, upper: int, misses: Mapping[int, int], locked_target: int | None = None,
    config: OrientationConfig = OrientationConfig(),
) -> AttemptPlan | None:
    """Compose independent quota and angle decisions for a serial cold action."""
    target = select_target(n=n, upper=upper, misses=misses, locked_target=locked_target, config=config)
    if target is None:
        return None
    angle = select_angles(problem, target_misses=misses.get(target.target_k, 0), config=config)
    return AttemptPlan(target.target_k, target.reason, angle)
