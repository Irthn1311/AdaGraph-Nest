"""Independent verifier for the exact R0.7 local judge model."""

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from math import isqrt
from time import perf_counter_ns
from typing import Iterator, Literal

from .problem import ContractError, Placement, Point, Problem, parse_output, waste_area_interval

MODEL_ID = "r07-fitted-solid-epsilon-v1"
VERIFIER_VERSION = "agn.r07.verifier.v2"
DEFAULT_MAX_BYTES = 8 * 1024 * 1024

_EPS = Fraction(1, 1_000_000)
_GAP = 1 - _EPS
_ROOT_SCALE = 1 << 96
_EDGE_BOX_SCALE = 1024
_Box = tuple[Fraction, Fraction, Fraction, Fraction]
_Failure = Literal["INVALID", "UNKNOWN"]


@dataclass(frozen=True, slots=True)
class VerifyResult:
    verdict: Literal["VALID", "INVALID", "UNKNOWN"]
    n: int | None
    byte_sha256: str
    problem_digest: str
    model_id: str
    verifier_version: str
    wa_interval: tuple[Fraction, Fraction] | None
    diagnostic: str


@dataclass(slots=True)
class VerificationProfile:
    """Opt-in counters additive across calls, including early verdicts.

    Timings are in nanoseconds. Narrowphase time is included in sweep_and_gap_ns.
    Keep a separate profile for each concurrent caller.
    """

    hash_and_parse_ns: int = 0
    fit_and_wall_ns: int = 0
    sweep_and_gap_ns: int = 0
    narrowphase_ns: int = 0
    score_ns: int = 0
    placements_decoded: int = 0
    source_frames: int = 0
    polygon_fits: int = 0
    fit_vertices: int = 0
    wall_checks: int = 0
    gap_checks: int = 0


@dataclass(frozen=True, slots=True)
class _Solid:
    # One point and a positive radius for a disk, polygon vertices otherwise.
    points: tuple[Point, ...]
    radius: int
    error: Fraction
    box: _Box

    @classmethod
    def from_points(cls, points: tuple[Point, ...], radius: int, error: Fraction) -> "_Solid":
        xs, ys = zip(*points)
        box = min(xs) - radius, min(ys) - radius, max(xs) + radius, max(ys) + radius
        return cls(points, radius, error, box)


class _GeometryFailure(Exception):
    def __init__(self, verdict: _Failure, diagnostic: str):
        super().__init__(diagnostic)
        self.verdict = verdict


def _distance_sq(a: Point, b: Point) -> Fraction:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def _mean(points: tuple[Point, ...]) -> Point:
    xs, ys = zip(*points)
    return sum(xs) / len(points), sum(ys) / len(points)


