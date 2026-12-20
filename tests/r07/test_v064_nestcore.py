from dataclasses import asdict, replace
from hashlib import sha256
import json
from time import monotonic

import pytest

from adagraph_nest.r07 import v064_nestcore as adapter
from adagraph_nest.r07.problem import ContractError, empty_output, parse, waste_area_interval
from adagraph_nest.r07.runner import InvocationResult
from adagraph_nest.r07.verifier import verify_bytes


_PROBLEM = b'{"L":6000,"W":1500,"pieces":[{"id":"disk","quantity":1,"radius":300}]}'
_ONE_KIT = b'{ "placements": [ { "piece_id": "disk", "set_id": 1, "center": [301, 301] } ] }\n'


@pytest.fixture
def solver(tmp_path):
    problem = tmp_path / "input.json"
    problem.write_bytes(_PROBLEM)
    exe = tmp_path / "audited.exe"
    exe.write_bytes(b"fake executable for the Job seam")
    return adapter.NestCoreSolver(
        problem, backend_path=exe, work_dir=tmp_path / "runs", memory_limit_bytes=1 << 29,
        job_affinity_mask=0x80000, expected_backend_sha256=sha256(exe.read_bytes()).hexdigest(),
    )


def _runner(monkeypatch, *, raw=_ONE_KIT, native_changes=None, admission_changes=None, token_edit=None):
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        now = adapter.monotonic()
        deadline = now + kwargs["wall_seconds"]
        job = InvocationResult(
            argv=tuple(argv), cwd=str(kwargs["cwd"]), stdout_path=str(kwargs["stdout_path"]),
            stderr_path=str(kwargs["stderr_path"]), started_at=now, execution_cutoff=deadline - 0.05,
            deadline=deadline, finished_at=now, status="exited", pid=11, returncode=0,
            termination_requested=False, cleanup_confirmed=True, errors=(), cpu_seconds=0.01,
            reported_peak_job_memory_bytes=1234, total_processes=1,
            job_memory_limit_bytes=kwargs["job_memory_limit_bytes"], job_affinity_mask=kwargs["job_affinity_mask"],
        )
        folder = kwargs["cwd"]
        if kwargs["stdout_path"].name == "token.json":
            problem = parse((folder / "problem.json").read_bytes())
            token = asdict(verify_bytes(problem, (folder / "candidate.json").read_bytes()))
            if token_edit is not None:
                token_edit(token, problem)
            kwargs["stdout_path"].write_text(json.dumps(token, default=str), encoding="utf-8")
            return replace(job, **(admission_changes or {}))
        kwargs["stdout_path"].write_bytes(raw)
        return replace(job, **(native_changes or {}))

    monkeypatch.setattr(adapter, "run_invocation", run)
    return calls


def test_raw_proposal_returns_native_bytes_without_starting_verifier(monkeypatch, solver):
    calls = _runner(monkeypatch)
    result = solver.run_proposal(target_k=1, seed=-1, deadline=monotonic() + 4)
    assert result.raw == _ONE_KIT
    assert result.target_k == 1
    assert result.cleanup_confirmed and result.outcome == "proposal"
    assert len(calls) == 1
    argv, kwargs = calls[0]
    assert argv[1] == "native-input.json"
    assert argv[-4:] == ["--seed", str((1 << 64) - 1), "--target-k", "1"]
    assert kwargs["job_memory_limit_bytes"] == 1 << 29
    assert kwargs["job_affinity_mask"] == 0x80000
    receipt = json.loads(result.receipt_path.read_bytes())
    assert receipt["output_sha256"] == sha256(_ONE_KIT).hexdigest()
    assert receipt["input_sha256"] == sha256(_PROBLEM).hexdigest()
    assert receipt["backend_sha256"] == solver.backend_sha256
    assert receipt["source_commit"] == adapter.SOURCE_COMMIT


def test_action_runs_independent_job_and_binds_exact_bytes(monkeypatch, solver):
    calls = _runner(monkeypatch)
    deadline = monotonic() + 4
    result = solver.run_action(seed=2, deadline=deadline)
    assert len(calls) == 2
    assert "--target-k" not in calls[0][0]
    assert "adagraph_nest.r07.isolated_verify" in calls[1][0][3]
    assert calls[1][1]["job_affinity_mask"] == calls[0][1]["job_affinity_mask"]
    assert calls[1][1]["job_memory_limit_bytes"] == calls[0][1]["job_memory_limit_bytes"]
    assert result.cleanup_confirmed and result.outcome == "verified"
    assert result.output == _ONE_KIT and result.n == 1 and result.verified_at < deadline
    assert result.token.byte_sha256 == sha256(result.output).hexdigest()
    assert (result.receipt_path.parent / "admission" / "candidate.json").read_bytes() == result.output


@pytest.mark.parametrize(("changes", "outcome", "clean"), [
    ({"cleanup_confirmed": False}, "native_cleanup_unconfirmed", False),
    ({"status": "timed_out", "returncode": None}, "native_timeout", True),
    ({"returncode": 2}, "native_process_failure", True),
    ({"finished_at": float("inf")}, "native_timeout", True),
])
def test_native_failure_discards_written_candidate(monkeypatch, solver, changes, outcome, clean):
    if changes.get("finished_at") == float("inf"):
        changes = {"finished_at": monotonic() + 20}
    calls = _runner(monkeypatch, native_changes=changes)
    result = solver.run_action(target_k=1, seed=2, deadline=monotonic() + 4)
    assert len(calls) == 1
    assert result.output is None and result.n == 0 and result.token is None
    assert result.outcome == outcome and result.cleanup_confirmed is clean


