from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import pytest

from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.verifier import verify_bytes


@pytest.mark.skipif(os.name != "nt", reason="requires Windows Job Objects")
def test_anytime_two_variant_menu_shares_targets_sources_and_budgets(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[2] / "src"))
    source = b'{"L":6000,"W":1500,"pieces":[{"id":"C","quantity":1,"radius":2}]}'
    input_path = tmp_path / "input.json"
    input_path.write_bytes(source)
    output, error = tmp_path / "out.json", tmp_path / "trace.jsonl"
    args = [sys.executable, "-m", "adagraph_nest.r07.solve", str(input_path), "--engine", "D6", "--anytime",
            "--action-menu", "d6-pair", "--exploration-rate", "1", "--seconds", "8", "--action-seconds", "3",
            "--max-target-k", "2", "--work-dir", str(tmp_path)]
    result = run_invocation(args, cwd=tmp_path, stdout_path=output, stderr_path=error, wall_seconds=10)
    trace = [json.loads(line) for line in error.read_bytes().splitlines()]
    assert result.status == "exited" and result.returncode == 0 and result.deadline_met, trace
    dispatches = [event for event in trace if event["event"] == "dispatch"]
    assert dispatches
    for event in dispatches:
        left, right = event["offered_actions"]
        assert (left.pop("variant"), right.pop("variant")) == ("ils", "guided")
        assert left == right
        assert event["action_probabilities"] == [0.5, 0.5]
    assert verify_bytes(parse(source), output.read_bytes()).verdict == "VALID"


@pytest.mark.skipif(os.name != "nt", reason="requires Windows Job Objects")
@pytest.mark.parametrize(("engine", "flags"), [
    ("D0", ()), ("D1", ()), ("D6", ()),
    ("D5", ("--d5-graph", "spatial", "--d5-search", "quorum")),
    ("D5", ("--d5-graph", "compact", "--d5-search", "compact")),
])
def test_standalone_worker_frame_through_isolated_verifier(tmp_path, monkeypatch, engine, flags):
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[2] / "src"))
    source = b'{"L":6000,"W":1500,"pieces":[{"id":"C","quantity":1,"radius":2}]}'
    input_path = tmp_path / "input.json"
    input_path.write_bytes(source)
    stdout, stderr = tmp_path / "stdout", tmp_path / "stderr"
    result = run_invocation(
        [sys.executable, "-m", "adagraph_nest.r07.solve", str(input_path), "--engine", engine,
         "--target-k", "2", "--seconds", "6", "--seed", "13", "--work-dir", str(tmp_path), *flags],
        cwd=tmp_path, stdout_path=stdout, stderr_path=stderr, wall_seconds=8,
        job_memory_limit_bytes=768 << 20,
    )
    trace = [json.loads(line) for line in stderr.read_bytes().splitlines()]
    assert result.status == "exited" and result.returncode == 0 and result.deadline_met, trace
    raw = stdout.read_bytes()
    token = verify_bytes(parse(source), raw)
    assert token.verdict == "VALID" and token.n == 2, trace
    final = trace[-1]
    assert final["event"] == "final" and final["byte_sha256"] == sha256(raw).hexdigest()
    sandbox = Path(trace[0]["path"])
    assert (sandbox / "verify-0001/candidate.json").read_bytes() == raw
    assert json.loads((sandbox / "verify-0001/invocation.json").read_bytes())["cleanup_confirmed"]


@pytest.mark.skipif(os.name != "nt", reason="requires Windows Job Objects")
@pytest.mark.parametrize("sharing", ["on", "off"])
def test_anytime_monotonic_commits_and_source_delivery(tmp_path, monkeypatch, sharing):
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[2] / "src"))
    source = b'{"L":6000,"W":1500,"pieces":[{"id":"C","quantity":1,"radius":2}]}'
    input_path = tmp_path / "input.json"
    input_path.write_bytes(source)
    stdout, stderr = tmp_path / "stdout", tmp_path / "stderr"
    result = run_invocation(
        [sys.executable, "-m", "adagraph_nest.r07.solve", str(input_path), "--engines", "D0,D1",
         "--anytime", "--max-target-k", "4", "--seconds", "10", "--sharing", sharing,
         "--action-seconds", "3.0", "--seed", "13", "--work-dir", str(tmp_path)],
        cwd=tmp_path, stdout_path=stdout, stderr_path=stderr, wall_seconds=12,
        job_memory_limit_bytes=768 << 20,
    )
    trace = [json.loads(line) for line in stderr.read_bytes().splitlines()]
    assert result.status == "exited" and result.returncode == 0 and result.deadline_met, trace
    committed = [event["b_C"] for event in trace if event["event"] == "commit"]
    assert committed == [1, 2, 3, 4], trace
    assert verify_bytes(parse(source), stdout.read_bytes()).n == 4
    passes = [event for event in trace if event["event"] == "transfer_result"
              and event["status"] == "passed_to_engine"]
    assert len(passes) == (3 if sharing == "on" else 0)
    assert all(event["passed_pose_count"] > 0 for event in passes)


@pytest.mark.skipif(os.name != "nt", reason="requires Windows Job Objects")
def test_e2_records_executed_action_and_phase_receipts(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[2] / "src"))
    source = b'{"L":6000,"W":1500,"pieces":[{"id":"C","quantity":1,"radius":2}]}'
    input_path = tmp_path / "input.json"
    input_path.write_bytes(source)
    stdout, stderr = tmp_path / "stdout", tmp_path / "stderr"
    result = run_invocation(
        [sys.executable, "-m", "adagraph_nest.r07.solve", str(input_path), "--engines", "D0,D1",
         "--anytime", "--policy", "E2", "--phase-profile", "--max-target-k", "2",
         "--seconds", "8", "--seed", "13", "--work-dir", str(tmp_path)],
        cwd=tmp_path, stdout_path=stdout, stderr_path=stderr, wall_seconds=10,
        job_memory_limit_bytes=768 << 20,
    )
    events = [json.loads(line) for line in stderr.read_bytes().splitlines()]
    assert result.status == "exited" and result.returncode == 0 and result.deadline_met, events
    assert verify_bytes(parse(source), stdout.read_bytes()).n == 2
    dispatches = {e["action_id"]: e for e in events if e["event"] == "dispatch"}
    observed = {e["action_id"]: e for e in events if e["event"] == "action_outcome"}
    assert dispatches.keys() == observed.keys()
    for action, e in dispatches.items():
        assert 0 < e["propensity"] <= 1
        assert e["policy_features"]["engine"] == e["engine"]
        assert e["selected_at"] <= e["at"] and observed[action]["seconds"] > 0
    sandbox = Path(events[0]["path"])
    assert "emit_flush" in json.loads((sandbox / "parent-phases.json").read_bytes())
    assert "frame_read_admit" in json.loads((sandbox / "action-0001/parent-action-phases.json").read_bytes())
    assert "placement_serialize" in json.loads((sandbox / "action-0001/worker-phases.json").read_bytes())
    assert (sandbox / "verify-0001/verifier-geometry.json").is_file()
