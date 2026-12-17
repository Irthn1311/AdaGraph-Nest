from collections import Counter
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

import pytest

from adagraph_nest.r07 import construction, continuous
from adagraph_nest.r07.framing import read_proposal_body, read_proposal_header
from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.search_geometry import SearchGeometry
from adagraph_nest.r07.state import GeometryPolicy
from adagraph_nest.r07.verifier import verify_bytes


_ENGINES = [
    ("D0", construction.run_d0, construction),
    ("D1", construction.run_d1, construction),
    ("D6", continuous.run_d6, continuous),
]


def _input(*pieces):
    return json.dumps({"L": 6000, "W": 1500, "pieces": pieces}).encode()


def _assert_target(problem, poses, target, raw=None):
    assert Counter(pose.type_index for pose in poses) == {
        i: target * piece.quantity for i, piece in enumerate(problem.pieces)
    }
    assert len({pose.uid for pose in poses}) == len(poses)
    geometry = SearchGeometry(problem, GeometryPolicy("sheet", (0, 0, problem.L, problem.W)))
    shapes = [geometry.transformed(pose) for pose in poses]
    for i, shape in enumerate(shapes):
        assert geometry.wall(shape) == "COMPATIBLE"
        assert all(geometry.relation(shape, other) == "COMPATIBLE" for other in shapes[:i])
    if raw is None:
        raw = serialize(problem, poses)
    else:
        assert raw == serialize(problem, poses)
    result = verify_bytes(problem, raw)
    assert result.verdict == "VALID", result.diagnostic
    assert result.n == target


@pytest.mark.parametrize("engine,run", [(engine, run) for engine, run, _ in _ENGINES],
                         ids=[engine for engine, _, _ in _ENGINES])
def test_worker_transfers_canonical_mixed_layout_across_two_increases(tmp_path, monkeypatch, engine, run):
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[2] / "src"))
    raw_input = _input(
        {"id": "tri", "quantity": 2, "vertices": [[2, 3], [59, 4], [10, 50]]},
        {"id": "disk", "quantity": 1, "radius": 5},
    )
    input_path = tmp_path / "input.json"
    input_path.write_bytes(raw_input)
    problem = parse(raw_input)
    previous = ()
    source_args = []
    for target in (1, 2, 3):
        sandbox = tmp_path / str(target)
        sandbox.mkdir()
        child = subprocess.run(
            [sys.executable, "-m", "adagraph_nest.r07.engine_worker", str(input_path),
             "--engine", engine, "--target-k", str(target), "--seed", "17",
             "--action-id", str(target), "--deadline", str(monotonic() + 5), *source_args],
            cwd=sandbox, capture_output=True, timeout=7,
        )
        assert child.returncode == 0 and child.stdout, child.stderr
        stream = BytesIO(child.stdout)
        header = read_proposal_header(stream)
        assert header.action_id == target and header.problem_digest == problem.problem_digest
        raw = read_proposal_body(stream, header.byte_length)
        assert header.byte_sha256 == sha256(raw).hexdigest()

        path = sandbox / "proposal-snapshot.json"
        record = json.loads(path.read_bytes())
        assert (record["engine"], record["target_k"]) == (engine, target)
        poses = tuple(Pose(**entry) for entry in record["poses"])
        _assert_target(problem, poses, target, raw)
        if previous:
            retained = poses[:len(previous)]
            assert [p.uid for p in retained] == [p.uid for p in previous]
            if engine == "D6":
                assert [p.type_index for p in retained] == [p.type_index for p in previous]
                assert any(old == new for old, new in zip(previous, retained))
            else:
                assert retained == previous
            cold = run(problem, target_k=target, seed=17, deadline=monotonic() + 3)
            _assert_target(problem, cold, target)
        previous = poses
        source_args = ["--source-snapshot", str(path)]


@pytest.mark.parametrize("run,module", [(run, module) for _, run, module in _ENGINES],
                         ids=[engine for engine, _, _ in _ENGINES])
