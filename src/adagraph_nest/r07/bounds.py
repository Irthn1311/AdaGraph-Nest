"""Conservative integer kit bounds scoped to the local fitted-solid model."""

from dataclasses import dataclass
from fractions import Fraction
from math import isqrt

from .problem import PI_LOWER, PI_UPPER, Point, Problem

EPS_MM = Fraction(1, 10**6)
JUDGE_GAP_MM = 1 - EPS_MM
# The parallel solids must be disjoint even as closed sets.
EXPANSION_MM = (JUDGE_GAP_MM - EPS_MM) / 2


@dataclass(frozen=True, slots=True)
class KitBounds:
    problem_digest: str
    area: int
    expanded_gap: int
    disk_fit: int | None
    policy_id: str = "r07-fitted-solid-epsilon-v1"

    @property
    def upper(self) -> int:
        if self.disk_fit is not None:
            return min(self.area, self.expanded_gap, self.disk_fit)
        return min(self.area, self.expanded_gap)


def _hull(vertices: tuple[Point, ...]) -> list[Point]:
    points = sorted(set(vertices))

    def chain(sequence):
        result = []
        for c in sequence:
            while len(result) >= 2:
                a, b = result[-2:]
                cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
                if cross > 0:
                    break
                result.pop()
            result.append(c)
        return result

    return chain(points)[:-1] + chain(reversed(points))[:-1]


def _length_lower(a: Point, b: Point) -> Fraction:
    square = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
    scale = 10**12
    return Fraction(isqrt(square.numerator * scale**2 // square.denominator), scale)


def judge_model_bounds(problem: Problem) -> KitBounds:
    """Use exact arithmetic with directed bounds on pi and hull edge lengths."""
    length, width = problem.L + 2 * EPS_MM, problem.W + 2 * EPS_MM
    area_kit_lower, _ = problem.a_kit_interval
    area_upper = length * width // area_kit_lower
    perimeter_kit_lower = Fraction()
    disk_fit = None
    for piece in problem.pieces:
        if piece.vertices is None:
            assert piece.radius is not None
            perimeter = 2 * piece.radius * PI_LOWER
            if 2 * piece.radius > min(length, width):
                disk_fit = 0
        else:
            hull = _hull(piece.vertices)
            perimeter = sum(_length_lower(a, b) for a, b in zip(hull, hull[1:] + hull[:1]))
        perimeter_kit_lower += piece.quantity * perimeter
    r = EXPANSION_MM
    total_pieces = sum(piece.quantity for piece in problem.pieces)
    outer_area_upper = length * width + 2 * r * (length + width) + PI_UPPER * r**2
    expanded_kit_lower = area_kit_lower + r * perimeter_kit_lower + total_pieces * PI_LOWER * r**2
    return KitBounds(problem.problem_digest, area_upper, outer_area_upper // expanded_kit_lower, disk_fit)
