"""Canonical problem and the contest JSON wire format."""

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
import math
from typing import Iterable

CONTRACT_VERSION = "agn.r07.v1"
MAX_INPUT_BYTES = 1 << 20
MAX_OUTPUT_BYTES = 8 << 20
COORDINATE_SCALE = 1_000_000  # Units of 10^-6 mm in canonical decimal inputs.
PI_LOWER = Fraction("3.14159265358979323846264338327950288419716939937510")
PI_UPPER = PI_LOWER + Fraction(1, 10**50)
Point = tuple[Fraction, Fraction]
AreaInterval = tuple[Fraction, Fraction]


class ContractError(ValueError):
    """The input or output violates the reference wire contract."""


@dataclass(frozen=True, slots=True)
class PieceType:
    id: str
    quantity: int
    vertices: tuple[Point, ...] | None
    radius: int | None


@dataclass(frozen=True, slots=True)
class Problem:
    source_sha256: str
    problem_digest: str
    L: int
    W: int
    pieces: tuple[PieceType, ...]
    a_kit_interval: AreaInterval
    contract_version: str = CONTRACT_VERSION


@dataclass(frozen=True, slots=True)
class Pose:
    uid: str
    type_index: int
    anchor_x_mm: float
    anchor_y_mm: float
    theta_rad: float
    provenance: str


@dataclass(frozen=True, slots=True)
class Placement:
    set_id: int
    type_index: int
    vertices: tuple[Point, ...] | None
    center: Point | None


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("duplicate JSON key")
        result[key] = value
    return result


def _nonfinite(_: str) -> None:
    raise ContractError("non-finite JSON number")


def _read_object(raw: bytes, max_bytes: int) -> dict:
    if not isinstance(raw, bytes) or len(raw) > max_bytes:
        raise ContractError("byte payload exceeds contract limits")
    try:
        data = json.loads(
            raw.decode("utf-8"), parse_float=Decimal, parse_constant=_nonfinite,
            object_pairs_hook=_unique_object,
        )
    except ContractError:
        raise
    except (ValueError, ArithmeticError, RecursionError) as exc:
        raise ContractError("malformed UTF-8 JSON") from exc
    if type(data) is not dict:
        raise ContractError("expected a JSON object")
    return data


def _point(value: object) -> Point:
    if type(value) is not list or len(value) != 2:
        raise ContractError("expected a coordinate pair")
    coords = []
    for number in value:
        if type(number) not in (int, Decimal):
            raise ContractError("coordinates must be JSON numbers")
        # Limit resource demand from e.g. an exponent encoded in a few bytes.
        if isinstance(number, Decimal) and abs(number.as_tuple().exponent) > 4096:
            raise ContractError("coordinate exponent exceeds reference limit")
        coords.append(Fraction(number))
    return coords[0], coords[1]


def _cross(a: tuple, b: tuple, c: tuple):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _simple_twice_area(vertices: list[tuple[int, int]]) -> int:
    edges = list(zip(vertices, vertices[1:] + vertices[:1]))
    count = len(edges)
    area = 0
    boxes = []
    for i, (a, b) in enumerate(edges):
        if a == b:
            raise ContractError("consecutive vertices coincide")
        c = vertices[(i + 2) % count]
        if _cross(a, b, c) == 0 and (
            (a[0] - b[0]) * (c[0] - b[0]) + (a[1] - b[1]) * (c[1] - b[1]) > 0
        ):
            raise ContractError("adjacent polygon edges overlap")
        area += a[0] * b[1] - a[1] * b[0]
        boxes.append((min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])))
    if area <= 0:
        raise ContractError("polygon must have positive CCW area")
    for i, (left, right, bottom, top) in enumerate(boxes):
        a, b = edges[i]
        end = count - 1 if i == 0 else count
        for j in range(i + 2, end):
            x1, x2, y1, y2 = boxes[j]
            if right < x1 or x2 < left or top < y1 or y2 < bottom:
                continue
            c, d = edges[j]
            if _cross(a, b, c) * _cross(a, b, d) <= 0 and _cross(c, d, a) * _cross(c, d, b) <= 0:
                raise ContractError("non-adjacent polygon edges intersect")
    return area


