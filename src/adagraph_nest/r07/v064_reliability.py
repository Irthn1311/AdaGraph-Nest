"""Staged wall-clock leases and exact-byte admission for the v0.6.4 parent."""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import math
from pathlib import Path
import sys
from time import monotonic
from typing import TYPE_CHECKING

from .bounds import judge_model_bounds
from .isolated_verify import _read_token
from .problem import MAX_OUTPUT_BYTES, ContractError, Problem, waste_area_interval
from .runner import InvocationResult, run_invocation
from .v05_external import _isolated_python, _json
from .verifier import VerifyResult

if TYPE_CHECKING:
    from .v063_hybrid import Incumbent


_RUNNER_ENTRY_GUARD_SECONDS = 0.01
_TAIL_WINDOW = 8
_TAIL_MARGIN = 1.25


@dataclass(frozen=True, slots=True)
class ReservePolicy:
    """Cold-start floors in seconds for one solver invocation."""

    conversion_seconds: float = 0.15
    admission_seconds: float = 1.25
    cleanup_seconds: float = 0.30  # Per Job: native search and verifier.
    commit_seconds: float = 0.15  # Parent readback, binding and commit.
    final_pad_seconds: float = 0.75  # Coordinator output and exit.

    def __post_init__(self) -> None:
        if not all(math.isfinite(value) and value > 0 for value in asdict(self).values()):
            raise ValueError("reserve floors must be finite and positive")


@dataclass(frozen=True, slots=True)
class ActionLease:
    """Absolute monotonic cutoffs for a serial search and admission action.

    Search Job drain has its own interval before conversion. By the conversion
    cutoff the exact bytes must be staged and the verifier ready to launch.
    The verifier root must exit by the token cutoff. Job drain may take until
    the cleanup deadline, followed by parent readback and commit.
    """

    started_at: float
    search_cutoff: float
    search_cleanup_deadline: float
    conversion_cutoff: float
    token_cutoff: float
    cleanup_deadline: float
    action_deadline: float
    final_deadline: float

    def __post_init__(self) -> None:
        times = tuple(asdict(self).values())
        if not all(math.isfinite(value) for value in times) or any(a >= b for a, b in zip(times, times[1:])):
            raise ValueError("action cutoffs must be finite and strictly increasing")


@dataclass(frozen=True, slots=True)
class AdmissionResult:
    output: bytes | None
    n: int
    verified_at: float | None
    outcome: str
    receipt_path: Path  # The invocation receipt exists when readback and its write succeeded.
    cleanup_confirmed: bool
    lease: ActionLease
    finished_at: float
    staging_seconds: float
    token: VerifyResult | None = None
    invocation: InvocationResult | None = None


