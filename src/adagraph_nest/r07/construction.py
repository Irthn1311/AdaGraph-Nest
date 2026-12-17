"""Fixed-target vector construction. Results are working search candidates."""

from collections import Counter
from dataclasses import dataclass, replace
from itertools import chain, combinations_with_replacement, islice, product
import logging
import math
from random import Random
from time import monotonic

from .problem import ContractError, Pose, Problem
from .search_geometry import SearchGeometry
from .state import GeometryPolicy

_LOG = logging.getLogger(__name__)
_Point = tuple[float, float]
_Box = tuple[float, float, float, float]
_CARDINAL = (0.0, math.pi / 2, math.pi, 3 * math.pi / 2)
_PAD = 1e-7  # Also try slightly interior proposals at rounded contacts.


@dataclass(frozen=True, slots=True)
class _Outline:
    points: tuple[_Point, ...]
    radius: float
    bounds: _Box

    @property
    def edges(self):
        if not self.radius:
            return zip(self.points, self.points[1:] + self.points[:1])
        return iter(())


def _rotate(x: float, y: float, cosine: float, sine: float) -> _Point:
    return cosine * x - sine * y, sine * x + cosine * y


def _outline(points, radius: float) -> _Outline:
    points = tuple(points)
    xs, ys = zip(*points)
    return _Outline(points, radius, (min(xs) - radius, min(ys) - radius,
                                     max(xs) + radius, max(ys) + radius))


def _union(outlines: tuple[_Outline, ...]) -> _Box:
    left, bottom, right, top = zip(*(outline.bounds for outline in outlines))
    return min(left), min(bottom), max(right), max(top)


def _area(bounds: _Box) -> float:
    left, bottom, right, top = bounds
    return (right - left) * (top - bottom)


def _edge_angle(edge) -> float:
    (ax, ay), (bx, by) = edge
    return math.atan2(by - ay, bx - ax)


def _long_edges(outline: _Outline, limit: int = 8):
    return sorted(outline.edges, key=lambda edge: math.dist(*edge), reverse=True)[:limit]


