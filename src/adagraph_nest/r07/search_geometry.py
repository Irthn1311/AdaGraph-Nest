"""Conservative search predicates for canonical poses and strict policies."""

from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from math import isfinite, tau
from typing import Literal

from .problem import PI_LOWER, PI_UPPER, ContractError, Point, Pose, Problem
from .state import GeometryPolicy

# Share rational primitives only. The output verifier fits serialized vertices
# independently and applies its own policy.
from .verifier import (
    _contains,
    _distance_sq,
    _edge_boxes,
    _edges,
    _point_polygon_distance_sq,
    _point_segment_distance_sq,
    _segments_intersect,
    _sqrt_bounds,
)

Relation = Literal["COMPATIBLE", "CONFLICT", "UNKNOWN"]
Box = tuple[Fraction, Fraction, Fraction, Fraction]
_Measure = int | float | Fraction
_ZERO = Fraction(0)
_TRIG_SCALE = 1 << 112
_TRIG_ERROR = Fraction(38, _TRIG_SCALE)


@dataclass(frozen=True, slots=True)
class TransformedShape:
    """A rational proxy for the rigid solid, with a certified outward bbox.

    ``points`` are ordered polygon vertices or a single disk center. They
    represent the rigid solid within ``error_mm`` in Hausdorff distance.
    """

    points: tuple[Point, ...]
    radius: int
    bbox: Box
    error_mm: Fraction
    _extrema_witness: Box
    _anchor_radius_mm: Fraction


def _binary64(number: int | float) -> Fraction:
    if type(number) is int:
        try:
            value = float(number)
        except OverflowError as exc:
            raise ContractError("pose coordinate exceeds binary64") from exc
        if value != number:
            raise ContractError("pose coordinate must be exactly representable in binary64")
    elif type(number) is float:
        value = number
    else:
        raise ContractError("pose coordinates must be binary64 numbers")
    if not isfinite(value):
        raise ContractError("pose coordinates must be finite")
    return Fraction(value)


def _angle(number: int | float) -> Fraction:
    angle = _binary64(number)
    if not 0 <= number < tau:
        raise ContractError("pose angle is outside the canonical range")
    return angle


def _nonnegative(number: _Measure) -> Fraction:
    if type(number) is Fraction or type(number) is int:
        value = Fraction(number)
    else:
        value = _binary64(number)
    if value < 0:
        raise ContractError("cell extents and displacements must be nonnegative")
    return value


def angular_distance_upper(first_rad: float, second_rad: float) -> Fraction:
    """Upper bound on the shortest angular distance between canonical angles."""
    delta = abs(_angle(first_rad) - _angle(second_rad))
    return min(delta, 2 * PI_UPPER - delta)


@lru_cache(maxsize=256)
def _rotation(theta: Fraction) -> tuple[Fraction, Fraction, Fraction]:
    if theta == 0:
        return Fraction(1), _ZERO, _ZERO

    # Reduce by the nearest multiple of pi/2 using its certified lower bound.
    # With theta in [0, tau), the quadrant is 0..4 and the reduced argument
    # has magnitude below 1, including after dyadic rounding.
    half_pi = PI_LOWER / 2
    quadrant = round(theta / half_pi)
    x = round((theta - quadrant * half_pi) * _TRIG_SCALE)
    neg_x_sq = -x * x
    scale_sq = _TRIG_SCALE * _TRIG_SCALE
    cosine = cos_term = _TRIG_SCALE
    sine = sin_term = x
    for k in range(1, 19):
        cos_term = cos_term * neg_x_sq // (scale_sq * (2 * k - 1) * (2 * k))
        sin_term = sin_term * neg_x_sq // (scale_sq * (2 * k) * (2 * k + 1))
        cosine += cos_term
        sine += sin_term
    c, s = Fraction(cosine, _TRIG_SCALE), Fraction(sine, _TRIG_SCALE)
    c, s = ((c, s), (-s, c), (-c, -s), (s, -c))[quadrant % 4]

    # Each term recurrence multiplies inherited error by at most 1/2 and
    # floors by less than 1/scale. The 18 updates therefore add less
    # than 36/scale to the sum error. The Taylor remainder <= 1/37!, pi
    # reduction error <= 2*(PI_UPPER - PI_LOWER), and rounding x to the
    # dyadic grid by <= 1/(2*scale) together fit in the remaining 2/scale.
    return c, s, _TRIG_ERROR


