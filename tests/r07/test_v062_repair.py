import json
import math
from time import monotonic

import pytest

from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.v062_repair import recover_source, run_repair
from adagraph_nest.r07.verifier import verify_bytes


def test_wire_recovery_preserves_ordered_polygon_orientation_and_disks():
    problem = parse(json.dumps({"L": 6000, "W": 1500, "pieces": [
        {"id": "T", "quantity": 1, "vertices": [[10, 20], [210, 20], [10, 120]]},
        {"id": "D", "quantity": 1, "radius": 300},
    ]}).encode())
    original = (Pose("t", 0, 400, 300, 3.31, "test"), Pose("d", 1, 1000, 400, 0, "test"))
    raw = serialize(problem, original)
    recovered = recover_source(problem, raw)
    assert all(math.isclose(new.theta_rad, old.theta_rad) for new, old in zip(recovered, original))
    assert (recovered[1].anchor_x_mm, recovered[1].anchor_y_mm) == (1000, 400)
    assert verify_bytes(problem, serialize(problem, recovered)).n == 1


@pytest.mark.parametrize("engine", ("D4", "D5", "D6"))
def test_frontier_search_keeps_source_separate(engine):
    problem = parse(b'{"L":6000,"W":1500,"pieces":[{"id":"disk","radius":350,"quantity":1}]}')
    raw = serialize(problem, (Pose("seed", 0, 3000, 500, 0, "test"),))
    source = recover_source(problem, raw)
    poses = run_repair(problem, target_k=2, deadline=monotonic() + 4, seed=3, source=source, engine=engine)
    verified = verify_bytes(problem, serialize(problem, poses))
    assert (verified.verdict, verified.n) == ("VALID", 2)
    assert source[0].anchor_x_mm == 3000
    assert verify_bytes(problem, raw).n == 1
    assert not run_repair(problem, target_k=2, deadline=monotonic() - 1, seed=3, source=source, engine=engine)


@pytest.mark.parametrize("engine", ("D4", "D5", "D6"))
def test_frontier_opens_a_strip_from_fragmented_disk_incumbent(engine):
    problem = parse(b'{"L":6000,"W":1500,"pieces":[{"id":"disk","radius":700,"quantity":1}]}')
    source = tuple(Pose(str(i), 0, x, 750, 0, "test") for i, x in enumerate((2050, 3950)))
    assert verify_bytes(problem, serialize(problem, source)).n == 2
    # Any third center would need horizontal clearance >1397 mm from both
    # fixed centers. The sheet leaves 1350 mm at either side and 1900 between.
    assert math.sqrt(1401**2 - 100**2) > 1397
    diagnostic = {}
    poses = run_repair(problem, target_k=3, deadline=monotonic() + 4, seed=3, source=source,
                       engine=engine, diagnostic=diagnostic)
    verified = verify_bytes(problem, serialize(problem, poses))
    assert diagnostic["rigid_source_changed"]
    assert (verified.verdict, verified.n) == ("VALID", 3)


@pytest.mark.parametrize("engine", ("D4", "D5"))
def test_trim_repairs_clearance_mismatch_without_modifying_source(engine):
    problem = parse(b'{"L":6000,"W":1500,"pieces":[{"id":"disk","radius":350,"quantity":1}]}')
    raw = serialize(problem, (Pose("a", 0, 1000, 500, 0, "test"),
                              Pose("b", 0, 1700.9999995, 500, 0, "test")))
    assert verify_bytes(problem, raw).n == 2
    source = recover_source(problem, raw)
    settings = dict(target_k=3, seed=3, source=source, engine=engine)
    assert not run_repair(problem, deadline=monotonic() + 5, operator="frontier", **settings)
    diagnostic = {}
    new = run_repair(problem, deadline=monotonic() + 5, operator="frontier-clean", diagnostic=diagnostic, **settings)
    assert diagnostic["trimmed_reference_poses"] == 1
    assert verify_bytes(problem, serialize(problem, new)).n == 3
    assert verify_bytes(problem, raw).n == 2