def _sqrt_bounds(value: Fraction) -> tuple[Fraction, Fraction]:
    numerator, denominator = value.as_integer_ratio()
    p, q = isqrt(numerator), isqrt(denominator)
    if p * p == numerator and q * q == denominator:
        root = Fraction(p, q)
        return root, root
    # floor(sqrt(x)) == isqrt(floor(x)) for positive x.
    lower = isqrt(numerator * _ROOT_SCALE**2 // denominator)
    return Fraction(lower, _ROOT_SCALE), Fraction(lower + 1, _ROOT_SCALE)


def _centered_source(source: tuple[Point, ...]) -> tuple[Point, ...]:
    px, py = _mean(source)
    return tuple((x - px, y - py) for x, y in source)


def _fit_polygon(offsets: tuple[Point, ...], submitted: tuple[Point, ...]) -> _Solid:
    qx, qy = _mean(submitted)
    u = v = Fraction(0)
    # Each source offset column sums to exactly zero. The terms involving
    # (qx, qy) cancel in both covariances, so use the raw target coordinates.
    for (x, y), (sx, sy) in zip(offsets, submitted):
        u += x * sx + y * sy
        v += x * sy - y * sx
    scale = max(abs(u), abs(v))
    if not scale:
        raise _GeometryFailure("UNKNOWN", "rigid fit has no unique rotation")

    # The ordered least-squares rotation has cos/sin proportional to (u, v).
    # Scale first so the norm is in [1, sqrt(2)], even for tiny covariance.
    u, v = u / scale, v / scale
    low, high = _sqrt_bounds(u * u + v * v)
    cosine, sine = u / low, v / low
    rotated = tuple((cosine * x - sine * y, sine * x + cosine * y) for x, y in offsets)
    fitted = tuple((qx + x, qy + y) for x, y in rotated)

    # True rotated offsets equal these offsets times low / norm. The resulting
    # L1 displacement bound on vertices holds throughout the polygon as well
    # by convexity, giving a Euclidean Hausdorff bound for the two solids.
    shrink = (high - low) / high
    error = shrink * max(abs(x) + abs(y) for x, y in rotated)
    residual_sq = max(_distance_sq(a, b) for a, b in zip(fitted, submitted))
    if residual_sq > (_EPS + error) ** 2:
        raise _GeometryFailure("INVALID", "rigid fit residual exceeds epsilon")
    if error > _EPS or residual_sq > (_EPS - error) ** 2:
        raise _GeometryFailure("UNKNOWN", "rigid fit residual enclosure straddles epsilon")
    return _Solid.from_points(fitted, 0, error)


def _edges(points: tuple[Point, ...]) -> tuple[tuple[Point, Point], ...]:
    return tuple(zip(points, points[1:] + points[:1]))


def _orientation(a: Point, b: Point, p: Point) -> Fraction:
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def _contains(point: Point, edges: tuple[tuple[Point, Point], ...]) -> bool:
    x, y = point
    inside = False
    for a, b in edges:
        if y < min(a[1], b[1]) or y > max(a[1], b[1]):
            continue
        side = _orientation(a, b, point)
        if side == 0 and min(a[0], b[0]) <= x <= max(a[0], b[0]):
            return True
        # Count rightward ray crossings on a half-open y interval.
        if (a[1] > y) != (b[1] > y) and (side > 0) == (b[1] > a[1]):
            inside = not inside
    return inside


def _segments_intersect(a: Point, b: Point, c: Point, d: Point) -> bool:
    for axis in (0, 1):
        if max(a[axis], b[axis]) < min(c[axis], d[axis]):
            return False
        if max(c[axis], d[axis]) < min(a[axis], b[axis]):
            return False
    return (
        _orientation(a, b, c) * _orientation(a, b, d) <= 0
        and _orientation(c, d, a) * _orientation(c, d, b) <= 0
    )


def _point_segment_distance_sq(p: Point, a: Point, b: Point) -> Fraction:
    dx, dy = b[0] - a[0], b[1] - a[1]
    x, y = p[0] - a[0], p[1] - a[1]
    projection = x * dx + y * dy
    if projection <= 0:
        return x * x + y * y
    length_sq = dx * dx + dy * dy
    if projection >= length_sq:
        return _distance_sq(p, b)
    return (dx * y - dy * x) ** 2 / length_sq


def _point_polygon_distance_sq(point: Point, polygon: tuple[Point, ...]) -> Fraction:
    edges = _edges(polygon)
    if _contains(point, edges):
        return Fraction(0)
    return min(_point_segment_distance_sq(point, a, b) for a, b in edges)


def _edge_boxes(edges: tuple[tuple[Point, Point], ...], pad: Fraction):
    for a, b in edges:
        yield (
            a, b, min(a[0], b[0]) - pad, min(a[1], b[1]) - pad,
            max(a[0], b[0]) + pad, max(a[1], b[1]) + pad,
        )


def _outward_edge_boxes(edges: tuple[tuple[Point, Point], ...]):
    # Enclose exact rational coordinates in integer boxes. Rounding outwards
    # may admit additional segment pairs to the exact distance check.
    def interval(point: Point):
        return tuple(divmod(value.numerator * _EDGE_BOX_SCALE, value.denominator) for value in point)

    corners = [interval(a) for a, _ in edges]
    for ((a, b), ((ax, ar), (ay, at)), ((bx, br), (by, bt))) in zip(
        edges, corners, corners[1:] + corners[:1],
    ):
        yield (
            a, b, min(ax, bx), min(ay, by),
            max(ax + bool(ar), bx + bool(br)), max(ay + bool(at), by + bool(bt)),
        )


def _polygon_gap_failure(first: _Solid, second: _Solid, error: Fraction) -> _Failure | None:
    edges1, edges2 = _edges(first.points), _edges(second.points)
    lower, upper = _GAP - error, _GAP + error
    lower_sq, upper_sq = max(Fraction(0), lower) ** 2, upper**2
    if _contains(first.points[0], edges2) or _contains(second.points[0], edges1):
        return "INVALID" if lower > 0 else "UNKNOWN"

    unknown = False
    pad = -((-upper.numerator * _EDGE_BOX_SCALE) // upper.denominator)
    bounds2 = sorted(_outward_edge_boxes(edges2), key=lambda entry: entry[2])
    for a, b, left, bottom, right, top in _outward_edge_boxes(edges1):
        left, bottom, right, top = left - pad, bottom - pad, right + pad, top + pad
        for c, d, x1, y1, x2, y2 in bounds2:
            # A full gap along a single axis suffices, including equality.
            if x1 >= right:
                break
            if x2 <= left or y1 >= top or y2 <= bottom:
                continue
            if _segments_intersect(a, b, c, d):
                return "INVALID" if lower > 0 else "UNKNOWN"
            # On disjoint segments at least one closest point can be an endpoint.
            distance_sq = min(
                _point_segment_distance_sq(a, c, d), _point_segment_distance_sq(b, c, d),
                _point_segment_distance_sq(c, a, b), _point_segment_distance_sq(d, a, b),
            )
            if distance_sq < lower_sq:
                return "INVALID"
            if distance_sq < upper_sq:
                unknown = True
    return "UNKNOWN" if unknown else None


def _gap_failure(first: _Solid, second: _Solid) -> _Failure | None:
    error = first.error + second.error
    if first.radius and second.radius:
        distance_sq = _distance_sq(first.points[0], second.points[0])
    elif first.radius:
        distance_sq = _point_polygon_distance_sq(first.points[0], second.points)
    elif second.radius:
        distance_sq = _point_polygon_distance_sq(second.points[0], first.points)
    else:
        return _polygon_gap_failure(first, second, error)

    # Subtract the analytic disk radii in the distance comparison. Distance
    # between compact sets is Lipschitz in the sum of their Hausdorff errors.
    threshold = _GAP + first.radius + second.radius
    if distance_sq >= (threshold + error) ** 2:
        return None
    if threshold > error and distance_sq < (threshold - error) ** 2:
        return "INVALID"
    return "UNKNOWN"


def _nearby_pairs(solids: list[_Solid]) -> Iterator[tuple[int, int]]:
    boxes = []
    for index, solid in enumerate(solids):
        left, bottom, right, top = solid.box
        error = solid.error
        boxes.append((left - error, bottom - error, right + error, top + error, index))
    boxes.sort()
    for i, (_, bottom, right, top, first) in enumerate(boxes):
        for j in range(i + 1, len(boxes)):
            left, other_bottom, _, other_top, second = boxes[j]
            if left - right >= _GAP:
                break
            if max(bottom - other_top, other_bottom - top) < _GAP:
                yield first, second


def _fit_and_check_walls(
    problem: Problem, placements: tuple[Placement, ...], profile: VerificationProfile | None,
) -> list[_Solid]:
    source_frames: dict[int, tuple[Point, ...]] = {}
    solids: list[_Solid] = []
    for index, placement in enumerate(placements):
        piece = problem.pieces[placement.type_index]
        if piece.vertices is not None:
            assert placement.vertices is not None
            offsets = source_frames.get(placement.type_index)
            if offsets is None:
                offsets = source_frames[placement.type_index] = _centered_source(piece.vertices)
                if profile is not None:
                    profile.source_frames += 1
            if profile is not None:
                profile.polygon_fits += 1
                profile.fit_vertices += len(offsets)
            try:
                solid = _fit_polygon(offsets, placement.vertices)
            except _GeometryFailure as exc:
                raise _GeometryFailure(exc.verdict, f"placement {index}: {exc}") from exc
        else:
            assert placement.center is not None and piece.radius is not None
            solid = _Solid.from_points((placement.center,), piece.radius, Fraction(0))

        if profile is not None:
            profile.wall_checks += 1
        left, bottom, right, top = solid.box
        clearance = min(left, bottom, problem.L - right, problem.W - top) + _EPS
        if clearance < -solid.error:
            raise _GeometryFailure("INVALID", f"placement {index}: outside sheet wall tolerance")
        if clearance < solid.error:
            raise _GeometryFailure("UNKNOWN", f"placement {index}: wall enclosure straddles tolerance")
        solids.append(solid)
    return solids


def _check_gaps(solids: list[_Solid], profile: VerificationProfile | None) -> None:
    for first, second in _nearby_pairs(solids):
        if profile is not None:
            started = perf_counter_ns()
        verdict = _gap_failure(solids[first], solids[second])
        if profile is not None:
            profile.narrowphase_ns += perf_counter_ns() - started
            profile.gap_checks += 1
        if verdict == "INVALID":
            raise _GeometryFailure(verdict, f"placements {first}, {second}: solid gap below tolerance")
        if verdict == "UNKNOWN":
            raise _GeometryFailure(verdict, f"placements {first}, {second}: gap enclosure straddles tolerance")


def verify_bytes(
    problem: Problem, raw: bytes, *, max_bytes: int = DEFAULT_MAX_BYTES,
    profile: VerificationProfile | None = None,
) -> VerifyResult:
    """Check exact output bytes for a canonical problem under the local model."""
    if profile is not None:
        started = perf_counter_ns()
    byte_digest = sha256(raw).hexdigest()

    def failure(verdict: _Failure, diagnostic: str) -> VerifyResult:
        return VerifyResult(verdict, None, byte_digest, problem.problem_digest,
                            MODEL_ID, VERIFIER_VERSION, None, diagnostic)

    try:
        placements = parse_output(problem, raw, max_bytes=max_bytes)
    except ContractError as exc:
        return failure("INVALID", f"output contract: {exc}")
    finally:
        if profile is not None:
            now = perf_counter_ns()
            profile.hash_and_parse_ns += now - started
            started = now

    if profile is not None:
        profile.placements_decoded += len(placements)
    try:
        solids = _fit_and_check_walls(problem, placements, profile)
    except _GeometryFailure as exc:
        return failure(exc.verdict, str(exc))
    finally:
        if profile is not None:
            now = perf_counter_ns()
            profile.fit_and_wall_ns += now - started
            started = now

    try:
        _check_gaps(solids, profile)
    except _GeometryFailure as exc:
        return failure(exc.verdict, str(exc))
    finally:
        if profile is not None:
            now = perf_counter_ns()
            profile.sweep_and_gap_ns += now - started
            started = now

    n = len({placement.set_id for placement in placements})
    wa = waste_area_interval(problem, n)
    if profile is not None:
        profile.score_ns += perf_counter_ns() - started
    return VerifyResult("VALID", n, byte_digest, problem.problem_digest, MODEL_ID, VERIFIER_VERSION, wa, "")
