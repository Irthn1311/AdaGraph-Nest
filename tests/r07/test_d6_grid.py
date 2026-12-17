from random import Random
from time import monotonic

from adagraph_nest.r07.continuous import _Layout, _footprint, run_d6
from adagraph_nest.r07.d6_grid import GridLayout
from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.verifier import verify_bytes


def test_grid_matches_base_incidents_through_moves_and_candidate_queries():
    r = Random(381)
    problem = parse(b'{"L":6000,"W":1500,"pieces":[{"id":"a","quantity":1,"radius":90}]}')
    poses = [Pose(str(i), 0, r.uniform(-200, 6200), r.uniform(-200, 1700), 0.0, "test") for i in range(90)]
    cutoff = monotonic() + 8
    full = _Layout(problem, poses.copy(), [()], cutoff)
    grid = GridLayout(problem, poses.copy(), [()], cutoff)
    assert grid.pairs == full.pairs
    for _ in range(70):
        i = r.randrange(len(poses))
        pose = Pose(str(i), 0, r.uniform(-200, 6200), r.uniform(-200, 1700), 0.0, "test")
        shape = _footprint(pose, (), 90)
        a = full.incident(i, shape, cutoff)
        b = grid.incident(i, shape, cutoff)
        assert list(a.items()) == list(b.items())
        full.move(i, pose, shape, 0, a, cutoff)
        grid.move(i, pose, shape, 0, b, cutoff)
        assert grid.pairs == full.pairs


def test_grid_matches_d6_base_bytes_for_non_timeout_case():
    problem = parse(b'{"L":6000,"W":1500,"pieces":[{"id":"a","quantity":4,"radius":95}]}')
    base = run_d6(problem, variant="base", target_k=2, seed=14, deadline=monotonic()+4)
    grid = run_d6(problem, variant="grid", target_k=2, seed=14, deadline=monotonic()+4)
    assert base and serialize(problem, grid) == serialize(problem, base)
    assert verify_bytes(problem, serialize(problem, grid)).n == 2
