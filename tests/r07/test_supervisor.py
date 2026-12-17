from dataclasses import dataclass, replace
from hashlib import sha256
from io import BytesIO
from threading import Event
from time import monotonic

import pytest

from adagraph_nest.r07 import supervisor as w2
from adagraph_nest.r07.problem import Pose, empty_output, parse, parse_output, serialize


@dataclass(frozen=True)
class MockVerifyResult:
    verdict: str
    n: int | None
    byte_sha256: str
    problem_digest: str
    model_id: str = "test-checker"
    verifier_version: str = "mock-v1"
    wa_interval: tuple | None = (0, 0)
    diagnostic: str = ""


@dataclass
class FakeClock:
    now: float = 0.0

    def __call__(self):
        return self.now


@pytest.fixture
def problem():
    return parse(b'{"L":6000,"W":1500,"pieces":[{"id":"C","quantity":1,"radius":2}]}')


def structural_token(problem, raw, *, max_bytes):
    # W0 runs for real. W1's geometry/verdict is mocked to exercise W2's boundary.
    placements = parse_output(problem, raw, max_bytes=max_bytes)
    return MockVerifyResult("VALID", len(placements), sha256(raw).hexdigest(), problem.problem_digest)


@pytest.fixture
def setup(monkeypatch, problem):
    clock = FakeClock()
    budget = w2.Budget(deadline=100, dispatch_until=60, verify_seconds=3, reap_seconds=4,
                       emit_fixed_seconds=2, emit_seconds_per_byte=0.0, safety_seconds=2)
    limits = w2.Limits(worker_cpu_tokens=2, worker_memory_bytes=128, max_pending=2,
                       max_pending_bytes=4096, max_bytes=2048)

    def make(*, verify=structural_token, timing=budget, caps=limits):
        monkeypatch.setattr(w2, "_verify", verify)
        return w2.Supervisor(problem, budget=timing, limits=caps, clock=clock)

    return clock, budget, limits, make


def candidate(problem, n, *, shift=0):
    return serialize(problem, [Pose(str(i), 0, 10 + i * 10 + shift, 10, 0, "fixture") for i in range(n)])


def header(problem, lease, raw):
    return w2.ProposalHeader(lease.action_id, problem.problem_digest, len(raw), sha256(raw).hexdigest())


def submit(sup, problem, lease, raw):
    return sup.offer(header(problem, lease, raw), lambda size: raw[:size])


def dispatch(sup, until=80):
    lease = sup.dispatch(until=until, cpu_tokens=1, memory_bytes=64)
    assert lease is not None
    return lease


def decision(sup):
    end = monotonic() + 3
    wake = Event()
    while monotonic() < end:
        result = sup.poll()
        if result is not None:
            return result
        wake.wait(0.001)
    pytest.fail("no verification decision")


@pytest.mark.parametrize("order, expected", [
    ((6, 7), ((0, 6), (6, 7))),
    ((7, 6), ((0, 7), (7, 7))),
])
def test_T20_arrival_order_compares_current_n(problem, setup, order, expected):
    _, _, _, make = setup
    sup = make()
    actions = {n: dispatch(sup) for n in (6, 7)}
    assert actions[6].b_j == actions[7].b_j == 0
    for n in order:
        assert submit(sup, problem, actions[n], candidate(problem, n)) == "queued"
    for n, transition in zip(order, expected):
        record = decision(sup)
        assert (record.b_before, record.b_after) == transition
        assert record.header.action_id == actions[n].action_id
        assert record.outcome == ("committed" if transition[1] > transition[0] else "not_improved")
    assert sup.best.raw == candidate(problem, 7)


def test_T28_stale_self_contained_proposal_can_improve_but_equal_n_cannot_overwrite(problem, setup):
    _, _, _, make = setup
    sup = make()
    early = dispatch(sup)
    later = dispatch(sup)
    assert submit(sup, problem, later, candidate(problem, 1)) == "queued"
    assert decision(sup).outcome == "committed"
    sup.reaped(later.action_id)
    assert dispatch(sup).b_j == 1
    raw = candidate(problem, 2)
    assert early.b_j == 0
    assert submit(sup, problem, early, raw) == "queued"
    assert decision(sup).outcome == "committed"
    assert submit(sup, problem, early, candidate(problem, 2, shift=50)) == "queued"
    assert decision(sup).outcome == "not_improved"
    assert sup.best.raw == raw


@pytest.mark.parametrize("change", [
    {"byte_sha256": sha256(b"different bytes").hexdigest()},
    {"problem_digest": "different problem"},
    {"model_id": "different model"},
    {"verifier_version": "different verifier"},
    {"n": True},
])
def test_T28_tampered_verifier_token_is_rejected(problem, setup, change):
    _, _, _, make = setup

    def verify(problem, raw, *, max_bytes):
        token = structural_token(problem, raw, max_bytes=max_bytes)
        return replace(token, **change) if token.n else token

    sup = make(verify=verify)
    assert submit(sup, problem, dispatch(sup), candidate(problem, 1)) == "queued"
    assert decision(sup).outcome == "token_mismatch"
    assert sup.best.raw == empty_output()


