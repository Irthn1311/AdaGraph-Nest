"""Exact-byte lineage and pose reconstruction for the v0.6.3 repair worker."""

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from math import atan2, tau

from .finite import _check_time
from .problem import ContractError, Placement, Pose, Problem, parse_output
from .search_geometry import SearchGeometry, TransformedShape
from .verifier import _GeometryFailure, _Solid, _centered_source, _fit_polygon


@dataclass(frozen=True, slots=True)
class VerifiedWire:
    """Wire bytes previously admitted by the caller for this exact problem."""

    raw: bytes
    sha256: str
    problem_digest: str
    placements: tuple[Placement, ...]
    n: int


@dataclass(frozen=True, slots=True)
class PoseFit:
    fitted: _Solid
    wire_to_fit_upper_mm: Fraction
    fit_to_pose_upper_mm: Fraction


@dataclass(frozen=True, slots=True)
class MutableSeed:
    """Search poses that may be copied and moved within a worker action."""

    wire: VerifiedWire
    poses: tuple[Pose, ...]
    shapes: tuple[TransformedShape, ...]
    fits: tuple[PoseFit, ...]


def read_verified_wire(problem: Problem, raw: bytes) -> VerifiedWire:
    """Bind the admitted bytes and parse quotas without rerunning admission."""
    placements = parse_output(problem, raw)
    return VerifiedWire(raw, sha256(raw).hexdigest(), problem.problem_digest, placements,
                        len({placement.set_id for placement in placements}))


def _vertex_error(first, second) -> Fraction:
    # L1 gives a cheap Euclidean upper bound. Same-index mapping extends
    # through the fitted rigid map, including over the interior of a polygon.
    return max(abs(x - sx) + abs(y - sy) for (x, y), (sx, sy) in zip(first, second))


def reconstruct_seed(problem: Problem, wire: VerifiedWire, geometry: SearchGeometry,
                     *, deadline: float) -> MutableSeed:
    """Recover the all-vertex no-reflection fit in the first-vertex pose frame."""
    if wire.problem_digest != problem.problem_digest:
        raise ContractError("wire names another problem")
    frames = {}
    poses = []
    shapes = []
    fits = []
    for i, placement in enumerate(wire.placements):
        _check_time(deadline)
        index = placement.type_index
        piece = problem.pieces[index]
        if placement.center is not None:
            submitted = (placement.center,)
            fitted = _Solid.from_points(submitted, piece.radius, Fraction(0))
            angle = 0.0
        else:
            submitted = placement.vertices
            if index not in frames:
                a, b = piece.vertices[0]
                offsets = tuple((x - a, y - b) for x, y in piece.vertices)
                j = max(range(1, len(offsets)), key=lambda k: sum(v * v for v in offsets[k]))
                frames[index] = _centered_source(piece.vertices), j, offsets[j]
            offsets, j, (x, y) = frames[index]
            try:
                fitted = _fit_polygon(offsets, submitted)
            except _GeometryFailure as exc:
                raise ContractError(f"fit_{exc.verdict.lower()}: placement {i}: {exc}") from exc
            dx = fitted.points[j][0] - fitted.points[0][0]
            dy = fitted.points[j][1] - fitted.points[0][1]
            # The fitted proxy uses a uniform scale, which cancels in atan2.
            dot, cross = x * dx + y * dy, x * dy - y * dx
            scale = max(abs(dot), abs(cross))
            angle = atan2(float(cross / scale), float(dot / scale)) % tau
            if angle == tau:
                angle = 0.0
        ax, ay = fitted.points[0]
        pose = Pose(f"wire:{i}", index, float(ax), float(ay), angle, "v063-wire-fit")
        shape = geometry.transformed(pose)
        poses.append(pose)
        shapes.append(shape)
        fits.append(PoseFit(
            fitted,
            _vertex_error(submitted, fitted.points) + fitted.error,
            _vertex_error(fitted.points, shape.points) + fitted.error + shape.error_mm,
        ))
    _check_time(deadline)
    return MutableSeed(wire, tuple(poses), tuple(shapes), tuple(fits))