def _encoded(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii")


def parse(raw: bytes, *, max_bytes: int = MAX_INPUT_BYTES) -> Problem:
    data = _read_object(raw, max_bytes)
    if set(data) != {"L", "W", "pieces"}:
        raise ContractError("expected L, W and pieces")
    length, width, records = data["L"], data["W"], data["pieces"]
    if type(length) is not int or type(width) is not int or (length, width) != (6000, 1500):
        raise ContractError("expected a 6000 x 1500 mm sheet")
    if type(records) is not list or not 1 <= len(records) <= 30:
        raise ContractError("expected 1 to 30 piece types")

    types = []
    identities = set()
    canonical_types = []
    polygon_area = Fraction()
    circle_area_factor = 0
    quantity_total = 0
    for record in records:
        if type(record) is not dict or set(record) not in (
            {"id", "quantity", "vertices"}, {"id", "quantity", "radius"}
        ):
            raise ContractError("expected exactly one shape per piece type")
        piece_id, quantity = record["id"], record["quantity"]
        if type(piece_id) is not str or not piece_id or piece_id in identities:
            raise ContractError("piece IDs must be unique nonempty strings")
        try:
            piece_id.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ContractError("invalid Unicode piece identifier") from exc
        identities.add(piece_id)
        if type(quantity) is not int or not 1 <= quantity <= 40:
            raise ContractError("invalid quantity")
        quantity_total += quantity
        if quantity_total > 40:
            raise ContractError("kit has more than 40 pieces")
        if "radius" in record:
            radius = record["radius"]
            if type(radius) is not int or radius < 1:
                raise ContractError("circle radius must be a positive integer")
            types.append(PieceType(piece_id, quantity, None, radius))
            canonical_types.append([piece_id, quantity, "disk", radius])
            circle_area_factor += quantity * radius**2
            continue
        points = record["vertices"]
        if type(points) is not list or not 3 <= len(points) <= 256:
            raise ContractError("expected 3 to 256 vertices")
        vertices = tuple(_point(point) for point in points)
        grid_points = []
        for x, y in vertices:
            grid_x, grid_y = x * COORDINATE_SCALE, y * COORDINATE_SCALE
            if grid_x.denominator != 1 or grid_y.denominator != 1:
                raise ContractError("input vertex has more than six decimal places")
            grid_points.append((grid_x.numerator, grid_y.numerator))
        polygon_area += Fraction(quantity * _simple_twice_area(grid_points), 2 * COORDINATE_SCALE**2)
        types.append(PieceType(piece_id, quantity, vertices, None))
        canonical_types.append([piece_id, quantity, "polygon", grid_points])

    canonical = _encoded([CONTRACT_VERSION, length, width, canonical_types])
    a_kit = polygon_area + circle_area_factor * PI_LOWER, polygon_area + circle_area_factor * PI_UPPER
    return Problem(sha256(raw).hexdigest(), sha256(canonical).hexdigest(), length, width, tuple(types), a_kit)


def waste_area_interval(problem: Problem, n: int) -> AreaInterval:
    if type(n) is not int or n < 0:
        raise ContractError("kit count must be a nonnegative integer")
    lower, upper = problem.a_kit_interval
    sheet_area = problem.L * problem.W
    return sheet_area - n * upper, sheet_area - n * lower


def parse_output(problem: Problem, raw: bytes, *, max_bytes: int = MAX_OUTPUT_BYTES) -> tuple[Placement, ...]:
    data = _read_object(raw, max_bytes)
    if set(data) != {"placements"} or type(data["placements"]) is not list:
        raise ContractError("expected only the placements list")
    index = {piece.id: i for i, piece in enumerate(problem.pieces)}
    needed = [p.quantity for p in problem.pieces]
    counts: dict[int, list[int]] = {}
    placements = []
    for record in data["placements"]:
        if type(record) is not dict or type(record.get("set_id")) is not int:
            raise ContractError("set_id must be an integer")
        piece_id = record.get("piece_id")
        if type(piece_id) is not str or piece_id not in index:
            raise ContractError("unknown piece_id")
        set_id = record["set_id"]
        type_index = index[piece_id]
        piece = problem.pieces[type_index]
        coords_key = "center" if piece.radius is not None else "vertices"
        if set(record) != {"set_id", "piece_id", coords_key}:
            raise ContractError("invalid fields for the submitted shape")
        if piece.vertices is None:
            placement = Placement(set_id, type_index, None, _point(record["center"]))
        else:
            vertices = record["vertices"]
            if type(vertices) is not list or len(vertices) != len(piece.vertices):
                raise ContractError("wrong number of submitted vertices")
            placement = Placement(set_id, type_index, tuple(_point(p) for p in vertices), None)
        if set_id not in counts:
            counts[set_id] = [0] * len(needed)
        counts[set_id][type_index] += 1
        if counts[set_id][type_index] > needed[type_index]:
            raise ContractError("kit exceeds quota")
        placements.append(placement)
    if any(count != needed for count in counts.values()):
        raise ContractError("incomplete kit")
    return tuple(placements)


def empty_output() -> bytes:
    return b'{"placements":[]}'


def serialize(problem: Problem, poses: Iterable[Pose]) -> bytes:
    """Serialize complete kit counts. The caller must verify the exact returned bytes."""
    placed: list[list[Pose]] = [[] for _ in problem.pieces]
    seen: set[str] = set()
    for pose in poses:
        if type(pose.type_index) is not int or not 0 <= pose.type_index < len(placed):
            raise ContractError("invalid type index")
        if not pose.uid or pose.uid in seen:
            raise ContractError("duplicate or empty pose uid")
        seen.add(pose.uid)
        if not all(math.isfinite(value) for value in (pose.anchor_x_mm, pose.anchor_y_mm, pose.theta_rad)):
            raise ContractError("non-finite pose")
        if not 0 <= pose.theta_rad < math.tau:
            raise ContractError("angle must be in [0, 2pi)")
        placed[pose.type_index].append(pose)
    kit_count = len(placed[0]) // problem.pieces[0].quantity
    records = []
    for piece, group in zip(problem.pieces, placed):
        if len(group) != kit_count * piece.quantity:
            raise ContractError("layout must contain exact complete kit counts")
        for i, pose in enumerate(group):
            record = {"set_id": 1 + i // piece.quantity, "piece_id": piece.id}
            if piece.vertices is None:
                if pose.theta_rad != 0:
                    raise ContractError("circle angle must be zero")
                record["center"] = [pose.anchor_x_mm, pose.anchor_y_mm]
            else:
                ax, ay = piece.vertices[0]
                cosine, sine = math.cos(pose.theta_rad), math.sin(pose.theta_rad)
                vertices = []
                for vx, vy in piece.vertices:
                    dx, dy = float(vx - ax), float(vy - ay)
                    vertices.append([
                        pose.anchor_x_mm + cosine * dx - sine * dy,
                        pose.anchor_y_mm + sine * dx + cosine * dy,
                    ])
                record["vertices"] = vertices
            records.append(record)
    try:
        return _encoded({"placements": records})
    except (ValueError, OverflowError) as exc:
        raise ContractError("coordinates cannot be encoded") from exc
