from dataclasses import FrozenInstanceError, asdict
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from types import ModuleType

import pytest

from adagraph_nest.r07.problem import parse, waste_area_interval
from adagraph_nest.r07.verifier import MODEL_ID, VERIFIER_VERSION, VerificationProfile, verify_bytes

_BASELINE_SHA = "a230e717b09c562c78459e42d502432efc3bc991"


def _json(value):
    return json.dumps(value, separators=(",", ":")).encode("utf-8")


def _problem(*pieces):
    return parse(_json({"L": 6000, "W": 1500, "pieces": pieces}))


def _polygon(vertices, piece_id="poly", quantity=1):
    return {"id": piece_id, "quantity": quantity, "vertices": vertices}


def _circle(quantity=1):
    return {"id": "disk", "quantity": quantity, "radius": 1}


def _placed_polygon(vertices, piece_id="poly", set_id=1):
    return {"piece_id": piece_id, "set_id": set_id, "vertices": vertices}


def _placed_circle(x, y, set_id=1):
    return {"piece_id": "disk", "set_id": set_id, "center": [x, y]}


def _raw(*placements):
    return _json({"placements": placements})


def _box(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def _check(problem, raw, verdict, *, n=1, reason="", **kwargs):
    result = verify_bytes(problem, raw, **kwargs)
    assert result.verdict == verdict, result.diagnostic
    assert result.byte_sha256 == sha256(raw).hexdigest()
    assert result.problem_digest == problem.problem_digest
    assert result.model_id == MODEL_ID
    assert result.verifier_version == VERIFIER_VERSION
    if verdict == "VALID":
        assert result.n == n
        assert result.wa_interval == waste_area_interval(problem, n)
    else:
        assert result.n is None and result.wa_interval is None
        assert reason and reason in result.diagnostic
    return result


def test_empty_result_binds_exact_bytes_and_is_immutable():
    problem = _problem(_circle())
    raw = _raw()
    result = _check(problem, raw, "VALID", n=0, max_bytes=len(raw))
    equivalent = _check(problem, raw + b"\n", "VALID", n=0)
    assert result.byte_sha256 != equivalent.byte_sha256
    with pytest.raises(FrozenInstanceError):
        result.n = 3


def test_t01_ordered_nonzero_anchor_rotation():
    source = [(12, -7), (16, -7), (13, -4)]
    problem = _problem(_polygon(source))
    for theta in (math.pi / 2, math.pi / 2 + 0.127):
        c, s = math.cos(theta), math.sin(theta)
        rotated = [(round(10 + c * (x - 12) - s * (y + 7), 9),
                    round(10 + s * (x - 12) + c * (y + 7), 9)) for x, y in source]
        raw = _raw(_placed_polygon(rotated))
        _check(problem, raw, "VALID")

    mirrored = [(10 - (x - 12), 10 + (y + 7)) for x, y in source]
    scaled = [(10 + 1.1 * (x - 12), 10 + 1.1 * (y + 7)) for x, y in source]
    cyclic = rotated[1:] + rotated[:1]
    for transformed in (mirrored, scaled, cyclic):
        _check(problem, _raw(_placed_polygon(transformed)), "INVALID", reason="rigid fit residual")


def test_t01_zero_covariance_is_unknown():
    problem = _problem(_polygon([(0, 0), (4, 0), (1, 3)]))
    raw = _raw(_placed_polygon([(5, 5)] * 3))
    _check(problem, raw, "UNKNOWN", reason="no unique rotation")


@pytest.mark.parametrize(("x", "verdict"), [
    (4, "VALID"), (4.000002, "VALID"), (3.999999, "VALID"), (3.999998, "INVALID"),
])
def test_t02_analytic_circle_gap_and_wall(x, verdict):
    problem = _problem(_circle())
    raw = _raw(_placed_circle(1, 1, 3), _placed_circle(x, 1, 17))
    _check(problem, raw, verdict, n=2, reason="solid gap")


def test_t02_equality_at_oblique_gap_and_expanded_walls():
    problem = _problem(_circle())
    # Center difference is exactly (3/5, 4/5) times the required separation.
    raw = _raw(_placed_circle(2, 2, 1), _placed_circle(3.7999994, 4.3999992, 2))
    _check(problem, raw, "VALID", n=2)
    for x, y in ((0.999999, 0.999999), (5999.000001, 1499.000001)):
        _check(problem, _raw(_placed_circle(x, y)), "VALID")
    for x, y in ((0.999998, 1), (1, 0.999998), (5999.000002, 1), (1, 1499.000002)):
        _check(problem, _raw(_placed_circle(x, y)), "INVALID", reason="outside sheet wall")


@pytest.mark.parametrize("other", [
    _box(4, 4, 5, 5),   # Containment without an edge crossing.
    _box(8, 4, 9, 5),   # Collinear contact.
    _box(8, 8, 9, 9),   # Vertex contact.
    _box(4, 1, 5, 9),   # Crossing with the first vertex of each polygon outside the other.
])
def test_t03_polygon_pairs_are_closed_solids(other):
    first = _box(2, 2, 8, 8)
    problem = _problem(_polygon(first), _polygon(other, "other"))
    raw = _raw(_placed_polygon(first), _placed_polygon(other, "other"))
    _check(problem, raw, "INVALID", reason="solid gap")


@pytest.mark.parametrize(("x", "verdict"), [(3.5999994, "VALID"), (3.5999993, "INVALID")])
def test_polygon_corner_gap_at_judge_threshold(x, verdict):
    first = _box(2, 2, 3, 3)
    second = _box(x, 3.7999992, x + 1, 4.7999992)
    problem = _problem(_polygon(first), _polygon(_box(0, 0, 1, 1), "other"))
    raw = _raw(_placed_polygon(first), _placed_polygon(second, "other"))
    _check(problem, raw, verdict, reason="solid gap")


def test_r07_two_rectangles_fit_exact_wall_and_strict_gap():
    first = _box(0, 0, 2999.5, 1500)
    second = _box(3000.5, 0, 6000, 1500)
    problem = _problem(_polygon(first, quantity=2))
    _check(problem, _raw(_placed_polygon(first), _placed_polygon(second)), "VALID")


@pytest.mark.parametrize(("center", "verdict"), [
    ((6, 7), "VALID"),          # T15, exact 1 mm clearance on both sides of the notch.
    ((6.000001, 7), "VALID"),   # Exact judge-model threshold.
    ((6.01, 7), "INVALID"),
    ((2, 7), "INVALID"),       # T03, disk entirely contained in a branch of the U.
    ((4, 7), "INVALID"),       # T03, disk center on the polygon boundary.
])
def test_t03_t15_circle_in_concave_notch_and_solid(center, verdict):
    u = [(0, 0), (12, 0), (12, 12), (8, 12), (8, 3), (4, 3), (4, 12), (0, 12)]
    problem = _problem(_polygon(u), _circle())
    _check(problem, _raw(_placed_polygon(u), _placed_circle(*center)), verdict, reason="solid gap")


def test_t25_gap_checks_fitted_vertices_in_both_directions():
    problem = _problem(_polygon(_box(0, 0, 2, 2)), _circle())
    enlarged = _box(4.9999995, 5, 7.0000005, 7)
    shrunk = _box(5.0000005, 5, 6.9999995, 7)
    # Symmetric width changes retain the fit centroid and angle, so the fitted
    # right edge is always at x=7 even when the raw edge gives the opposite verdict.
    valid = _raw(_placed_polygon(enlarged), _placed_circle(8.999999, 6))
    invalid = _raw(_placed_polygon(shrunk), _placed_circle(8.99999875, 6))
    _check(problem, valid, "VALID")
    _check(problem, invalid, "INVALID", reason="solid gap")


def test_t25_wall_checks_fitted_vertices():
    problem = _problem(_polygon(_box(0, 0, 2, 2)))
    raw = _raw(_placed_polygon(_box(-0.0000015, 5, 1.9999995, 7)))
    _check(problem, raw, "VALID")
    raw = _raw(_placed_polygon(_box(-0.00000075, 5, 1.99999825, 7)))
    _check(problem, raw, "INVALID", reason="outside sheet wall")


def test_t25_irrational_rotation_near_gap_returns_unknown():
    problem = _problem(_polygon(_box(-1, -1, 1, 1)), _circle())
    diamond = [(5, 3.585786438), (6.414213562, 5), (5, 6.414213562), (3.585786438, 5)]
    raw = _raw(_placed_polygon(diamond), _placed_circle("x", 5))
    # The true right tip is 5+sqrt(2). Put the disk at separation 2-eps
    # from that tip to within 60 decimal places, inside the rational enclosure.
    raw = raw.replace(b'"x"', b"8.414212562373095048801688724209698078569671875376948073176680")
    _check(problem, raw, "UNKNOWN", reason="gap enclosure")
    _check(problem, _raw(_placed_polygon(diamond), _placed_circle(8.414212563, 5)), "VALID")
    _check(problem, _raw(_placed_polygon(diamond), _placed_circle(8.414212562, 5)),
           "INVALID", reason="solid gap")


@pytest.mark.parametrize(("height", "verdict"), [(0.000001, "VALID"), (0.000002, "INVALID")])
def test_t26_thin_mirror_is_judged_by_rotation_residual(height, verdict):
    source = _box(2, 0, 6, height)
    problem = _problem(_polygon(source))
    mirror = [(x, 1 - y) for x, y in source]
    _check(problem, _raw(_placed_polygon(mirror)), verdict, reason="rigid fit residual")


@pytest.mark.parametrize("raw", [
    b'{"placements":[],"placements":[]}',
    b'{"placements":[{"piece_id":"disk","set_id":true,"center":[1,1]}]}',
    b'{"placements":[{"piece_id":"disk","set_id":1,"center":[true,1]}]}',
    b'{"placements":[{"piece_id":"disk","set_id":1,"center":[NaN,1]}]}',
    b'{"placements":[{"piece_id":"disk","set_id":1,"center":[Infinity,1]}]}',
    b'{"placements":[{"piece_id":"other","set_id":1,"center":[1,1]}]}',
    b'{"placements":[{"piece_id":"disk","set_id":1}]}',
    b'\xff',
])
def test_t23_contract_failures_return_invalid(raw):
    _check(_problem(_circle()), raw, "INVALID", reason="output contract")


def test_t24_honors_exact_quotas_for_each_set_and_all_cross_set_gaps():
    problem = _problem(_circle(quantity=2))
    _check(problem, _raw(_placed_circle(1, 1, 5), _placed_circle(4, 1, 9)),
           "INVALID", reason="incomplete kit")
    raw = _raw(_placed_circle(1, 1, 5), _placed_circle(4, 1, 5),
               _placed_circle(10, 1, 9), _placed_circle(13, 1, 9))
    _check(problem, raw, "VALID", n=2)
    raw = _raw(_placed_circle(1, 1, 5), _placed_circle(4, 1, 5),
               _placed_circle(4, 1, 9), _placed_circle(13, 1, 9))
    _check(problem, raw, "INVALID", reason="solid gap")


def test_t27_byte_limit_is_forwarded_to_contract():
    raw = _raw()
    _check(_problem(_circle()), raw, "INVALID", reason="byte payload", max_bytes=len(raw) - 1)


def test_opt_in_profile_counts_reused_frames_and_early_exit():
    problem = _problem(_polygon(_box(0, 0, 1, 1)))
    profile = VerificationProfile()
    first = _placed_polygon(_box(2, 2, 3, 3))
    raw = _raw(first, _placed_polygon(_box(5, 2, 6, 3), set_id=2))
    assert verify_bytes(problem, raw, profile=profile) == verify_bytes(problem, raw)
    assert profile.placements_decoded == profile.wall_checks == profile.polygon_fits == 2
    assert profile.source_frames == 1
    assert profile.fit_vertices == 8
    assert profile.gap_checks == profile.narrowphase_ns == 0
    assert profile.score_ns > 0
    first_score_ns = profile.score_ns

    raw = _raw(first, _placed_polygon(_box(3.5, 2, 4.5, 3), set_id=2))
    _check(problem, raw, "INVALID", reason="solid gap", profile=profile)
    assert profile.source_frames == 2
    assert profile.wall_checks == profile.polygon_fits == 4
    assert profile.fit_vertices == 16
    assert profile.gap_checks == 1
    assert 0 < profile.narrowphase_ns <= profile.sweep_and_gap_ns
    assert profile.score_ns == first_score_ns

    bad_fit = _raw(_placed_polygon([(5, 5)] * 4))
    _check(problem, bad_fit, "UNKNOWN", reason="no unique rotation", profile=profile)
    assert profile.placements_decoded == 5
    assert profile.source_frames == 3
    assert profile.polygon_fits == 5
    assert profile.wall_checks == 4
    assert profile.fit_and_wall_ns > 0

    fit_ns = profile.fit_and_wall_ns
    parse_ns = profile.hash_and_parse_ns
    _check(problem, b"invalid", "INVALID", reason="output contract", profile=profile)
    assert profile.hash_and_parse_ns > parse_ns
    assert profile.fit_and_wall_ns == fit_ns


def _load_baseline():
    root = Path(__file__).resolve().parents[2]
    source_path = "src/adagraph_nest/r07/verifier.py"
    pathspec = f"{_BASELINE_SHA}:{source_path}"
    try:
        source = subprocess.check_output(["git", "show", pathspec], cwd=root, stderr=subprocess.PIPE)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip(f"pinned verifier source unavailable: {pathspec}")
    name = "adagraph_nest.r07._verifier_parity_baseline"
    module = ModuleType(name)
    sys.modules[name] = module
    exec(compile(source, pathspec, "exec"), module.__dict__)
    return module.verify_bytes


@pytest.fixture(scope="module")
def baseline_verify():
    return _load_baseline()


def _assert_exact_parity(baseline_verify, problem, raw, saved_token=None):
    old = asdict(baseline_verify(problem, raw))
    new = asdict(verify_bytes(problem, raw))
    assert old.pop("verifier_version") == "agn.r07.verifier.v1"
    assert new.pop("verifier_version") == VERIFIER_VERSION
    assert old == new
    if saved_token is not None:
        assert saved_token.pop("verifier_version") == "agn.r07.verifier.v1"
        assert json.loads(json.dumps(old, default=str)) == saved_token
    return new


@pytest.mark.parametrize(("x", "verdict"), [
    (b"8.414212562", "INVALID"),
    (b"8.414212562373095048801688724209698078569671875376948073176680", "UNKNOWN"),
    (b"8.414212563", "VALID"),
])
def test_pinned_parity_reused_rotated_type_near_irrational_gap(baseline_verify, x, verdict):
    problem = _problem(_polygon(_box(-1, -1, 1, 1)), _circle())
    diamond = [(5, 3.585786438), (6.414213562, 5), (5, 6.414213562), (3.585786438, 5)]
    raw = _raw(
        _placed_polygon(_box(5997.000001, 1498.000001, 5999.000001, 1500.000001), set_id=2),
        _placed_polygon(diamond), _placed_circle("x", 5), _placed_circle(5990, 1490, 2),
    ).replace(b'"x"', x)
    assert _assert_exact_parity(baseline_verify, problem, raw)["verdict"] == verdict


@pytest.mark.parametrize(("left", "right", "verdict"), [
    (b"4.999999000000000000000000000001", b"7.250000999999999999999999999999", "VALID"),
    (b"4.999999", b"7.250001", "VALID"),
    (b"4.999998999999999999999999999999", b"7.250001000000000000000000000001", "INVALID"),
])
def test_pinned_parity_at_exact_rigidity_threshold(baseline_verify, left, right, verdict):
    problem = _problem(_polygon(_box(0.1, 0.2, 2.35, 3.2)))
    raw = _raw(_placed_polygon(_box("left", 5, "right", 8)))
    raw = raw.replace(b'"left"', left).replace(b'"right"', right)
    result = _assert_exact_parity(baseline_verify, problem, raw)
    assert result["verdict"] == verdict
    if verdict == "INVALID":
        assert "rigid fit residual" in result["diagnostic"]


def _saved_candidates(campaign):
    for token in sorted(campaign.glob("conditioned-*/*/verifier-token.json")):
        yield token.parents[1] / "problem.json", token.with_name("candidate.json"), token
    for suite in ("anytime-results", "native-boundary-results"):
        for token in sorted(campaign.glob(f"{suite}/runs/*/verify-0001/token.json")):
            yield token.parents[1] / "input.json", token.with_name("candidate.json"), token


def test_pinned_parity_on_saved_campaign(baseline_verify):
    campaign = os.environ.get("AGN_R07_I4_I5_CAMPAIGN")
    if not campaign:
        pytest.skip("set AGN_R07_I4_I5_CAMPAIGN to the saved I4-I5-R07 directory")
    cases = list(_saved_candidates(Path(campaign)))
    assert cases, f"no saved verifier tokens under {campaign}"
    for source, candidate, token in cases:
        saved = json.loads(token.read_bytes())
        try:
            _assert_exact_parity(baseline_verify, parse(source.read_bytes()), candidate.read_bytes(), saved)
        except AssertionError as exc:
            raise AssertionError(f"verifier parity failure at {candidate}") from exc
    print(f"Checked {len(cases)} saved candidates against baseline and archived tokens")
