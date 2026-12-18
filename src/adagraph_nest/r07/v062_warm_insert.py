"""Build tentative movable insertions without changing the native angle menu."""

from collections import Counter
import math
from random import Random
from time import monotonic


def _extent(piece, angle):
    if piece.radius is not None:
        r = piece.radius
        return -r, -r, r, r
    theta = math.radians(angle)
    c, s = math.cos(theta), math.sin(theta)
    points = [(c * float(x) - s * float(y), s * float(x) + c * float(y)) for x, y in piece.vertices]
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def _separated(first, second, gap):
    return (first[2] + gap <= second[0] or second[2] + gap <= first[0]
            or first[3] + gap <= second[1] or second[3] + gap <= first[1])


def _translate(box, x, y):
    return box[0] + x, box[1] + y, box[2] + x, box[3] + y


def fill_seed(problem, source_rows, *, target_k, variant, seed, deadline, gap, wall):
    """Suggest at most one kit of extra poses for subsequent native local search."""
    rng = Random(seed)
    rows = list(source_rows)
    counts = Counter(row["id"] for row in rows)
    cache = {}

    def box_for(index, angle):
        key = index, angle
        if key not in cache:
            cache[key] = _extent(problem.pieces[index], angle)
        return cache[key]

    boxes = [_translate(box_for(row["id"], row["angle"]), row["x"], row["y"]) for row in source_rows]
    facing_right = sorted(boxes, key=lambda b: -b[2])[:16]
    facing_top = sorted(boxes, key=lambda b: -b[3])[:16]
    # These pre-insertions are seed perturbations, never feasibility claims.
    clearance = gap + 0.01
    wall = wall + 0.01
    for index, piece in enumerate(problem.pieces):
        angles = sorted({row["angle"] for row in source_rows if row["id"] == index})
        if not angles:
            angles = [0.0] if piece.radius is not None else [0.0, 90.0, 180.0, 270.0]
        # The executable accepts a movable partial seed with at least one
        # unfilled slot per type. Let native insertion handle these slots.
        prefill = max(0, target_k * piece.quantity - counts[index] - 1)
        for _ in range(min(piece.quantity, prefill)):
            if monotonic() >= deadline:
                return rows
            angle_options = list(angles)
            if variant == "random-insert":
                rng.shuffle(angle_options)
            chosen = None
            for angle in angle_options:
                if monotonic() >= deadline:
                    return rows
                extent = box_for(index, angle)
                x_min, y_min = wall - extent[0], wall - extent[1]
                x_max, y_max = problem.L - wall - extent[2], problem.W - wall - extent[3]
                if x_min > x_max or y_min > y_max:
                    continue
                if variant == "random-insert":
                    chosen = (angle, rng.uniform(x_min, x_max), rng.uniform(y_min, y_max))
                    break
                proposals = [(x_min, y_min), (x_max, y_min), (x_min, y_max), (x_max, y_max)]
                proposals.extend((p[2] + clearance - extent[0], y) for p in facing_right for y in (y_min, y_max))
                proposals.extend((x, p[3] + clearance - extent[1]) for p in facing_top for x in (x_min, x_max))
                for x, y in proposals:
                    if monotonic() >= deadline:
                        return rows
                    if x_min <= x <= x_max and y_min <= y <= y_max:
                        candidate = _translate(extent, x, y)
                        if all(_separated(candidate, box, clearance) for box in boxes):
                            chosen = (angle, x, y)
                            break
                if chosen is not None:
                    break
            if chosen is not None:
                angle, x, y = chosen
                extent = box_for(index, angle)
                rows.append({"id": index, "x": x, "y": y, "angle": angle, "mirror": False,
                             "center_x": x + (extent[0] + extent[2]) / 2})
                boxes.append(_translate(extent, x, y))
    return rows