@pytest.mark.parametrize(("changes", "outcome", "clean"), [
    ({"cleanup_confirmed": False}, "admission_cleanup_unconfirmed", False),
    ({"status": "timed_out", "returncode": None}, "admission_timeout", True),
    ({"returncode": 2}, "admission_process_failure", True),
])
def test_admission_failure_discards_valid_token(monkeypatch, solver, changes, outcome, clean):
    _runner(monkeypatch, admission_changes=changes)
    result = solver.run_action(target_k=1, seed=2, deadline=monotonic() + 4)
    assert result.output is None and result.n == 0 and result.token is None
    assert result.outcome == outcome and result.cleanup_confirmed is clean


@pytest.mark.parametrize(("field", "outcome"), [
    ("byte_sha256", "admission_identity_failure"),
    ("problem_digest", "admission_identity_failure"),
    ("wrong_quota", "admission_rejected"),
    ("wa_interval", "admission_rejected"),
    ("invalid", "admission_rejected"),
])
def test_admission_fails_closed_on_validity_and_identity(monkeypatch, solver, field, outcome):
    def edit(token, problem):
        if field == "wrong_quota":
            token.update(n=2, wa_interval=waste_area_interval(problem, 2))
        elif field == "wa_interval":
            token[field] = [0, 0]
        elif field == "invalid":
            token.update(verdict="INVALID", n=None, wa_interval=None)
        else:
            token[field] = "0" * 64

    _runner(monkeypatch, token_edit=edit)
    result = solver.run_action(target_k=1, seed=2, deadline=monotonic() + 4)
    assert result.output is None and result.n == 0
    assert result.outcome == outcome and result.cleanup_confirmed


def test_raw_readback_is_limited_and_empty_does_not_start_admission(monkeypatch, solver):
    calls = _runner(monkeypatch, raw=empty_output())
    assert solver.run_action(seed=1, deadline=monotonic() + 4).outcome == "no_proposal"
    assert len(calls) == 1
    monkeypatch.setattr(adapter, "MAX_OUTPUT_BYTES", 100)
    _runner(monkeypatch, raw=b"x" * 101)
    result = solver.run_proposal(seed=1, deadline=monotonic() + 4)
    assert result.raw is None and result.outcome == "native_adapter_failure" and result.cleanup_confirmed


def test_expired_or_over_bound_proposal_does_not_launch(monkeypatch, solver):
    calls = _runner(monkeypatch)
    early = solver.run_proposal(seed=1, deadline=monotonic() - 1)
    over = solver.run_proposal(target_k=solver.upper + 1, seed=1, deadline=monotonic() + 4)
    assert early.outcome == "proposal_cutoff" and early.cleanup_confirmed
    assert over.outcome == "quota_above_bound" and over.cleanup_confirmed
    assert not calls


def test_lease_applies_to_readback_and_receipt(monkeypatch, solver):
    now = [1.0]
    monkeypatch.setattr(adapter, "monotonic", lambda: now[0])
    _runner(monkeypatch)
    write_json = adapter._json

    def delay_receipt(path, receipt):
        write_json(path, receipt)
        if path.name == "receipt.json":
            now[0] = 5.0

    monkeypatch.setattr(adapter, "_json", delay_receipt)
    result = solver.run_proposal(target_k=1, seed=1, deadline=5.0)
    assert result.raw is None and result.outcome == "proposal_cutoff"
    assert json.loads(result.receipt_path.read_bytes())["output_sha256"] is None


def test_replaced_executable_never_enters_job(monkeypatch, solver):
    calls = _runner(monkeypatch)
    solver.backend_path.write_bytes(b"different binary")
    result = solver.run_proposal(seed=1, deadline=monotonic() + 4)
    assert result.raw is None and result.outcome == "backend_digest_changed"
    assert result.cleanup_confirmed and not calls


def test_optional_hybrid_library_belongs_only_to_isolated_admission_job(monkeypatch, tmp_path, solver):
    dll = tmp_path / "filter.dll"
    dll.write_bytes(b"fake filter for the Job seam")
    problem = tmp_path / "problem.json"
    problem.write_bytes(_PROBLEM)
    solver = adapter.NestCoreSolver(
        problem, backend_path=solver.backend_path, work_dir=tmp_path / "hybrid", native_library=dll,
    )
    calls = _runner(monkeypatch)
    result = solver.run_action(seed=2, deadline=monotonic() + 4)
    assert len(calls) == 2 and str(dll) not in calls[0][0]
    assert "adagraph_nest.r07.v063_verify_worker" in calls[1][0][3]
    assert calls[1][0][-2:] == ["--native-library-sha256", sha256(dll.read_bytes()).hexdigest()]
    assert result.output == _ONE_KIT


def test_expected_binary_hash_is_enforced_during_setup(tmp_path, solver):
    problem = tmp_path / "input.json"
    with pytest.raises(ContractError, match="does not match"):
        adapter.NestCoreSolver(
            problem, backend_path=solver.backend_path, work_dir=tmp_path, expected_backend_sha256="f" * 64,
        )
