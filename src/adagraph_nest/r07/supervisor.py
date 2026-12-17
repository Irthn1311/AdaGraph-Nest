"""Parent-side supervision of immutable contest output proposals.

Drive the methods from one parent event loop. The transport supplies parsed
headers and nonblocking bounded reads. The runner supplies process termination
observations and waits between polls. This module accounts for leases and time
but cannot enforce OS resource caps or interrupt a blocking sink or verifier.
"""

from __future__ import annotations

from collections import deque
from concurrent.futures import Future
from dataclasses import dataclass, replace
from enum import Enum
from hashlib import sha256
from math import isfinite
import re
from threading import Thread
from time import monotonic
from typing import TYPE_CHECKING, BinaryIO, Callable

from .problem import CONTRACT_VERSION, MAX_OUTPUT_BYTES, Problem, empty_output

if TYPE_CHECKING:
    from .verifier import VerifyResult


class ProtocolError(RuntimeError):
    """The invocation could not establish or emit a valid fallback."""


class Phase(str, Enum):
    DISPATCH_OPEN = "DISPATCH_OPEN"
    DRAIN_VERIFY = "DRAIN_VERIFY"
    FINALIZE = "FINALIZE"


@dataclass(frozen=True, slots=True)
class Budget:
    # Absolute monotonic times in the same clock domain as the invocation.
    deadline: float
    dispatch_until: float
    verify_seconds: float
    reap_seconds: float
    emit_fixed_seconds: float
    emit_seconds_per_byte: float
    safety_seconds: float

    def __post_init__(self) -> None:
        reserves = (self.verify_seconds, self.reap_seconds, self.emit_fixed_seconds,
                    self.emit_seconds_per_byte, self.safety_seconds)
        if (not isfinite(self.deadline) or not isfinite(self.dispatch_until)
                or self.dispatch_until > self.deadline
                or any(not isfinite(value) or value < 0 for value in reserves)
                or self.verify_seconds == 0):
            raise ValueError("invalid supervisor budget")

    def finish_reserve(self, byte_length: int) -> float:
        return (self.reap_seconds + self.emit_fixed_seconds
                + byte_length * self.emit_seconds_per_byte + self.safety_seconds)


@dataclass(frozen=True, slots=True)
class Limits:
    # Worker capacity remaining after the runner budgets the parent and verifier.
    worker_cpu_tokens: int
    worker_memory_bytes: int
    max_pending: int = 4
    max_pending_bytes: int = MAX_OUTPUT_BYTES
    max_bytes: int = MAX_OUTPUT_BYTES

    def __post_init__(self) -> None:
        values = (self.worker_cpu_tokens, self.worker_memory_bytes,
                  self.max_pending, self.max_pending_bytes, self.max_bytes)
        if (any(type(value) is not int or value <= 0 for value in values)
                or self.max_bytes > MAX_OUTPUT_BYTES):
            raise ValueError("invalid supervisor limits")


@dataclass(frozen=True, slots=True)
class ActionLease:
    action_id: int
    until: float
    cpu_tokens: int
    memory_bytes: int
    b_j: int


@dataclass(frozen=True, slots=True)
class ProposalHeader:
    action_id: int
    problem_digest: str
    byte_length: int
    byte_sha256: str
    contract_version: str = CONTRACT_VERSION


@dataclass(frozen=True, slots=True)
class VerifiedBlob:
    raw: bytes
    token: VerifyResult

    @property
    def n(self) -> int:
        return self.token.n


@dataclass(frozen=True, slots=True)
class Decision:
    header: ProposalHeader
    outcome: str
    at: float
    b_before: int
    b_after: int


@dataclass(frozen=True, slots=True)
class Finalization:
    unreaped_action_ids: tuple[int, ...]
    verifier_running: bool
    cleanup_overrun: bool
    deadline_missed: bool


@dataclass(slots=True)
class _Verification:
    thread: Thread
    result: Future[tuple[float, VerifyResult | Exception]]


