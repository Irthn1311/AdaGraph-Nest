from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import pytest

from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.verifier import verify_bytes


@pytest.mark.skipif(os.name != "nt", reason="Windows measured runner")
def test_replay_verifies_exact_bytes_and_retains_higher_incumbent(tmp_path, monkeypatch):
    src = Path(__file__).resolve().parents[2] / "src"
    monkeypatch.setenv("PYTHONPATH", str(src))
    problem_raw = b'{"L":6000,"W":1500,"pieces":[{"id":"disk","quantity":1,"radius":1}]}'
    higher = b'{"placements":[{"set_id":1,"piece_id":"disk","center":[1,1]},\n' \
             b'{"set_id":2,"piece_id":"disk","center":[4,1]}]}\n'
    lower = b'{"placements":[{"set_id":1,"piece_id":"disk","center":[1,1]}]}'
    overlap = higher.replace(b"[4,1]", b"[3,1]")
    paths = []
    for name, raw in (("problem", problem_raw), ("higher", higher), ("lower", lower), ("overlap", overlap)):
        path = tmp_path / f"{name}.json"
        path.write_bytes(raw)
        paths.append(str(path))
    output, trace = tmp_path / "emitted.json", tmp_path / "trace.jsonl"
    result = run_invocation(
        [sys.executable, "-m", "adagraph_nest.r07.replay", *paths, "--seconds", "3"],
        cwd=tmp_path, stdout_path=output, stderr_path=trace, wall_seconds=5,
        job_memory_limit_bytes=128 << 20,
    )
    assert result.status == "exited" and result.returncode == 0
    assert result.deadline_met and result.cleanup_confirmed
    assert output.read_bytes() == higher
    token = verify_bytes(parse(problem_raw), output.read_bytes())
    assert token.verdict == "VALID" and token.n == 2
    assert token.byte_sha256 == sha256(higher).hexdigest()
    events = [json.loads(line) for line in trace.read_text().splitlines()]
    assert [d["outcome"] for d in events if d["event"] == "verification"] == [
        "committed", "not_improved", "invalid",
    ]
