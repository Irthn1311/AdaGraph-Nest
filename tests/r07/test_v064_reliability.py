from dataclasses import asdict, replace
from fractions import Fraction
import json
import os
from pathlib import Path
import sys
from time import monotonic

import pytest

from adagraph_nest.r07 import v064_reliability as reliability
from adagraph_nest.r07.problem import Pose, empty_output, parse, serialize, waste_area_interval
from adagraph_nest.r07.runner import InvocationResult
from adagraph_nest.r07.v063_hybrid import Incumbent
from adagraph_nest.r07.verifier import verify_bytes


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(reliability, "monotonic", clock)
    return clock


@pytest.fixture
def layout(tmp_path):
    input_path = tmp_path / "input.json"
    input_bytes = b'''{"L":6000,"W":1500,"pieces":[
        {"id":"disk","radius":25,"quantity":1},
        {"id":"bar","vertices":[[0,0],[100,0],[100,40],[0,40]],"quantity":1}
    ]}'''
    input_path.write_bytes(input_bytes)
    problem = parse(input_bytes)
    first = [Pose("d0", 0, 100, 100, 0, "fixture"), Pose("p0", 1, 100, 200, 0, "fixture")]
    second = [Pose("d1", 0, 400, 100, 0, "fixture"), Pose("p1", 1, 400, 200, 0, "fixture")]
    old = serialize(problem, first)
    raw = serialize(problem, first + second)
    token = verify_bytes(problem, raw)
    assert token.verdict == "VALID" and token.n == 2
    return input_path, problem, Incumbent(old, 1, 99.0, verify_bytes(problem, old)), raw, token


@pytest.fixture
def fake_job(monkeypatch, clock):
    def install(token, *, status="exited", confirmed=True, returncode=0, end_delta=0.08, entry_delay=0.0):
        def run(argv, *, cwd, stdout_path, stderr_path, wall_seconds, cleanup_reserve_seconds,
                job_memory_limit_bytes, job_affinity_mask, sample_working_set):
            started = clock() + entry_delay
            drain_deadline = started + wall_seconds
            execution_cutoff = drain_deadline - cleanup_reserve_seconds
            clock.now = execution_cutoff + end_delta
            assert (cwd / "candidate.json").is_file()
            assert "--variant" in argv and "hybrid-fit" in argv
            stdout_path.write_text(json.dumps(asdict(token), default=str), encoding="utf-8")
            return InvocationResult(
                argv=tuple(argv), cwd=str(cwd), stdout_path=str(stdout_path), stderr_path=str(stderr_path),
                started_at=started, execution_cutoff=execution_cutoff, deadline=drain_deadline, finished_at=clock(),
                status=status, pid=123, returncode=returncode, termination_requested=status == "timed_out",
                cleanup_confirmed=confirmed, errors=() if confirmed else ("Job drain unconfirmed",), cpu_seconds=None,
                reported_peak_job_memory_bytes=None, total_processes=1,
                job_memory_limit_bytes=job_memory_limit_bytes, job_affinity_mask=job_affinity_mask,
            )
        monkeypatch.setattr(reliability, "run_invocation", run)
    return install


def test_stages_leave_outer_final_pad_and_decline_late_dispatch(clock):
    planner = reliability.LeasePlanner(120.0, outer_deadline=119.65)
    lease = planner.next_action(15)
    assert lease.started_at == 100
    assert lease.search_cutoff < lease.search_cleanup_deadline < lease.conversion_cutoff < lease.token_cutoff
    assert lease.token_cutoff < lease.cleanup_deadline < lease.action_deadline == 115
    assert lease.final_deadline == planner.final_deadline == 119.65
    clipped = planner.next_action(120)
    assert clipped.action_deadline == planner.dispatch_deadline == pytest.approx(118.9)
    # C3 outer-timeout pattern: another slice could overrun and lose the old stdout.
    clock.now = 117.1
    assert planner.next_action(5) is None
    assert clock() < planner.dispatch_deadline < planner.final_deadline


