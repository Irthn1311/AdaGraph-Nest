from fractions import Fraction
from math import pi

import pytest

from adagraph_nest.r07.problem import (
    ContractError, Pose, empty_output, parse, parse_output, serialize, waste_area_interval,
)


MIXED = b"""{"L":6000,"W":1500,"pieces":[
    {"id":"P","quantity":2,"vertices":[[10,20],[16,20],[10,24]]},
    {"id":"C","quantity":1,"radius":2}]}"""


def test_canonical_identity_and_area():
    problem = parse(MIXED)
    formatted = parse(MIXED.replace(b"10,20", b"1e1,20.000000"))
    assert problem.source_sha256 != formatted.source_sha256
    assert problem.problem_digest == formatted.problem_digest
    shifted_order = parse(MIXED.replace(b"[10,20],[16,20],[10,24]", b"[16,20],[10,24],[10,20]"))
    assert problem.problem_digest != shifted_order.problem_digest
    lower, upper = problem.a_kit_interval
    assert Fraction("36.566") < lower < upper < Fraction("36.567")
    assert waste_area_interval(problem, 2) == (9_000_000 - 2 * upper, 9_000_000 - 2 * lower)


@pytest.mark.parametrize("bad", [
    MIXED.replace(b'"W":1500', b'"W":1500,"W":1500'),
    MIXED.replace(b'"radius":2', b'"radius":true'),
    MIXED.replace(b'"radius":2', b'"radius":NaN'),
    MIXED.replace(b'"quantity":2', b'"quantity":2.0'),
    MIXED.replace(b'"id":"C"', b'"id":"P"'),
    MIXED.replace(b"[16,20]", b"[16.0000001,20]"),
    MIXED.replace(b"[10,20],[16,20],[10,24]", b"[10,20],[10,24],[16,20]"),
    MIXED.replace(b"[10,20],[16,20],[10,24]", b"[0,0],[4,4],[0,4],[3,0]"),
    MIXED.replace(b"[10,20],[16,20],[10,24]", b"[0,0],[4,0],[2,0],[4,4],[0,4]"),
])
def test_T23_malformed_problem(bad):
    with pytest.raises(ContractError):
        parse(bad)


def test_collinear_vertices_are_preserved():
    raw = MIXED.replace(b"[10,20],[16,20]", b"[10,20],[11,20],[16,20]")
    assert len(parse(raw).pieces[0].vertices) == 4


def test_T01_T24_mixed_output_shape_and_exact_quota():
    problem = parse(MIXED)
    poses = [
        Pose("p1", 0, 1, 1, 0, "fixture"),
        Pose("p2", 0, 20, 2, pi / 2, "fixture"),
        Pose("c1", 1, 35, 20, 0, "fixture"),
    ]
    raw = serialize(problem, poses)
    first, second, circle = parse_output(problem, raw)
    assert first.vertices == ((1, 1), (7, 1), (1, 5))
    for actual, expected in zip(second.vertices, ((20, 2), (20, 8), (16, 2))):
        assert actual == pytest.approx(expected, abs=1e-12, rel=0)
    assert circle.center == (35, 20)
    assert {p.set_id for p in parse_output(problem, raw.replace(b'"set_id":1', b'"set_id":9'))} == {9}
    assert serialize(problem, []) == empty_output()
    assert parse_output(problem, empty_output()) == ()
    with pytest.raises(ContractError, match="complete kit counts"):
        serialize(problem, poses[:-1])
    with pytest.raises(ContractError, match="incomplete kit"):
        parse_output(problem, b'{"placements":[{"set_id":1,"piece_id":"C","center":[35,20]}]}')
    for bad in (
        raw.replace(b'"set_id":1', b'"set_id":true'),
        raw.replace(b'"center":[35,20]', b'"radius":2'),
        raw.replace(b'"piece_id":"C"', b'"piece_id":0'),
        raw.replace(b'"center":[35,20]', b'"center":[Infinity,20]'),
        raw.replace(b'"piece_id":"C"', b'"piece_id":"C","piece_id":"C"'),
    ):
        with pytest.raises(ContractError):
            parse_output(problem, bad)
