"""Bounded D6 insertion-opportunity and restart heuristics."""

from dataclasses import dataclass

from .continuous import _GAP, _PAD, _Layout, _check_time
from .problem import Problem


@dataclass(frozen=True, slots=True)
class D6Mechanisms:
    opportunity: bool = False
    guided: bool = False
    restart: bool = False


MECHANISMS = {
    "opportunity": D6Mechanisms(opportunity=True),
    "guided": D6Mechanisms(guided=True),
    "restart": D6Mechanisms(restart=True),
    "combined": D6Mechanisms(opportunity=True, guided=True, restart=True),
}


Bounds = tuple[float, float, float, float]
_MAX_OWNERS = 4
_MAX_LAYOUT_SIZE = 128


def _blocks(first: Bounds, second: Bounds) -> bool:
    a, b, c, d = first
    e, f, g, h = second
    dx = max(0.0, a - g, e - c)
    dy = max(0.0, b - h, f - d)
    return dx * dx + dy * dy < _GAP**2


def _sites(bounds: Bounds, blocker: Bounds | None, problem: Problem):
    left, bottom, right, top = bounds
    width, height = right - left, top - bottom
    max_x, max_y = problem.L - _PAD - width, problem.W - _PAD - height
    if max_x < _PAD or max_y < _PAD:
        return
    yield from ((_PAD, _PAD), (_PAD, max_y), (max_x, _PAD), (max_x, max_y))
    if blocker is not None:
        a, b, c, d = blocker
        gap = _GAP + _PAD
        x = min(max_x, max(_PAD, left))
        y = min(max_y, max(_PAD, bottom))
        for sx, sy in ((a - gap - width, y), (c + gap, y), (x, b - gap - height), (x, d + gap)):
            if _PAD <= sx <= max_x and _PAD <= sy <= max_y:
                yield sx, sy


@dataclass(slots=True)
class InsertionProbe:
    owner: int
    bounds: Bounds
    blockers: set[int]


class InsertionOpportunities:
    """Sample candidate boxes of unresolved pieces at sweep entry.

    Current orientations and rectangular bounds keep this a cheap proxy. A
    probe tests one possible insertion in isolation, with its owner removed.
    """

    def __init__(self, probes: list[InsertionProbe]):
        self.probes = probes

    @classmethod
    def sample(cls, layout: _Layout, problem: Problem, active: list[int], deadline: float):
        if len(active) < 2 or len(layout.poses) > _MAX_LAYOUT_SIZE:
            return cls([])
        probes = []
        # First cover distinct types, then fill remaining slots by violation order.
        first_by_type = {}
        for i in active:
            _check_time(deadline)
            first_by_type.setdefault(layout.poses[i].type_index, i)
        owners = dict.fromkeys((*first_by_type.values(), *active[:_MAX_OWNERS]))
        for i in list(owners)[:_MAX_OWNERS]:
            bounds = layout.shapes[i].bounds
            width, height = bounds[2] - bounds[0], bounds[3] - bounds[1]
            blocker = max(layout.pairs[i], key=lambda j: (layout.pairs[i][j], -j), default=None)
            blocker_bounds = layout.shapes[blocker].bounds if blocker is not None else None
            for x, y in dict.fromkeys(_sites(bounds, blocker_bounds, problem)):
                box = (x, y, x + width, y + height)
                blockers = set()
                for j, shape in enumerate(layout.shapes):
                    _check_time(deadline)
                    if j != i and _blocks(box, shape.bounds):
                        blockers.add(j)
                probes.append(InsertionProbe(i, box, blockers))
        return cls(probes)

    def available_after_removal(self, moved: int, deadline: float) -> list[tuple[Bounds, float]]:
        available = {}
        for probe in self.probes:
            _check_time(deadline)
            if probe.owner != moved and (
                not probe.blockers or (len(probe.blockers) == 1 and moved in probe.blockers)
            ):
                available.setdefault(probe.owner, []).append(probe.bounds)
        # Losing all sampled sites of a scarce owner weighs as much as losing
        # all sites of an owner that has more alternatives.
        return [(box, 1 / len(sites)) for sites in available.values() for box in sites]

    def update(self, moved: int, bounds: Bounds, deadline: float) -> None:
        for probe in self.probes:
            _check_time(deadline)
            if probe.owner != moved and _blocks(probe.bounds, bounds):
                probe.blockers.add(moved)
            else:
                probe.blockers.discard(moved)


def blocker_risk(bounds: Bounds, available: list[tuple[Bounds, float]], deadline: float) -> float:
    risk = 0.0
    for box, weight in available:
        _check_time(deadline)
        if _blocks(box, bounds):
            risk += weight
    return risk


def graph_order(layout: _Layout, active: list[int], deadline: float) -> tuple[list[int], list[int]]:
    """Prioritize incident-conflict hubs, with original severity order for ties."""
    degrees = []
    for pairs in layout.pairs:
        _check_time(deadline)
        degrees.append(len(pairs))
    return sorted(active, key=lambda i: -degrees[i]), degrees


def graph_blocker(pairs: dict[int, float], degrees: list[int]) -> int:
    """Use the sweep-entry degree snapshot to prefer crowded blockers."""
    return max(pairs, key=lambda j: (degrees[j], pairs[j], -j))


@dataclass(slots=True)
class RestartProgress:
    """Leave a basin after three levels without a material drop in proxy loss."""

    reference_loss: float
    stale_levels: int = 0

    def stalled(self, loss: float) -> bool:
        if self.reference_loss - loss > max(1e-12, self.reference_loss * 0.01):
            self.reference_loss = loss
            self.stale_levels = 0
        else:
            self.stale_levels += 1
        return self.stale_levels >= 3
