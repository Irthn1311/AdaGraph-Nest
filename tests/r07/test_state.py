from dataclasses import replace
from fractions import Fraction

import pytest

from adagraph_nest.r07.problem import ContractError, Pose, parse
from adagraph_nest.r07.state import Delta, GeometryPolicy, apply_delta, snapshot


def test_T10_T28_snapshot_delta_counts_and_exact_parent():
    problem = parse(b"""{"L":6000,"W":1500,"pieces":[
        {"id":"A","quantity":2,"radius":1},
        {"id":"B","quantity":1,"radius":1},
        {"id":"C","quantity":1,"radius":1}]}""")
    policy = GeometryPolicy("sheet", (0, 0, problem.L, problem.W))
    poses = tuple(
        Pose(f"{i}-{j}", i, 4 * j + 1, 5 * i + 1, 0, "test")
        for i, count in enumerate((12, 5, 6))
        for j in range(count)
    )
    base = snapshot(problem, policy, poses, target_k=6, action_id="seed", geometry_status="VALID_IN_REGION")
    admission = Pose("extra", 1, 30, 6, 0, "test")
    expected = snapshot(
        problem, policy, poses[2:] + (admission,), target_k=6, action_id="repair", revision=1,
        base_digest=base.snapshot_digest,
    )
    delta = Delta(base.snapshot_digest, 0, ("0-0", "0-1"), (admission,), expected.snapshot_digest, "repair")
    result = apply_delta(problem, base, delta)
    assert result == expected
    assert base.counts == (12, 5, 6)
    assert result.deficits == (2, 0, 0)
    assert result.geometry_status == "UNKNOWN"
    with pytest.raises(ContractError, match="current parent"):
        apply_delta(problem, result, delta)
    with pytest.raises(ContractError, match="result digest"):
        apply_delta(problem, base, replace(delta, result_snapshot_digest="wrong"))
    variant = snapshot(problem, replace(policy, gap_mm=Fraction("1.01")), poses, target_k=6, action_id="seed")
    with pytest.raises(ContractError, match="current parent"):
        apply_delta(problem, variant, delta)
    with pytest.raises(ContractError, match="pose UID"):
        apply_delta(problem, base, replace(delta, admissions=(poses[-1],)))
