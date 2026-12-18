"""Functional coordinator checks on small synthetic R0.7 inputs."""

from collections import Counter
from dataclasses import asdict
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from time import monotonic
from types import SimpleNamespace

import pytest

from adagraph_nest.r07 import v06_dual, v06_dual_packing
from adagraph_nest.r07.benchmark import _solver_trace
from adagraph_nest.r07.framing import read_proposal_body, read_proposal_header, write_proposal
from adagraph_nest.r07.problem import empty_output, parse
from adagraph_nest.r07.runner import InvocationResult, run_invocation
from adagraph_nest.r07.verifier import verify_bytes


INPUT = b'{"L":6000,"W":1500,"pieces":[{"id":"C","quantity":1,"radius":750}]}'


def _bytes(n):
    return json.dumps({"placements": [
        {"set_id": i + 1, "piece_id": "C", "center": [750 + 1501 * i, 750]} for i in range(n)
    ]}, indent=2).encode() + b"\n"


@pytest.mark.parametrize(("mode", "schedule", "index", "now", "expected"), [
    ("dual", "alternate", 0, 5, ("D6", "Packing")),
    ("dual", "alternate", 1, 5, ("Packing", "D6")),
    ("dual", "adaptive", 1, 5, ("Packing", "D6")),
    ("dual", "d6-first", 0, 5, ("D6",)),
    ("dual", "d6-first", 7, 9, ("Packing",)),
    ("dual", "packing-first", 0, 5, ("Packing",)),
    ("dual", "packing-first", 2, 8, ("D6",)),
    ("packing-only", "alternate", 0, 5, ("Packing",)),
    ("d6-only", "alternate", 0, 5, ("D6",)),
])
def test_phase_menu(mode, schedule, index, now, expected):
    menu, deadline, phase = v06_dual._phase_menu(v06_dual._MODES[mode], schedule, index, now, 10, 20, 6)
    assert menu == expected
    assert deadline == (10 if phase == "first" else 20)


def _job(trial, *, cleanup=True, status="exited"):
    now = monotonic()
    return InvocationResult(
        ("worker",), str(trial), str(trial / "proposal.bin"), str(trial / "worker.stderr"),
        now, now + 1, now + 2, now, status, 1, 0 if status == "exited" else None,
        status != "exited", cleanup, (), None, None, None, None, None,
    )


def _mock_run(tmp_path, monkeypatch, cap, candidates, *, verifier_failure_at=None, flags=()):
    source = tmp_path / "input.json"
    source.write_bytes(INPUT)
    backend = tmp_path / "unused.exe"
    backend.touch()
    monkeypatch.setattr(sys, "argv", [
        "v06_dual", str(source), "--engine", "dual", "--seconds", "8", "--backend-path", str(backend),
        "--action-seconds", "3", "--max-target-k", str(cap), "--work-dir", str(tmp_path), *flags,
    ])
    executed = []
    verified = []
    events = []

    def worker(args, problem_path, trial, engine, target, seed, lease, source_path, problem_digest):
        assert len(executed) < len(candidates)
        step = candidates[len(executed)]
        executed.append((engine, target, lease.b_j, source_path))
        if step == "unclean":
            return _job(trial, cleanup=False)
        if step == "timeout":
            return _job(trial, status="timed_out")
        if engine == "Packing":
            receipt = {
                "outcome": "verified", "accepted_by_adapter": step != "native_unclean",
                "cleanup_confirmed": step != "native_unclean",
            }
            if args.packing_admission == "parent":
                receipt.update(outcome="projected", accepted_by_adapter=False, packing_backend="v06",
                               packing_admission="parent", proposal_ready=True, proposed_k=target)
            (trial / "packing-result.json").write_text(json.dumps(receipt), encoding="utf-8")
        if step == "native_unclean":
            return _job(trial)
        with (trial / "proposal.bin").open("wb") as output:
            write_proposal(output, lease.action_id, problem_digest, step)
        return _job(trial)

    def independent(argv, *, cwd, stdout_path, **kwargs):
        problem = parse(Path(argv[3]).read_bytes())
        raw = Path(argv[4]).read_bytes()
        verified.append(raw)
        if len(verified) == verifier_failure_at:
            return _job(cwd, cleanup=False)
        token = verify_bytes(problem, raw)
        stdout_path.write_text(json.dumps(asdict(token), default=str), encoding="utf-8")
        return _job(cwd)

    def log(event, **fields):
        events.append((event, fields))

    monkeypatch.setattr(v06_dual, "_run_worker", worker)
    monkeypatch.setattr(v06_dual, "run_invocation", independent)
    monkeypatch.setattr(v06_dual, "_log", log)
    sink = BytesIO()
    status = v06_dual._run(v06_dual._arguments(), monotonic(), tmp_path, sink)
    return status, sink.getvalue(), executed, verified, events


