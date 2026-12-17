from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from time import monotonic

import pytest

from adagraph_nest.r07 import isolated_verify
from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.runner import run_invocation


pytestmark = pytest.mark.skipif(os.name != "nt", reason="requires Windows Job Objects")
_PROBLEM = b'{"L":6000,"W":1500,"pieces":[{"id":"c","quantity":1,"radius":1}]}'


@pytest.fixture
def isolate(tmp_path, monkeypatch):
    source = Path(__file__).resolve().parents[2] / "src"
    monkeypatch.setenv("PYTHONPATH", str(source))
    problem_file = tmp_path / "problem.json"
    problem_file.write_bytes(_PROBLEM)
    return isolated_verify.IsolatedVerifier(problem_file, tmp_path, 128 << 20)


def test_isolated_verifier_checks_exact_bytes(isolate, tmp_path):
    raw = b'{"placements":[{"set_id":1,"piece_id":"c","center":[1,1]}]}\n'
    result = isolate(parse(_PROBLEM), raw, 1024, monotonic() + 3)
    assert result.verdict == "VALID" and result.n == 1
    assert result.byte_sha256 == sha256(raw).hexdigest()
    invocation = json.loads((tmp_path / "verify-0001/invocation.json").read_bytes())
    assert invocation["cleanup_confirmed"] and invocation["deadline_met"]


def test_hung_verifier_process_is_terminated_and_reaped(isolate, tmp_path, monkeypatch):
    def hung_verifier(argv, **settings):
        return run_invocation([sys.executable, "-c", "import time; time.sleep(15)"], **settings)

    monkeypatch.setattr(isolated_verify, "run_invocation", hung_verifier)
    with pytest.raises(TimeoutError):
        isolate(parse(_PROBLEM), b'{"placements":[]}', 1024, monotonic() + 1)
    invocation = json.loads((tmp_path / "verify-0001/invocation.json").read_bytes())
    assert invocation["status"] == "timed_out"
    assert invocation["termination_requested"] and invocation["cleanup_confirmed"]
