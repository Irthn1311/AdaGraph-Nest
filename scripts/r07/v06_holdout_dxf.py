"""Read reviewed cutting contours from pinned DXF model-space entities."""

from dataclasses import dataclass
from io import StringIO

from shapely import Point, Polygon

from v04_fabrication_geometry import polygon_contour
from v05_external_data import _connected_loops

MESH_MM = 1000
FLATTEN_MM = 0.05
UNIT_MM = {1: 25.4, 4: 1}


@dataclass(frozen=True)
class Ring:
    identity: str
    points: tuple


def rings_from_dxf(raw, *, units, handles=None):
    """Require registered DXF units and closed, unbranched source chains."""
    import ezdxf
    from ezdxf.path import make_path

    doc = ezdxf.read(StringIO(raw.decode("ascii")))
    if doc.units != units or units not in UNIT_MM:
        raise ValueError("DXF units differ from the reviewed source declaration")
    scale = UNIT_MM[units]
    selected = set(handles) if handles is not None else None
    rings, edges, circles, visited = [], {}, [], set()
    for entity in doc.modelspace():
        kind = entity.dxftype()
        handle = entity.dxf.handle
        if selected is not None and handle not in selected:
            continue
        visited.add(handle)
        if kind == "CIRCLE":
            center = entity.dxf.center
            if center.z or entity.dxf.extrusion.xyz != (0, 0, 1):
                raise ValueError(f"{handle}: expected planar XY circle")
            circles.append((handle, center.x * scale, center.y * scale, entity.dxf.radius * scale))
            continue
        if kind not in {"LINE", "ARC", "SPLINE", "LWPOLYLINE", "POLYLINE"}:
            raise ValueError(f"{handle}: unexpected selected entity {kind}")
        path = make_path(entity)
        points = tuple(path.flattening(FLATTEN_MM / scale, segments=8))
        if any(abs(point.z * scale) > 1e-6 for point in points) or path.has_sub_paths:
            raise ValueError(f"{handle}: expected one planar path")
        coords = tuple((p.x * scale, p.y * scale) for p in points)
        if path.is_closed:
            rings.append(Ring(handle, coords[:-1]))
        else:
            edges[handle] = tuple((round(x * MESH_MM), round(y * MESH_MM)) for x, y in coords)
    if selected is not None and selected != visited:
        raise ValueError(f"missing reviewed DXF handles: {sorted(selected - visited)}")
    loops, unresolved = _connected_loops(edges)
    rings.extend(Ring(handle, tuple(points)) for handle, points in loops)
    return sorted(rings, key=lambda ring: ring.identity), circles, unresolved


def exterior_cuts(raw, *, units, handles, expected_ids):
    rings, circles, unresolved = rings_from_dxf(raw, units=units, handles=handles)
    if unresolved:
        raise ValueError(f"unclosed or branched selected paths: {unresolved}")
    if any(len(ring.points) < 3 for ring in rings):
        raise ValueError("selected cut drawing includes a degenerate ring")
    polygons = [(ring, Polygon(ring.points)) for ring in rings]
    if any(not poly.is_valid for _, poly in polygons):
        raise ValueError("selected cut drawing includes a non-simple ring")
    external, internal = [], []
    for ring, poly in polygons:
        covering = [shell for _, shell in polygons if shell.area > poly.area and shell.covers(poly)]
        (internal if covering else external).append((ring, poly))
    if {ring.identity for ring, _ in external} != set(expected_ids):
        raise ValueError("DXF exteriors differ from the reviewed source handles")
    if any(
        poly.intersection(other).area > 0
        for i, (_, poly) in enumerate(external) for _, other in external[:i]
    ):
        raise ValueError("overlapping exteriors in a cutting drawing")
    for handle, x, y, radius in circles:
        center = Point(x, y)
        if radius <= 0 or not any(
            polygon.contains(center) and polygon.boundary.distance(center) >= radius
            for _, polygon in external
        ):
            raise ValueError(f"{handle}: circle could not be classified as an interior cut")
    return (
        [(polygon_contour(ring.identity, ring.points), ring.points) for ring, _ in external],
        sorted([ring.identity for ring, _ in internal] + [handle for handle, *_ in circles]),
    )
