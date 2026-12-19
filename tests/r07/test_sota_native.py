from dataclasses import replace
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

import pytest

from adagraph_nest.r07 import sota_native
from adagraph_nest.r07.problem import Pose, empty_output, parse, serialize
from adagraph_nest.r07.runner import InvocationResult
from adagraph_nest.r07.verifier import verify_bytes


SOURCE = b"""{"L":6000,"W":1500,"pieces":[
  {"id":"panel","quantity":2,"vertices":[[73,15],[573,15],[573,155],[273,155],[273,235],[73,235]]},
  {"id":"disk","quantity":1,"radius":50}
]}"""


@pytest.fixture
def problem_path(tmp_path):
    path = tmp_path / "set_000000.json"
    path.write_bytes(SOURCE)
    return path


def test_stage_problem_preserves_fractional_displacements():
    original = SOURCE.replace(b"[573,15]", b"[573.023461,15]")
    staged = json.loads(sota_native._stage_problem(parse(original)))
    first, second, *_ = staged["pieces"][0]["vertices"]
    assert first == [0, 0] and second == [500.023461, 0]
    assert staged["pieces"][1]["radius"] == 50


def test_team_native_binary_and_windows_job_wrapper(problem_path, tmp_path):
    executable = os.environ.get("AGN_TEAM_NATIVE_EXE")
    if os.name != "nt" or not executable:
        pytest.skip("provide a local team solver build for the Windows native integration test")
    binary = Path(executable).resolve(strict=True)
    problem = parse(SOURCE)
    command = subprocess.run([binary, problem_path, "--seconds", "2", "--seed", "13", "--threads", "1", "--max-k", "3"],
                             capture_output=True, check=True, timeout=4)
    assert json.loads(command.stdout)["n"] == 3
    result = sota_native.search(problem_path, backend_path=binary, work_dir=tmp_path / "work",
                                seed=13, deadline=monotonic() + 6)
    token = verify_bytes(problem, result.raw)
    assert result.cleanup_confirmed and token.verdict == "VALID" and token.n == result.n >= 3


@pytest.mark.skipif(os.name != "nt", reason="independent Windows verifier Job")
def test_wrapper_does_not_admit_native_overlap(problem_path, tmp_path, monkeypatch):
    def counterfeit(*args, cwd, stdout_path, stderr_path, **kwargs):
        pose = {"x": 100, "y": 100, "theta": 0}
        stdout_path.write_text(json.dumps({
            "n": 1, "poses": [pose | {"type_index": 0}] * 2 + [pose | {"type_index": 1}],
        }))
        at = monotonic()
        return InvocationResult((), str(cwd), str(stdout_path), str(stderr_path), at, at + 1, at + 1, at,
                                "exited", 221, 0, False, True, (), 0.0, 1024, 1, None, None)

    monkeypatch.setattr(sota_native, "run_invocation", counterfeit)
    result = sota_native.search(problem_path, backend_path=sys.executable, work_dir=tmp_path / "work",
                                seed=0, deadline=monotonic() + 5)
    assert result.raw == empty_output() and result.cleanup_confirmed


def test_unconfirmed_native_cleanup_does_not_launch_verifier(problem_path, tmp_path, monkeypatch):
    def incomplete(*args, cwd, stdout_path, stderr_path, **kwargs):
        at = monotonic()
        invocation = InvocationResult((), str(cwd), str(stdout_path), str(stderr_path), at, at + 1, at + 1, at,
                                      "timed_out", 221, None, True, True, (), None, None, 1, None, None)
        return replace(invocation, cleanup_confirmed=False)

    monkeypatch.setattr(sota_native, "run_invocation", incomplete)
    result = sota_native.search(problem_path, backend_path=sys.executable, work_dir=tmp_path / "work",
                                seed=0, deadline=monotonic() + 5)
    assert result.raw == empty_output() and not result.cleanup_confirmed


def test_expired_budget_returns_empty(problem_path, tmp_path):
    result = sota_native.search(problem_path, backend_path=sys.executable, work_dir=tmp_path / "work",
                                seed=0, deadline=monotonic() - 1)
    assert result.raw == empty_output() and result.cleanup_confirmed


def _native_binary() -> Path:
    executable = os.environ.get("AGN_TEAM_NATIVE_EXE")
    if os.name != "nt" or not executable:
        pytest.skip("provide a local team solver build for the Windows native integration test")
    return Path(executable).resolve(strict=True)