def _polygon_pair(first: TransformedShape, second: TransformedShape,
                  lower: Fraction, upper: Fraction) -> Relation:
    edges1, edges2 = _edges(first.points), _edges(second.points)
    if _contains(first.points[0], edges2) or _contains(second.points[0], edges1):
        return "CONFLICT" if lower > 0 else "UNKNOWN"

    lower_sq, upper_sq = max(_ZERO, lower) ** 2, upper ** 2
    unknown = False
    boxes2 = sorted(_edge_boxes(edges2, _ZERO), key=lambda edge: edge[2])
    for a, b, left, bottom, right, top in _edge_boxes(edges1, upper):
        for c, d, x1, y1, x2, y2 in boxes2:
            if x1 >= right:
                break
            if x2 <= left or y1 >= top or y2 <= bottom:
                continue
            if _segments_intersect(a, b, c, d):
                return "CONFLICT" if lower > 0 else "UNKNOWN"
            # Disjoint segments achieve their minimum at an endpoint of one
            # segment, including when there are parallel closest interiors.
            distance_sq = min(
                _point_segment_distance_sq(a, c, d), _point_segment_distance_sq(b, c, d),
                _point_segment_distance_sq(c, a, b), _point_segment_distance_sq(d, a, b),
            )
            if distance_sq < lower_sq:
                return "CONFLICT"
            if distance_sq < upper_sq:
                unknown = True
    return "UNKNOWN" if unknown else "COMPATIBLE"


