from fractions import Fraction
import json
import math
from pathlib import Path

import pytest

from adagraph_nest.r07.problem import ContractError, Pose, parse, serialize
from adagraph_nest.r07.search_geometry import SearchGeometry, angular_distance_upper
from adagraph_nest.r07.state import GeometryPolicy
from adagraph_nest.r07.verifier import verify_bytes


def _problem(*pieces):
    return parse(json.dumps({"L": 6000, "W": 1500, "pieces": pieces}).encode())


def _polygon(vertices, piece_id="poly"):
    return {"id": piece_id, "quantity": 1, "vertices": vertices}


def _disk(radius=1, piece_id="disk"):
    return {"id": piece_id, "quantity": 1, "radius": radius}


def _rectangle(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _geometry(problem):
    return SearchGeometry(problem, GeometryPolicy("sheet", (0, 0, problem.L, problem.W)))


def _shape(geometry, index, x, y, theta=0):
    return geometry.transformed(Pose("shape", index, x, y, theta, "test"))


@pytest.mark.parametrize(("x", "expected"), [
    (4, "COMPATIBLE"),
    (4.000002, "COMPATIBLE"),
    (3.999998, "CONFLICT"),
    (math.nextafter(4, 5), "COMPATIBLE"),
    (math.nextafter(4, 3), "CONFLICT"),
])
def test_t02_disk_gap_at_and_around_exact_threshold(x, expected):
    geometry = _geometry(_problem(_disk()))
    first = _shape(geometry, 0, 1, 1)
    second = _shape(geometry, 0, x, 1)
    assert geometry.relation(first, second) == geometry.relation(second, first) == expected
    assert geometry.wall(first) == "COMPATIBLE"
    assert first.bbox == (0, 0, 2, 2)


def test_t02_strict_search_and_fitted_byte_model_use_their_own_thresholds():
    problem = _problem(_disk())
    geometry = _geometry(problem)
    first = Pose("a", 0, 1, 1, 0, "test")
    second = Pose("b", 0, 3.9999995, 1, 0, "test")
    assert geometry.relation(geometry.transformed(first), geometry.transformed(second)) == "CONFLICT"
    assert verify_bytes(problem, serialize(problem, (first, second))).verdict == "VALID"


def test_t02_oblique_clearance_for_disk_and_polygon_pairs():
    problem = _problem(_disk(), _disk(3, "r3"), _disk(4, "r4"), _polygon(_rectangle(0, 0, 2, 2)))
    geometry = _geometry(problem)
    first = _shape(geometry, 0, 3, 3)
    assert geometry.relation(first, _shape(geometry, 1, 6, 7)) == "COMPATIBLE"
    assert geometry.relation(first, _shape(geometry, 1, 6, math.nextafter(7, 6))) == "CONFLICT"
    square = _shape(geometry, 3, 1, 1)
    assert geometry.relation(square, _shape(geometry, 2, 6, 7)) == "COMPATIBLE"
    assert geometry.relation(square, _shape(geometry, 2, 6, math.nextafter(7, 6))) == "CONFLICT"


@pytest.mark.parametrize("other", [
    (4, 4, 1, 1),  # Contained solid.
    (8, 4, 1, 1),  # Collinear edge contact.
    (8, 8, 1, 1),  # Vertex contact.
    (4, 1, 1, 8),  # Crossing with both first vertices outside the other polygon.
])
def test_t03_containment_and_closed_polygon_edges(other):
    problem = _problem(_polygon(_rectangle(2, 2, 6, 6)), _polygon(_rectangle(*other), "other"))
    geometry = _geometry(problem)
    first = _shape(geometry, 0, 2, 2)
    second = _shape(geometry, 1, *other[:2])
    assert geometry.relation(first, second) == geometry.relation(second, first) == "CONFLICT"


def test_t04_proxy_boxes_and_anchor_separation_need_the_solid_predicate():
    u = [(0, 0), (12, 0), (12, 12), (8, 12), (8, 3), (4, 3), (4, 12), (0, 12)]
    geometry = _geometry(_problem(_polygon(u), _polygon(_rectangle(0, 0, 2, 2), "square")))
    solid = _shape(geometry, 0, 0, 0)
    # The notch lies strictly inside the outer body box and convex hull.
    assert geometry.relation(solid, _shape(geometry, 1, 5, 6)) == "COMPATIBLE"
    assert geometry.relation(solid, _shape(geometry, 1, math.nextafter(5, 4), 6)) == "CONFLICT"
    # The anchors are far apart while the closed bodies touch.
    assert geometry.relation(solid, _shape(geometry, 1, 12, 6)) == "CONFLICT"


def test_t15_concave_notch_centerline_keeps_exact_equality():
    fixtures = Path(__file__).resolve().parents[2] / "research/r07/fixtures/tiny_cases.json"
    case = next(case for case in json.loads(fixtures.read_text())["cases"] if case["id"] == "T15")
    geometry = _geometry(_problem(_polygon(case["polygon"]), _disk(case["radius_mm"])))
    polygon = _shape(geometry, 0, 0, 0)
    disk = _shape(geometry, 1, *case["center"])
    assert geometry.wall(polygon) == "COMPATIBLE"
    assert geometry.relation(polygon, disk) == geometry.relation(disk, polygon) == "COMPATIBLE"
    for center in (case["shifted_center"], (2, 7), (4, 7)):
        assert geometry.relation(polygon, _shape(geometry, 1, *center)) == "CONFLICT"


def test_exact_local_walls_and_custom_gap_apply_to_the_original_bodies():
    problem = _problem(_disk(), _polygon(_rectangle(-8, 4, 2, 2)))
    policy = GeometryPolicy("local", (-2, -3, 20, 9), Fraction(5), Fraction(1, 2))
    geometry = SearchGeometry(problem, policy)
    for x, y in ((-0.5, -1.5), (18.5, 7.5)):
        assert geometry.wall(_shape(geometry, 0, x, y)) == "COMPATIBLE"
    for x, y in ((math.nextafter(-0.5, -1), -1.5), (18.5, math.nextafter(7.5, 8))):
        assert geometry.wall(_shape(geometry, 0, x, y)) == "CONFLICT"
    first = _shape(geometry, 1, 2, 2)
    assert geometry.relation(first, _shape(geometry, 1, 7, 8)) == "COMPATIBLE"
    assert geometry.relation(first, _shape(geometry, 1, 7, math.nextafter(8, 7))) == "CONFLICT"


def test_two_rectangles_fit_both_sheet_walls_and_the_exact_gap():
    problem = _problem(_polygon(_rectangle(-1, -1, 2999.5, 1500)))
    geometry = _geometry(problem)
    first = _shape(geometry, 0, 0, 0)
    second = _shape(geometry, 0, 3000.5, 0)
    assert geometry.wall(first) == geometry.wall(second) == "COMPATIBLE"
    assert geometry.relation(first, second) == "COMPATIBLE"
    assert geometry.wall(_shape(geometry, 0, math.nextafter(3000.5, 6000), 0)) == "CONFLICT"
    assert geometry.relation(first, _shape(geometry, 0, math.nextafter(3000.5, 0), 0)) == "CONFLICT"


def test_binary64_rotation_encloses_original_vertices_about_nonzero_anchor():
    problem = _problem(_polygon([(8, -11), (9, -11), (8, -10)]))
    geometry = _geometry(problem)
    shape = _shape(geometry, 0, 11, 12, 1)
    c = Fraction("0.5403023058681397174009366074429766037323104206")
    s = Fraction("0.8414709848078965066525023216302989996225630608")
    assert shape.points[0] == (11, 12)
    for point, expected in zip(shape.points, ((11, 12), (11 + c, 12 + s), (11 - s, 12 + c))):
        assert sum(abs(a - b) for a, b in zip(point, expected)) <= shape.error_mm
        assert shape.bbox[0] <= expected[0] <= shape.bbox[2]
        assert shape.bbox[1] <= expected[1] <= shape.bbox[3]


def test_quarter_turns_are_binary64_radians_and_are_never_snapped():
    geometry = _geometry(_problem(_polygon([(0, 0), (2, 0), (2, 1)])))
    # pi/2 rounds down in binary64. Its immediate successor rotates the
    # upper vertex strictly beyond the wall even though both sines round to 1.
    below = _shape(geometry, 0, 1, 3, math.pi / 2)
    above = _shape(geometry, 0, 1, 3, math.nextafter(math.pi / 2, math.inf))
    assert geometry.wall(below) == "COMPATIBLE"
    assert geometry.wall(above) == "CONFLICT"


@pytest.mark.parametrize(("theta", "x_sign", "y_sign"), [
    (2.0, -1, 1), (3.5, -1, -1), (5.1, 1, -1), (6.2, 1, -1),
])
def test_rotation_quadrants(theta, x_sign, y_sign):
    geometry = _geometry(_problem(_polygon([(0, 0), (1, 0), (0, 1)])))
    shape = _shape(geometry, 0, 0, 0, theta)
    x, y = shape.points[1]
    assert x_sign * x > shape.error_mm and y_sign * y > shape.error_mm


def test_transform_enclosure_can_leave_a_near_threshold_pose_unknown():
    geometry = _geometry(_problem(_polygon(_rectangle(0, 0, 2, 2))))
    tiny_angle = math.nextafter(0, 1)
    first = _shape(geometry, 0, 0, 0, tiny_angle)
    assert geometry.wall(first) == "UNKNOWN"
    assert geometry.relation(first, _shape(geometry, 0, 3, 0)) == "UNKNOWN"
    assert geometry.relation(first, _shape(geometry, 0, math.nextafter(3, 4), 0)) == "COMPATIBLE"
    assert geometry.relation(first, _shape(geometry, 0, math.nextafter(3, 2), 0)) == "CONFLICT"


def test_t05_shortest_wrap_and_certified_cell_displacement():
    geometry = _geometry(_problem(_polygon(_rectangle(11, -3, 3, 4)), _disk()))
    shape = _shape(geometry, 0, 3, 3, math.radians(359))
    h = angular_distance_upper(math.radians(359), math.radians(1))
    assert Fraction("0.0349") < h < Fraction("0.035")
    assert angular_distance_upper(1, 1) == 0
    assert angular_distance_upper(1, 2) == 1
    displacement = geometry.cell_displacement(shape, half_width_mm=3, half_height_mm=4, angle_radius_rad=h)
    assert Fraction("5.17452") < displacement < Fraction("5.17453")
    assert geometry.cell_displacement(shape, half_width_mm=3, half_height_mm=4, angle_radius_rad=4) == 15
    disk = _shape(geometry, 1, 1, 1)
    assert geometry.cell_displacement(disk, half_width_mm=3, half_height_mm=4, angle_radius_rad=h) == 5


def test_t05_cell_gap_and_wall_certificates_include_both_displacements():
    geometry = _geometry(_problem(_disk()))
    first = _shape(geometry, 0, 2, 2)
    motion = {"first_displacement_mm": Fraction(1, 2), "second_displacement_mm": Fraction(3, 2)}
    assert geometry.relation(first, _shape(geometry, 0, 7, 2), **motion) == "COMPATIBLE"
    assert geometry.relation(first, _shape(geometry, 0, 6, 2), **motion) == "UNKNOWN"
    assert geometry.relation(first, _shape(geometry, 0, 3, 2), **motion) == "UNKNOWN"
    assert geometry.relation(first, _shape(geometry, 0, 2.5, 2), **motion) == "CONFLICT"
    assert geometry.wall(first, displacement_mm=1) == "COMPATIBLE"
    assert geometry.wall(first, displacement_mm=2) == "UNKNOWN"
    assert geometry.wall(_shape(geometry, 0, -1, 2), displacement_mm=2) == "UNKNOWN"
    assert geometry.wall(_shape(geometry, 0, -1, 2), displacement_mm=1) == "CONFLICT"


@pytest.mark.parametrize(("index", "x", "theta"), [
    (-1, 0, 0), (0, math.inf, 0), (0, 2**53 + 1, 0), (0, True, 0),
    (0, 0, 1), (1, 0, math.tau), (1, 0, -1), (1, 0, math.nan),
])
def test_invalid_pose_geometry_fails_closed(index, x, theta):
    geometry = _geometry(_problem(_disk(), _polygon(_rectangle(0, 0, 1, 1))))
    with pytest.raises(ContractError):
        _shape(geometry, index, x, 0, theta)