def test_tail_reserve_learns_within_one_invocation(clock):
    planner = reliability.LeasePlanner(130)
    cold = planner.next_action(7.5)
    planner.observe(conversion_seconds=0.8, admission_seconds=2.4, cleanup_seconds=0.6)
    warm = planner.next_action(7.5)
    assert warm.action_deadline == cold.action_deadline
    assert warm.conversion_cutoff - warm.search_cleanup_deadline == pytest.approx(1.0)
    assert warm.token_cutoff - warm.conversion_cutoff == pytest.approx(3.0)
    assert warm.cleanup_deadline - warm.token_cutoff == pytest.approx(0.75)
    assert warm.search_cleanup_deadline - warm.search_cutoff == pytest.approx(0.75)
    assert warm.search_cutoff < cold.search_cutoff
    assert planner.next_action(5) is None
    assert reliability.LeasePlanner(130).next_action(7.5) == cold


def test_large_candidate_reserve_is_applied_to_the_first_lease(clock):
    planner = reliability.LeasePlanner(130)
    floor = 4.0
    minimum = planner.minimum_action_seconds(admission_floor_seconds=floor)
    assert planner.next_action(minimum - 0.05, admission_floor_seconds=floor) is None
    lease = planner.next_action(minimum + 0.05, admission_floor_seconds=floor)
    assert lease.token_cutoff - lease.conversion_cutoff == pytest.approx(floor)
    planner.observe(admission_seconds=4.8)
    assert planner.minimum_action_seconds(admission_floor_seconds=floor) > minimum
    assert planner.next_action(minimum + 0.05, admission_floor_seconds=floor) is None


def test_exact_free_target_admission_can_finish_after_token_cutoff(tmp_path, layout, fake_job, clock):
    input_path, problem, incumbent, raw, token = layout
    fake_job(token)
    planner = reliability.LeasePlanner(120)
    lease = planner.next_action(7.5)
    admission = reliability.HybridFitAdmission(input_path, problem, upper=2, job_memory_limit_bytes=64 << 20)
    result = admission.admit(raw, None, lease, tmp_path / "admit", proposal_cleanup_confirmed=True)
    assert result.outcome == "verified" and result.output is raw and result.token == token
    assert lease.token_cutoff < result.verified_at < lease.cleanup_deadline < lease.action_deadline
    assert result.finished_at == result.verified_at == clock()
    invocation = json.loads(result.receipt_path.read_bytes())
    assert invocation["execution_cutoff"] <= lease.token_cutoff
    assert invocation["deadline"] <= lease.cleanup_deadline
    assert invocation["job_memory_limit_bytes"] == 64 << 20
    assert result.receipt_path.with_name("candidate.json").read_bytes() == raw
    committed = reliability.commit_incumbent(incumbent, result, lease)
    assert committed.raw is raw and committed.n == 2
    assert reliability.commit_incumbent(committed, result, lease) is committed
    assert reliability.commit_incumbent(incumbent, result, replace(lease)) is incumbent
    clock.now = lease.action_deadline
    assert reliability.commit_incumbent(incumbent, result, lease) is incumbent


@pytest.mark.parametrize("confirmed", [True, False])
def test_published_token_on_timeout_requires_recovery_of_old_incumbent(
        tmp_path, layout, fake_job, clock, confirmed):
    input_path, problem, incumbent, raw, token = layout
    # C3 admission failure pattern: the token exists, but root exit missed its cutoff.
    fake_job(token, status="timed_out", confirmed=confirmed, returncode=None)
    planner = reliability.LeasePlanner(160)
    lease = planner.next_action(7.5)
    admission = reliability.HybridFitAdmission(input_path, problem)
    result = admission.admit(raw, 2, lease, tmp_path / "timed-out", proposal_cleanup_confirmed=True)
    assert result.receipt_path.with_name("token.json").is_file()
    assert result.outcome == ("admission_timeout" if confirmed else "admission_cleanup_failure")
    assert result.cleanup_confirmed is confirmed and result.output is None and result.token is None
    assert reliability.commit_incumbent(incumbent, result, lease) is incumbent
    planner.observe(result)
    if confirmed:
        following = planner.next_action(12)
        assert following.token_cutoff - following.conversion_cutoff > lease.token_cutoff - lease.conversion_cutoff
        fake_job(token)
        recovered = admission.admit(raw, 2, following, tmp_path / "following", proposal_cleanup_confirmed=True)
        assert reliability.commit_incumbent(incumbent, recovered, following).raw is raw
    else:
        assert planner.next_action(12) is None
        assert reliability.LeasePlanner(160).next_action(12) is not None


