from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

import pytest

from adagraph_nest.r07 import sota_native
from adagraph_nest.r07.problem import empty_output, parse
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


@pytest.fixture(params=("reference", "hybrid-fit"))
def native_library(request):
    if request.param == "reference":
        return None
    path = os.environ.get("AGN_V062_TEST_LIBRARY")
    if not path:
        pytest.skip("provide the local native verifier library for hybrid-fit admission")
    return Path(path).resolve(strict=True)


def test_stage_problem_preserves_fractional_displacements():
    original = SOURCE.replace(b"[573,15]", b"[573.023461,15]")
    staged = json.loads(sota_native._stage_problem(parse(original)))
    first, second, *_ = staged["pieces"][0]["vertices"]
    assert first == [0, 0] and second == [500.023461, 0]
    assert staged["pieces"][1]["radius"] == 50


def test_team_native_binary_and_windows_job_wrapper(problem_path, tmp_path, native_library):
    executable = os.environ.get("AGN_TEAM_NATIVE_EXE")
    if os.name != "nt" or not executable:
        pytest.skip("provide a local team solver build for the Windows native integration test")
    binary = Path(executable).resolve(strict=True)
    problem = parse(SOURCE)
    command = subprocess.run([binary, problem_path, "--seconds", "2", "--seed", "13", "--threads", "1", "--max-k", "3"],
                             capture_output=True, check=True, timeout=4)
    assert json.loads(command.stdout)["n"] == 3
    result = sota_native.search(problem_path, backend_path=binary, work_dir=tmp_path / "work",
                                seed=13, deadline=monotonic() + 6, native_library=native_library)
    token = verify_bytes(problem, result.raw)
    assert result.cleanup_confirmed and token.verdict == "VALID" and token.n == result.n >= 3
    if native_library is not None:
        receipts = list((tmp_path / "work").glob("team-native-*/verify-*/verifier-native.json"))
        assert receipts and all(json.loads(path.read_bytes())["effective_variant"] == "hybrid-fit" for path in receipts)


@pytest.mark.skipif(os.name != "nt", reason="independent Windows verifier Job")
def test_wrapper_does_not_admit_native_overlap(problem_path, tmp_path, monkeypatch, native_library):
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
                                seed=0, deadline=monotonic() + 5, native_library=native_library)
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