class LeasePlanner:
    """Plan serial actions using a short tail of costs seen in this invocation."""

    def __init__(self, deadline: float, *, outer_deadline: float | None = None,
                 policy: ReservePolicy = ReservePolicy()):
        if not math.isfinite(deadline) or (outer_deadline is not None and not math.isfinite(outer_deadline)):
            raise ValueError("invocation deadlines must be finite")
        # If provided, outer_deadline is the enclosing Job's *execution* cutoff.
        self.final_deadline = deadline if outer_deadline is None else min(deadline, outer_deadline)
        self.dispatch_deadline = self.final_deadline - policy.final_pad_seconds
        self._cleanup_confirmed = True
        self.policy = policy
        self._conversion = deque(maxlen=_TAIL_WINDOW)
        self._admission = deque(maxlen=_TAIL_WINDOW)
        self._cleanup = deque(maxlen=_TAIL_WINDOW)

    @property
    def cleanup_confirmed(self) -> bool:
        """A missing Job drain confirmation stops dispatch for this invocation."""
        return self._cleanup_confirmed

    def _action_reserves(self, admission_floor_seconds: float) -> tuple[float, float, float]:
        if not math.isfinite(admission_floor_seconds) or admission_floor_seconds < 0:
            raise ValueError("admission floor must be finite and nonnegative")
        return (self._reserve(self._cleanup, self.policy.cleanup_seconds),
                self._reserve(self._conversion, self.policy.conversion_seconds),
                self._reserve(self._admission, max(self.policy.admission_seconds, admission_floor_seconds)))

    def minimum_action_seconds(self, *, admission_floor_seconds: float = 0.0) -> float:
        """All-in minimum for the current reserves and one second of search."""
        cleanup, conversion, admission = self._action_reserves(admission_floor_seconds)
        return 1.0 + 2 * cleanup + conversion + admission + self.policy.commit_seconds

    def next_action(self, slice_seconds: float, *, min_search_seconds: float = 1.0,
                    admission_floor_seconds: float = 0.0) -> ActionLease | None:
        """Allocate an all-in slice, or decline if search plus every reserve cannot fit."""
        if not all(math.isfinite(value) and value > 0 for value in (slice_seconds, min_search_seconds)):
            raise ValueError("action slice and search minimum must be finite and positive")
        if not self.cleanup_confirmed:
            return None
        now = monotonic()
        cleanup_reserve, conversion_reserve, admission_reserve = self._action_reserves(admission_floor_seconds)
        action_end = min(now + slice_seconds, self.dispatch_deadline)
        cleanup_end = action_end - self.policy.commit_seconds
        token_end = cleanup_end - cleanup_reserve
        conversion_end = token_end - admission_reserve
        search_cleanup_end = conversion_end - conversion_reserve
        search_end = search_cleanup_end - cleanup_reserve
        if search_end < now + max(min_search_seconds, _RUNNER_ENTRY_GUARD_SECONDS):
            return None
        return ActionLease(now, search_end, search_cleanup_end, conversion_end, token_end,
                           cleanup_end, action_end, self.final_deadline)

    @staticmethod
    def _reserve(samples: deque, floor: float) -> float:
        return max(floor, _TAIL_MARGIN * max(samples, default=0.0))

    @staticmethod
    def _record(samples: deque, seconds: float | None) -> None:
        if seconds is not None:
            if not math.isfinite(seconds) or seconds < 0:
                raise ValueError("observed cost must be finite and nonnegative")
            samples.append(seconds)

    def observe_job(self, job: InvocationResult) -> None:
        """Feed cleanup evidence from a completed search or worker Job."""
        if job.cleanup_confirmed is not True:
            self._cleanup_confirmed = False
        if job.status == "timed_out" or job.finished_at > job.execution_cutoff:
            self._record(self._cleanup, max(0.0, job.finished_at - job.execution_cutoff))
        elif job.termination_requested:
            # Runner has no separate exit timestamp. Use total wall as an upper
            # estimate when remaining descendants had to be killed after root exit.
            self._record(self._cleanup, job.elapsed_seconds)

    def observe(self, result: AdmissionResult | None = None, *, conversion_seconds: float | None = None,
                admission_seconds: float | None = None, cleanup_seconds: float | None = None) -> None:
        """Record one action. External conversion cost excludes admission's file staging."""
        if result is not None and result.cleanup_confirmed is not True:
            self._cleanup_confirmed = False
        if conversion_seconds is not None and (not math.isfinite(conversion_seconds) or conversion_seconds < 0):
            raise ValueError("conversion cost must be finite and nonnegative")
        measured_conversion = conversion_seconds
        if result is not None:
            measured_conversion = result.staging_seconds + (conversion_seconds or 0.0)
        self._record(self._conversion, measured_conversion)
        self._record(self._admission, admission_seconds)
        self._record(self._cleanup, cleanup_seconds)
        if result is None:
            return
        job = result.invocation
        if job is None:
            return
        self.observe_job(job)
        if job.status == "timed_out":
            # Censored execution is a lower bound on required verifier time.
            # Taking a padded tail of such observations lets the next lease grow.
            self._record(self._admission, job.execution_cutoff - job.started_at)
        elif job.status == "exited" and job.returncode == 0 and not job.errors:
            self._record(self._admission, job.elapsed_seconds)