@dataclass(slots=True)
class _PendingCheck:
    header: ProposalHeader
    raw: bytes
    due: float
    check: _Verification
    timeout_reported: bool = False


def _verify(problem: Problem, raw: bytes, *, max_bytes: int) -> VerifyResult:
    from .verifier import verify_bytes

    return verify_bytes(problem, raw, max_bytes=max_bytes)


class Supervisor:
    """Single-writer supervisor with byte-only worker ingress.

    One daemon thread services the verification slot. The invocation can
    supply a deadline-aware isolated verifier backend. A timed out check loses
    commit eligibility and occupies the slot until its task exits. The
    reserves are estimates to be calibrated on the deployment host.
    """

    def __init__(self, problem: Problem, *, budget: Budget, limits: Limits,
                 clock: Callable[[], float] = monotonic,
                 verify_candidate: Callable[[Problem, bytes, int, float], VerifyResult] | None = None) -> None:
        self._problem = problem
        self._budget = budget
        self._limits = limits
        self._clock = clock
        self._verify_candidate = verify_candidate
        self._leases: dict[int, ActionLease] = {}
        self._next_action_id = 1
        self._queue: deque[tuple[ProposalHeader, bytes]] = deque()
        self._pending_bytes = 0
        self._check: _PendingCheck | None = None
        self._cleanup_deadline: float | None = None
        self._late_reap = False
        self._emitting = False

        raw = empty_output()
        now = clock()
        due = now + budget.verify_seconds
        if len(raw) > limits.max_bytes or due >= budget.deadline - budget.finish_reserve(len(raw)):
            raise ProtocolError("empty output verification and finalization do not fit")
        try:
            check = self._start_verification(raw, due, fallback=True)
            completed, token = check.result.result(timeout=max(0.0, due - clock()))
        except Exception as exc:
            raise ProtocolError("empty output verification failed") from exc
        if isinstance(token, Exception):
            raise ProtocolError("empty output verification failed") from token
        if (completed >= due or not self._matches(token, sha256(raw).hexdigest())
                or token.n != 0 or clock() >= budget.deadline - budget.finish_reserve(len(raw))):
            raise ProtocolError("empty output was not verified in budget")
        self._best = VerifiedBlob(raw, token)
        self._phase = Phase.DISPATCH_OPEN
        self._refresh(clock())

    @property
    def best(self) -> VerifiedBlob:
        return self._best

    @property
    def phase(self) -> Phase:
        self._refresh(self._clock())
        return self._phase

    def _start_verification(self, raw: bytes, due: float, *, fallback: bool = False) -> _Verification:
        result: Future[tuple[float, VerifyResult | Exception]] = Future()

        def run() -> None:
            try:
                if fallback or self._verify_candidate is None:
                    token = _verify(self._problem, raw, max_bytes=self._limits.max_bytes)
                else:
                    token = self._verify_candidate(self._problem, raw, self._limits.max_bytes, due)
            except Exception as exc:
                result.set_result((self._clock(), exc))
            except BaseException:
                result.set_result((self._clock(), RuntimeError("verifier thread interrupted")))
            else:
                result.set_result((self._clock(), token))

        thread = Thread(target=run, name="r07-verifier", daemon=True)
        thread.start()
        return _Verification(thread, result)

    def _matches(self, token: VerifyResult, byte_digest: str) -> bool:
        return (token.verdict == "VALID" and type(token.n) is int and token.n >= 0
                and token.byte_sha256 == byte_digest
                and token.problem_digest == self._problem.problem_digest
                and isinstance(token.model_id, str) and bool(token.model_id)
                and isinstance(token.verifier_version, str) and bool(token.verifier_version))

    def _cutoff(self, length: int) -> float:
        return self._budget.deadline - self._budget.finish_reserve(length)

    def _refresh(self, now: float) -> None:
        cutoff = self._cutoff(len(self._best.raw))
        if self._phase is not Phase.FINALIZE and now >= cutoff:
            self._enter_finalize(now)
        elif self._phase is Phase.DISPATCH_OPEN and (
            now >= self._budget.dispatch_until or now + self._budget.verify_seconds >= cutoff
        ):
            self._phase = Phase.DRAIN_VERIFY

    def close_dispatch(self) -> None:
        if self.phase is Phase.DISPATCH_OPEN:
            self._phase = Phase.DRAIN_VERIFY

    def set_verification_reserve(self, seconds: float) -> None:
        """Adjust the next serial action while no lease or verification is active."""
        pending = self._check
        if pending is not None and pending.timeout_reported and not pending.check.thread.is_alive():
            self._check = None
            self._pending_bytes -= len(pending.raw)
        if self._phase is not Phase.DISPATCH_OPEN or self._leases or self._queue or self._check:
            raise ProtocolError("verification reserve requires idle dispatch")
        self._budget = replace(self._budget, verify_seconds=seconds)

    def dispatch(self, *, until: float, cpu_tokens: int, memory_bytes: int) -> ActionLease | None:
        """Reserve an action up to an absolute subdeadline and capture current n."""
        now = self._clock()
        self._refresh(now)
        if (self._phase is not Phase.DISPATCH_OPEN or not isfinite(until) or until <= now
                or until + self._budget.verify_seconds >= self._cutoff(len(self._best.raw))
                or type(cpu_tokens) is not int or cpu_tokens <= 0
                or type(memory_bytes) is not int or memory_bytes <= 0):
            return None
        leases = self._leases.values()
        if (sum(lease.cpu_tokens for lease in leases) + cpu_tokens > self._limits.worker_cpu_tokens
                or sum(lease.memory_bytes for lease in leases) + memory_bytes > self._limits.worker_memory_bytes):
            return None
        lease = ActionLease(self._next_action_id, until, cpu_tokens, memory_bytes, self._best.n)
        self._leases[lease.action_id] = lease
        self._next_action_id += 1
        return lease

    def reaped(self, action_id: int) -> None:
        """Runner confirms actual termination after forwarding any buffered proposal."""
        lease = self._leases.pop(action_id, None)
        if lease is not None and self._cleanup_deadline is not None and self._clock() > self._cleanup_deadline:
            self._late_reap = True

    def offer(self, header: ProposalHeader, read_payload: Callable[[int], bytes]) -> str:
        """Admit one complete frame. Reader must return immediately with at most the requested bytes.

        A rejected header leaves its payload unread. The transport must drop or
        discard that frame with bounded I/O. The parent calls this only when a
        complete frame is available for bounded read, and never passes tokens.
        """
        now = self._clock()
        self._refresh(now)
        if self._phase is Phase.FINALIZE:
            return "intake_closed"
        if (type(header) is not ProposalHeader or type(header.contract_version) is not str
                or header.contract_version != CONTRACT_VERSION or type(header.problem_digest) is not str
                or header.problem_digest != self._problem.problem_digest
                or type(header.action_id) is not int or type(header.byte_length) is not int
                or type(header.byte_sha256) is not str
                or re.fullmatch(r"[0-9a-f]{64}", header.byte_sha256) is None):
            return "invalid_header"
        lease = self._leases.get(header.action_id)
        if lease is None or now >= lease.until:
            return "inactive_action"
        if not 0 < header.byte_length <= self._limits.max_bytes:
            return "payload_size"
        if (len(self._queue) + (self._check is not None) >= self._limits.max_pending
                or self._pending_bytes + header.byte_length > self._limits.max_pending_bytes):
            return "queue_full"
        try:
            raw = read_payload(header.byte_length)
        except (OSError, ValueError):
            return "payload_read_failed"
        if (type(raw) is not bytes or len(raw) != header.byte_length
                or sha256(raw).hexdigest() != header.byte_sha256):
            return "payload_mismatch"
        now = self._clock()
        self._refresh(now)
        if self._phase is Phase.FINALIZE:
            return "intake_closed"
        if now >= lease.until:
            return "inactive_action"
        self._queue.append((header, raw))
        self._pending_bytes += len(raw)
        return "queued"

    def poll(self) -> Decision | None:
        """Advance one parent-side verification step without waiting for a task."""
        now = self._clock()
        self._refresh(now)
        if self._phase is Phase.FINALIZE:
            return None
        pending = self._check
        if pending is not None:
            if pending.check.thread.is_alive():
                if now >= pending.due and not pending.timeout_reported:
                    pending.timeout_reported = True
                    return Decision(pending.header, "verify_timeout", now, self._best.n, self._best.n)
                return None
            self._check = None
            self._pending_bytes -= len(pending.raw)
            if not pending.timeout_reported:
                return self._decide(pending)
        if self._queue:
            header, raw = self._queue.popleft()
            due = now + self._budget.verify_seconds
            if due >= self._cutoff(len(self._best.raw)):
                self._pending_bytes -= len(raw)
                return Decision(header, "verify_reserve", now, self._best.n, self._best.n)
            try:
                self._check = _PendingCheck(header, raw, due, self._start_verification(raw, due))
            except RuntimeError:
                self._pending_bytes -= len(raw)
                return Decision(header, "verify_error", now, self._best.n, self._best.n)
        return None

    def _decide(self, pending: _PendingCheck) -> Decision:
        before = self._best.n
        now = self._clock()
        active = self._best.token
        if not pending.check.result.done():
            return Decision(pending.header, "verify_error", now, before, before)
        completed, token = pending.check.result.result(timeout=0)
        if completed >= pending.due:
            outcome = "verify_timeout"
        elif isinstance(token, TimeoutError):
            outcome = "verify_timeout"
        elif isinstance(token, Exception):
            outcome = "verify_error"
        elif token.verdict != "VALID":
            outcome = "invalid" if token.verdict == "INVALID" else "unknown"
        elif (not self._matches(token, pending.header.byte_sha256)
              or token.model_id != active.model_id or token.verifier_version != active.verifier_version):
            outcome = "token_mismatch"
        elif token.n <= before:
            outcome = "not_improved"
        else:
            now = self._clock()
            length = max(len(self._best.raw), len(pending.raw))
            if now >= self._cutoff(length):
                outcome = "emit_reserve"
            else:
                self._best = VerifiedBlob(pending.raw, token)
                outcome = "committed"
        self._refresh(now)
        return Decision(pending.header, outcome, now, before, self._best.n)

    def _enter_finalize(self, now: float) -> float:
        self._phase = Phase.FINALIZE
        self._queue.clear()
        self._pending_bytes = 0 if self._check is None else len(self._check.raw)
        emit_cutoff = self._cutoff(len(self._best.raw)) + self._budget.reap_seconds
        self._cleanup_deadline = min(now + self._budget.reap_seconds, emit_cutoff)
        return self._cleanup_deadline

    def begin_finalize(self) -> float:
        """Close intake and return the absolute deadline for runner-side cleanup."""
        if self._cleanup_deadline is None:
            return self._enter_finalize(self._clock())
        return self._cleanup_deadline

    @property
    def has_cleanup_pending(self) -> bool:
        return bool(self._leases or (self._check is not None and self._check.check.thread.is_alive()))

    def emit(self, sink: BinaryIO) -> Finalization:
        """Write and flush the exact verified bytes once, with a cleanup status."""
        if self._emitting or self._cleanup_deadline is None:
            raise ProtocolError("emit requires finalization and can only be attempted once")
        running = self._check is not None and self._check.check.thread.is_alive()
        verifier_overrun = self._check is not None and (
            running or (self._check.check.result.done()
                        and self._check.check.result.result(timeout=0)[0] > self._cleanup_deadline)
        )
        unreaped = tuple(self._leases)
        now = self._clock()
        if (running or unreaped) and now < self._cleanup_deadline:
            raise ProtocolError("runner cleanup still has time remaining")
        self._emitting = True
        raw = self._best.raw
        if sink.write(raw) != len(raw):
            raise ProtocolError("short output write")
        sink.flush()
        return Finalization(unreaped, running, self._late_reap or verifier_overrun or bool(unreaped),
                            self._clock() >= self._budget.deadline)
