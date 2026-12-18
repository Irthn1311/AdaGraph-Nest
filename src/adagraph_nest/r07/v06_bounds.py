"""Replayable geometric upper bounds for the local R0.7 fitted-solid model.

For each fitted copy, a disk contained in the original is carried along by
the same rigid transform. The wall tolerance applies to that disk, and the
distance between any two such disks is at least the fitted-solid clearance.
An input disk serves as its own witness. In a simple polygon, an interior
point with distance at least r from every closed edge contains the whole
closed disk of radius r. Candidate centers only determine proof strength.

For a threshold r0, keep witnesses of radius >= r0. Their centers along the
transverse axis lie in an interval of length B - 2*r0, where B is the
tolerance-expanded transverse span. Partition this interval into m bands,
assigning shared endpoints once. Within one band, put b = (B - 2*r0)/m,
d = 2*r0 + gap and require b < d. In longitudinal order, consecutive centers
have distance along that axis >= sqrt((ri + rj + gap)^2 - b^2). Therefore:

* Every separation is >= sqrt(d^2 - b^2), so the count is at most
  1 + floor((A - 2*r0) / sqrt(d^2 - b^2)) per band of length A.
* Let h be a directed lower bound on sqrt(d^2 - b^2), and let e = d - h.
  Since sqrt(s^2 - b^2) - s is nondecreasing for s >= d, every separation
  is >= ri + rj + gap - e. The first/last centers are inset by their own
  radii. Summing the gaps and adding these two insets gives
  sum(2*ri + gap - e) <= A + gap - e per nonempty band. The inequality also
  holds with one disk (wall containment) or an empty band.

Sum over bands and divide by the threshold's per-kit count or weight.
All floors use exact rational arithmetic. Any completed projection is valid
over continuous rotations and positions, independently of the search pool.
"""

from dataclasses import dataclass
from fractions import Fraction
from itertools import groupby
from math import isqrt
from time import perf_counter_ns

from .bounds import EPS_MM, JUDGE_GAP_MM
from .problem import Point, Problem, PieceType
from .v05_bounds import BoundCertificate, certified_bounds as v05_certified_bounds
from .verifier import MODEL_ID

CERTIFICATE_VERSION = "r07-certified-bounds-v2"
_BAND_LIMIT = 8
_RADIUS_SCALE = 10**6
_PROJECTION_SCALE = 10**12


@dataclass(frozen=True, slots=True)
class DiskWitness:
    piece_id: str
    quantity: int
    center: Point
    radius_mm: Fraction
    kind: str


@dataclass(frozen=True, slots=True)
class PieceAudit:
    piece_id: str
    witness: DiskWitness | None
    elapsed_ns: int


@dataclass(frozen=True, slots=True)
class CertifiedBounds:
    problem_digest: str
    baseline_upper: int
    certificates: tuple[BoundCertificate, ...]
    piece_audit: tuple[PieceAudit, ...]
    elapsed_by_method_ns: tuple[tuple[str, int], ...]
    policy_id: str = MODEL_ID
    certificate_version: str = CERTIFICATE_VERSION

    @property
    def upper(self) -> int:
        return min(certificate.upper for certificate in self.certificates)