def run_leased(argv: Sequence[str], *, cwd: Path, stdout_path: Path, stderr_path: Path,
               execution_cutoff: float, cleanup_deadline: float, job_memory_limit_bytes: int | None = None,
               job_affinity_mask: int | None = None, sample_working_set: bool = False,
               launch_cutoff: float | None = None) -> InvocationResult:
    """Use the runner's separate execution and Job drain clocks.

    A small entry margin accommodates the relative runner interface. A caller
    admitting work checks the recorded cutoffs too, since preemption can consume
    the margin. TimeoutError here means no Job was launched.
    """
    if not (math.isfinite(execution_cutoff) and math.isfinite(cleanup_deadline)
            and execution_cutoff < cleanup_deadline):
        raise ValueError("Job cleanup deadline must be finite and later than its execution cutoff")
    if launch_cutoff is not None and not math.isfinite(launch_cutoff):
        raise ValueError("Job launch cutoff must be finite")
    now = monotonic()
    last_start = execution_cutoff if launch_cutoff is None else min(launch_cutoff, execution_cutoff)
    if now + _RUNNER_ENTRY_GUARD_SECONDS >= last_start:
        raise TimeoutError("execution lease expired before Job launch")
    return run_invocation(
        argv, cwd=cwd, stdout_path=stdout_path, stderr_path=stderr_path,
        wall_seconds=cleanup_deadline - now - _RUNNER_ENTRY_GUARD_SECONDS,
        cleanup_reserve_seconds=cleanup_deadline - execution_cutoff,
        job_memory_limit_bytes=job_memory_limit_bytes, job_affinity_mask=job_affinity_mask,
        sample_working_set=sample_working_set,
    )


def exited_within_lease(job: InvocationResult, *, execution_cutoff: float, cleanup_deadline: float) -> bool:
    """Require a successful root exit and a confirmed, in-lease Job drain."""
    return (job.cleanup_confirmed is True and job.deadline_met
            and job.status == "exited" and job.returncode == 0 and not job.errors
            and job.started_at < job.execution_cutoff <= execution_cutoff
            and job.started_at <= job.finished_at < cleanup_deadline
            and job.execution_cutoff < job.deadline <= cleanup_deadline)


