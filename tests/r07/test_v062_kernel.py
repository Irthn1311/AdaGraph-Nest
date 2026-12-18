import json
import math
import os
from pathlib import Path
from random import Random
from time import monotonic

import pytest

from adagraph_nest.r07.continuous import _Expired, _GAP, _Layout, _footprint, _wall_penalty
from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.v062_kernel import BatchProfile, Broadphase, run_d6_batch
from adagraph_nest.r07.verifier import verify_bytes


@pytest.fixture(params=["python", "native"])
def library(request):
    if request.param == "python":
        return None
    path = os.environ.get("AGN_V062_KERNEL_DLL")
    if not path:
        pytest.skip("AGN_V062_KERNEL_DLL not supplied")
    return Path(path)


def test_batch_preserves_order_skip_moves_and_cutoff(library):
    rng = Random(20)
    box = (0.0, 0.0, 1.0, 1.0)
    cases = [(x, 0.0, x + 1, 1.0) for x in (
        1 + _GAP, math.nextafter(1 + _GAP, 0), math.nextafter(1 + _GAP, math.inf),
    )]
    cases.extend((x, y, x + 2, y + 2) for x, y in
                 ((rng.uniform(-5, 5), rng.uniform(-5, 5)) for _ in range(1100)))
    index = Broadphase(len(cases), library)
    assert index.engine == ("native" if library else "python")
    for case in cases:
        index.append(case)
    cases[1000] = box
    index.update(1000, box)
    for probe in (box, *cases[::13]):
        expected = []
        for j, (a, b, c, d) in enumerate(cases):
            dx = max(0, probe[0] - c, a - probe[2])
            dy = max(0, probe[1] - d, b - probe[3])
            if dx * dx + dy * dy < _GAP**2 and j != 2:
                expected.append(j)
        assert index.hits(probe, skip=2, deadline=monotonic() + 1) == expected
    with pytest.raises(_Expired):
        index.hits(box, skip=-1, deadline=monotonic() - 1)


def test_batch_matches_proxy_on_initialization_and_moves(library):
    problem = parse(json.dumps({"L": 6000, "W": 1500, "pieces": [
        {"id": "disk", "radius": 10, "quantity": 2},
        {"id": "triangle", "vertices": [[0, 0], [14, 0], [1, 10]], "quantity": 1},
    ]}).encode())
    poses = [Pose(str(i), i % 2, 100 + 6 * i, 100 + (i % 3), 0, "test") for i in range(10)]
    vertices = [(), ((0., 0.), (14., 0.), (1., 10.))]
    deadline = monotonic() + 5
    legacy = _Layout(problem, poses.copy(), vertices, deadline)
    profile = BatchProfile(library)
    batch = profile.layout(problem, poses.copy(), vertices, deadline)
    assert legacy.pairs == batch.pairs
    for i in (9, 0, 8, 5):
        pose = Pose(str(i), i % 2, 100, 100, 0, "test")
        shape = _footprint(pose, vertices[i % 2], 10 if i % 2 == 0 else 0)
        wall = _wall_penalty(shape, problem)
        pairs = legacy.incident(i, shape, deadline)
        assert batch.incident(i, shape, deadline) == pairs
        legacy.move(i, pose, shape, wall, pairs, deadline)
        batch.move(i, pose, shape, wall, pairs, deadline)
    assert legacy.pairs == batch.pairs


def test_batch_search_requires_strict_geometry_and_independent_bytes(library):
    problem = parse(b'{"L":6000,"W":1500,"pieces":[{"id":"disk","radius":200,"quantity":2}]}')
    source = (Pose("x", 0, 200, 200, 0, "test"), Pose("y", 0, 600.9, 200, 0, "test"))
    assert verify_bytes(problem, serialize(problem, source)).verdict == "INVALID"
    profile = BatchProfile(library)
    poses = run_d6_batch(problem, target_k=1, deadline=monotonic() + 3, seed=7, source=source, profile=profile)
    exact = verify_bytes(problem, serialize(problem, poses))
    assert (exact.verdict, exact.n) == ("VALID", 1)
    assert profile.as_dict()["counts"][f"{'native' if library else 'python'}_layouts"] >= 1


def test_unavailable_library_falls_back(tmp_path):
    assert Broadphase(1, tmp_path / "missing.dll").engine == "python"
