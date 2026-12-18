from fractions import Fraction
import json
from math import cos, sin
import os
import random

import pytest

from adagraph_nest.r07 import verifier as exact
from adagraph_nest.r07.problem import ContractError, parse
from adagraph_nest.r07.v062_native_verifier import NativeProfile, NativeVerifier, _pack


SQUARE = [(0, 0), (2, 0), (2, 2), (0, 2)]
NOTCH = [(0, 0), (12, 0), (12, 12), (8, 12), (8, 3), (4, 3), (4, 12), (0, 12)]


def _json(obj):
    return json.dumps(obj, separators=(",", ":")).encode()


def _input(*shapes):
    return _json({
        "L": 6000, "W": 1500,
        "pieces": [
            {"id": str(i), "quantity": 1, **(
                {"radius": shape} if isinstance(shape, int) else {"vertices": shape}
            )}
            for i, shape in enumerate(shapes)
        ],
    })


def _candidate(first, second, *, first_set=1, second_set=1):
    return _json({"placements": [
        {"piece_id": str(i), "set_id": set_id, ("center" if len(shape) == 2 else "vertices"): shape}
        for i, (shape, set_id) in enumerate(zip((first, second), (first_set, second_set)))
    ]})


def _pose(polygon, x, y, angle=0.0):
    c, s = cos(angle), sin(angle)
    return [(round(x + a*c - b*s, 12), round(y + a*s + b*c, 12)) for a, b in polygon]


@pytest.fixture(scope="module")
def native():
    path = os.environ.get("AGN_V062_TEST_LIBRARY")
    if path is None:
        pytest.skip("set AGN_V062_TEST_LIBRARY to exercise the compiled C++ filter")
    result = NativeVerifier(path)
    assert result.available, result.unavailable_reason
    return result


def _compare(native, raw_input, raw, verdict=None, **kwargs):
    profile = NativeProfile()
    result = native.shadow(parse(raw_input), raw, profile=profile, **kwargs)
    assert result.agrees, (raw_input, raw, result, profile)
    assert not result.false_accept
    if verdict is not None:
        assert result.oracle.verdict == verdict
    return profile


def test_missing_or_unpinned_library_uses_reference(tmp_path):
    raw_input = _input(1, 1)
    raw = _candidate((1, 1), (4, 1))
    invalid_library = tmp_path / "not-a-library"
    invalid_library.write_bytes(b"irrelevant")
    for backend in (NativeVerifier(), NativeVerifier(tmp_path / "missing"),
                    NativeVerifier(invalid_library), NativeVerifier(invalid_library, expected_sha256="0" * 64)):
        profile = NativeProfile()
        assert not backend.available and backend.unavailable_reason
        assert backend.verify_raw(raw_input, raw, profile=profile) == exact.verify_bytes(parse(raw_input), raw)
        assert profile.reference_only


@pytest.mark.parametrize("raw_input", [
    b"\xff", b'{"L":6000,"L":6000,"W":1500,"pieces":[]}', _input(0),
    _input([(0, 0), (2, 2), (0, 2), (2, 0)]),
    _input([(0, 0), (2.0000001, 0), (2, 2), (0, 2)]),
])
def test_raw_input_reuses_contract_errors(raw_input):
    with pytest.raises(ContractError) as err:
        parse(raw_input)
    with pytest.raises(ContractError, match=str(err.value)):
        NativeVerifier().verify_raw(raw_input, b'{"placements":[]}')


@pytest.mark.parametrize("raw", [
    b"\xff", b'{"placements":[],"placements":[]}', b'{"placements":[{"set_id":false}]}',
    b'{"placements":[{"set_id":0,"piece_id":"0","center":[NaN,0]}]}',
    b'{"placements":[{"set_id":0,"piece_id":"0","center":[1e-4097,0]}]}',
    b'{"placements":[{"set_id":0,"piece_id":"0","center":[1,1]}]}',
    b'{"placements":[]}' + b" " * 600,
    _candidate((2, 2), (5, 2), first_set=-5, second_set=7),
])
def test_output_contract_and_byte_limit(native, raw):
    _compare(native, _input(1, 1), raw, "INVALID", max_bytes=512)


def test_empty_set_ids_score_and_fit_order(native):
    _compare(native, _input(1, 1), b'{"placements":[]}\n', "VALID")
    _compare(native, _input(1, 1), _candidate((2, 2), (5, 2), first_set=-99, second_set=-99), "VALID")
    _compare(native, _input(SQUARE, 1), _candidate([(5, 5)] * 4, (2, 2)), "UNKNOWN")
    _compare(native, _input(SQUARE, 1), _candidate(_pose(SQUARE, -0.000001, 5), (9, 9)), "VALID")
    _compare(native, _input(SQUARE, 1), _candidate(_pose(SQUARE, -0.000002, 5), (9, 9)), "INVALID")