def test_T28_worker_cannot_send_a_token_or_swap_payload_bytes(problem, setup):
    _, _, limits, make = setup
    sup = make()
    lease = dispatch(sup)
    raw = candidate(problem, 1)
    token = structural_token(problem, raw, max_bytes=limits.max_bytes)
    proposal = header(problem, lease, raw)
    assert sup.offer(token, lambda _: pytest.fail("read without proposal header")) == "invalid_header"
    assert sup.offer(proposal, lambda _: token) == "payload_mismatch"
    assert sup.offer(proposal, lambda _: candidate(problem, 1, shift=1)) == "payload_mismatch"
    assert sup.poll() is None
    assert sup.best.n == 0


@pytest.mark.parametrize("explicit", [False, True])
def test_T20_drain_commits_timely_result_and_closes_intake_on_finalize(problem, setup, explicit):
    clock, _, _, make = setup
    sup = make()
    action = dispatch(sup)
    if explicit:
        sup.close_dispatch()
    clock.now = 59 if explicit else 60
    assert sup.phase is w2.Phase.DRAIN_VERIFY
    assert sup.dispatch(until=80, cpu_tokens=1, memory_bytes=64) is None
    raw = candidate(problem, 1) + b" \n"
    assert submit(sup, problem, action, raw) == "queued"
    sup.reaped(action.action_id)
    assert decision(sup).outcome == "committed"
    assert sup.begin_finalize() == clock.now + 4
    assert sup.phase is w2.Phase.FINALIZE
    assert sup.offer(header(problem, action, raw), lambda _: pytest.fail("intake closed")) == "intake_closed"

    class Sink(BytesIO):
        writes = flushes = 0

        def write(self, payload):
            self.writes += 1
            assert payload is sup.best.raw
            return super().write(payload)

        def flush(self):
            self.flushes += 1
            super().flush()

    sink = Sink()
    assert sup.emit(sink) == w2.Finalization((), False, False, False)
    assert sink.getvalue() == raw
    with pytest.raises(w2.ProtocolError, match="once"):
        sup.emit(sink)
    assert (sink.writes, sink.flushes) == (1, 1)


def test_T20_growth_must_leave_balanced_emit_reserve(problem, setup):
    clock, budget, _, make = setup
    sup = make(timing=replace(budget, emit_seconds_per_byte=0.02))
    action = dispatch(sup)
    small = candidate(problem, 1)
    assert submit(sup, problem, action, small) == "queued"
    assert decision(sup).outcome == "committed"
    clock.now = 75
    large = candidate(problem, 2) + b" " * 1200
    assert submit(sup, problem, action, large) == "queued"
    assert decision(sup).outcome == "emit_reserve"
    assert sup.best.raw == small


def test_T20_pending_verification_cannot_consume_protected_finish_time(problem, setup):
    clock, budget, _, make = setup
    sup = make()
    action = dispatch(sup)
    assert submit(sup, problem, action, candidate(problem, 1)) == "queued"
    finish_start = budget.deadline - budget.finish_reserve(len(sup.best.raw))
    clock.now = finish_start - budget.verify_seconds
    assert sup.phase is w2.Phase.DRAIN_VERIFY
    assert decision(sup).outcome == "verify_reserve"
    clock.now = finish_start
    assert sup.phase is w2.Phase.FINALIZE
    assert sup.best.raw == empty_output()


@pytest.mark.parametrize("failure, outcome", [("INVALID", "invalid"), ("UNKNOWN", "unknown"),
                                              ("exception", "verify_error")])
def test_T22_verification_failure_preserves_last_blob(problem, setup, failure, outcome):
    _, _, _, make = setup

    def verify(problem, raw, *, max_bytes):
        token = structural_token(problem, raw, max_bytes=max_bytes)
        if token.n < 2:
            return token
        if failure == "exception":
            raise OSError("checker crashed")
        return replace(token, verdict=failure, n=None)

    sup = make(verify=verify)
    action = dispatch(sup)
    clean = candidate(problem, 1)
    assert submit(sup, problem, action, clean) == "queued"
    assert decision(sup).outcome == "committed"
    assert submit(sup, problem, action, candidate(problem, 2)) == "queued"
    assert decision(sup).outcome == outcome
    assert sup.best.raw == clean


