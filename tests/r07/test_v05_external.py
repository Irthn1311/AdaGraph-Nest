"""Focused native comparator checks. Native probes use the optional W4 executable pins."""

from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sys
from threading import Event, Thread
from time import monotonic

import pytest

from adagraph_nest.r07 import v05_external
from adagraph_nest.r07.benchmark import _solver_trace
from adagraph_nest.r07.problem import ContractError, Pose, parse, serialize
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.v05_native_certificate import (
    balanced_subset, counts, packing_knapsack_instance, packing_knapsack_poses, strip_subset,
)
from adagraph_nest.r07.verifier import verify_bytes


def _input(*pieces):
    return json.dumps({"L": 6000, "W": 1500, "pieces": pieces}).encode()


EXACT_RECT = _input({"id": "r", "quantity": 1,
                    "vertices": [[0, 0], [2999.5, 0], [2999.5, 1500], [0, 1500]]})
EXACT_DISK = _input({"id": "c", "quantity": 1, "radius": 750})
MIXED = _input(
    {"id": "g", "quantity": 1,
     "vertices": [[12, 13], [1412, 13], [1412, 813], [1012, 813], [1012, 1213], [12, 1213]]},
    {"id": "d", "quantity": 2, "radius": 500},
)


def _certificate(*items):
    return json.dumps({"bins": [{"copies": 1, "id": 0, "items": items}]}).encode()


def _native_pose(i, x, y, *, angle=0, mirror=False):
    return {"id": i, "x": x, "y": y, "angle": angle, "mirror": mirror}


def test_knapsack_instance_and_import_preserve_gap_type_supply_and_continuous_angles():
    problem = parse(MIXED)
    instance = json.loads(packing_knapsack_instance(problem, 3, 1.0))
    assert instance["objective"] == "knapsack"
    assert instance["parameters"]["item_item_minimum_spacing"] == 1.0
    assert instance["bin_types"][0]["item_bin_minimum_spacing"] == 0
    polygon, disk = instance["item_types"]
    assert polygon["allowed_rotations"] == [{"start": 0, "end": 360, "mirror": False}]
    assert polygon["copies"] == 3
    assert disk == {"copies": 6, "type": "circle", "radius": 500}
    original = packing_knapsack_poses(problem, 3, _certificate(
        _native_pose(0, 1200, 25, angle=0.25), _native_pose(1, 3400, 600),
        _native_pose(1, 4450, 600, angle=60), _native_pose(1, 5500, 600),
    ))
    assert counts(problem, original) == [1, 3]
    assert original[0].theta_rad == math.radians(0.25)
    assert original[2].theta_rad == 0
    candidate = balanced_subset(problem, original)
    assert candidate == original[:3]
    verification = verify_bytes(problem, serialize(problem, candidate))
    assert (verification.verdict, verification.n) == ("VALID", 1)


@pytest.mark.parametrize("items", [
    [_native_pose(0, 0, 0, mirror=True)],
    [_native_pose(True, 0, 0)],
    [_native_pose(0, 0, 0), _native_pose(0, 0, 0)],
])
def test_knapsack_rejects_unsupported_or_excess_placements(items):
    with pytest.raises(ContractError):
        packing_knapsack_poses(parse(MIXED), 1, _certificate(*items))


def test_positive_native_item_count_without_a_kit_has_no_adapted_credit():
    problem = parse(MIXED)
    poses = packing_knapsack_poses(problem, 2, _certificate(_native_pose(1, 500, 500)))
    assert counts(problem, poses) == [0, 1]
    assert balanced_subset(problem, poses) == ()


