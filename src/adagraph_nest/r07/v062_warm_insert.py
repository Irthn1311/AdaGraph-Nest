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


def _area(box):
    return (box[2] - box[0]) * (box[3] - box[1])


def blocker_seed(problem, source_rows, *, target_k, seed, deadline, gap, wall):
    """Remove a small neighborhood obstructing a sheet-valid box for one new pose."""
    remove_limit = min(8, len(source_rows) - 1, (len(source_rows) + 3) // 4)
    evidence = {"remove_limit": max(0, remove_limit), "removed_source_indices": [],
                "preinserted_poses": 0, "probes": 0, "box_tests": 0}
    if remove_limit <= 0:
        return source_rows, evidence | {"outcome": "source_too_small"}
    margin = wall + 0.01
    clearance = gap + 0.01
    extents = {}
    by_type = {}
    boxes = []
    for row in source_rows:
        if monotonic() >= deadline:
            return source_rows, evidence | {"outcome": "preprocess_budget"}
        key = row["id"], row["angle"]
        if key not in extents:
            extent = extents[key] = _extent(problem.pieces[key[0]], key[1])
            if (extent[2] - extent[0] <= problem.L - 2 * margin
                    and extent[3] - extent[1] <= problem.W - 2 * margin):
                by_type.setdefault(key[0], []).append((key[1], extent))
        boxes.append(_translate(extents[key], row["x"], row["y"]))
    if not by_type:
        return source_rows, evidence | {"outcome": "no_fitting_probe_box"}

    # Favor the type whose most compact observed box occupies the most space.
    for options in by_type.values():
        options.sort(key=lambda option: (_area(option[1]), option[0]))
    type_index = max(by_type, key=lambda i: (_area(by_type[i][0][1]), -i))
    evidence["probe_type_index"] = type_index
    counts = Counter(row["id"] for row in source_rows)
    quota = target_k * problem.pieces[type_index].quantity
    rng = Random(seed)
    sampled_boxes = rng.sample(boxes, min(6, len(boxes)))
    box_areas = [_area(box) for box in boxes]
    best = None
    for angle, extent in by_type[type_index][:2]:
        x_min, y_min = margin - extent[0], margin - extent[1]
        x_max, y_max = problem.L - margin - extent[2], problem.W - margin - extent[3]
        anchors = [(x, y) for x in (x_min, (x_min + x_max) / 2, x_max)
                   for y in (y_min, (y_min + y_max) / 2, y_max)]
        for box in sampled_boxes:
            x = (box[0] + box[2] - extent[0] - extent[2]) / 2
            y = (box[1] + box[3] - extent[1] - extent[3]) / 2
            anchors.append((max(x_min, min(x_max, x)), max(y_min, min(y_max, y))))
            offset = (extent[2] - extent[0]) / 4
            anchors.append((max(x_min, min(x_max, x + offset)), max(y_min, min(y_max, y))))
        for x, y in dict.fromkeys(anchors):
            if monotonic() >= deadline:
                return source_rows, evidence | {"outcome": "preprocess_budget"}
            evidence["probes"] += 1
            candidate = _translate(extent, x, y)
            blocked = []
            for index, box in enumerate(boxes):
                if not _separated(candidate, box, clearance):
                    blocked.append(index)
                    if len(blocked) > remove_limit:
                        break
            evidence["box_tests"] += index + 1
            if not 0 < len(blocked) <= remove_limit:
                continue
            retained_of_type = counts[type_index] - sum(source_rows[i]["id"] == type_index for i in blocked)
            preinsert = retained_of_type + 1 < quota
            if preinsert and len(blocked) == 1:
                old = source_rows[blocked[0]]
                if (old["id"] == type_index and old["angle"] == angle
                        and abs(x - old["x"]) <= 1e-7 and abs(y - old["y"]) <= 1e-7):
                    continue
            score = len(blocked), not preinsert, sum(box_areas[i] for i in blocked)
            if best is None or score < best[0]:
                best = score, blocked, preinsert, (x, y, angle, (candidate[0] + candidate[2]) / 2)
    if best is None:
        return source_rows, evidence | {"outcome": "no_local_blockers"}
    _, blocked, preinsert, (x, y, angle, center_x) = best
    removed = set(blocked)
    retained = [row for i, row in enumerate(source_rows) if i not in removed]
    if preinsert:
        retained.append({"id": type_index, "x": x, "y": y, "angle": angle,
                         "mirror": False, "center_x": center_x})
    return retained, evidence | {"outcome": "removed_blockers", "removed_source_indices": blocked,
                                "probe_angle_degrees": angle, "preinserted_poses": int(preinsert)}