class SearchGeometry:
    """Check transformed bodies against a single exact-rational search policy."""

    def __init__(self, problem: Problem, policy: GeometryPolicy) -> None:
        self._problem = problem
        self._gap = Fraction(policy.gap_mm)
        left, bottom, right, top = policy.bounds_mm
        wall = policy.wall_mm
        self._walls = left + wall, bottom + wall, right - wall, top - wall
        offsets = []
        radii = []
        for piece in problem.pieces:
            if piece.vertices is None:
                offsets.append(())
                radii.append(_ZERO)  # Rotation has no effect on a disk.
                continue
            ax, ay = piece.vertices[0]
            local = tuple((x - ax, y - ay) for x, y in piece.vertices)
            offsets.append(local)
            radii.append(_sqrt_bounds(max(x * x + y * y for x, y in local))[1])
        self._offsets = tuple(offsets)
        self._anchor_radii = tuple(radii)

    def transformed(self, pose: Pose) -> TransformedShape:
        index = pose.type_index
        if type(index) is not int or not 0 <= index < len(self._offsets):
            raise ContractError("invalid pose type")
        ax, ay = _binary64(pose.anchor_x_mm), _binary64(pose.anchor_y_mm)
        theta = _angle(pose.theta_rad)
        radius = self._problem.pieces[index].radius
        if radius is not None:
            if theta != 0:
                raise ContractError("disk has no rotation")
            box = ax - radius, ay - radius, ax + radius, ay + radius
            return TransformedShape(((ax, ay),), radius, box, _ZERO, box, _ZERO)

        local = self._offsets[index]
        if theta == 0:
            points = tuple((ax + x, ay + y) for x, y in local)
            xs, ys = zip(*points)
            box = min(xs), min(ys), max(xs), max(ys)
            return TransformedShape(points, 0, box, _ZERO, box, self._anchor_radii[index])

        c, s, coefficient_error = _rotation(theta)
        points = tuple((ax + c * x - s * y, ay + s * x + c * y) for x, y in local)
        errors = tuple(coefficient_error * (abs(x) + abs(y)) for x, y in local)
        x_intervals = tuple((x - e, x + e) for (x, _), e in zip(points, errors))
        y_intervals = tuple((y - e, y + e) for (_, y), e in zip(points, errors))
        xlo, xhi = zip(*x_intervals)
        ylo, yhi = zip(*y_intervals)
        box = min(xlo), min(ylo), max(xhi), max(yhi)
        witness = min(xhi), min(yhi), max(xlo), max(ylo)

        # The rational map is an invertible rotation and uniform scale. It
        # maps the entire original solid onto the proxy, including concave
        # boundaries. For any point, a convex combination of vertices bounds
        # its displacement by the largest vertex L1 error.
        return TransformedShape(points, 0, box, 2 * max(errors), witness,
                                self._anchor_radii[index])

    def cell_displacement(self, shape: TransformedShape, *, half_width_mm: _Measure,
                          half_height_mm: _Measure, angle_radius_rad: _Measure) -> Fraction:
        """Bound displacement from a center pose for the entire pose cell.

        The angular radius bounds shortest angular distance from the center to
        every angle in the cell, including cells that cross zero radians.
        """
        hx, hy = _nonnegative(half_width_mm), _nonnegative(half_height_mm)
        h = _nonnegative(angle_radius_rad)
        translation = _sqrt_bounds(hx * hx + hy * hy)[1]
        if shape._anchor_radius_mm == 0 or h == 0:
            return translation
        if h >= PI_LOWER:
            sine_upper = Fraction(1)
        else:
            _, sine, error = _rotation(h / 2)
            sine_upper = min(Fraction(1), sine + error)
        return translation + 2 * shape._anchor_radius_mm * sine_upper

    def _clearance(self, box: Box) -> Fraction:
        left, bottom, right, top = self._walls
        x1, y1, x2, y2 = box
        return min(x1 - left, y1 - bottom, right - x2, top - y2)

    def wall(self, shape: TransformedShape, *, displacement_mm: _Measure = 0) -> Relation:
        """Certify wall clearance for a pose or every pose in a bounded cell."""
        movement = _nonnegative(displacement_mm) if displacement_mm else _ZERO
        if self._clearance(shape.bbox) >= movement:
            return "COMPATIBLE"
        if self._clearance(shape._extrema_witness) < -movement:
            return "CONFLICT"
        return "UNKNOWN"

    def relation(self, first: TransformedShape, second: TransformedShape, *,
                 first_displacement_mm: _Measure = 0,
                 second_displacement_mm: _Measure = 0) -> Relation:
        """Certify the minimum pair gap, optionally across two pose cells."""
        motion = _ZERO
        if first_displacement_mm or second_displacement_mm:
            motion = _nonnegative(first_displacement_mm) + _nonnegative(second_displacement_mm)
        gap = self._gap

        # Enclosing boxes give a distance lower bound. Their intersection
        # supplies no upper bound, so ambiguous cases enter the narrow phase.
        a, b = first.bbox, second.bbox
        dx = max(_ZERO, b[0] - a[2], a[0] - b[2])
        dy = max(_ZERO, b[1] - a[3], a[1] - b[3])
        broad_gap = gap + motion
        if dx >= broad_gap or dy >= broad_gap or dx * dx + dy * dy >= broad_gap * broad_gap:
            return "COMPATIBLE"

        error = first.error_mm + second.error_mm + motion
        if first.radius and second.radius:
            distance_sq = _distance_sq(first.points[0], second.points[0])
        elif first.radius:
            distance_sq = _point_polygon_distance_sq(first.points[0], second.points)
        elif second.radius:
            distance_sq = _point_polygon_distance_sq(second.points[0], first.points)
        else:
            return _polygon_pair(first, second, gap - error, gap + error)

        # Compare the center distance (or center-to-solid distance) with the
        # gap plus original disk radii. The underlying distance shifts by at
        # most the total proxy error and cell displacement.
        threshold = gap + first.radius + second.radius
        if distance_sq >= (threshold + error) ** 2:
            return "COMPATIBLE"
        if threshold > error and distance_sq < (threshold - error) ** 2:
            return "CONFLICT"
        return "UNKNOWN"