def test_irrational_fit_boundary_uses_exact(native):
    diamond = [(5, 3.585786438), (6.414213562, 5), (5, 6.414213562), (3.585786438, 5)]
    center = b"8.414212562373095048801688724209698078569671875376948073176680"
    raw = _candidate(diamond, ("x", 5)).replace(b'"x"', center)
    # An axis-aligned tip near the exact sweep threshold may be pruned in
    # neighboring variants, but the straddling fit must remain UNKNOWN.
    profile = _compare(native, _input([(-1, -1), (1, -1), (1, 1), (-1, 1)], 1), raw, "UNKNOWN")
    assert profile.pairs_exact == 1


@pytest.mark.parametrize(("shapes", "positions"), [
    ((1, 1), ((10, 10), (12.2, 12.2))),
    ((SQUARE, 1), (_pose(SQUARE, 10, 10), (13.5, 13.5))),
    ((SQUARE, SQUARE), (_pose(SQUARE, 10, 10), _pose(SQUARE, 12.8, 12.8))),
])
def test_separated_nontrivial_pairs_use_native(native, shapes, positions):
    profile = _compare(native, _input(*shapes), _candidate(*positions), "VALID")
    assert profile.pairs_certified == 1 and profile.pairs_exact == 0


def test_concavity_containment_crossing_and_quantization_collapse(native):
    small = [(0, 0), (1, 0), (1, 1), (0, 1)]
    notch = _pose(NOTCH, 10, 10)
    profile = _compare(native, _input(NOTCH, small), _candidate(notch, _pose(small, 15.3, 15.3)), "VALID")
    assert profile.pairs_certified == 1
    profile = _compare(native, _input(NOTCH, SQUARE),
                       _candidate(notch, _pose(SQUARE, 14.99, 15.3)), "INVALID")
    assert profile.pairs_exact == 1
    for other in (_pose(small, 11, 11), _pose(small, 22, 12), _pose(small, 21.5, 12)):
        _compare(native, _input(NOTCH, small), _candidate(notch, other), "INVALID")
    bar1 = [(0, 0), (10, 0), (10, 1), (0, 1)]
    bar2 = [(0, 0), (1, 0), (1, 10), (0, 10)]
    _compare(native, _input(bar1, bar2), _candidate(_pose(bar1, 5, 10), _pose(bar2, 8, 7)), "INVALID")
    thin = [(0, 0), (4, 0), (4, 0.000001), (0, 0.000001)]
    _compare(native, _input(thin, 1), _candidate(_pose(thin, 10, 10, 0.62), (10, 13)), "VALID")


@pytest.mark.parametrize("seed", [6206, 6961, 19877])
def test_seeded_full_envelope_near_gaps(native, seed):
    rng = random.Random(seed)
    for _ in range(36):
        # Vary decimal phase, angle, type and the gap on each side of the
        # exact threshold. Raw coordinates remain the submitted wire values.
        phase = rng.choice([-0.0000009, 0.0000007, 0.01345])
        perturb = rng.choice([-0.05, -0.000005, -0.00000002, 0, 0.00000002, 0.000005, 0.05])
        theta = rng.choice([0, 0.18, 0.71, 1.57])
        x = rng.randint(10, 5980) + phase
        y = rng.randint(10, 1480) + phase
        model = rng.randrange(4)
        if model == 0:
            a = (x, y)
            b = (round(x + (3 - 0.000001 + perturb)*0.6, 12),
                 round(y + (3 - 0.000001 + perturb)*0.8, 12))
            shapes = (1, 1)
        elif model == 1:
            a = _pose(SQUARE, x, y, theta)
            corner = a[2]
            b = (round(corner[0] + (2 - 0.000001 + perturb)*0.6, 12),
                 round(corner[1] + (2 - 0.000001 + perturb)*0.8, 12))
            shapes = (SQUARE, 1)
        elif model == 2:
            a = _pose(NOTCH, x, y)
            b = _pose(SQUARE, x + 5 - 0.000001 + perturb, y + 5)
            shapes = (NOTCH, SQUARE)
        else:
            a = _pose(SQUARE, x, y, theta)
            b = _pose(SQUARE, x + 2.6 + perturb, y + 2.8, theta)
            shapes = (SQUARE, SQUARE)
        _compare(native, _input(*shapes), _candidate(a, b))