def _sqrt_lower(square: Fraction, scale: int) -> Fraction:
    return Fraction(isqrt(square.numerator * scale**2 // square.denominator), scale)


def _point_segment_sq(p: Point, a: Point, b: Point) -> Fraction:
    px, py = p[0] - a[0], p[1] - a[1]
    x, y = b[0] - a[0], b[1] - a[1]
    norm = x*x + y*y
    dot = px*x + py*y
    if dot <= 0:
        return px*px + py*py
    if dot >= norm:
        return (p[0] - b[0])**2 + (p[1] - b[1])**2
    return (x*py - y*px)**2 / norm


def _interior_clearance_sq(point: Point, edges: tuple[tuple[Point, Point], ...]) -> Fraction:
    # Half-open ray crossings handle horizontal edges and vertex ties.
    x, y = point
    inside = False
    for (ax, ay), (bx, by) in edges:
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            inside = not inside
    # A point on the boundary can pass the parity test, but its radius is zero.
    return min(_point_segment_sq(point, a, b) for a, b in edges) if inside else Fraction(0)


def _disk_witness(piece: PieceType) -> DiskWitness | None:
    if piece.radius is not None:
        return DiskWitness(piece.id, piece.quantity, (Fraction(0), Fraction(0)), Fraction(piece.radius), "disk")
    vertices = piece.vertices
    assert vertices is not None
    xs, ys = zip(*vertices)
    centers = dict.fromkeys((
        ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2),
        (sum(xs) / len(xs), sum(ys) / len(ys)),
    ))
    edges = tuple(zip(vertices, vertices[1:] + vertices[:1], strict=True))
    best_sq, best_center = max((_interior_clearance_sq(center, edges), center) for center in centers)
    radius = _sqrt_lower(best_sq, _RADIUS_SCALE)
    if radius <= 0:
        return None
    return DiskWitness(piece.id, piece.quantity, best_center, radius, "polygon_inball")


def _projection(
    method: str, witnesses: tuple[DiskWitness, ...], length: Fraction, width: Fraction,
) -> BoundCertificate | None:
    # Descending thresholds add an entire radius group at once. Use sufficient
    # statistics for the weights so the sweep is linear after sorting.
    ordered = sorted(witnesses, key=lambda witness: witness.radius_mm, reverse=True)
    quantity = 0
    radii = Fraction(0)
    kinds: set[str] = set()
    best_upper = None
    best_parameters = ()
    best_count = 0
    type_count = 0
    for radius, group in groupby(ordered, key=lambda witness: witness.radius_mm):
        for item in group:
            type_count += 1
            quantity += item.quantity
            radii += item.quantity * radius
            kinds.add(item.kind)
        if method == "inscribed_disk_projection" and "polygon_inball" not in kinds:
            continue
        if method == "mixed_disk_projection" and radii == quantity * radius:
            continue

        d = 2 * radius + JUDGE_GAP_MM
        for axis, A, B in (("x", length, width), ("y", width, length)):
            span = A - 2 * radius
            for bands in range(1, _BAND_LIMIT + 1):
                band_width = (B - 2 * radius) / bands
                step_sq = d*d - band_width*band_width
                if step_sq <= 0:
                    continue
                count_upper = bands * (1 + isqrt(span*span // step_sq)) // quantity
                h = _sqrt_lower(step_sq, _PROJECTION_SCALE)
                e = d - h
                kit_weight = 2 * radii + quantity * (JUDGE_GAP_MM - e)
                band_budget = A + JUDGE_GAP_MM - e
                # If quantization loses a positive step, use the exact squared count only.
                weighted_upper = bands * band_budget // kit_weight if kit_weight > 0 else count_upper
                upper = min(count_upper, weighted_upper)
                if best_upper is None or upper < best_upper:
                    best_upper = upper
                    best_count = type_count
                    best_parameters = tuple((key, str(value)) for key, value in (
                        ("projection_axis", axis), ("bands", bands), ("threshold_mm", radius),
                        ("band_width_mm", band_width), ("longitudinal_mm", A),
                        ("transverse_mm", B), ("separation_squared_mm2", step_sq),
                        ("separation_lower_mm", h), ("gap_loss_upper_mm", e),
                        ("disks_per_kit", quantity), ("radii_sum_per_kit_mm", radii),
                        ("kit_weight_mm", kit_weight), ("band_budget_mm", band_budget),
                        ("count_upper", count_upper), ("weighted_upper", weighted_upper),
                    ))
    if best_upper is None:
        return None
    return BoundCertificate(method, best_upper, (
        "Use only the listed disk witnesses and original per-kit quantities.",
        "Fitted solids lie inside the tolerance-expanded sheet and have the R0.7 gap.",
        "All centers in each transverse band satisfy count and radius-weighted projection constraints.",
    ), tuple(item.piece_id for item in ordered[:best_count]), best_parameters)


def certified_bounds(problem: Problem) -> CertifiedBounds:
    """Return V05 and S14 certificates, with wall-clock effort for the private audit."""
    start = perf_counter_ns()
    baseline = v05_certified_bounds(problem)
    timings = [("v05_certified", perf_counter_ns() - start)]
    length, width = problem.L + 2 * EPS_MM, problem.W + 2 * EPS_MM
    certificates = list(baseline.certificates)
    start = perf_counter_ns()
    piece_audit = []
    for piece in problem.pieces:
        begin_piece = perf_counter_ns()
        witness = _disk_witness(piece)
        piece_audit.append(PieceAudit(piece.id, witness, perf_counter_ns() - begin_piece))
    witnesses = tuple(audit.witness for audit in piece_audit if audit.witness is not None)
    timings.append(("disk_witness", perf_counter_ns() - start))
    start = perf_counter_ns()
    oversized = next((item for item in witnesses if item.kind == "polygon_inball"
                      and 2 * item.radius_mm > min(length, width)), None)
    if oversized is not None:
        certificates.append(BoundCertificate("inscribed_disk_containment", 0, (
            "The polygon contains a disk strictly larger than a tolerance-expanded sheet span.",
        ), (oversized.piece_id,), (("radius_mm", str(oversized.radius_mm)),)))
    timings.append(("inscribed_disk_containment", perf_counter_ns() - start))
    if baseline.upper > 0 and oversized is None:
        for method, group in (
            ("mixed_disk_projection", tuple(item for item in witnesses if item.kind == "disk")),
            ("inscribed_disk_projection", witnesses),
        ):
            start = perf_counter_ns()
            projection = _projection(method, group, length, width)
            timings.append((method, perf_counter_ns() - start))
            if projection is not None:
                certificates.append(projection)
    return CertifiedBounds(problem.problem_digest, baseline.upper, tuple(certificates),
                           tuple(piece_audit), tuple(timings))
