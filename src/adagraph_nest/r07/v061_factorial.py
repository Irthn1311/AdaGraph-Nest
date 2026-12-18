"""Separate PackingSolver rotation domains from feasible native dispatch choices."""

import argparse
from collections.abc import Iterable
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from time import monotonic

from .problem import Point, empty_output
from .v05_external import _event
from .v06_packing import PackingSolver, _instance, scan


ENGINE_FLAGS = {
    "auto": (),
    "tree": ("--use-tree-search", "true"),
    "direct": ("--use-local-search-direct-trigonometry", "true"),
    # On the pinned feasibility dispatcher maximal spaces alone leaves auto enabled.
    "tree-plus-maximal": ("--use-tree-search", "true", "--use-tree-search-maximal-spaces", "true"),
}
ROTATIONS = ("cardinal", "continuous", "geometry-discrete")
_CARDINAL = (0, 90, 180, 270)
_ANGLE_DIGITS = 6
_ANGLE_EPSILON = 10 ** -_ANGLE_DIGITS
_WALL_MARGIN_MM = 1e-4


def _angle_key(angle: float, period: int) -> float:
    return round(angle % period, _ANGLE_DIGITS) % period


def _new_angle(angle: float, existing: Iterable[float], period: int) -> bool:
    return all(abs(math.remainder(angle - other, period)) > _ANGLE_EPSILON for other in existing)


def _dominant_alignments(points: tuple[tuple[float, float], ...]) -> list[float]:
    edges = []
    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
        dx, dy = x2 - x1, y2 - y1
        alignment = _angle_key(-math.degrees(math.atan2(dy, dx)), 90)
        edges.append((-math.hypot(dx, dy), alignment))
    frames: list[float] = []
    for _, angle in sorted(edges):
        if _new_angle(angle, frames, 90):
            frames.append(angle)
        if len(frames) == 2:
            break
    return frames


def _projected_span(points: tuple[tuple[float, float], ...], angle: float) -> tuple[float, float]:
    radians = math.radians(angle)
    cosine, sine = math.cos(radians), math.sin(radians)
    xs, ys = zip(*((x * cosine - y * sine, x * sine + y * cosine) for x, y in points))
    return max(xs) - min(xs), max(ys) - min(ys)


def _wall_crossings(a: float, b: float, wall: float) -> tuple[float, ...]:
    """Angles in the first quadrant where a*cos(t) + b*sin(t) meets a wall."""
    radius = math.hypot(a, b)
    if radius <= wall:
        return ()
    phase = math.degrees(math.atan2(b, a))
    offset = math.degrees(math.acos(wall / radius))
    return tuple(angle for angle in (phase - offset, phase + offset) if 0 < angle < 90)


def _wall_relief(
    points: tuple[tuple[float, float], ...], frames: list[float],
    length: int, width: int, angles: list[float],
) -> None:
    # Box crossings locate narrow tilt windows without a dense angular sweep.
    # The whole outline is projected again at the rounded angle before accepting
    # a suggestion. The 0.0001 mm margin leaves room for projection roundoff.
    length -= _WALL_MARGIN_MM
    width -= _WALL_MARGIN_MM
    candidates = []
    for frame in frames:
        w, h = _projected_span(points, frame)
        breaks = sorted({0, 90, *_wall_crossings(w, h, length), *_wall_crossings(h, w, width)})
        for lo, hi in zip(breaks, breaks[1:]):
            tilt = (lo + hi) / 2
            for sign in (-1, 1):
                angle = _angle_key(frame + sign * tilt, 180)
                x_span, y_span = _projected_span(points, angle)
                clearance = min(length - x_span, width - y_span)
                if clearance >= 0:
                    candidates.append((-clearance, angle))
    count = 0
    for _, angle in sorted(candidates):
        if _new_angle(angle, angles, 180):
            angles.extend((angle, _angle_key(angle + 180, 360)))
            count += 1
            if count == 2:
                break