def test_coordinate_bounds_and_unsupported_status(native):
    f = Fraction
    huge = exact._Solid.from_points(((f(10**100), f(1)),), 1, f(0))
    assert _pack(huge) is None
    # Large perpendicular point/segment cross products exercise the widened
    # integer path with coordinates close to opposite corners of the sheet.
    diag = exact._Solid.from_points(((f(0), f(1500)), (f(6000), f(0)), (f(6000), f(1))), 0, f(0))
    corner = exact._Solid.from_points(((f(6000), f(1500)),), 1, f(0))
    gap = 2_000_002
    assert native._clear(_pack(diag), 3, _pack(corner), 1, gap) == 1
    assert native._clear(_pack(diag), 3, _pack(corner), 1, 2**32) == 0
    assert exact._gap_failure(diag, corner) is None
    assert native._clear(None, 3, _pack(corner), 1, gap) == 0
    assert native._clear(_pack(corner), 257, _pack(corner), 1, gap) == 0


def test_ffi_unrecognized_answer_uses_exact(native, monkeypatch):
    monkeypatch.setattr(native, "_clear", lambda *args: 2)
    profile = _compare(native, _input(1, 1), _candidate((10, 10), (12.9, 10)), "INVALID")
    assert profile.pairs_exact == 1 and profile.pairs_certified == 0


def test_opt_in_raw_input_uses_filter_and_exact_byte_result(native):
    raw_input = _input(1, 1)
    raw = _candidate((10, 10), (12.2, 12.2)) + b" "
    profile = NativeProfile()
    result = native.verify_raw(raw_input, raw, profile=profile)
    assert result == exact.verify_bytes(parse(raw_input), raw)
    assert profile.pairs_certified == 1
    with pytest.raises(ContractError, match="byte payload"):
        native.verify_raw(raw_input, raw, max_input_bytes=len(raw_input) - 1)


@pytest.mark.parametrize("seed", [5573, 36871, 25913])
def test_seeded_fitted_pair_homotopy_and_enclosures(native, seed):
    rng = random.Random(seed)
    profile = NativeProfile()
    tick = Fraction(1, 1_000_000)

    def check(operation, solids):
        try:
            operation(solids)
        except exact._GeometryFailure as exc:
            return exc.verdict, str(exc)
        return None

    for _ in range(200):
        # Rational rotation plus a sub-tick grid phase. Exercise closed walks
        # with edges which can collapse and directed fit-radius allowances.
        x = Fraction(rng.randint(5, 5980)) + tick * Fraction(rng.randrange(11), 11)
        y = Fraction(rng.randint(5, 1480)) + tick * Fraction(rng.randrange(13), 13)
        height = rng.choice([tick, Fraction(1, 3), Fraction(2)])
        outline = [(0, 0), (2, 0), (2, height), (0, height)]
        rotation = rng.choice([(1, 0), (Fraction(3, 5), Fraction(4, 5)), (0, 1)])
        c, s = rotation
        points = tuple((x + a*c - b*s, y + a*s + b*c) for a, b in outline)
        error = rng.choice([Fraction(0), tick/2, tick/13])
        a = exact._Solid.from_points(points, 0, error)
        # Offset around a corner in its two outward directions.
        clearance = 2 - tick + rng.choice([-100, -4, -1, 0, 1, 4, 100]) * tick / 3
        dx, dy = clearance * Fraction(3, 5), clearance * Fraction(4, 5)
        tx, ty = points[2]
        if rng.choice([False, True]):
            b = exact._Solid.from_points(((tx + c*dx - s*dy, ty + s*dx + c*dy),), 1, Fraction(0))
        else:
            translated = tuple((px + (tx - x) + dx/2, py + (ty - y) + dy/2) for px, py in points)
            b = exact._Solid.from_points(translated, 0, error)
        solids = [a, b] if rng.choice([False, True]) else [b, a]
        ref = check(lambda value: exact._check_gaps(value, None), solids)
        outcome = check(lambda value: native._check_gaps(value, profile), solids)
        assert outcome == ref, (seed, solids, ref, outcome)
    assert profile.pairs_certified >= 10
    assert profile.pairs_exact >= 10


def test_ffi_reported_error_uses_exact(native, monkeypatch):
    def fail(*args):
        raise OSError("simulated FFI error")

    monkeypatch.setattr(native, "_clear", fail)
    profile = _compare(native, _input(1, 1), _candidate((10, 10), (12.9, 10)), "INVALID")
    assert profile.ffi_failures == profile.pairs_exact == 1
