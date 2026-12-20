"""Geometry-derived placement anchors for the V064 next-kit worker."""

from collections import Counter, deque
from dataclasses import dataclass, replace
from math import pi, tau

from .finite import _check_time
from .problem import Pose, Problem
from .search_geometry import SearchGeometry, TransformedShape
from .v063_geometry import GAP, translated_shape

_CARDINAL = (0.0, pi / 2, pi, 3 * pi / 2)
_WALL_PAD = 0.00002
_GAP_PAD = float(GAP) + _WALL_PAD


@dataclass(frozen=True, slots=True)
class Orientation:
    origin: Pose
    shape: TransformedShape
    box: tuple[float, float, float, float]

    @property
    def size(self) -> tuple[float, float]:
        left, bottom, right, top = self.box
        return right - left, top - bottom

    def place(self, x: float, y: float, uid: str) -> tuple[Pose, TransformedShape]:
        # The generator works with lower-left box positions. SearchGeometry
        # and the serializer use the polygon's first vertex or disk center.
        pose = replace(self.origin, uid=uid, anchor_x_mm=x - self.box[0], anchor_y_mm=y - self.box[1])
        return pose, translated_shape(self.shape, self.origin, pose)


def orientations(problem: Problem, geometry: SearchGeometry, poses: tuple[Pose, ...], deadline: float):
    """Use up to two incumbent orientations per type followed by cardinals."""
    counts = [Counter() for _ in problem.pieces]
    representatives = {}
    for pose in poses:
        _check_time(deadline)
        key = round(pose.theta_rad, 8)
        counts[pose.type_index][key] += 1
        representatives.setdefault((pose.type_index, key), pose.theta_rad)

    result = []
    for kind, piece in enumerate(problem.pieces):
        angles = []
        incumbent = (representatives[kind, key] for key, _ in counts[kind].most_common(2))
        proposed = (*incumbent, *_CARDINAL) if piece.vertices is not None else (0.0,)
        for angle in proposed:
            _check_time(deadline)
            if all(abs((angle - other + pi) % tau - pi) >= 1e-8 for other in angles):
                angles.append(angle)

        options = []
        for angle in angles:
            _check_time(deadline)
            origin = Pose("origin", kind, 0.0, 0.0, angle, "v064-frontier")
            shape = geometry.transformed(origin)
            left, bottom, right, top = shape.bbox
            if right - left <= problem.L and top - bottom <= problem.W:
                options.append(Orientation(origin, shape, tuple(map(float, shape.bbox))))
        result.append(tuple(options))
    return tuple(result)


def _sample(ordered, limit):
    if len(ordered) <= limit:
        return ordered
    last = len(ordered) - 1
    return [ordered[i * last // (limit - 1)] for i in range(limit)]


def _gap_anchors(orientation, boxes, length, width, from_right, from_top, deadline):
    """Sample horizontal free intervals across the full sheet, including interior holes."""
    w, h = orientation.size
    xpad = min(_WALL_PAD, max(0.0, (length - w) / 2))
    ypad = min(_WALL_PAD, max(0.0, (width - h) / 2))
    low, high = ypad, max(ypad, width - h - ypad)
    boundary = (high, low) if from_top else (low, high)
    levels = set()
    for _, bottom, _, top in boxes:
        _check_time(deadline)
        for y in (bottom - h - _GAP_PAD, top + _GAP_PAD):
            if low < y < high:
                levels.add(y)
    sampled = _sample(sorted(levels, reverse=from_top), 9)

    for y in dict.fromkeys((*boundary, (low + high) / 2, *sampled)):
        _check_time(deadline)
        cursor = xpad
        gaps = []
        for left, bottom, right, top in boxes:  # ordered by left edge
            _check_time(deadline)
            if y + h <= bottom - _GAP_PAD or y >= top + _GAP_PAD:
                continue
            if left - _GAP_PAD - cursor >= w:
                gaps.append((cursor, left - _GAP_PAD - w))
            cursor = max(cursor, right + _GAP_PAD)
            if cursor + w > length - xpad:
                break
        if cursor + w <= length - xpad:
            gaps.append((cursor, length - xpad - w))
        for left, right in reversed(gaps) if from_right else gaps:
            # The preferred edge uses the available interval without splitting
            # it. A centered placement is unnecessary for this gap probe.
            yield (right if from_right else left), y


def _contact_anchors(orientation, boxes, length, width, from_right, from_top, deadline):
    """Probe contacts and box interiors, where concavity or one blocker can matter."""
    w, h = orientation.size
    x_limit, y_limit = max(0.0, length - w), max(0.0, width - h)
    xpad = min(_WALL_PAD, x_limit / 2)
    ypad = min(_WALL_PAD, y_limit / 2)
    x_high, y_high = x_limit - xpad, y_limit - ypad
    xs = (x_high, xpad) if from_right else (xpad, x_high)
    ys = (y_high, ypad) if from_top else (ypad, y_high)
    for y in ys:
        for x in (*xs, x_limit / 2):
            yield x, y
    for left, bottom, right, top in _sample(boxes[::-1] if from_right else boxes, 12):
        _check_time(deadline)
        y = top - h if from_top else bottom
        near, far = (right + _GAP_PAD, left - w - _GAP_PAD) if from_right else (
            left - w - _GAP_PAD, right + _GAP_PAD,
        )
        # The last three anchors can overlap the obstacle's enclosing box.
        # Only an exact geometry check can tell whether the bodies interfere.
        for x, y in ((near, y), (far, y), (left, top + _GAP_PAD), (right - w, bottom - h - _GAP_PAD),
                     (left, bottom), (right - w, top - h), ((left + right - w) / 2, (bottom + top - h) / 2)):
            yield min(x_high, max(xpad, x)), min(y_high, max(ypad, y))
    # Keep a few unguarded anchors for degenerate exact-width contacts.
    for y in ys:
        for x in xs:
            yield (0.0 if x == xpad else x_limit), (0.0 if y == ypad else y_limit)


def frontier(options, boxes, problem, *, from_right, from_top, deadline, contacts=False):
    """Interleave orientations so an expensive direction cannot consume all probes."""
    anchors = _contact_anchors if contacts else _gap_anchors
    streams = deque((option, anchors(option, boxes, problem.L, problem.W, from_right, from_top, deadline))
                    for option in options)
    seen = set()
    while streams:
        _check_time(deadline)
        option, stream = streams.popleft()
        point = next(stream, None)
        if point is None:
            continue
        streams.append((option, stream))
        key = option.origin.theta_rad, point
        if key not in seen:
            seen.add(key)
            yield option, *point