def _vertices(outline: _Outline):
    step = max(1, (len(outline.points) + 11) // 12)
    return outline.points[::step]


def _edge_contacts(edge_shape: _Outline, point_shape: _Outline, gap: float):
    for (ax, ay), (bx, by) in _long_edges(edge_shape):
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        if not length:
            continue
        # CCW polygon: (dy, -dx) points out of the solid.
        nx, ny = dy / length, -dx / length
        for px, py in _vertices(point_shape):
            for fraction in (0.0, 0.5, 1.0):
                offset = gap + point_shape.radius
                yield (ax + fraction * dx + offset * nx - px,
                       ay + fraction * dy + offset * ny - py)


def _contacts(fixed: _Outline, moving: _Outline, gap: float):
    direct = _edge_contacts(fixed, moving, gap)
    reverse = ((-x, -y) for x, y in _edge_contacts(moving, fixed, gap))
    reach = fixed.radius + moving.radius + gap
    tips = ((fx - mx + reach * math.cos(theta), fy - my + reach * math.sin(theta))
            for (fx, fy), (mx, my) in product(_vertices(fixed), _vertices(moving))
            for theta in (*_CARDINAL, math.pi / 4, 3 * math.pi / 4,
                          5 * math.pi / 4, 7 * math.pi / 4))
    yield from _interleave((direct, reverse, tips))


def _interleave(streams):
    active = [iter(stream) for stream in streams]
    while active:
        remaining = []
        for stream in active:
            point = next(stream, None)
            if point is not None:
                yield point
                remaining.append(stream)
        active = remaining


@dataclass(frozen=True, slots=True)
class _Motif:
    members: tuple[Pose, ...]
    inventory: tuple[tuple[int, int], ...]
    envelope: _Box
    density: float


@dataclass(frozen=True, slots=True)
class _Placed:
    pose: Pose
    outline: _Outline
    shape: object


class _Construction:
    def __init__(self, problem: Problem, deadline: float, seed: int, name: str):
        self.problem = problem
        self.deadline = deadline
        self.name = name
        self.geometry = SearchGeometry(problem, GeometryPolicy("sheet", (0, 0, problem.L, problem.W)))
        self.random = Random(seed)
        self.diagnostics = Counter()
        self.locals = []
        self.areas = []
        for piece in problem.pieces:
            if piece.vertices is None:
                self.locals.append(_outline(((0.0, 0.0),), float(piece.radius)))
                self.areas.append(math.pi * piece.radius ** 2)
            else:
                ax, ay = piece.vertices[0]
                local = _outline(((float(x - ax), float(y - ay)) for x, y in piece.vertices), 0.0)
                self.locals.append(local)
                self.areas.append(abs(math.fsum(
                    a[0] * b[1] - a[1] * b[0] for a, b in local.edges
                )) / 2)
        self.edge_angles = [tuple(map(_edge_angle, _long_edges(local))) for local in self.locals]
        self.placed: list[_Placed] = []
        self.repeats: dict[_Motif, tuple[float, float, float]] = {}

    def outline(self, pose: Pose) -> _Outline:
        local = self.locals[pose.type_index]
        cosine, sine = math.cos(pose.theta_rad), math.sin(pose.theta_rad)
        return _outline(((pose.anchor_x_mm + x, pose.anchor_y_mm + y)
                         for x, y in (_rotate(*point, cosine, sine) for point in local.points)),
                        local.radius)

    def admit(self, poses: tuple[Pose, ...], fixed: list[_Placed]) -> tuple[_Placed, ...]:
        admitted: list[_Placed] = []
        for pose in poses:
            if monotonic() >= self.deadline:
                return ()
            shape = self.geometry.transformed(pose)
            verdict = self.geometry.wall(shape)
            if verdict != "COMPATIBLE":
                self.diagnostics["unknown_wall"] += verdict == "UNKNOWN"
                return ()
            for other in chain(admitted, fixed):
                if monotonic() >= self.deadline:
                    return ()
                verdict = self.geometry.relation(shape, other.shape)
                if verdict != "COMPATIBLE":
                    self.diagnostics["unknown_pair"] += verdict == "UNKNOWN"
                    return ()
            admitted.append(_Placed(pose, self.outline(pose), shape))
        return tuple(admitted) if monotonic() < self.deadline else ()

    def source(self, source, quotas: tuple[int, ...]) -> list[_Placed]:
        retained = []
        counts = Counter()
        seen = set()
        for pose in source:
            if monotonic() >= self.deadline:
                return []
            index = pose.type_index
            if (type(index) is not int or not 0 <= index < len(quotas)
                    or type(pose.uid) is not str or not pose.uid or pose.uid in seen
                    or type(pose.provenance) is not str):
                return []
            seen.add(pose.uid)
            if counts[index] < quotas[index]:
                retained.append(pose)
                counts[index] += 1
        try:
            return list(self.admit(tuple(retained), []))
        except ContractError:
            return []

    def angles(self, members: tuple[Pose, ...], neighbors: tuple[_Outline, ...]):
        if len(members) == 1 and self.locals[members[0].type_index].radius:
            yield 0.0
            return
        agenda = list(_CARDINAL)
        phase = self.random.random()
        directions = [*_CARDINAL]
        directions.extend(_edge_angle(edge) + math.pi
                          for neighbor in neighbors[:3] for edge in _long_edges(neighbor, 2))
        aligned = [
            [direction - edge - member.theta_rad for edge, direction in product(
                self.edge_angles[member.type_index][:4], directions
            )]
            for member in members
        ]
        agenda.extend(_interleave((
            (math.pi / 4 + j * math.pi / 2 for j in range(4)),
            (math.tau * ((phase + j * 0.61803398875) % 1.0) for j in range(12)),
            *aligned,
        )))
        # Deduplicate only the orientation agenda. Admission always uses the actual pose.
        seen = set()
        for angle in agenda:
            angle %= math.tau
            if angle == math.tau:
                angle = 0.0
            key = round(angle, 10)
            if key not in seen:
                seen.add(key)
                yield angle

    def discover(self, deficits: list[int]) -> tuple[_Motif, ...]:
        # Discovery and construction share the action budget.
        now = monotonic()
        cutoff = now + 0.2 * (self.deadline - now)
        types = [index for index, count in enumerate(deficits) if count]
        pairs = sorted(combinations_with_replacement(types, 2),
                       key=lambda pair: (-min(deficits[i] // pair.count(i) for i in pair),
                                         -sum(self.areas[i] for i in pair)))
        bank = []
        diagonal = math.hypot(self.problem.L, self.problem.W)
        for first, second in islice(pairs, 24):
            if monotonic() >= cutoff:
                break
            inventory = tuple(sorted(Counter((first, second)).items()))
            if any(deficits[index] < count for index, count in inventory):
                continue
            a = Pose("motif:0", first, 0.0, 0.0, 0.0, "d1-discovery")
            b = Pose("motif:1", second, 0.0, 0.0, 0.0, "d1-discovery")
            fixed = self.locals[first]
            fixed_shape = self.geometry.transformed(a)
            best = None
            for theta in islice(self.angles((b,), (fixed,)), 12):
                if monotonic() >= cutoff:
                    break
                moving = self.outline(replace(b, theta_rad=theta))
                for x, y in islice(_contacts(fixed, moving, 1.0 + _PAD), 14):
                    if monotonic() >= cutoff:
                        break
                    placed_b = replace(b, anchor_x_mm=x, anchor_y_mm=y, theta_rad=theta)
                    envelope = _union((fixed, self.outline(placed_b)))
                    if envelope[2] - envelope[0] > diagonal or envelope[3] - envelope[1] > diagonal:
                        continue
                    density = (self.areas[first] + self.areas[second]) / _area(envelope)
                    if best is not None and density <= best.density:
                        continue
                    verdict = self.geometry.relation(fixed_shape, self.geometry.transformed(placed_b))
                    if verdict == "COMPATIBLE":
                        best = _Motif((a, placed_b), inventory, envelope, density)
                    else:
                        self.diagnostics["motif_discovery_unknown"] += verdict == "UNKNOWN"
            if best is not None:
                bank.append(best)
        self.diagnostics["motifs_discovered"] += len(bank)
        return tuple(bank)

    def positions(self, outlines, neighbors, bounds: _Box, repeat):
        left, bottom, right, top = bounds
        low_x, low_y = -left, -bottom
        high_x, high_y = self.problem.L - right, self.problem.W - top
        if low_x > high_x or low_y > high_y:
            return
        lattice = ()
        if repeat is not None:
            x, y = repeat
            # Finite orthogonal lattice proposals. Every actual copy is checked.
            pitch_x, pitch_y = right - left + 1.0 + _PAD, top - bottom + 1.0 + _PAD
            lattice = tuple(
                (x, y) for x, y in ((x + pitch_x, y), (x, y + pitch_y),
                                   (x - pitch_x, y), (x, y - pitch_y))
                if low_x <= x <= high_x and low_y <= y <= high_y
            )
        alignments = []
        vector = []
        for neighbor in neighbors:
            al, ab, ar, at = neighbor.bounds
            for gap in (1.0, 1.0 + _PAD):
                alignments.extend((x, y) for x, y in (
                    (ar - left + gap, low_y), (al - left, at - bottom + gap),
                    (ar - left + gap, ab - bottom), (al - right - gap, ab - bottom),
                    (low_x, at - bottom + gap), (al - left, ab - top - gap),
                ))
            vector.extend(_interleave((_contacts(neighbor, moving, 1.0),
                                       _contacts(neighbor, moving, 1.0 + _PAD)))
                          for moving in outlines)
        fractions = (0.0, 1.0, 0.5, 0.25, 0.75)
        grid = ((low_x + x * (high_x - low_x), low_y + y * (high_y - low_y))
                for x, y in product(fractions, repeat=2))
        seen = set(lattice)
        for x, y in lattice:
            yield x, y, True
        seeds = [(low_x, low_y), (low_x + _PAD, low_y + _PAD)]
        for x, y in _interleave((seeds, _interleave(vector), alignments, grid)):
            # Wall intersections are heuristic translations and are checked again.
            point = (min(high_x, max(x, low_x)), min(high_y, max(y, low_y)))
            if point not in seen:
                seen.add(point)
                yield point[0], point[1], False

    def place(self, members: tuple[Pose, ...], motif: _Motif | None, attempt: int):
        # Keep bottom-left pockets, the advancing frontier and recent placements in view.
        near = {entry.pose.uid: entry.outline for entry in self.placed[:3] + self.placed[-5:]}
        neighbors = tuple(near.values())
        rightmost = max((entry.outline.bounds[2] for entry in self.placed), default=0.0)
        repeat = self.repeats.get(motif)
        agenda = islice(self.angles(members, neighbors), 20 + 8 * attempt)
        best = ()
        best_score = (math.inf, math.inf)
        best_transform = None
        successes = 0
        angles = chain((repeat[2],) if repeat is not None else (), agenda)
        for theta in angles:
            if monotonic() >= self.deadline:
                break
            cosine, sine = math.cos(theta), math.sin(theta)
            relative = []
            for member in members:
                x, y = _rotate(member.anchor_x_mm, member.anchor_y_mm, cosine, sine)
                angle = 0.0 if self.locals[member.type_index].radius else (member.theta_rad + theta) % math.tau
                relative.append(replace(member, anchor_x_mm=x, anchor_y_mm=y, theta_rad=angle))
            outlines = tuple(map(self.outline, relative))
            bounds = _union(outlines)
            lattice = repeat[:2] if repeat is not None and theta == repeat[2] else None
            for x, y, is_lattice in islice(
                self.positions(outlines, neighbors, bounds, lattice), 44 + 10 * attempt
            ):
                if monotonic() >= self.deadline:
                    break
                poses = tuple(replace(member, anchor_x_mm=x + member.anchor_x_mm,
                                      anchor_y_mm=y + member.anchor_y_mm) for member in relative)
                admitted = self.admit(poses, self.placed)
                if not admitted:
                    continue
                if is_lattice:
                    self.diagnostics["lattice_copies"] += 1
                    return admitted, (x, y, theta)
                left, bottom, right, top = _union(tuple(entry.outline for entry in admitted))
                growth = max(0.0, right - rightmost) / self.problem.L
                contact = sum(
                    0.99 <= max(al - right, left - ar, ab - top, bottom - at) <= 1.01
                    for al, ab, ar, at in (neighbor.bounds for neighbor in neighbors)
                )
                score = (growth + 0.12 * bottom / self.problem.W - 0.02 * contact,
                         left / self.problem.L)
                if attempt == 1:
                    score = (bottom / self.problem.W, right / self.problem.L)
                if score < best_score:
                    best, best_score, best_transform = admitted, score, (x, y, theta)
                successes += 1
                if successes >= 5:
                    return best, best_transform
        return best, best_transform

    def construct(self, quotas: tuple[int, ...], source) -> tuple[Pose, ...]:
        if source:
            now = monotonic()
            action_deadline = self.deadline
            random_state = self.random.getstate()
            # Charge source validation and placement to one warm attempt.
            self.deadline = now + (action_deadline - now) / 2
            try:
                retained = self.source(source, quotas)
                if retained and (result := self._construct(quotas, retained, attempts=1)):
                    return result
            finally:
                self.deadline = action_deadline
                self.random.setstate(random_state)
        return self._construct(quotas, [], attempts=3)

    def _construct(
        self, quotas: tuple[int, ...], retained: list[_Placed], *, attempts: int,
    ) -> tuple[Pose, ...]:
        bank = None
        for attempt in range(attempts):
            if monotonic() >= self.deadline:
                break
            self.placed = retained.copy() if attempt == 0 else []
            self.repeats.clear()
            used = {entry.pose.uid for entry in self.placed}
            counts = Counter(entry.pose.type_index for entry in self.placed)
            deficits = [quota - counts[index] for index, quota in enumerate(quotas)]
            serial = 0

            def try_members(members, motif=None):
                nonlocal serial
                named = []
                for member in members:
                    while f"{self.name}:{serial}" in used:
                        serial += 1
                    provenance = f"{self.name}-motif" if motif else f"{self.name}-contact"
                    named.append(replace(member, uid=f"{self.name}:{serial}", provenance=provenance))
                    serial += 1
                admitted, transform = self.place(tuple(named), motif, attempt)
                if not admitted:
                    return False
                for entry in admitted:
                    deficits[entry.pose.type_index] -= 1
                    used.add(entry.pose.uid)
                self.placed.extend(admitted)
                if motif is not None:
                    self.diagnostics["motifs_repeated"] += motif in self.repeats
                    self.diagnostics["motifs_placed"] += 1
                    self.repeats[motif] = transform
                return True

            if self.name == "d1" and any(deficits) and (bank is None or (attempt == 1 and not bank)):
                bank = self.discover(deficits)
            while any(deficits) and monotonic() < self.deadline:
                ranked = [
                    (min(deficits[i] // count for i, count in motif.inventory), motif)
                    for motif in bank or ()
                ]
                ranked.sort(key=lambda item: (item[0], item[1].density), reverse=True)
                rejected = False
                for _, motif in islice((entry for entry in ranked if entry[0]), 4):
                    if try_members(motif.members, motif):
                        break
                    rejected = True
                    self.diagnostics["motifs_rejected"] += 1
                else:
                    order = [index for index, count in enumerate(deficits) if count]
                    if attempt == 2:
                        self.random.shuffle(order)
                    else:
                        order.sort(key=lambda i: (deficits[i] / quotas[i], self.areas[i]), reverse=True)
                    for index in order:
                        if monotonic() >= self.deadline:
                            break
                        if try_members((Pose("", index, 0.0, 0.0, 0.0, ""),)):
                            if self.name == "d1":
                                self.diagnostics["singles_placed"] += 1
                                self.diagnostics["motif_fallback_singles"] += rejected
                            break
                    else:
                        break
            if not any(deficits) and monotonic() < self.deadline:
                return tuple(entry.pose for entry in self.placed)
        return ()


def _run(problem: Problem, target_k: int, deadline: float, seed: int,
         source: tuple[Pose, ...], name: str) -> tuple[Pose, ...]:
    if type(target_k) is not int or target_k <= 0 or not monotonic() < deadline:
        return ()
    if target_k * problem.a_kit_interval[0] > problem.L * problem.W:
        return ()
    diagonal_sq = problem.L ** 2 + problem.W ** 2
    for piece in problem.pieces:
        if monotonic() >= deadline:
            return ()
        if piece.vertices is None:
            if 2 * piece.radius > min(problem.L, problem.W):
                return ()
        else:
            ax, ay = piece.vertices[0]
            if any((x - ax) ** 2 + (y - ay) ** 2 > diagonal_sq for x, y in piece.vertices):
                return ()
    construction = _Construction(problem, deadline, seed, name)
    quotas = tuple(target_k * piece.quantity for piece in problem.pieces)
    result = construction.construct(quotas, source)
    _LOG.debug("%s construction target=%d complete=%s counters=%s",
               name, target_k, bool(result), dict(construction.diagnostics))
    return result


def run_d0(problem: Problem, *, target_k: int, deadline: float, seed: int,
           source: tuple[Pose, ...] = ()) -> tuple[Pose, ...]:
    """Build exact target quotas by vector contacts and continuous-angle sampling."""
    return _run(problem, target_k, deadline, seed, source, "d0")


def run_d1(problem: Problem, *, target_k: int, deadline: float, seed: int,
           source: tuple[Pose, ...] = ()) -> tuple[Pose, ...]:
    """Discover relative pair motifs, repeat finite copies and replenish by singles."""
    return _run(problem, target_k, deadline, seed, source, "d1")
