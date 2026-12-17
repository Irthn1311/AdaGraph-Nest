"""Read the narrow set of pinned fabrication drawings used in the V04 register."""

from dataclasses import dataclass
from math import atan, atan2, ceil, cos, hypot, pi, sin, tan
import re
from xml.etree import ElementTree

from shapely import Polygon

from prepare_i7_real_data import normalize


@dataclass(frozen=True)
class Contour:
    id: str
    vertices: tuple | None = None
    radius: float | None = None
    simplify_mm: float = 0


def dxf_entities(raw):
    lines = raw.decode("latin-1").splitlines()
    if len(lines) % 2:
        raise ValueError("incomplete DXF group")
    tags = list(zip(map(str.strip, lines[::2]), map(str.strip, lines[1::2])))
    start = tags.index(("2", "ENTITIES"))
    end = tags.index(("0", "ENDSEC"), start)
    kind = None
    fields = []
    for code, value in tags[start + 1:end]:
        if code == "0":
            if kind:
                yield kind, fields
            kind, fields = value, []
        else:
            fields.append((code, value))
    if kind:
        yield kind, fields


def expand_arcs(points):
    """Flatten DXF bulges at at most 5 degrees and 0.05 mm sagitta."""
    vertices = []
    for (x, y, bulge), (ex, ey, _) in zip(points, points[1:] + points[:1]):
        vertices.append((x, y))
        if abs(bulge) < 1e-12:
            continue
        dx, dy = ex - x, ey - y
        angle = 4 * atan(bulge)
        offset = 0.5 / tan(angle / 2)
        cx, cy = (x + ex) / 2 - offset * dy, (y + ey) / 2 + offset * dx
        radius = hypot(x - cx, y - cy)
        if radius == 0:
            raise ValueError("degenerate DXF arc")
        # r * theta_step^2 / 8 upper-bounds sagitta.
        step = min(pi / 36, (0.4 / radius) ** 0.5)
        steps = ceil(abs(angle) / step)
        start = atan2(y - cy, x - cx)
        for index in range(1, steps):
            phase = start + angle * index / steps
            vertices.append((cx + radius * cos(phase), cy + radius * sin(phase)))
    return vertices


def polygon_contour(identity, vertices):
    # Work on a micron grid in source mm, then remove zero-length/collinear edges.
    grid = [(round(x * 1000), round(y * 1000)) for x, y in vertices]
    ring = normalize(grid)
    polygon = Polygon([(float(x / 1000), float(y / 1000)) for x, y in ring])
    if not polygon.is_valid:
        raise ValueError(f"{identity}: source exterior is not simple")
    for tolerance in (0, 0.05, 0.1, 0.25, 0.5, 1, 2):
        reduced = polygon.simplify(tolerance, preserve_topology=True) if tolerance else polygon
        coords = normalize([(round(x * 1000), round(y * 1000)) for x, y in reduced.exterior.coords])
        if len(coords) <= 256:
            return Contour(identity, tuple((x / 1000, y / 1000) for x, y in coords), simplify_mm=tolerance)
    raise ValueError(f"{identity}: exterior exceeds 256 vertices after allowed simplification")


def _flat(fields):
    if abs(float(fields.get("30", 0))) > 1e-6 or any(
        abs(float(fields.get(code, default)) - default) > 1e-6
        for code, default in (("210", 0), ("220", 0), ("230", 1))
    ):
        raise ValueError("expected XY model-space geometry")


def _lwpoints(fields, mm):
    points = []
    vertex = None
    for code, value in fields:
        if code == "10":
            if vertex is not None:
                points.append((vertex["10"] * mm, vertex["20"] * mm, vertex.get("42", 0)))
            vertex = {}
        if vertex is not None and code in ("10", "20", "42"):
            vertex[code] = float(value)
    if vertex is not None:
        points.append((vertex["10"] * mm, vertex["20"] * mm, vertex.get("42", 0)))
    return points


def dxf_outlines(raw, *, kind, mm, layer=None, excluded=None):
    entities = iter(dxf_entities(raw))
    outlines = []
    for entity, tags in entities:
        attrs = dict(tags)
        if layer is not None and attrs.get("8") != layer:
            continue
        if entity != kind:
            raise ValueError(f"unexpected DXF entity in selected scope: {entity}")
        _flat(attrs)
        identity = attrs["5"]
        if kind == "CIRCLE":
            outlines.append(Contour(identity, radius=float(attrs["40"]) * mm))
            continue
        if int(attrs.get("70", 0)) != 1:
            raise ValueError("expected closed 2D polyline")
        if kind == "LWPOLYLINE":
            points = _lwpoints(tags, mm)
        else:
            points = []
            for child, child_tags in entities:
                if child == "SEQEND":
                    break
                if child != "VERTEX":
                    raise ValueError("unterminated DXF POLYLINE")
                fields = dict(child_tags)
                _flat(fields)
                points.append((float(fields["10"]) * mm, float(fields["20"]) * mm, float(fields.get("42", 0))))
            else:
                raise ValueError("unterminated DXF POLYLINE")
        outlines.append((identity, expand_arcs(points)))
    if not outlines:
        raise ValueError("drawing yields no outlines")
    if kind == "CIRCLE":
        # Only the outside circular plate, excluding its drilled hole circles.
        return [max(outlines, key=lambda item: item.radius)]
    if kind == "LWPOLYLINE":
        # These panel drawings contain one exterior and optional contained slots.
        exterior = max(outlines, key=lambda item: Polygon(item[1]).area)
        shell = Polygon(exterior[1])
        if any(not shell.covers(Polygon(item[1])) for item in outlines if item is not exterior):
            raise ValueError("panel includes multiple exteriors")
        outlines = [exterior]
    converted = []
    for identity, points in outlines:
        try:
            converted.append(polygon_contour(identity, points))
        except ValueError as exc:
            if excluded is None:
                raise
            excluded.append({"outline": identity, "reason": str(exc), "admitted": False})
    return converted


def svg_enclosure(raw):
    """Read the authored, first exterior path in each pinned Fusion plate SVG."""
    root = ElementTree.fromstring(raw)
    if root.tag != "{http://www.w3.org/2000/svg}svg" or not list(root):
        raise ValueError("missing SVG plate")
    view = root.attrib["viewBox"].split()
    if view[:2] != ["0", "0"] or any(
        float(root.attrib[axis].removesuffix("cm")) != float(units)
        for axis, units in zip(("width", "height"), view[2:])
    ):
        raise ValueError("unexpected SVG scale")
    outer = root[0]
    path = outer.attrib["d"]
    if outer.tag != "{http://www.w3.org/2000/svg}path" or "transform" in root.attrib:
        raise ValueError("unsupported SVG exterior")
    num = r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
    pair = rf"{num},{num}"
    if not re.fullmatch(rf"M{pair}\s+L{pair}(?:\s+{pair})+\s*[zZ]", path):
        raise ValueError("unexpected SVG exterior path commands")
    transform = outer.attrib.get("transform", "matrix(1,0,0,1,0,0)")
    if not re.fullmatch(rf"matrix\(1,0,0,[+-]?1,{num},{num}\)", transform):
        raise ValueError("unexpected SVG transform")
    _, _, _, sign, tx, ty = map(float, transform[7:-1].split(","))
    points = [((float(x) + tx) * 10, (sign * float(y) + ty) * 10)
              for x, y in (s.split(",") for s in re.findall(pair, path))]
    return [polygon_contour("path-1", points)]