def test_T27_header_and_backpressure_precede_payload_read(problem, setup):
    _, _, limits, make = setup
    raw = candidate(problem, 1)
    sup = make(caps=replace(limits, max_pending_bytes=2 * len(raw) - 1))
    action = dispatch(sup)
    proposal = header(problem, action, raw)

    def must_not_read(_):
        pytest.fail("rejected header must leave body unread")

    assert sup.offer(replace(proposal, byte_length=limits.max_bytes + 1), must_not_read) == "payload_size"
    assert sup.offer(replace(proposal, contract_version="future"), must_not_read) == "invalid_header"
    assert sup.offer(replace(proposal, problem_digest="foreign"), must_not_read) == "invalid_header"
    assert sup.offer(replace(proposal, action_id=action.action_id + 1), must_not_read) == "inactive_action"
    assert submit(sup, problem, action, raw) == "queued"
    assert sup.offer(proposal, must_not_read) == "queue_full"
    assert decision(sup).outcome == "committed"
    assert submit(sup, problem, action, raw) == "queued"


def test_T13_T27_timed_out_verifier_still_holds_queue_slot(problem, setup):
    clock, budget, limits, make = setup
    entered = Event()
    unblock = Event()

    def verify(problem, raw, *, max_bytes):
        token = structural_token(problem, raw, max_bytes=max_bytes)
        if token.n:
            entered.set()
            unblock.wait(5)
        return token

    sup = make(verify=verify, caps=replace(limits, max_pending=1))
    action = dispatch(sup)
    raw = candidate(problem, 1)
    try:
        assert submit(sup, problem, action, raw) == "queued"
        assert sup.poll() is None
        assert entered.wait(2)
        clock.now = budget.verify_seconds
        assert decision(sup).outcome == "verify_timeout"
        assert sup.offer(header(problem, action, raw), lambda _: pytest.fail("slot still held")) == "queue_full"
        clock.now = sup.begin_finalize()
        report = sup.emit(BytesIO())
        assert report == w2.Finalization((action.action_id,), True, True, False)
        assert sup.best.raw == empty_output()
    finally:
        unblock.set()


def test_T29_elapsed_subdeadline_holds_lease_until_reaped(problem, setup):
    clock, _, _, make = setup
    sup = make()
    first = dispatch(sup, until=10)
    dispatch(sup)
    clock.now = 10
    expired = header(problem, first, candidate(problem, 1))
    assert sup.offer(expired, lambda _: pytest.fail("expired action")) == "inactive_action"
    assert sup.dispatch(until=80, cpu_tokens=1, memory_bytes=64) is None
    sup.reaped(first.action_id)
    sup.reaped(first.action_id)
    assert dispatch(sup).action_id > first.action_id


def test_T29_finalization_reports_unreaped_actions_and_wall_overrun(setup):
    clock, budget, _, make = setup
    sup = make()
    action = dispatch(sup)
    # Pick the time at which the empty incumbent's protected finish window begins.
    clock.now = budget.deadline - budget.finish_reserve(len(sup.best.raw))
    assert sup.phase is w2.Phase.FINALIZE
    assert sup.begin_finalize() == clock.now + budget.reap_seconds
    sink = BytesIO()
    with pytest.raises(w2.ProtocolError, match="cleanup"):
        sup.emit(sink)
    assert sink.getvalue() == b""
    clock.now = budget.deadline
    assert sup.emit(sink) == w2.Finalization((action.action_id,), False, True, True)
    assert sink.getvalue() == empty_output()


def test_startup_rejects_unverified_empty_fallback(setup):
    _, _, _, make = setup

    def verify(problem, raw, *, max_bytes):
        return replace(structural_token(problem, raw, max_bytes=max_bytes), verdict="UNKNOWN", n=None)

    with pytest.raises(w2.ProtocolError, match="empty output"):
        make(verify=verify)


def test_real_checker_rejects_overlap_and_binds_exact_output(problem, setup):
    verifier = pytest.importorskip("adagraph_nest.r07.verifier")
    clock, budget, limits, _ = setup
    sup = w2.Supervisor(problem, budget=budget, limits=limits, clock=clock)
    assert sup.best.token == verifier.verify_bytes(problem, empty_output(), max_bytes=limits.max_bytes)
    lease = dispatch(sup)
    raw = candidate(problem, 1) + b" \n"
    sup.close_dispatch()
    assert submit(sup, problem, lease, raw) == "queued"
    assert decision(sup).outcome == "committed"
    assert sup.best.token == verifier.verify_bytes(problem, raw, max_bytes=limits.max_bytes)
    overlap = serialize(problem, [Pose(str(i), 0, 10, 10, 0, "fixture") for i in range(2)])
    assert submit(sup, problem, lease, overlap) == "queued"
    assert decision(sup).outcome == "invalid"
    sup.reaped(lease.action_id)
    sup.begin_finalize()
    sink = BytesIO()
    assert sup.emit(sink) == w2.Finalization((), False, False, False)
    assert sink.getvalue() == raw