def _geometry_angles(vertices: tuple[Point, ...], length: int, width: int) -> tuple[float, ...]:
    """Propose up to 16 fixed six-decimal-degree angles, with no feasibility inference."""
    # Remove translation on exact input coordinates before using floats. Keep
    # the original polygon for export, certificate import and R0.7 verification.
    x0, y0 = vertices[0]
    points = tuple((float(x - x0), float(y - y0)) for x, y in vertices)
    frames = _dominant_alignments(points)
    angles: list[float] = list(_CARDINAL)
    for frame in frames:
        if _new_angle(frame, _CARDINAL, 90):
            angles.extend(_angle_key(frame + cardinal, 360) for cardinal in _CARDINAL)
    w, h = _projected_span(points, 0)
    if not ((w <= length and h <= width) or (h <= length and w <= width)):
        # Try the input axes too, even if neither dominant edge follows them.
        if _new_angle(0, frames, 90):
            frames.append(0)
        _wall_relief(points, frames, length, width, angles)
    return tuple(sorted(angles))


class FactorialSolver(PackingSolver):
    def __init__(self, *args, rotation, native_engine, **kwargs):
        flags = ENGINE_FLAGS[native_engine]
        if rotation not in ROTATIONS:
            raise ValueError("unknown rotation domain")
        self.rotation = rotation
        self.flags = flags
        super().__init__(*args, **kwargs)
        if rotation == "geometry-discrete":
            self._geometry_domains = tuple(
                None if piece.vertices is None else _geometry_angles(piece.vertices, self.problem.L, self.problem.W)
                for piece in self.problem.pieces
            )

    def _native_recipe(self, target_k, variant):
        domain = "orthogonal" if self.rotation == "cardinal" else "auto"
        raw = _instance(self.problem, target_k, domain)
        if self.rotation != "geometry-discrete":
            return raw, self.flags
        instance = json.loads(raw)
        for item, angles in zip(instance["item_types"], self._geometry_domains, strict=True):
            if angles is not None:
                item["allowed_rotations"] = [
                    {"start": angle, "end": angle, "mirror": False} for angle in angles
                ]
        return json.dumps(instance, allow_nan=False, separators=(",", ":")).encode("ascii"), self.flags


def main():
    started = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--backend-path", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--rotation", choices=ROTATIONS, required=True,
                        help="polygon angle domain; geometry-discrete proposes angles for search")
    parser.add_argument("--native-engine", choices=ENGINE_FLAGS, required=True)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--target-k", type=int)
    modes.add_argument("--anytime", action="store_true")
    parser.add_argument("--engine", choices=("packing-v061-factorial",))
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or args.seconds <= 0 or args.anytime != bool(args.engine):
        parser.error("a finite positive budget is required, and --engine is paired with --anytime")
    try:
        solver = FactorialSolver(args.input, backend_path=args.backend_path, work_dir=args.work_dir,
                                 rotation=args.rotation, native_engine=args.native_engine)
        deadline = started + args.seconds
        _event("factorial_recipe", requested_rotation=args.rotation, native_engine=args.native_engine,
               native_flags=list(solver.flags), at=monotonic())
        if args.anytime:
            # Keep allowance/retry schedule constant across fixed rotation domains.
            output, n = scan(solver, seed=args.seed, started=started, deadline=deadline, growth="bound",
                             first_kernel="auto")
        else:
            action = solver.run_action(target_k=args.target_k, seed=args.seed, deadline=deadline - 0.25)
            output = action.output if action.output is not None and action.cleanup_confirmed else empty_output()
            n = action.n if action.output is not None and action.cleanup_confirmed else 0
            _event("fixed_target_result", n=n, outcome=action.outcome, cleanup_confirmed=action.cleanup_confirmed,
                   verified_at=action.verified_at, at=monotonic())
            if not action.cleanup_confirmed:
                return 2
            if n:
                _event("verification", outcome="committed", b_before=0, b_after=n, at=action.verified_at,
                       elapsed_seconds=action.verified_at - started, header={"byte_sha256": sha256(output).hexdigest()})
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(output)
    sys.stdout.buffer.flush()
    _event("final", engine="packing-v061-factorial", n=n, byte_sha256=sha256(output).hexdigest(),
           engine_outcome="committed" if n else "no_proposal", at=monotonic())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