@pytest.mark.parametrize("advance_to", [6.0, 11.0], ids=["warm-cutoff", "action-deadline"])
def test_warm_cutoff_uses_cold_fallback_only_while_action_is_live(monkeypatch, run, module, advance_to):
    problem = parse(_input({"id": "disk", "quantity": 1, "radius": 5}))
    source = (Pose("previous", 0, 200.0, 200.0, 0.0, "test"),)
    _assert_target(problem, source, 1)
    clock = [1.0]
    monkeypatch.setattr(module, "monotonic", lambda: clock[0])
    cold = run(problem, target_k=2, deadline=11.0, seed=17)
    _assert_target(problem, cold, 2)

    wall = SearchGeometry.wall
    source_bbox = (195, 195, 205, 205)

    def slow_source_check(self, shape, **kwargs):
        if shape.bbox == source_bbox:
            clock[0] = advance_to
        return wall(self, shape, **kwargs)

    monkeypatch.setattr(SearchGeometry, "wall", slow_source_check)
    result = run(problem, target_k=2, deadline=11.0, seed=17, source=source)
    assert clock[0] == advance_to
    assert result == (cold if advance_to == 6.0 else ())


@pytest.mark.parametrize("engine,run", [(engine, run) for engine, run, _ in _ENGINES],
                         ids=[engine for engine, _, _ in _ENGINES])
def test_previous_bytes_valid_under_checker_epsilon_still_need_strict_search_recheck(engine, run):
    problem = parse(_input({"id": "disk", "quantity": 1, "radius": 5}))
    source = (
        Pose("previous-a", 0, 5.0, 5.0, 0.0, "test"),
        Pose("previous-b", 0, 15.9999995, 5.0, 0.0, "test"),
    )
    token = verify_bytes(problem, serialize(problem, source))
    assert token.verdict == "VALID" and token.n == 2
    geometry = SearchGeometry(problem, GeometryPolicy("sheet", (0, 0, problem.L, problem.W)))
    assert geometry.relation(*(geometry.transformed(pose) for pose in source)) == "CONFLICT"

    poses = run(problem, target_k=3, deadline=monotonic() + 3, seed=17, source=source)
    _assert_target(problem, poses, 3)
    if engine == "D6":
        assert [p.uid for p in poses[:2]] == [p.uid for p in source]
        assert poses[:2] != source
    else:
        cold = run(problem, target_k=3, deadline=monotonic() + 3, seed=17)
        assert poses == cold


@pytest.mark.parametrize("run", [construction.run_d0, construction.run_d1])
def test_blocking_clean_source_falls_back_to_exact_contact_cold_layout(run):
    problem = replace(parse(_input({"id": "disk", "quantity": 1, "radius": 1})), L=5, W=2)
    source = (Pose("centered", 0, 2.5, 1.0, 0.0, "test"),)
    _assert_target(problem, source, 1)
    # The only pair that fits has centers at (1,1) and (4,1).
    cold = run(problem, target_k=2, deadline=monotonic() + 2, seed=17)
    warm = run(problem, target_k=2, deadline=monotonic() + 2, seed=17, source=source)
    _assert_target(problem, warm, 2)
    assert warm == cold
    assert sorted(pose.anchor_x_mm for pose in warm) == [1.0, 4.0]


def test_d1_rebuilds_motif_bank_for_cold_deficits_after_blocked_warm_attempt(monkeypatch):
    problem = replace(parse(_input(
        {"id": "a", "quantity": 1, "radius": 1},
        {"id": "b", "quantity": 1, "radius": 1},
    )), L=12, W=2)
    source = (Pose("old-a", 0, 2.5, 1.0, 0.0, "test"), Pose("old-b", 1, 9.5, 1.0, 0.0, "test"))
    _assert_target(problem, source, 1)
    # The fixed source leaves room for only one additional disk, between x=5.5 and x=6.5.
    discover = construction._Construction.discover
    calls = []

    def record_discovery(self, deficits):
        bank = discover(self, deficits)
        calls.append((tuple(deficits), len(bank)))
        return bank

    cold = construction.run_d1(problem, target_k=2, deadline=monotonic() + 2, seed=17)
    monkeypatch.setattr(construction._Construction, "discover", record_discovery)
    warm = construction.run_d1(problem, target_k=2, deadline=monotonic() + 2, seed=17, source=source)
    _assert_target(problem, warm, 2)
    assert warm == cold
    assert calls == [((1, 1), 1), ((2, 2), 3)]
