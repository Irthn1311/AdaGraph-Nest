"""Exact upper bounds for R0.7 fitted solids and separate finite-pool cuts."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import isqrt

from .bounds import EPS_MM, EXPANSION_MM, JUDGE_GAP_MM, judge_model_bounds
from .capacity import CapacityResult, CapacityScope, quota_capacity
from .problem import ContractError, Point, Problem, Pose
from .search_geometry import SearchGeometry
from .state import GeometryPolicy, snapshot
from .verifier import MODEL_ID

_CERTIFICATE_VERSION = "r07-certified-bounds-v1"
_ANGLE_CELL_LIMIT = 255


@dataclass(frozen=True, slots=True)
class AngleExclusion:
    """A vertex pair whose axis projection exceeds the wall span throughout a cell."""

    t_low: Fraction
    t_high: Fraction
    quarter_turn: bool
    axis: str
    first: Point
    second: Point
    projection_lower_mm: Fraction
    wall_span_mm: Fraction


@dataclass(frozen=True, slots=True)
class BoundCertificate:
    method: str
    upper: int
    assumptions: tuple[str, ...]
    piece_ids: tuple[str, ...] = ()
    parameters: tuple[tuple[str, str], ...] = ()
    angle_exclusions: tuple[AngleExclusion, ...] = ()


@dataclass(frozen=True, slots=True)
class CertifiedBounds:
    problem_digest: str
    certificates: tuple[BoundCertificate, ...]
    policy_id: str = MODEL_ID
    certificate_version: str = _CERTIFICATE_VERSION

    @property
    def upper(self) -> int:
        return min(certificate.upper for certificate in self.certificates)


def _rotation(t: Fraction) -> tuple[Fraction, Fraction]:
    # t = tan(theta/2) maps [0, 1] onto [0, pi/2] without trigonometry.
    return (1 - t * t) / (1 + t * t), 2 * t / (1 + t * t)


def _extreme_pair(
    points: tuple[Point, ...], a: Fraction, b: Fraction,
) -> tuple[Point, Point, Fraction]:
    projections = [(a * point[0] + b * point[1], point) for point in points]
    left, first = min(projections)
    right, second = max(projections)
    return first, second, right - left


def _polygon_exclusion(
    vertices: tuple[Point, ...], length: Fraction, width: Fraction,
) -> tuple[AngleExclusion, ...]:
    quarter_turns = ((False, length, width), (True, width, length))
    # A feasible axis-aligned orientation immediately defeats an exclusion.
    span_x = max(x for x, _ in vertices) - min(x for x, _ in vertices)
    span_y = max(y for _, y in vertices) - min(y for _, y in vertices)
    if any(span_x <= x and span_y <= y for _, x, y in quarter_turns):
        return ()

    cells = [(turn, x, y, Fraction(0), Fraction(1)) for turn, x, y in quarter_turns]
    excluded = []
    for _ in range(_ANGLE_CELL_LIMIT):
        if not cells:
            return tuple(excluded)
        turn, x, y, low, high = cells.pop()
        cosine, sine = _rotation((low + high) / 2)
        x_pair = _extreme_pair(vertices, cosine, -sine)
        y_pair = _extreme_pair(vertices, sine, cosine)
        if x_pair[2] <= x and y_pair[2] <= y:
            return ()
        for axis, span, (first, second, projection) in (
            ("x", x, x_pair), ("y", y, y_pair),
        ):
            # Rotation speed in t is <= 2. The pair's L1 length bounds its
            # Euclidean length, so over half the cell this is a safe decrease.
            delta = abs(second[0] - first[0]) + abs(second[1] - first[1])
            projection_lower = projection - (high - low) * delta
            if projection_lower > span:
                excluded.append(AngleExclusion(
                    low, high, turn, axis, first, second, projection_lower, span,
                ))
                break
        else:
            middle = (low + high) / 2
            cells.extend(((turn, x, y, low, middle), (turn, x, y, middle, high)))
    # An uncovered interval prevents a proof, including unresolved equality.
    return tuple(excluded) if not cells else ()


def _disk_projection(
    length: Fraction, width: Fraction, radius: int, quantity: int,
    piece_ids: tuple[str, ...],
) -> BoundCertificate | None:
    center_separation = 2 * radius + JUDGE_GAP_MM
    room_x, room_y = length - 2 * radius, width - 2 * radius
    if min(room_x, room_y) < 0:
        return BoundCertificate(
            "disk_containment", 0, ("A disk needs its diameter along each sheet axis.",),
            piece_ids, (("radius_mm", str(radius)),),
        )

    # Within a transverse band of width b < d, consecutive centers ordered
    # along the other axis differ by at least sqrt(d*d - b*b).
    best = None
    for axis, longitudinal, transverse in (("x", room_x, room_y), ("y", room_y, room_x)):
        for bands in range(1, 9):
            band_width = transverse / bands
            separation_sq = center_separation**2 - band_width**2
            if separation_sq <= 0:
                continue
            per_band = 1 + isqrt(longitudinal**2 // separation_sq)
            disk_capacity = bands * per_band
            if best is None or disk_capacity < best[0]:
                best = (disk_capacity, axis, bands, band_width, separation_sq, longitudinal)
    if best is None:
        return None
    capacity, axis, bands, band_width, separation_sq, longitudinal = best
    return BoundCertificate(
        "equal_disk_projection", capacity // quantity,
        (
            "Group all required disks of this radius and ignore all other pieces.",
            "Centers lie in the tolerance-expanded rectangle inset by their radius.",
            "Center distances are at least the diameter plus the R0.7 clearance.",
            "Assign band-boundary centers to one band. Each band's projection capacity is independent.",
        ),
        piece_ids,
        (
            ("radius_mm", str(radius)), ("disks_per_kit", str(quantity)),
            ("projection_axis", axis), ("bands", str(bands)), ("band_width_mm", str(band_width)),
            ("projected_separation_squared_mm2", str(separation_sq)),
            ("projection_span_mm", str(longitudinal)), ("disk_capacity", str(capacity)),
        ),
    )


def certified_bounds(problem: Problem) -> CertifiedBounds:
    """Bound every exact fitted layout accepted by the stock R0.7 verifier.

    Angles remain continuous and each piece may rotate independently. This
    applies to the local reference model with its wall and gap tolerances.
    """
    baseline = judge_model_bounds(problem)
    length, width = problem.L + 2 * EPS_MM, problem.W + 2 * EPS_MM
    certificates = [
        BoundCertificate("area", baseline.area, (
            "Fitted originals have disjoint interiors inside the wall-tolerance rectangle.",
            "Use a directed lower bound on kit area.",
        )),
        BoundCertificate("expanded_gap", baseline.expanded_gap, (
            "The input parser admits connected simple polygons and analytic disks.",
            "Expansions by strictly less than half the tolerated gap are disjoint.",
            "Use original area, convex hull perimeter and directed area enclosures.",
        ), parameters=(("expansion_mm", str(EXPANSION_MM)),)),
    ]
    disk_groups = {}
    for piece in problem.pieces:
        if piece.radius is not None:
            disk_groups.setdefault(piece.radius, []).append(piece)
        else:
            assert piece.vertices is not None
            exclusions = _polygon_exclusion(piece.vertices, length, width)
            if exclusions:
                certificates.append(BoundCertificate(
                    "polygon_containment", 0,
                    (
                        "Vertex projections bound the fitted original under every rigid rotation.",
                        "A half-turn preserves extents. One quarter uses transposed wall limits.",
                        "Both closed quarter-turn parameter domains are fully covered.",
                    ),
                    (piece.id,), angle_exclusions=exclusions,
                ))
    for radius, group in disk_groups.items():
        certificate = _disk_projection(
            length, width, radius, sum(piece.quantity for piece in group),
            tuple(piece.id for piece in group),
        )
        if certificate is not None:
            certificates.append(certificate)
    return CertifiedBounds(problem.problem_digest, tuple(certificates))


@dataclass(frozen=True, slots=True)
class FiniteCapacityCut:
    """A certificate under the named search policy, fixed poses and finite pool."""

    scope: CapacityScope
    result: CapacityResult

    @property
    def excluded_target(self) -> int | None:
        return self.scope.target_k if self.result.status == "CUT_UNSAT" else None


def finite_capacity_cut(
    problem: Problem, policy: GeometryPolicy, fixed: tuple[Pose, ...], pool: tuple[Pose, ...],
    cliques: tuple[tuple[int, ...], ...], *, target_k: int, augmentation_limit: int | None = None,
) -> FiniteCapacityCut:
    """Check geometric premises and run the fixed-pool quota relaxation.

    All fixed poses are retained. Candidates must be wall- and fixed-compatible.
    Each clique permits at most one admission. Saturation alone gives no
    feasible layout. An exhausted budget or unknown geometry gives no cut.
    """
    fixed, pool = tuple(fixed), tuple(pool)
    fixed_state = snapshot(problem, policy, fixed, target_k=target_k, action_id="finite-fixed")
    pool_state = snapshot(problem, policy, pool, target_k=target_k, action_id="finite-pool")
    if {pose.uid for pose in fixed}.intersection(pose.uid for pose in pool):
        raise ContractError("fixed and pool poses must have distinct UIDs")
    members = [index for clique in cliques for index in clique]
    if any(type(index) is not int for index in members) or sorted(members) != list(range(len(pool))):
        raise ContractError("cliques must partition the pool")

    geometry = SearchGeometry(problem, policy)
    fixed_shapes = tuple(geometry.transformed(pose) for pose in fixed)
    pool_shapes = tuple(geometry.transformed(pose) for pose in pool)
    if any(geometry.wall(shape) != "COMPATIBLE" for shape in fixed_shapes + pool_shapes):
        raise ContractError("wall compatibility is unproven")
    if any(geometry.relation(a, b) != "COMPATIBLE" for a, b in combinations(fixed_shapes, 2)):
        raise ContractError("fixed layout compatibility is unproven")
    if any(geometry.relation(a, b) != "COMPATIBLE" for a in fixed_shapes for b in pool_shapes):
        raise ContractError("pool compatibility with the fixed layout is unproven")

    edges = frozenset(
        (a, b)
        for clique in cliques
        for a, b in combinations(sorted(clique), 2)
        if geometry.relation(pool_shapes[a], pool_shapes[b]) == "CONFLICT"
    )
    scope = CapacityScope(
        problem.problem_digest, policy.digest, fixed_state.snapshot_digest,
        pool_state.snapshot_digest, "fixed-direct", target_k, fixed_state.deficits,
    )
    result = quota_capacity(
        scope, tuple(pose.type_index for pose in pool), cliques, edges,
        augmentation_limit=augmentation_limit,
    )
    return FiniteCapacityCut(scope, result)