def test_shared_contiguous_verified_count_and_exact_bytes(tmp_path, monkeypatch):
    # The first Packing output is valid at the previous n, the next one closes target 2.
    status, output, actions, verified, events = _mock_run(
        tmp_path, monkeypatch, 2, [_bytes(1), _bytes(1), "timeout", _bytes(2)],
    )
    assert status == 0
    assert actions == [("D6", 1, 0, None), ("Packing", 2, 1, None), ("D6", 2, 1, None),
                       ("Packing", 2, 1, None)]
    assert output == _bytes(2)
    assert verified == [_bytes(1), _bytes(1), _bytes(2)]
    assert [row["b_C"] for name, row in events if name == "commit"] == [1, 2]
    assert events[-1][1]["byte_sha256"] == sha256(output).hexdigest()


def test_parent_checks_projected_invalid_bytes_and_retains_old_incumbent(tmp_path, monkeypatch):
    invalid = _bytes(2).replace(b"2251", b"1750")
    valid = _bytes(2)
    assert invalid != valid and verify_bytes(parse(INPUT), invalid).verdict == "INVALID"
    status, output, actions, verified, events = _mock_run(
        tmp_path, monkeypatch, 2, [_bytes(1), invalid, valid],
        flags=("--packing-backend", "v06", "--packing-admission", "parent"),
    )
    assert status == 0 and output == valid
    assert [action[2] for action in actions] == [0, 1, 1]
    assert verified == [_bytes(1), invalid, valid]
    assert [row["outcome"] for event, row in events if event == "verification"] == ["committed", "invalid", "committed"]


def test_unreaped_worker_stops_dispatch_and_preserves_verified_bytes(tmp_path, monkeypatch):
    status, output, actions, verified, events = _mock_run(tmp_path, monkeypatch, 2, [_bytes(1), "unclean"])
    assert status == 2
    assert len(actions) == 2 and verified == [_bytes(1)] and output == _bytes(1)
    assert events[-1][1]["unreaped_action_ids"] == (2,)
    assert events[-1][1]["cleanup_overrun"]


def test_unconfirmed_verifier_cleanup_stops_dispatch(tmp_path, monkeypatch):
    status, output, actions, verified, events = _mock_run(
        tmp_path, monkeypatch, 2, [_bytes(1), _bytes(2)], verifier_failure_at=2,
    )
    assert status == 2
    assert len(actions) == 2 and verified == [_bytes(1), _bytes(2)] and output == _bytes(1)
    assert events[-1][1]["cleanup_overrun"]


def test_empty_output_is_verified_when_cap_precludes_dispatch(tmp_path, monkeypatch):
    status, output, actions, verified, events = _mock_run(tmp_path, monkeypatch, 0, [])
    assert status == 0 and output == empty_output() and not actions and not verified
    assert verify_bytes(parse(INPUT), output).n == 0
    assert events[-1][1]["n"] == 0


@pytest.mark.parametrize(("gap", "misses", "order", "reason"), [
    (3, {}, ("D6", "Packing"), "default_d6"),
    (1, {}, ("Packing", "D6"), "near_bound"),
    (3, {"D6": 2}, ("Packing", "D6"), "stagnation"),
    (1, {"Packing": 2}, ("D6", "Packing"), "stagnation"),
    (3, {"D6": 2, "Packing": 2}, ("D6", "Packing"), "default_d6"),
])
def test_switch_order_uses_certified_gap_and_comparable_misses(gap, misses, order, reason):
    assert v06_dual._switch_order(("D6", "Packing"), Counter(misses), gap, 2, 1) == (order, reason)


