"""Exact common-denominator rigid fit and polygon wall checks for hybrid-fit."""

from dataclasses import dataclass
from fractions import Fraction
from math import gcd, isqrt, lcm
from time import perf_counter_ns

from . import verifier as reference
from .problem import Placement, Point, Problem

_EPS_NUM, _EPS_DEN = reference._EPS.as_integer_ratio()
_ROOT_SCALE = reference._ROOT_SCALE
_ROOT_SCALE_SQ = _ROOT_SCALE**2
# The wire permits much larger decimals. Limit this path's intermediates;
# an out-of-range placement is still fitted by the exact reference routine.
_GRID_LIMIT = 10**18
_NUMERATOR_BITS = 128
_ZERO = Fraction(0)


@dataclass(slots=True)
class FitWallProfile:
    integer_fit_attempts: int = 0
    irrational_norms: int = 0
    rational_fallbacks: int = 0
    source_grid_ns: int = 0
    submitted_grid_ns: int = 0
    covariance_ns: int = 0
    rotation_ns: int = 0
    transform_ns: int = 0
    residual_ns: int = 0
    polygon_wall_ns: int = 0
    disk_wall_ns: int = 0
    solid_materialization_ns: int = 0
    fallback_fit_ns: int = 0


@dataclass(frozen=True, slots=True)
class _Frame:
    offsets: tuple[tuple[int, int], ...]
    denominator: int


@dataclass(frozen=True, slots=True)
class _GridFit:
    points: tuple[tuple[int, int], ...]
    denominator: int
    error_numerator: int
    error_divisor: int