@pytest.mark.parametrize(("changes", "outcome"), [
    ({"problem_digest": "0" * 64}, "admission_identity_failure"),
    ({"byte_sha256": "0" * 64}, "admission_identity_failure"),
    ({"model_id": "different-model"}, "admission_token_failure"),
    ({"verifier_version": "different-version"}, "admission_token_failure"),
    ({"wa_interval": (Fraction(0), Fraction(0))}, "admission_rejected"),
    ({"verdict": "INVALID", "n": None, "wa_interval": None}, "admission_rejected"),
])
def test_rejects_token_identity_model_and_score(tmp_path, layout, fake_job, clock, changes, outcome):
    input_path, problem, incumbent, raw, token = layout
    fake_job(replace(token, **changes))
    lease = reliability.LeasePlanner(120).next_action(7.5)
    result = reliability.HybridFitAdmission(input_path, problem).admit(
        raw, 2, lease, tmp_path / "reject", proposal_cleanup_confirmed=True,
    )
    assert result.outcome == outcome and result.cleanup_confirmed and result.output is None
    assert reliability.commit_incumbent(incumbent, result, lease) is incumbent


def test_requires_exact_target_or_positive_free_target_within_both_uppers(tmp_path, layout, fake_job, clock):
    input_path, problem, _, raw, token = layout
    planner = reliability.LeasePlanner(175)
    admission = reliability.HybridFitAdmission(input_path, problem)
    tight = reliability.HybridFitAdmission(input_path, problem, upper=1)
    larger_than_model = admission.upper + 1
    cases = (
        ("different-quota", admission, raw, token, 1),
        ("empty", admission, empty_output(), verify_bytes(problem, empty_output()), None),
        ("certified-upper", tight, raw, token, None),
        ("model-upper", admission, raw, replace(token, n=larger_than_model, wa_interval=waste_area_interval(
            problem, larger_than_model)), None),
    )
    for name, checker, candidate, response, target in cases:
        fake_job(response)
        lease = planner.next_action(7.5)
        result = checker.admit(candidate, target, lease, tmp_path / name, proposal_cleanup_confirmed=True)
        assert result.outcome == "admission_rejected" and result.cleanup_confirmed and result.output is None


@pytest.mark.parametrize(("entry_delay", "end_delta", "outcome"), [
    (0.02, 0.08, "admission_timeout"),        # Relative runner entry drift crossed the absolute cutoff.
    (0.0, 0.33, "admission_cleanup_late"),  # Drain occurred, but after the handoff window.
])
def test_rejects_late_runner_clocks_without_losing_clean_incumbent(
        tmp_path, layout, fake_job, clock, entry_delay, end_delta, outcome):
    input_path, problem, incumbent, raw, token = layout
    fake_job(token, end_delta=end_delta, entry_delay=entry_delay)
    lease = reliability.LeasePlanner(120).next_action(7.5)
    result = reliability.HybridFitAdmission(input_path, problem).admit(
        raw, 2, lease, tmp_path / "late", proposal_cleanup_confirmed=True,
    )
    assert result.outcome == outcome and result.cleanup_confirmed
    assert reliability.commit_incumbent(incumbent, result, lease) is incumbent


def test_refuses_proposal_from_unconfirmed_search(tmp_path, layout, clock, monkeypatch):
    input_path, problem, incumbent, raw, _ = layout
    monkeypatch.setattr(reliability, "run_invocation", lambda *a, **kw: pytest.fail("Job was launched"))
    planner = reliability.LeasePlanner(120)
    lease = planner.next_action(7.5)
    result = reliability.HybridFitAdmission(input_path, problem).admit(
        raw, 2, lease, tmp_path / "unconfirmed", proposal_cleanup_confirmed=False,
    )
    assert not result.cleanup_confirmed and result.outcome == "proposal_cleanup_failure"
    assert not result.receipt_path.parent.exists()
    planner.observe(result)
    assert planner.next_action(7.5) is None
    assert reliability.commit_incumbent(incumbent, result, lease) is incumbent


