from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic
from types import SimpleNamespace

import pytest

from adagraph_nest.r07 import v06_packing as packing
from adagraph_nest.r07.problem import ContractError, empty_output
from adagraph_nest.r07.runner import InvocationResult
from adagraph_nest.r07.verifier import verify_bytes


@pytest.fixture
def solver(tmp_path, monkeypatch):
    backend = tmp_path / "packing.exe"
    backend.touch()
    problem = tmp_path / "problem.json"
    problem.write_text(
        '{"L":6000,"W":1500,"pieces":[{"id":"L","quantity":1,'
        '"vertices":[[7,11],[27,11],[27,16],[12,16],[12,31],[7,31]]},'
        '{"id":"C","quantity":1,"radius":3}]}',
        encoding="utf-8",
    )
    monkeypatch.setattr(packing, "_digest", lambda path: packing.WINDOWS_BINARY_SHA256)
    return packing.PackingSolver(
        problem, backend_path=backend, work_dir=tmp_path, memory_limit_bytes=100 << 20,
        job_affinity_mask=2,
    )


def _certificate(target=1, overlaps=False):
    items = []
    for kit in range(target):
        shift = 100 * kit
        items += [
            {"id": 0, "x": shift + 3, "y": -1, "angle": 0, "mirror": False},
            {"id": 1, "x": shift + (12 if overlaps else 40), "y": 13, "angle": 0, "mirror": False},
        ]
    return json.dumps({"bins": [{"id": 0, "copies": 1, "items": items}]}).encode()


def _fake_runner(monkeypatch, solver, *, native_bytes, status="exited", cleanup=True, bad_digest=False):
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        now = packing.monotonic()
        native = "--certificate" in argv
        if native:
            cert_path = Path(argv[argv.index("--certificate") + 1])
            cert_path.write_bytes(native_bytes)
        else:
            raw = Path(argv[-1]).read_bytes()
            token = asdict(verify_bytes(solver.problem, raw))
            if bad_digest:
                token["byte_sha256"] = "f" * 64
            kwargs["stdout_path"].write_text(json.dumps(token, default=str), encoding="utf-8")
        return InvocationResult(
            argv=tuple(argv), cwd=str(kwargs["cwd"]), stdout_path=str(kwargs["stdout_path"]),
            stderr_path=str(kwargs["stderr_path"]), started_at=now, execution_cutoff=now + 0.1,
            deadline=now + 0.2, finished_at=now, status=status if native else "exited", pid=1,
            returncode=None if native and status == "timed_out" else 0,
            termination_requested=native and status == "timed_out",
            cleanup_confirmed=cleanup if native else True, errors=(), cpu_seconds=0.0,
            reported_peak_job_memory_bytes=None, total_processes=1,
            job_memory_limit_bytes=kwargs["job_memory_limit_bytes"], job_affinity_mask=kwargs["job_affinity_mask"],
        )

    monkeypatch.setattr(packing, "run_invocation", run)
    return calls


@pytest.mark.parametrize("variant", ["auto", "orthogonal"])
def test_exact_verified_action_with_reused_input_and_limits(solver, monkeypatch, variant):
    calls = _fake_runner(monkeypatch, solver, native_bytes=_certificate(target=2))
    deadline = monotonic() + 5
    result = solver.run_action(target_k=2, seed=-1, deadline=deadline, variant=variant)
    assert result.outcome == "verified" and result.cleanup_confirmed and result.n == 2
    assert result.native_started_at <= result.verified_at < deadline
    assert verify_bytes(solver.problem, result.output).n == 2
    receipt = json.loads(result.receipt_path.read_bytes())
    assert receipt["output_sha256"] == sha256(result.output).hexdigest()
    assert receipt["backend_seed"] == (1 << 31) - 1
    assert len(calls) == 2
    native, verifier = calls
    assert all(kw["job_memory_limit_bytes"] == 100 << 20 and kw["job_affinity_mask"] == 2
               for _, kw in calls)
    assert native[1]["wall_seconds"] < verifier[1]["wall_seconds"] < 5
    instance = json.loads((result.receipt_path.parent / "instance.json").read_bytes())
    assert [item["copies"] for item in instance["item_types"]] == [2, 2]
    rotation = instance["item_types"][0]["allowed_rotations"]
    if variant == "orthogonal":
        assert [(option["start"], option["end"]) for option in rotation] == [(0, 0), (90, 90), (180, 180), (270, 270)]
        assert native[0][-2:] == ["--use-tree-search", "true"]
    else:
        assert rotation == [{"start": 0, "end": 360, "mirror": False}]
        assert "--use-tree-search" not in native[0]
    assert all(option["mirror"] is False for option in rotation)


@pytest.mark.parametrize(("certificate", "bad_digest", "outcome", "children"), [
    (_certificate(), False, "certificate_rejected", 1),
    (_certificate(target=2, overlaps=True), False, "verification_rejected", 2),
    (_certificate(target=2), True, "verification_rejected", 2),
    (b'{"bins":[]}', False, "no_proposal", 1),
])
def test_rejects_incomplete_invalid_or_unbound_output(solver, monkeypatch, certificate, bad_digest, outcome, children):
    calls = _fake_runner(monkeypatch, solver, native_bytes=certificate, bad_digest=bad_digest)
    result = solver.run_action(target_k=2, seed=0, deadline=monotonic() + 5)
    assert result.outcome == outcome
    assert result.n == 0 and result.output is None and result.verified_at is None
    assert len(calls) == children


