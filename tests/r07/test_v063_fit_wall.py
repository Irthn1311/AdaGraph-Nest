from hashlib import sha256
import os
from pathlib import Path
import random

import pytest

from adagraph_nest.r07 import verifier as oracle
from adagraph_nest.r07.problem import MAX_OUTPUT_BYTES, parse, parse_output
from adagraph_nest.r07.v063_fit_wall import FitWallProfile, fit_and_check_walls
from adagraph_nest.r07.v063_native_verifier import AdmissionPairFilter, NativeProfile, verify_hybrid

from test_v062_native_verifier import NOTCH, SQUARE, _candidate, _input, _pose

_UNSPECIFIED = object()


def _fit_or_failure(fit, problem, placements, geometry):
    try:
        return fit(problem, placements, geometry)
    except oracle._GeometryFailure as exc:
        return exc.verdict, str(exc)


def _compare_solids(raw_input, candidate, *, expected=_UNSPECIFIED):
    problem = parse(raw_input)
    placements = parse_output(problem, candidate)
    reference_profile = oracle.VerificationProfile()
    fit_profile = oracle.VerificationProfile()
    stats = FitWallProfile()
    exact = _fit_or_failure(oracle._fit_and_check_walls, problem, placements, reference_profile)
    fitted = _fit_or_failure(lambda *args: fit_and_check_walls(*args, stats=stats), problem, placements, fit_profile)
    assert fitted == exact, (raw_input, candidate, fitted, exact)
    assert fit_profile == reference_profile  # Includes the first-failure index via the counters.
    if expected is None:
        assert isinstance(fitted, list) and len(fitted) == len(placements)
    elif expected is not _UNSPECIFIED:
        assert exact == expected
    return stats


@pytest.mark.parametrize(("offset", "expected"), [
    (-0.000000999999, None),
    (-0.000001, None),
    (-0.000001000001, ("INVALID", "placement 0: outside sheet wall tolerance")),
])
def test_polygon_wall_exact_boundary(offset, expected):
    stats = _compare_solids(_input(SQUARE, 1), _candidate(_pose(SQUARE, offset, 10), (14, 20)), expected=expected)
    assert stats.integer_fit_attempts == 1 and stats.rational_fallbacks == 0


@pytest.mark.parametrize("delta", [0.000000999999, 0.000001, 0.000001000001])
def test_rigid_residual_exact_boundary(delta):
    points = [(10 - delta, 10), (12 + delta, 10), (12 + delta, 12), (10 - delta, 12)]
    expected = None if delta <= 0.000001 else ("INVALID", "placement 0: rigid fit residual exceeds epsilon")
    stats = _compare_solids(_input(SQUARE, 1), _candidate(points, (16, 20)), expected=expected)
    assert stats.integer_fit_attempts == 1 and stats.irrational_norms == 0


def test_fit_failure_order_and_covariance_collapse():
    problem = _input(SQUARE, SQUARE)
    collapsed = [(12, 12)] * 4
    assert _compare_solids(problem, _candidate(collapsed, _pose(SQUARE, -1, 4)), expected=(
        "UNKNOWN", "placement 0: rigid fit has no unique rotation",
    )).integer_fit_attempts == 1
    assert _compare_solids(problem, _candidate(_pose(SQUARE, -1, 4), collapsed), expected=(
        "INVALID", "placement 0: outside sheet wall tolerance",
    )).integer_fit_attempts == 1


def test_high_precision_and_wide_source_keep_exact_fallback():
    raw = _candidate([("x", 10), (12, 10), (12, 12), (10, 12)], (24, 24))
    raw = raw.replace(b'"x"', b"10.00000000000000000000000000000000001")
    assert _compare_solids(_input(SQUARE, 1), raw).rational_fallbacks == 1
    origin = 10**80
    translated = [(origin + x, origin + y) for x, y in SQUARE]
    assert _compare_solids(_input(translated, 1), _candidate(_pose(SQUARE, 20, 20), (24, 24))).rational_fallbacks == 1


def test_vertex_cap_and_collinear_edges():
    ring = ([(i, 0) for i in range(64)] + [(64, i) for i in range(64)]
            + [(i, 64) for i in range(64, 0, -1)] + [(0, i) for i in range(64, 0, -1)])
    stats = _compare_solids(_input(ring, 1), _candidate(_pose(ring, 300, 80, 0.63), (150, 111)))
    assert stats.integer_fit_attempts == 1 and stats.irrational_norms == 1


@pytest.mark.parametrize("seed", [96303, 96331, 96332])
def test_randomized_exact_solid_and_failure_parity(seed):
    rng = random.Random(seed)
    polygon = [(x / 10, y / 10) for x, y in NOTCH]
    problem = _input(polygon, SQUARE)
    for _ in range(70):
        rotation = rng.choice((0, 0.3, 0.66, 1.57, 2.33))
        x = rng.choice((-0.000002, -0.000001, 0, 22, 5980))
        y = rng.choice((0, 5.0134, 1213.65, 1499.25))
        first = _pose(polygon, x, y, rotation)
        second = _pose(SQUARE, x + 3, y + 5, rotation)
        change = rng.choice(("roundoff", "fit-edge", "reflection", "collapse", "none"))
        if change in ("roundoff", "fit-edge"):
            px, py = first[0]
            first[0] = (px + (2e-7 if change == "roundoff" else 2e-6), py)
        if change == "reflection":
            first = [(px, -py) for px, py in first]
        if change == "collapse":
            second = [second[0]] * len(second)
        _compare_solids(problem, _candidate(first, second))


@pytest.fixture(scope="module")
def filter_dll():
    name = os.environ.get("AGN_V062_TEST_LIBRARY")
    if name is None:
        pytest.skip("set AGN_V062_TEST_LIBRARY to the trusted A2 verifier build")
    path = Path(name)
    backend = AdmissionPairFilter(path, expected_sha256=sha256(path.read_bytes()).hexdigest())
    assert backend.available, backend.unavailable_reason
    return backend


def test_full_result_parity_at_irrational_gap_and_random_mixed_gaps(filter_dll):
    square = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    problem = parse(_input(square, 1))
    diamond = [(5, 3.585786438), (6.414213562, 5), (5, 6.414213562), (3.585786438, 5)]
    center = b"8.414212562373095048801688724209698078569671875376948073176680"
    borderline = _candidate(diamond, ("x", 5)).replace(b'"x"', center)
    native = NativeProfile()
    result = verify_hybrid(problem, borderline, filter_dll, fit_and_check_walls=fit_and_check_walls,
                           max_bytes=MAX_OUTPUT_BYTES, native=native)
    assert result == oracle.verify_bytes(problem, borderline)
    assert result.verdict == "UNKNOWN" and native.pairs_exact == 1

    rng = random.Random(963933)
    for _ in range(60):
        dx = rng.choice((0, 1e-8, -1e-8, 1e-5, -1e-5, 0.1, -0.1))
        x, y = rng.uniform(20, 5900), rng.uniform(20, 1450)
        theta = rng.choice((0, 0.37, 0.72, 1.24))
        polygon = _pose(square, x, y, theta)
        px, py = polygon[2]
        disk = (px + 0.6 * (2 - 1e-6 + dx), py + 0.8 * (2 - 1e-6 + dx))
        candidate = _candidate(polygon, disk, first_set=-7, second_set=-7) + b" \n"
        expected = oracle.verify_bytes(problem, candidate)
        actual = verify_hybrid(problem, candidate, filter_dll, fit_and_check_walls=fit_and_check_walls,
                               max_bytes=MAX_OUTPUT_BYTES)
        assert actual == expected, (candidate, expected, actual)