def test_latest_complete_certificate_survives_interrupted_native_overwrite(tmp_path):
    path = tmp_path / "backend-result.json"
    raw = json.dumps(json.loads(_certificate(_native_pose(0, 700, 800))), indent=4).encode()
    path.write_bytes(raw)
    snapshot = []
    stop = Event()
    watcher = Thread(target=v05_external._watch_certificate, args=(path, stop, snapshot))
    watcher.start()
    try:
        guard = Event()
        deadline = monotonic() + 4
        while not snapshot and monotonic() < deadline:
            guard.wait(0.03)
        assert snapshot == [raw]
        path.write_bytes(raw[:len(raw) // 2])
        guard.wait(0.4)
        assert snapshot == [raw]
    finally:
        stop.set()
        watcher.join()


def test_strip_projection_requires_a_common_vertical_window_and_original_disks():
    problem = parse(_input({"id": "A", "quantity": 1, "radius": 400},
                           {"id": "B", "quantity": 1, "radius": 400}))
    poses = (
        Pose("a", 0, 400, 400, 0.0, "strip"), Pose("b", 1, 1300, 400, 0.0, "strip"),
        Pose("tall-a", 0, 2200, 1140, 0.0, "strip"), Pose("far-b", 1, 8500, 1140, 0.0, "strip"),
    )
    candidate = strip_subset(problem, poses, monotonic() + 1)
    assert tuple(pose.uid for pose in candidate) == ("a", "b")
    assert verify_bytes(problem, serialize(problem, candidate)).n == 1
    assert strip_subset(problem, (poses[0], poses[-1]), monotonic() + 1) == ()


@pytest.mark.parametrize(("mode", "raw", "target_k", "expected"), [
    ("packing-fixed", EXACT_RECT, 2, {2}),
    ("packing-fixed", EXACT_DISK, 1, {1}),
    ("packing-fixed", MIXED, 1, {1}),
    ("packing-knapsack", MIXED, None, {1}),
    ("spyrrow-strip", EXACT_RECT, None, {1, 2}),
    ("spyrrow-strip", MIXED, None, {1, 2}),
])
def test_pinned_native_cli_under_outer_job(mode, raw, target_k, expected, tmp_path):
    key = "AGN_R07_D3_PYTHON" if mode == "spyrrow-strip" else "AGN_R07_D2_EXE"
    executable = os.environ.get(key)
    if not executable:
        pytest.skip(f"{key} is unset")
    input_path = tmp_path / "problem.json"
    input_path.write_bytes(raw)
    args = v05_external._isolated_python(Path(sys.executable), "v05_external", "main")
    args += [str(input_path), "--seconds", "5", "--seed", "42", "--mode", mode,
             "--work-dir", str(tmp_path / "work"), "--backend-path", executable]
    if target_k is not None:
        args += ["--target-k", str(target_k)]
    stdout, stderr = tmp_path / "stdout.bin", tmp_path / "stderr.log"
    invocation = run_invocation(args, cwd=tmp_path, stdout_path=stdout, stderr_path=stderr,
                                wall_seconds=7, job_memory_limit_bytes=768 << 20)
    assert invocation.deadline_met and invocation.returncode == 0 and invocation.cleanup_confirmed
    (receipt_path,) = (tmp_path / "work").glob("*/receipt.json")
    receipt = json.loads(receipt_path.read_bytes())
    independent = verify_bytes(parse(raw), stdout.read_bytes())
    assert independent.verdict == "VALID" and independent.n in expected, receipt
    assert sha256(stdout.read_bytes()).hexdigest() == receipt["output_sha256"]
    assert receipt["output_n"] == receipt["projection"]["proposed_kits"] == independent.n
    native = receipt["native"]
    assert native["invocation"]["cleanup_confirmed"]
    assert native["certificate_sha256"] == sha256((receipt_path.parent / "backend-result.json").read_bytes()).hexdigest()
    if mode == "packing-knapsack":
        assert native["certificate_area_profit_estimate"] > 0
        assert sum(native["counts_by_type"]) >= independent.n * 3
    if mode == "spyrrow-strip":
        assert native["strip_width_mm"] > 0
        assert receipt["backend"]["extension_sha256"] == v05_external.native_engines.SPYRROW_BINARY_SHA256
    timeline = _solver_trace(stderr, tmp_path / "timeline.jsonl", invocation, independent.byte_sha256, independent.n)
    assert timeline["trace_gain_chain"] == "consistent"
    assert timeline["time_to_first_gain_outer_seconds_reported"] > 0
