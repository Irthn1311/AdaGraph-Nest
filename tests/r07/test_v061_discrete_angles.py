import json
import math
from hashlib import sha256

import pytest

from adagraph_nest.r07 import v06_packing
from adagraph_nest.r07.packing_direct import complete_candidate
from adagraph_nest.r07.problem import parse, serialize
from adagraph_nest.r07.v061_factorial import ENGINE_FLAGS, FactorialSolver, _geometry_angles
from adagraph_nest.r07.verifier import verify_bytes


CARDINAL = (0, 90, 180, 270)


def _fixture(vertices):
    return json.dumps({
        "L": 6000, "W": 1500, "pieces": [
            {"id": "bar", "quantity": 1, "vertices": vertices},
            {"id": "disk", "quantity": 2, "radius": 30},
        ],
    }).encode()


def _oblique_bar(length):
    # A translated rectangle with orthogonal 3-4-5 edges, in native input coordinates.
    dx, dy = 4 * length // 5, 3 * length // 5
    return [(13, -7), (13 + dx, -7 + dy), (dx - 11, dy + 25), (-11, 25)]


def _spans(vertices, angle):
    theta = math.radians(angle)
    points = [complex(x, y) * complex(math.cos(theta), math.sin(theta)) for x, y in vertices]
    return (max(p.real for p in points) - min(p.real for p in points),
            max(p.imag for p in points) - min(p.imag for p in points))


def _fits(vertices, angle):
    x, y = _spans(vertices, angle)
    return x < 6000 and y < 1500


def test_dominant_edge_aligns_to_both_sheet_axes_and_deduplicates_parallel_edges():
    vertices = _oblique_bar(500)
    problem = parse(_fixture(vertices))
    angles = _geometry_angles(problem.pieces[0].vertices, problem.L, problem.W)
    assert angles == (0, 53.130102, 90, 143.130102, 180, 233.130102, 270, 323.130102)
    assert _spans(vertices, 53.130102) == pytest.approx((40, 500), abs=1e-5)
    assert _spans(vertices, 323.130102) == pytest.approx((500, 40), abs=1e-5)
    translated = [(x + 10**12, y - 10**12) for x, y in vertices]
    reordered = translated[1:] + translated[:1]
    for outline in (translated, reordered):
        moved = parse(_fixture(outline))
        assert _geometry_angles(moved.pieces[0].vertices, moved.L, moved.W) == angles


@pytest.mark.parametrize("vertices", [
    _oblique_bar(6060),
    [(0, 0), (6180, 0), (6180, 4), (0, 4)],
])
def test_wall_relief_adds_an_interior_fit_when_every_cardinal_angle_fails(vertices):
    problem = parse(_fixture(vertices))
    vertices = problem.pieces[0].vertices
    angles = _geometry_angles(vertices, problem.L, problem.W)
    assert set(CARDINAL) <= set(angles)
    assert tuple(sorted(set(angles))) == angles and len(angles) <= 16
    assert not any(_fits(vertices, angle) for angle in CARDINAL)
    feasible = [angle for angle in angles if _fits(vertices, angle)]
    assert feasible and any(angle < 180 for angle in feasible)
    for angle in feasible:
        counterpart = (angle + 180) % 360
        assert any(math.isclose(candidate, counterpart, abs_tol=1e-8) for candidate in feasible)


def test_no_wall_relief_keeps_cardinal_search_available():
    vertices = [(0, 0), (7000, 0), (7000, 20), (0, 20)]
    piece = parse(_fixture(vertices)).pieces[0]
    assert _geometry_angles(piece.vertices, 6000, 1500) == CARDINAL


def test_relief_witness_with_two_disks_passes_reference_verifier():
    vertices = _oblique_bar(6060)
    problem = parse(_fixture(vertices))
    angles = _geometry_angles(problem.pieces[0].vertices, problem.L, problem.W)
    angle = next(angle for angle in angles if _fits(vertices, angle) and _spans(vertices, angle)[1] < 1400)
    theta = math.radians(angle)
    points = [complex(x, y) * complex(math.cos(theta), math.sin(theta)) for x, y in vertices]
    certificate = json.dumps({"bins": [{"id": 0, "copies": 1, "items": [
        {"id": 0, "x": 1 - min(p.real for p in points), "y": 1 - min(p.imag for p in points),
         "angle": angle, "mirror": False},
        {"id": 1, "x": 50, "y": 1469, "angle": 0, "mirror": False},
        {"id": 1, "x": 130, "y": 1469, "angle": 0, "mirror": False},
    ]}]}).encode()
    candidate = serialize(problem, complete_candidate(problem, 1, certificate))
    token = verify_bytes(problem, candidate)
    assert token.verdict == "VALID" and token.n == 1
    assert token.byte_sha256 == sha256(candidate).hexdigest()


@pytest.mark.parametrize("rotation", ["cardinal", "continuous", "geometry-discrete"])
def test_domain_only_changes_polygon_angles_and_preserves_exact_quotas(tmp_path, monkeypatch, rotation):
    source = tmp_path / "input.json"
    source.write_bytes(_fixture(_oblique_bar(6060)))
    backend = tmp_path / "packing.exe"
    backend.touch()
    monkeypatch.setattr(v06_packing, "_digest", lambda _: v06_packing.WINDOWS_BINARY_SHA256)
    solver = FactorialSolver(source, backend_path=backend, work_dir=tmp_path,
                             rotation=rotation, native_engine="tree")
    for target in (1, 2):
        raw, flags = solver._native_recipe(target, "auto")
        assert flags == ENGINE_FLAGS["tree"]
        assert raw == solver._native_recipe(target, "orthogonal")[0]
        baseline = v06_packing._instance(solver.problem, target, "auto")
        if rotation == "cardinal":
            assert raw == v06_packing._instance(solver.problem, target, "orthogonal")
        elif rotation == "continuous":
            assert raw == baseline
        else:
            instance = json.loads(raw)
            expected = json.loads(baseline)
            assert [item["copies"] for item in instance["item_types"]] == [target, target * 2]
            rotations = instance["item_types"][0].pop("allowed_rotations")
            assert all(row["start"] == row["end"] and row["mirror"] is False for row in rotations)
            assert {row["start"] for row in rotations} >= set(CARDINAL)
            assert any(_fits(solver.problem.pieces[0].vertices, row["start"]) for row in rotations)
            expected["item_types"][0].pop("allowed_rotations")
            assert instance == expected
