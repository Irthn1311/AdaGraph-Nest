import json

import pytest

from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.v061_factorial import ENGINE_FLAGS, FactorialSolver


@pytest.mark.parametrize("engine", ENGINE_FLAGS)
def test_rotation_and_flags_are_separate(engine):
    solver = object.__new__(FactorialSolver)
    solver.problem = parse(b'{"L":6000,"W":1500,"pieces":[{"id":"p","quantity":2,'
                           b'"vertices":[[0,0],[60,0],[60,10],[0,10]]},{"id":"c","quantity":1,"radius":3}]}')
    solver.flags = ENGINE_FLAGS[engine]
    solver.rotation = "continuous"
    continuous, flags = solver._native_recipe(3, "orthogonal")
    solver.rotation = "cardinal"
    cardinal, fixed_flags = solver._native_recipe(3, "auto")
    assert flags == fixed_flags == ENGINE_FLAGS[engine]
    a, b = json.loads(continuous), json.loads(cardinal)
    assert [item["copies"] for item in a["item_types"]] == [6, 3]
    assert [item["end"] for item in a["item_types"][0].pop("allowed_rotations")] == [360]
    assert [item["end"] for item in b["item_types"][0].pop("allowed_rotations")] == [0, 90, 180, 270]
    assert a == b