def _common_grid(points: tuple[Point, ...]):
    denominator = 1
    for x, y in points:
        if x.numerator.bit_length() > _NUMERATOR_BITS or y.numerator.bit_length() > _NUMERATOR_BITS:
            return None
        if x.denominator > _GRID_LIMIT or y.denominator > _GRID_LIMIT:
            return None
        denominator = lcm(denominator, x.denominator, y.denominator)
        if denominator > _GRID_LIMIT:
            return None
    grid = tuple((x.numerator * (denominator // x.denominator),
                  y.numerator * (denominator // y.denominator)) for x, y in points)
    return grid, denominator


def _source_frame(source: tuple[Point, ...]) -> _Frame | None:
    scaled = _common_grid(source)
    if scaled is None:
        return None
    points, denominator = scaled
    count = len(points)
    sum_x, sum_y = map(sum, zip(*points))
    return _Frame(tuple((count * x - sum_x, count * y - sum_y) for x, y in points), count * denominator)


def _fit_on_grid(frame: _Frame, submitted, stats: FitWallProfile | None) -> _GridFit:
    if stats is not None:
        stats.integer_fit_attempts += 1
        started = perf_counter_ns()
    points, denominator = submitted
    u = v = 0
    for (x, y), (sx, sy) in zip(frame.offsets, points):
        u += x * sx + y * sy
        v += x * sy - y * sx
    common_factor = gcd(u, v)
    if stats is not None:
        now = perf_counter_ns()
        stats.covariance_ns += now - started
        started = now
    if not common_factor:
        raise reference._GeometryFailure("UNKNOWN", "rigid fit has no unique rotation")
    u, v = u // common_factor, v // common_factor

    norm_sq = u * u + v * v
    rotation_den = isqrt(norm_sq)
    error_divisor = 1
    if rotation_den * rotation_den != norm_sq:
        # Reference takes the low endpoint of the same 96-bit enclosure after
        # normalizing by max(|u|, |v|). Its shrink is exactly 1 / (low_tick + 1).
        scale = max(abs(u), abs(v))
        low_tick = isqrt(norm_sq * _ROOT_SCALE_SQ // (scale * scale))
        u, v = u * _ROOT_SCALE, v * _ROOT_SCALE
        rotation_den = scale * low_tick
        error_divisor = low_tick + 1
        if stats is not None:
            stats.irrational_norms += 1
    if stats is not None:
        now = perf_counter_ns()
        stats.rotation_ns += now - started
        started = now

    # Use one denominator for the rotated offsets, target centroid, fitted
    # and submitted coordinates. All comparisons below are integer.
    count = len(points)
    target_den = count * denominator
    rotated_den = frame.denominator * rotation_den
    fitted_den = lcm(target_den, rotated_den)
    target_multiple = fitted_den // target_den
    rotated_multiple = fitted_den // rotated_den
    sum_x, sum_y = map(sum, zip(*points))
    cx, cy = sum_x * target_multiple, sum_y * target_multiple
    u, v = u * rotated_multiple, v * rotated_multiple
    rotated = tuple((u * x - v * y, v * x + u * y) for x, y in frame.offsets)
    fitted = tuple((cx + x, cy + y) for x, y in rotated)
    error = max(abs(x) + abs(y) for x, y in rotated) if error_divisor != 1 else 0
    if stats is not None:
        now = perf_counter_ns()
        stats.transform_ns += now - started
        started = now

    target_step = count * target_multiple
    residual_sq = max((x - sx * target_step)**2 + (y - sy * target_step)**2
                      for (x, y), (sx, sy) in zip(fitted, points))
    residual_sq *= (_EPS_DEN * error_divisor)**2
    eps = _EPS_NUM * fitted_den * error_divisor
    scaled_error = error * _EPS_DEN
    if stats is not None:
        stats.residual_ns += perf_counter_ns() - started
    if residual_sq > (eps + scaled_error)**2:
        raise reference._GeometryFailure("INVALID", "rigid fit residual exceeds epsilon")
    if scaled_error > eps or residual_sq > (eps - scaled_error)**2:
        raise reference._GeometryFailure("UNKNOWN", "rigid fit residual enclosure straddles epsilon")
    return _GridFit(fitted, fitted_den, error, error_divisor)


def _wall_verdict(clearance, error):
    if clearance < -error:
        raise reference._GeometryFailure("INVALID", "outside sheet wall tolerance")
    if clearance < error:
        raise reference._GeometryFailure("UNKNOWN", "wall enclosure straddles tolerance")


def _integer_walls(problem: Problem, fitted: _GridFit):
    xs, ys = zip(*fitted.points)
    left, bottom, right, top = min(xs), min(ys), max(xs), max(ys)
    den = fitted.denominator
    margin = min(left, bottom, problem.L * den - right, problem.W * den - top)
    clearance = (margin * _EPS_DEN + _EPS_NUM * den) * fitted.error_divisor
    _wall_verdict(clearance, fitted.error_numerator * _EPS_DEN)
    return left, bottom, right, top


def fit_and_check_walls(
    problem: Problem, placements: tuple[Placement, ...], geometry: reference.VerificationProfile | None,
    *, stats: FitWallProfile | None = None,
) -> list[reference._Solid]:
    frames: dict[int, _Frame | None] = {}
    exact_offsets: dict[int, tuple[Point, ...]] = {}
    solids: list[reference._Solid] = []
    for index, placement in enumerate(placements):
        type_index = placement.type_index
        piece = problem.pieces[type_index]
        try:
            if piece.vertices is None:
                assert placement.center is not None and piece.radius is not None
                if stats is not None:
                    started = perf_counter_ns()
                solid = reference._Solid.from_points((placement.center,), piece.radius, _ZERO)
                _rational_walls(problem, solid, geometry)
                if stats is not None:
                    stats.disk_wall_ns += perf_counter_ns() - started
                solids.append(solid)
                continue

            assert placement.vertices is not None
            if type_index not in frames:
                if stats is not None:
                    started = perf_counter_ns()
                frames[type_index] = _source_frame(piece.vertices)
                if stats is not None:
                    stats.source_grid_ns += perf_counter_ns() - started
                if geometry is not None:
                    geometry.source_frames += 1
            if geometry is not None:
                geometry.polygon_fits += 1
                geometry.fit_vertices += len(piece.vertices)
            frame = frames[type_index]
            if stats is not None:
                started = perf_counter_ns()
            submitted = _common_grid(placement.vertices) if frame is not None else None
            if stats is not None:
                stats.submitted_grid_ns += perf_counter_ns() - started
            if submitted is None:
                if stats is not None:
                    stats.rational_fallbacks += 1
                    started = perf_counter_ns()
                if type_index not in exact_offsets:
                    exact_offsets[type_index] = reference._centered_source(piece.vertices)
                solid = reference._fit_polygon(exact_offsets[type_index], placement.vertices)
                if stats is not None:
                    now = perf_counter_ns()
                    stats.fallback_fit_ns += now - started
                    started = now
                _rational_walls(problem, solid, geometry)
            else:
                fitted = _fit_on_grid(frame, submitted, stats)
                if stats is not None:
                    started = perf_counter_ns()
                if geometry is not None:
                    geometry.wall_checks += 1
                box = _integer_walls(problem, fitted)
                if stats is not None:
                    now = perf_counter_ns()
                    stats.polygon_wall_ns += now - started
                    started = now
                den = fitted.denominator
                solid = reference._Solid(
                    tuple((Fraction(x, den), Fraction(y, den)) for x, y in fitted.points), 0,
                    Fraction(fitted.error_numerator, den * fitted.error_divisor),
                    tuple(Fraction(value, den) for value in box),
                )
            if stats is not None:
                if submitted is None:
                    stats.polygon_wall_ns += perf_counter_ns() - started
                else:
                    stats.solid_materialization_ns += perf_counter_ns() - started
            solids.append(solid)
        except reference._GeometryFailure as exc:
            raise reference._GeometryFailure(exc.verdict, f"placement {index}: {exc}") from exc
    return solids


def _rational_walls(problem: Problem, solid: reference._Solid, geometry: reference.VerificationProfile | None):
    if geometry is not None:
        geometry.wall_checks += 1
    left, bottom, right, top = solid.box
    _wall_verdict(min(left, bottom, problem.L - right, problem.W - top) + reference._EPS, solid.error)