def test_static_switch_tracks_misses_and_new_verified_target(tmp_path, monkeypatch):
    status, output, actions, _, events = _mock_run(
        tmp_path, monkeypatch, 3, ["timeout", "timeout", _bytes(1), _bytes(2), _bytes(3)],
        flags=("--schedule", "switch"),
    )
    assert status == 0 and output == _bytes(3)
    assert [(engine, target) for engine, target, _, _ in actions] == [
        ("D6", 1), ("D6", 1), ("Packing", 1), ("D6", 2), ("Packing", 3),
    ]
    assert [row["switch_reason"] for name, row in events if name == "dispatch"] == [
        "default_d6", "default_d6", "stagnation", "default_d6", "near_bound",
    ]


def test_s12_cleanup_failure_preserves_the_incumbent(tmp_path, monkeypatch):
    status, output, actions, verified, events = _mock_run(
        tmp_path, monkeypatch, 2, [_bytes(1), "native_unclean"],
    )
    assert status == 2 and output == _bytes(1) and verified == [_bytes(1)] and len(actions) == 2
    assert events[-1][1]["cleanup_overrun"]


@pytest.mark.parametrize(("cleanup", "verified_offset", "emitted"), [
    (True, -1, True), (False, -1, False), (True, 1, False),
])
def test_s12_packing_worker_calls_exact_quota_api(tmp_path, monkeypatch, cleanup, verified_offset, emitted):
    deadline = monotonic() + 10
    digest = parse(INPUT).problem_digest
    native_receipt = tmp_path / "receipt.json"
    captured = {}

    class PackingStub:
        def __init__(self, input_path, **settings):
            captured.update(input_path=input_path, **settings)
            self.problem = parse(INPUT)

        def run_action(self, **settings):
            captured.update(settings)
            return SimpleNamespace(output=_bytes(2), n=2, outcome="verified", receipt_path=native_receipt,
                                   cleanup_confirmed=cleanup, verified_at=deadline + verified_offset,
                                   native_started_at=deadline - 2)

    monkeypatch.setitem(sys.modules, "adagraph_nest.r07.v06_packing", SimpleNamespace(PackingSolver=PackingStub))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", [
        "v06_dual_packing", "input.json", "--target-k", "2", "--seed", "17", "--action-id", "3",
        "--problem-digest", digest, "--backend-path", "pin.exe", "--gap-mm", "1",
        "--deadline", str(deadline), "--packing-backend", "v06", "--job-memory-mib", "512",
    ])
    output = BytesIO()
    with monkeypatch.context() as streams:
        streams.setattr(sys, "stdout", SimpleNamespace(buffer=output))
        assert v06_dual_packing.main() == 0
    assert captured == {"input_path": Path("input.json"), "backend_path": Path("pin.exe"), "work_dir": tmp_path,
                        "memory_limit_bytes": 512 << 20, "target_k": 2, "seed": 17,
                        "deadline": deadline, "variant": "auto"}
    if emitted:
        output.seek(0)
        header = read_proposal_header(output)
        assert (header.action_id, header.problem_digest) == (3, digest)
        assert read_proposal_body(output, header.byte_length) == _bytes(2)
    else:
        assert not output.getvalue()
    report = json.loads((tmp_path / "packing-result.json").read_bytes())
    assert report["accepted_by_adapter"] is emitted and report["cleanup_confirmed"] is cleanup


def test_v06_bound_profile_calls_s14(tmp_path, monkeypatch):
    pytest.importorskip("adagraph_nest.r07.v06_bounds")
    status, output, _, _, events = _mock_run(tmp_path, monkeypatch, 0, [], flags=("--bound-profile", "v06"))
    assert status == 0 and output == empty_output()
    start = next(row for name, row in events if name == "invocation_start")
    assert start["bound_profile"] == "v06" and start["upper"] == 0 and start["certified_upper"] == 3


def test_cli_learned_online_passes_frozen_model_path(tmp_path, monkeypatch):
    model = tmp_path / "model.json"
    monkeypatch.setattr(sys, "argv", [
        "v06_dual", "input.json", "--engine", "D6", "--seconds", "8", "--schedule", "switch",
        "--policy", "learned-online", "--policy-model", str(model),
    ])
    args = v06_dual._arguments()
    assert (args.policy, args.policy_model) == ("learned-online", model)