def test_slow_staging_cannot_launch_verifier(tmp_path, layout, clock, monkeypatch):
    input_path, problem, incumbent, raw, _ = layout
    planner = reliability.LeasePlanner(120)
    lease = planner.next_action(7.5)
    write_bytes = Path.write_bytes

    def slow_write(path, contents):
        result = write_bytes(path, contents)
        clock.now = lease.conversion_cutoff + 0.01
        return result

    monkeypatch.setattr(Path, "write_bytes", slow_write)
    monkeypatch.setattr(reliability, "run_invocation", lambda *a, **kw: pytest.fail("Job was launched"))
    result = reliability.HybridFitAdmission(input_path, problem).admit(
        raw, 2, lease, tmp_path / "slow", proposal_cleanup_confirmed=True,
    )
    assert result.outcome == "admission_conversion_cutoff" and result.invocation is None
    assert result.staging_seconds == pytest.approx(clock() - lease.started_at)
    assert result.cleanup_confirmed and reliability.commit_incumbent(incumbent, result, lease) is incumbent


def test_readback_cannot_commit_after_action_deadline(tmp_path, layout, fake_job, clock, monkeypatch):
    input_path, problem, incumbent, raw, token = layout
    fake_job(token)
    lease = reliability.LeasePlanner(120).next_action(7.5)
    original_read = reliability._read_token

    def slow_read(path):
        result = original_read(path)
        clock.now = lease.action_deadline
        return result

    monkeypatch.setattr(reliability, "_read_token", slow_read)
    result = reliability.HybridFitAdmission(input_path, problem).admit(
        raw, 2, lease, tmp_path / "readback", proposal_cleanup_confirmed=True,
    )
    assert result.outcome == "admission_commit_cutoff" and result.invocation.cleanup_confirmed
    assert reliability.commit_incumbent(incumbent, result, lease) is incumbent


