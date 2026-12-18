import json
import os
from pathlib import Path
import shutil
import subprocess
from time import monotonic

import pytest

from adagraph_nest.r07 import sota_native
from adagraph_nest.r07.problem import empty_output, parse
from adagraph_nest.r07.verifier import verify_bytes


pytestmark = pytest.mark.skipif(os.name != "posix" or not shutil.which("g++"), reason="uses POSIX g++")
SOURCE = b"""{"L":6000,"W":1500,"pieces":[
  {"id":"panel","quantity":2,"vertices":[[73,15],[573,15],[573,155],[273,155],[273,235],[73,235]]},
  {"id":"disk","quantity":1,"radius":50}
]}"""


@pytest.fixture(scope="module")
def solver():
    return sota_native.build_solver(deadline=monotonic() + 45)


def test_native_binary_and_wrapper(solver, tmp_path):
    path = tmp_path / "input.json"
    path.write_bytes(SOURCE)
    problem = parse(SOURCE)
    result = subprocess.run(
        [solver, path, "--seconds", "2", "--seed", "13", "--threads", "2", "--max-k", "3"],
        capture_output=True, check=True, timeout=4,
    )
    assert json.loads(result.stdout)["n"] == 3
    assert all(json.loads(line)["n"] <= 3 for line in result.stderr.splitlines())
    raw = sota_native.run_sota(problem, deadline=monotonic() + 4, threads=2)
    token = verify_bytes(problem, raw)
    assert token.verdict == "VALID" and token.n >= 3


def test_wrapper_rejects_native_overlap(solver, monkeypatch):
    problem = parse(SOURCE)

    class Completed:
        status = "exited"
        returncode = 0
        deadline_met = True

    def counterfeit(*args, stdout_path, **kwargs):
        pose = {"x": 100, "y": 100, "theta": 0}
        stdout_path.write_text(json.dumps({
            "n": 1, "poses": [pose | {"type_index": 0}] * 2 + [pose | {"type_index": 1}],
        }))
        return Completed()

    monkeypatch.setattr(sota_native, "run_invocation", counterfeit)
    raw = sota_native.run_sota(problem, deadline=monotonic() + 4, threads=2)
    assert raw == empty_output()


def test_expired_budget_returns_empty():
    assert sota_native.run_sota(parse(SOURCE), deadline=monotonic() - 1) == empty_output()