def test_policy_attempts_reconcile_with_s15_schema(tmp_path, monkeypatch):
    fitter = pytest.importorskip("adagraph_nest.r07.v06_adapt_fit")
    status, output, _, _, events = _mock_run(
        tmp_path, monkeypatch, 2, [_bytes(1), _bytes(2)],
        flags=("--schedule", "adaptive", "--policy", "bandit", "--exploration-rate", "1"),
    )
    assert status == 0 and output == _bytes(2)
    attempts = [row for name, row in events if name == "policy_attempt"]
    assert len(attempts) == 2
    assert all(row["decision"]["propensity"] == 0.5 for row in attempts)
    assert attempts[0]["decision"]["context"]["n"] == 0
    assert attempts[1]["decision"]["context"]["n"] == 1
    other = tmp_path / "second-seed"
    other.mkdir()
    _, _, _, _, other_events = _mock_run(
        other, monkeypatch, 2, [_bytes(1), _bytes(2)],
        flags=("--schedule", "adaptive", "--policy", "bandit", "--exploration-rate", "1", "--seed", "1"),
    )
    other_attempts = [row for name, row in other_events if name == "policy_attempt"]
    rows = tmp_path / "runs.jsonl"
    rows.write_text("\n".join(
        json.dumps({"run_id": f"{family}-{seed}", "family": family, "job": family,
                    "split": "development", "verified_n": 2, "attempts": series})
        for family in ("train", "calibration")
        for seed, series in enumerate((attempts, other_attempts))
    ), encoding="utf-8")
    groups = tmp_path / "groups.json"
    groups.write_text(json.dumps({
        "version": 1, "group_by": "family", "groups": {"train": "train", "calibration": "calibration"},
    }), encoding="utf-8")
    model = tmp_path / "model.json"
    fitter.fit_model([rows], groups, model, min_observed=1, min_jobs=1)
    work = tmp_path / "learned"
    work.mkdir()
    status, output, _, _, events = _mock_run(
        work, monkeypatch, 1, [_bytes(1)],
        flags=("--schedule", "adaptive", "--policy", "learned", "--policy-model", str(model)),
    )
    assert status == 0 and output == _bytes(1)
    assert any(name == "policy_attempt" and row["decision"]["reason"] == "learned" for name, row in events)


@pytest.mark.skipif(os.name != "nt", reason="requires Windows Job Objects")
@pytest.mark.parametrize(("engine", "want"), [("D6", ["D6", "D6"]),
                                              ("Packing", ["Packing", "Packing"]),
                                              ("dual", ["D6", "Packing"])])
def test_cli_tiny_input_with_independent_verification(tmp_path, monkeypatch, engine, want):
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[2] / "src"))
    input_path = tmp_path / "input.json"
    easy = INPUT.replace(b'"radius":750', b'"radius":300')
    input_path.write_bytes(easy)
    stdout, stderr = tmp_path / "out.json", tmp_path / "trace.log"
    argv = [sys.executable, "-m", "adagraph_nest.r07.v06_dual", str(input_path), "--engine", engine,
            "--anytime", "--seconds", "19", "--action-seconds", "7.5", "--max-target-k", "2",
            "--work-dir", str(tmp_path), "--phase-profile"]
    if engine != "D6":
        executable = os.environ.get("AGN_R07_D2_EXE")
        if not executable:
            pytest.skip("AGN_R07_D2_EXE is unset")
        argv.extend(("--backend-path", executable))
    invocation = run_invocation(argv, cwd=tmp_path, stdout_path=stdout, stderr_path=stderr,
                                wall_seconds=23, job_memory_limit_bytes=1024 << 20)
    trace = [json.loads(line) for line in stderr.read_bytes().splitlines()]
    assert invocation.status == "exited" and invocation.returncode == 0 and invocation.deadline_met, trace
    token = verify_bytes(parse(easy), stdout.read_bytes())
    assert (token.verdict, token.n) == ("VALID", 2), trace
    assert [row["engine"] for row in trace if row["event"] == "dispatch"] == want
    timeline = _solver_trace(stderr, tmp_path / "timeline.jsonl", invocation, token.byte_sha256, token.n)
    assert timeline["trace_gain_chain"] == "consistent"
    sandbox = Path(trace[0]["path"])
    assert stdout.read_bytes() == (sandbox / "action-0002/candidate.json").read_bytes()
    assert (sandbox / "coordinator-phases.json").is_file()
    if engine == "D6":
        assert any(row["event"] == "transfer_result" and row["status"] == "passed_to_engine" for row in trace)