class HybridFitAdmission:
    """Recheck proposal bytes with the isolated R0.7 hybrid-fit worker."""

    def __init__(self, input_path: Path, problem: Problem, *, upper: int | None = None,
                 native_library: Path | None = None, native_library_sha256: str | None = None,
                 job_memory_limit_bytes: int | None = None, job_affinity_mask: int | None = None,
                 profile_phases: bool = False):
        if upper is not None and (type(upper) is not int or upper < 0):
            raise ValueError("certified upper must be a nonnegative integer")
        model_upper = judge_model_bounds(problem).upper
        self.upper = model_upper if upper is None else min(model_upper, upper)
        self.problem = problem
        self.input_path = Path(input_path).absolute()
        self.job_memory_limit_bytes = job_memory_limit_bytes
        self.job_affinity_mask = job_affinity_mask
        native_args = []
        if native_library is not None:
            native_args.extend(("--native-library", str(Path(native_library).absolute())))
        if native_library_sha256 is not None:
            native_args.extend(("--native-library-sha256", native_library_sha256))
        if profile_phases:
            native_args.append("--phase-profile")
        self._native_args = tuple(native_args)

    def admit(self, raw: bytes, target_k: int | None, lease: ActionLease, folder: Path, *,
              proposal_cleanup_confirmed: bool) -> AdmissionResult:
        """Check one proposal from a drained action in a new, private sandbox.

        For a free-target proposal, the actual positive exact quota comes from
        the token. The caller still decides whether it improves the incumbent.
        """
        folder = Path(folder).absolute()
        receipt = folder / "invocation.json"
        started = monotonic()
        staged_seconds = 0.0
        job = None

        def fail(outcome: str, *, cleanup: bool = True) -> AdmissionResult:
            return AdmissionResult(None, 0, None, outcome, receipt, cleanup, lease, monotonic(), staged_seconds,
                                   invocation=job)

        if proposal_cleanup_confirmed is not True:
            return fail("proposal_cleanup_failure", cleanup=False)
        if type(raw) is not bytes or not 0 < len(raw) <= MAX_OUTPUT_BYTES:
            return fail("proposal_bytes_invalid")
        if self.upper == 0 or (target_k is not None and (type(target_k) is not int or not 0 < target_k <= self.upper)):
            return fail("admission_target_invalid")
        if not lease.started_at <= started < lease.conversion_cutoff:
            return fail("admission_conversion_cutoff")

        candidate = folder / "candidate.json"
        token_path = folder / "token.json"
        try:
            folder.mkdir()
            candidate.write_bytes(raw)
        except OSError:
            staged_seconds = monotonic() - started
            return fail("admission_stage_failure")
        argv = [*_isolated_python(Path(sys.executable), "v063_verify_worker", "main"),
                str(self.input_path), str(candidate), "--variant", "hybrid-fit", *self._native_args]
        staged_at = monotonic()
        staged_seconds = staged_at - started
        if staged_at >= lease.conversion_cutoff:
            return fail("admission_conversion_cutoff")
        try:
            job = run_leased(
                argv, cwd=folder, stdout_path=token_path, stderr_path=folder / "verifier.stderr",
                execution_cutoff=lease.token_cutoff, cleanup_deadline=lease.cleanup_deadline,
                job_memory_limit_bytes=self.job_memory_limit_bytes, job_affinity_mask=self.job_affinity_mask,
                launch_cutoff=lease.conversion_cutoff,
            )
        except TimeoutError:
            return fail("admission_launch_cutoff")
        try:
            _json(receipt, {**asdict(job), "deadline_met": job.deadline_met,
                            "lease": asdict(lease), "staging_seconds": staged_seconds})
        except OSError:
            return fail("admission_receipt_failure", cleanup=job.cleanup_confirmed is True)
        if job.cleanup_confirmed is not True:
            return fail("admission_cleanup_failure", cleanup=False)
        if not job.deadline_met or job.finished_at >= lease.cleanup_deadline:
            return fail("admission_cleanup_late")
        if (job.status == "timed_out" or job.execution_cutoff > lease.token_cutoff
                or job.started_at >= lease.conversion_cutoff):
            return fail("admission_timeout")
        if not exited_within_lease(job, execution_cutoff=lease.token_cutoff, cleanup_deadline=lease.cleanup_deadline):
            return fail("admission_process_failure")
        if monotonic() >= lease.action_deadline:
            return fail("admission_commit_cutoff")

        try:
            token = _read_token(token_path)
        except (OSError, ContractError):
            return fail("admission_token_failure")
        if token.problem_digest != self.problem.problem_digest or token.byte_sha256 != sha256(raw).hexdigest():
            return fail("admission_identity_failure")
        if (token.verdict != "VALID" or token.n is None or not 0 < token.n <= self.upper
                or (target_k is not None and token.n != target_k)
                or token.wa_interval != waste_area_interval(self.problem, token.n)):
            return fail("admission_rejected")
        verified_at = monotonic()
        if verified_at >= lease.action_deadline:
            return fail("admission_commit_cutoff")
        return AdmissionResult(raw, token.n, verified_at, "verified", receipt, True, lease, verified_at,
                               staged_seconds, token, job)


def commit_incumbent(current: Incumbent, result: AdmissionResult, lease: ActionLease) -> Incumbent:
    """Retain the current exact bytes unless this lease has a strict, timely gain."""
    now = monotonic()
    if (result.lease is lease and result.cleanup_confirmed is True and result.outcome == "verified"
            and result.token is not None and result.output is not None and result.n > current.n
            and result.verified_at is not None and lease.started_at <= result.verified_at <= now < lease.action_deadline):
        return replace(current, raw=result.output, n=result.n, verified_at=result.verified_at, token=result.token)
    return current