def _poses_from_native(payload: dict) -> tuple[Pose, ...]:
    return tuple(
        Pose(f"native:{i}", item["type_index"], float(item["x"]), float(item["y"]),
             float(item["theta"]), sota_native.ENGINE)
        for i, item in enumerate(payload["poses"])
    )


def test_native_gls_and_smart_swap_modes(problem_path):
    binary = _native_binary()
    problem = parse(SOURCE)
    for extra_args in (
        ["--gls-mode", "metr"],
        ["--gls-mode", "sparrow"],
        ["--gls-mode", "sparrow", "--swap-mode", "smart"],
    ):
        command = subprocess.run(
            [binary, problem_path, "--seconds", "2", "--seed", "13", "--threads", "1", "--max-k", "3", *extra_args],
            capture_output=True, check=True, timeout=10,
        )
        payload = json.loads(command.stdout)
        assert payload["n"] == 3
        poses = _poses_from_native(payload)
        token = verify_bytes(problem, serialize(problem, poses))
        assert token.verdict == "VALID" and token.n == 3


def test_native_invalid_gls_and_swap_modes_fail(problem_path):
    binary = _native_binary()
    for bad_args in (["--gls-mode", "unknown"], ["--swap-mode", "unknown"]):
        command = subprocess.run(
            [binary, problem_path, "--seconds", "1", "--seed", "13", "--threads", "1", "--max-k", "1", *bad_args],
            capture_output=True, timeout=10,
        )
        assert command.returncode != 0


def test_native_seed_layout_advances_and_blocks_echo(problem_path, tmp_path):
    binary = _native_binary()
    problem = parse(SOURCE)
    seed_payload = {
        "n": 1,
        "poses": [
            {"type_index": 0, "x": 300.0, "y": 10.0, "theta": math.pi / 2},
            {"type_index": 0, "x": 600.0, "y": 10.0, "theta": math.pi / 2},
            {"type_index": 1, "x": 1000.0, "y": 100.0, "theta": 0.0},
        ],
    }
    seed_token = verify_bytes(problem, serialize(problem, _poses_from_native(seed_payload)))
    assert seed_token.verdict == "VALID" and seed_token.n == 1
    seed_path = tmp_path / "seed.json"
    seed_path.write_text(json.dumps(seed_payload), encoding="utf-8")

    advance = subprocess.run(
        [binary, problem_path, "--seed-layout", str(seed_path), "--max-k", "3",
         "--seconds", "2", "--seed", "13", "--threads", "1"],
        capture_output=True, check=True, timeout=10,
    )
    advance_payload = json.loads(advance.stdout)
    assert advance_payload["n"] >= 2
    advance_token = verify_bytes(problem, serialize(problem, _poses_from_native(advance_payload)))
    assert advance_token.verdict == "VALID" and advance_token.n == advance_payload["n"]

    no_echo = subprocess.run(
        [binary, problem_path, "--seed-layout", str(seed_path), "--max-k", "1",
         "--seconds", "1", "--seed", "13", "--threads", "1"],
        capture_output=True, check=True, timeout=10,
    )
    no_echo_payload = json.loads(no_echo.stdout)
    assert no_echo_payload["n"] == 0 and no_echo_payload["poses"] == []


def test_native_seed_layout_accepts_tight_1mm_seed(problem_path, tmp_path):
    binary = _native_binary()
    problem = parse(SOURCE)
    seed_payload = {
        "n": 1,
        "poses": [
            {"type_index": 0, "x": 10.0, "y": 10.0, "theta": 0.0},
            {"type_index": 0, "x": 511.0002, "y": 10.0, "theta": 0.0},
            {"type_index": 1, "x": 1200.0, "y": 100.0, "theta": 0.0},
        ],
    }
    seed_token = verify_bytes(problem, serialize(problem, _poses_from_native(seed_payload)))
    assert seed_token.verdict == "VALID" and seed_token.n == 1
    seed_path = tmp_path / "tight_seed.json"
    seed_path.write_text(json.dumps(seed_payload), encoding="utf-8")

    command = subprocess.run(
        [binary, problem_path, "--seed-layout", str(seed_path), "--max-k", "2",
         "--seconds", "2", "--seed", "13", "--threads", "1"],
        capture_output=True, check=True, timeout=10,
    )
    payload = json.loads(command.stdout)
    assert payload["n"] == 2
    token = verify_bytes(problem, serialize(problem, _poses_from_native(payload)))
    assert token.verdict == "VALID" and token.n == 2