@pytest.mark.parametrize("cleanup", [True, False])
def test_interrupted_overwrite_requires_snapshot_and_confirmed_cleanup(solver, monkeypatch, cleanup):
    calls = _fake_runner(monkeypatch, solver, native_bytes=b'{"bins": [', status="timed_out", cleanup=cleanup)
    snapshot_ready = packing.Event()

    def watch(path, stop, snapshot, item_count):
        assert item_count == 4
        snapshot[:] = [_certificate(target=2)]
        snapshot_ready.set()

    real_fake = packing.run_invocation

    def run(argv, **kwargs):
        assert snapshot_ready.wait(1)
        return real_fake(argv, **kwargs)

    monkeypatch.setattr(packing, "_watch_certificate", watch)
    monkeypatch.setattr(packing, "run_invocation", run)
    result = solver.run_action(target_k=2, seed=0, deadline=monotonic() + 5)
    assert result.cleanup_confirmed is cleanup
    if cleanup:
        assert result.n == 2
        assert len(calls) == 2
        assert (result.receipt_path.parent / "recovered-certificate.json").read_bytes() == _certificate(target=2)
    else:
        assert result.n == 0 and result.outcome == "backend_failure"
        assert len(calls) == 1


def test_watcher_keeps_complete_quota_across_empty_and_partial_overwrites(tmp_path):
    path = tmp_path / "native.json"
    snapshot = []
    writes = iter([_certificate(target=2), b'{"bins":[]}', b'{"bins":['])

    def next_write(_):
        raw = next(writes, None)
        if raw is None:
            return True
        path.write_bytes(raw)
        return False

    packing._watch_certificate(path, SimpleNamespace(wait=next_write), snapshot, item_count=4)
    assert snapshot == [_certificate(target=2)]


def test_unpinned_executable_is_rejected(tmp_path):
    executable = tmp_path / "backend.exe"
    executable.write_bytes(b"wrong binary")
    with pytest.raises(ContractError, match="does not match the pin"):
        packing.PackingSolver(tmp_path / "input.json", backend_path=executable, work_dir=tmp_path)


def test_deadline_and_invalid_request_prevent_launch(solver, monkeypatch):
    calls = _fake_runner(monkeypatch, solver, native_bytes=_certificate())
    with pytest.raises(ContractError):
        solver.run_action(target_k=solver.upper + 1, seed=0, deadline=monotonic() + 5)
    result = solver.run_action(target_k=1, seed=0, deadline=monotonic() - 1)
    assert result.outcome == "action_timeout" and not calls


def test_drops_valid_token_if_observed_after_the_action_cutoff(solver, monkeypatch):
    clock = [10.0]
    monkeypatch.setattr(packing, "monotonic", lambda: clock[0])
    _fake_runner(monkeypatch, solver, native_bytes=_certificate())
    read_token = packing._read_token

    def read_late(path):
        token = read_token(path)
        clock[0] = 16.0
        return token

    monkeypatch.setattr(packing, "_read_token", read_late)
    result = solver.run_action(target_k=1, seed=0, deadline=15.0)
    assert result.outcome == "action_timeout" and result.output is None


def test_schedule_backfills_after_miss_then_retries_without_tightening_bound():
    schedule = packing._Schedule(upper=12, target=2)
    schedule.record(True)
    assert (schedule.best, schedule.target) == (2, 6)
    schedule.record(False)
    assert (schedule.target, schedule.variant, schedule.soft_miss) == (6, "auto", None)
    schedule.record(False)
    assert (schedule.target, schedule.soft_miss, schedule.upper) == (4, 6, 12)
    schedule.record(True)
    assert schedule.target == 5
    schedule.record(True)
    assert (schedule.target, schedule.variant) == (6, "auto")
    allowance = schedule.allowance()
    schedule.record(False)
    assert schedule.target == 6 and schedule.allowance() > allowance
    schedule.record(True)
    assert (schedule.target, schedule.soft_miss) == (8, None)


@pytest.mark.parametrize(("mode", "next_target"), [("linear", 3), ("adaptive", 6), ("exponential", 4), ("bound", 8)])
def test_growth_modes_only_jump_from_verified_gains(mode, next_target):
    schedule = packing._Schedule(upper=20, target=2, growth=mode)
    schedule.record(False)
    assert (schedule.target, schedule.best, schedule.upper) == (2, 0, 20)
    schedule.record(True)
    assert (schedule.target, schedule.best, schedule.upper) == (next_target, 2, 20)


def test_scan_keeps_accepted_bytes_if_a_later_job_fails_to_clean(monkeypatch, tmp_path, capsys):
    now = monotonic()
    accepted = b'accepted'
    calls = []

    def run_action(**kwargs):
        calls.append(kwargs)
        committed = len(calls) == 1
        return packing.PackingActionResult(
            accepted if committed else None, 2 if committed else 0,
            monotonic() if committed else None, "verified" if committed else "backend_failure",
            tmp_path / "receipt.json", now, committed,
        )

    fake = SimpleNamespace(upper=12, run_action=run_action)
    result = packing.scan(fake, seed=5, started=now, deadline=now + 120)
    assert result == (accepted, 2)
    assert [call["target_k"] for call in calls] == [2, 6]
    assert [call["seed"] for call in calls] == [5, 6]
    events = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    commits = [event for event in events if event["event"] == "verification"]
    assert len(commits) == 1
    assert commits[0]["header"]["byte_sha256"] == sha256(accepted).hexdigest()
    assert packing.scan(fake, seed=0, started=now, deadline=now) == (empty_output(), 0)
