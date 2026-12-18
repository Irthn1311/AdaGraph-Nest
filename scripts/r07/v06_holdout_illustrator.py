"""Recover reviewed outer cut chains from PDF-compatible Illustrator cut sheets."""

from math import dist

from shapely import Polygon

from v04_fabrication_geometry import polygon_contour

POINT_MM = 25.4 / 72
JOIN_MM = 0.025
FLATNESS_MM = 0.05


def flat_cubic(a, b, c, d, result, depth=0):
    # Bound the control net's deviation from a linear interpolation of the chord.
    # A Bezier curve stays in the convex hull of this control-point difference.
    chord_b = tuple((2 * x + y) / 3 for x, y in zip(a, d))
    chord_c = tuple((x + 2 * y) / 3 for x, y in zip(a, d))
    if max(dist(b, chord_b), dist(c, chord_c)) <= FLATNESS_MM:
        result.append(d)
        return
    if depth >= 20:
        raise ValueError("could not flatten Illustrator cubic")
    ab, bc, cd = (tuple((x + y) / 2 for x, y in zip(p, q)) for p, q in ((a, b), (b, c), (c, d)))
    left, right = (tuple((x + y) / 2 for x, y in zip(p, q)) for p, q in ((ab, bc), (bc, cd)))
    middle = tuple((x + y) / 2 for x, y in zip(left, right))
    flat_cubic(a, ab, left, middle, result, depth + 1)
    flat_cubic(middle, right, cd, d, result, depth + 1)


def stroke(row):
    if row["type"] != "s" or row["color"] != (0, 0, 0) or row["dashes"] != "[] 0":
        raise ValueError("expected a solid black cut stroke")
    points = []
    for kind, start, *rest in row["items"]:
        if kind not in {"l", "c"}:
            raise ValueError(f"unreviewed Illustrator operation {kind}")
        a, *coords = [(p.x * POINT_MM, -p.y * POINT_MM) for p in (start, *rest)]
        if not points:
            points.append(a)
        elif dist(points[-1], a) > JOIN_MM:
            raise ValueError("disconnected operations within Illustrator stroke")
        if kind == "l":
            points.append(coords[0])
        else:
            flat_cubic(a, *coords, points)
    return points


def join_strokes(curves):
    # The initial stroke is arbitrary. Each junction must have one continuation.
    points, *pending = curves
    points = list(points)
    while pending:
        joins = [(i, reverse) for i, curve in enumerate(pending) for reverse in (False, True)
                 if dist(points[-1], curve[-1 if reverse else 0]) <= JOIN_MM]
        if len(joins) != 1:
            raise ValueError("ambiguous or open Illustrator cut junction")
        index, reverse = joins[0]
        curve = pending.pop(index)
        oriented = curve[::-1] if reverse else curve
        points.extend(oriented[1:])
    if dist(points[-1], points[0]) > JOIN_MM:
        raise ValueError("Illustrator cut chain is open")
    return points[:-1]


def illustrator_cuts(raw, chains):
    import pymupdf

    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 1 or doc[0].rotation or doc[0].rect.width != 2232 or doc[0].rect.height != 1440:
            raise ValueError("unexpected Illustrator cutting artboard")
        rows = {row["seqno"]: row for row in doc[0].get_drawings()}
    selections = [index for indices in chains.values() for index in indices]
    if len(set(selections)) != len(selections) or set(selections) != set(rows):
        raise ValueError("cut stroke selection does not cover the reviewed artboard")
    cuts, polygons = [], []
    for identity, indices in chains.items():
        points = join_strokes([stroke(rows[index]) for index in indices])
        contour = polygon_contour(identity, points)
        polygon = Polygon(points)
        if any(polygon.intersection(other).area > 0 for other in polygons):
            raise ValueError("overlapping cuts on Illustrator artboard")
        polygons.append(polygon)
        cuts.append((contour, points))
    return cuts