def test_preflight_does_not_reuse_existing_tokens_or_launch_at_cutoff(tmp_path, layout, clock, monkeypatch):
    input_path, problem, _, raw, token = layout
    monkeypatch.setattr(reliability, "run_invocation", lambda *a, **kw: pytest.fail("Job was launched"))
    lease = reliability.LeasePlanner(120).next_action(7.5)
    folder = tmp_path / "old"
    folder.mkdir()
    token_path = folder / "token.json"
    stale = json.dumps(asdict(token), default=str)
    token_path.write_text(stale, encoding="utf-8")
    result = reliability.HybridFitAdmission(input_path, problem).admit(
        raw, 2, lease, folder, proposal_cleanup_confirmed=True,
    )
    assert result.outcome == "admission_stage_failure" and token_path.read_text(encoding="utf-8") == stale
    clock.now = lease.search_cutoff
    with pytest.raises(TimeoutError):
        reliability.run_leased([sys.executable], cwd=folder, stdout_path=token_path, stderr_path=folder / "err",
                               execution_cutoff=lease.search_cutoff, cleanup_deadline=lease.search_cleanup_deadline)


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object smoke")
def test_real_isolated_worker(tmp_path, layout):
    input_path, problem, incumbent, raw, token = layout
    native_library = os.getenv("ADAGRAPH_V064_TEST_VERIFIER")
    pin = os.getenv("ADAGRAPH_V064_TEST_VERIFIER_SHA256")
    mask = os.getenv("ADAGRAPH_V064_TEST_AFFINITY")
    admission = reliability.HybridFitAdmission(
        input_path, problem, native_library=Path(native_library) if native_library else None,
        native_library_sha256=pin, job_affinity_mask=int(mask, 0) if mask else None,
        job_memory_limit_bytes=128 << 20,
    )
    lease = reliability.LeasePlanner(monotonic() + 8).next_action(7)
    result = admission.admit(raw, None, lease, tmp_path / "real-verify", proposal_cleanup_confirmed=True)
    assert result.outcome == "verified" and result.token == token
    assert reliability.commit_incumbent(incumbent, result, lease).raw is raw
    native = json.loads(result.receipt_path.with_name("verifier-native.json").read_bytes())
    assert native["requested_variant"] == "hybrid-fit"
    if native_library and pin:
        assert native["effective_variant"] == "hybrid-fit" and native["library_sha256"] == pin.lower()
    else:
        assert native["effective_variant"] == "reference" and native["fallback_reason"]


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object smoke")
def test_real_job_is_timed_out_and_drained_after_flushing_token(tmp_path, layout, monkeypatch):
    input_path, problem, incumbent, raw, token = layout
    token_json = json.dumps(asdict(token), default=str)
    code = f"import time; print({token_json!r}, flush=True); time.sleep(20)"
    monkeypatch.setattr(reliability, "_isolated_python", lambda *a: [sys.executable, "-I", "-S", "-B", "-c", code])
    mask = os.getenv("ADAGRAPH_V064_TEST_AFFINITY")
    admission = reliability.HybridFitAdmission(input_path, problem, job_affinity_mask=int(mask, 0) if mask else None)
    now = monotonic()
    lease = reliability.ActionLease(now, now + 0.1, now + 0.2, now + 0.6, now + 1.1,
                                   now + 1.8, now + 2.1, now + 3.0)
    result = admission.admit(raw, 2, lease, tmp_path / "flushed-token", proposal_cleanup_confirmed=True)
    assert result.receipt_path.with_name("token.json").read_text(encoding="utf-8").strip() == token_json
    assert result.invocation.termination_requested and result.invocation.cleanup_confirmed
    assert result.outcome == "admission_timeout" and result.cleanup_confirmed
    assert reliability.commit_incumbent(incumbent, result, lease) is incumbent


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object smoke")
def test_real_outer_job_can_return_incumbent_when_late_dispatch_is_refused(tmp_path, layout):
    input_path, _, incumbent, _, _ = layout
    previous = tmp_path / "previous.json"
    previous.write_bytes(incumbent.raw)
    # Synthetic coordinator only. Exercise the outer stdout window using an
    # incumbent that was verified before the attempted late dispatch.
    code = """
from pathlib import Path
import sys
from time import monotonic, sleep

sys.path.insert(0, sys.argv[1])
from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.v064_reliability import LeasePlanner
from adagraph_nest.r07.verifier import verify_bytes

prior = Path(sys.argv[3]).read_bytes()
assert verify_bytes(parse(Path(sys.argv[2]).read_bytes()), prior).n == 1
planner = LeasePlanner(float(sys.argv[4]))
sleep(max(0, planner.dispatch_deadline - 0.15 - monotonic()))
assert monotonic() < planner.final_deadline
assert planner.next_action(10.0) is None
sys.stdout.buffer.write(prior)
sys.stdout.buffer.flush()
"""
    execution_cutoff = monotonic() + 2.5
    cleanup_deadline = execution_cutoff + 0.5
    source_root = Path(reliability.__file__).resolve().parents[2]
    stdout = tmp_path / "outer.stdout"
    stderr = tmp_path / "outer.stderr"
    mask = os.getenv("ADAGRAPH_V064_TEST_AFFINITY")
    job = reliability.run_leased(
        [sys.executable, "-I", "-B", "-c", code, str(source_root), str(input_path), str(previous),
         str(execution_cutoff - 0.10)], cwd=tmp_path, stdout_path=stdout, stderr_path=stderr,
        execution_cutoff=execution_cutoff, cleanup_deadline=cleanup_deadline,
        job_affinity_mask=int(mask, 0) if mask else None,
    )
    assert reliability.exited_within_lease(job, execution_cutoff=execution_cutoff, cleanup_deadline=cleanup_deadline)
    assert stdout.read_bytes() == incumbent.raw and stderr.read_bytes() == b""
