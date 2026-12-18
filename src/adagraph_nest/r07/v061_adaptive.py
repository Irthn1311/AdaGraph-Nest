"""Independent V06 PackingSolver time and quota ablations."""

import argparse
from collections import deque
from dataclasses import asdict, dataclass
from hashlib import sha256
import math
from pathlib import Path
import sys
from time import monotonic

from . import v06_packing as packing
from .problem import ContractError, Problem, empty_output
from .v05_external import _event


ENGINE = "packing-v061"
_SEARCH_MISSES = {"backend_timeout", "no_proposal"}


@dataclass(frozen=True, slots=True)
class Mechanisms:
    adaptive_verifier_reserve: bool = False
    adaptive_orthogonal_duration: bool = False
    near_bound: bool = False
    stagnation: bool = False
    cardinal_escalation: bool = False
    geometry_informed: bool = False


@dataclass(frozen=True, slots=True)
class _VerifierObservation:
    seconds: float
    censored: bool


class AdaptivePackingSolver(packing.PackingSolver):
    """Change the native cutoff only. V06 still admits or rejects the bytes."""

    def __init__(self, *args, adaptive_verifier_reserve: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.adaptive_verifier_reserve = adaptive_verifier_reserve
        self._observations: deque[_VerifierObservation] = deque(maxlen=5)
        self._action_observations: list[_VerifierObservation] = []

    def _reserve(self, base: float, allowance: float) -> float:
        # Preserve a native window even for a clipped final action. Timeout
        # exposure is a lower bound, so grant more headroom than on completion.
        requested = max(
            (sample.seconds * (1.6 if sample.censored else 1.25) + 0.20
             for sample in self._observations),
            default=1.15,
        )
        return max(base, min(6.0, allowance * 0.60, allowance - 0.85, requested))

    def _run_native(self, folder, receipt, state, target_k, variant, native_deadline, deadline):
        if not self.adaptive_verifier_reserve:
            return super()._run_native(folder, receipt, state, target_k, variant, native_deadline, deadline)
        base = receipt["verification_reserve_seconds"]
        reserve = self._reserve(base, deadline - receipt["started_at"])
        native_deadline = deadline - reserve
        receipt.update(
            base_verification_reserve_seconds=base, verification_reserve_seconds=reserve,
            native_deadline=native_deadline, verifier_observations_used=len(self._observations),
        )
        self._action_observations.clear()
        try:
            return super()._run_native(folder, receipt, state, target_k, variant, native_deadline, deadline)
        finally:
            receipt["verifier_observations"] = [asdict(sample) for sample in self._action_observations]

    def _verify(self, raw, folder, deadline):
        started = monotonic()
        result = super()._verify(raw, folder, deadline)
        if self.adaptive_verifier_reserve and result.deadline_met and not result.errors:
            censored = result.status == "timed_out"
            if censored or (result.status == "exited" and result.returncode == 0):
                sample = _VerifierObservation(max(0.0, result.finished_at - started), censored)
                self._observations.append(sample)
                self._action_observations.append(sample)
        return result


@dataclass(frozen=True, slots=True)
class _Geometry:
    kit_work: float
    has_polygon: bool
    cardinal_wall_miss: bool

    @classmethod
    def inspect(cls, problem: Problem) -> "_Geometry":
        kit_work = 0.0
        has_polygon = cardinal_wall_miss = False
        for piece in problem.pieces:
            if piece.vertices is None:
                kit_work += piece.quantity
                continue
            has_polygon = True
            kit_work += piece.quantity * (1 + len(piece.vertices) / 8)
            xs, ys = zip(*piece.vertices)
            x_span, y_span = max(xs) - min(xs), max(ys) - min(ys)
            fits_cardinal = ((x_span <= problem.L and y_span <= problem.W)
                             or (y_span <= problem.L and x_span <= problem.W))
            cardinal_wall_miss |= not fits_cardinal
        return cls(kit_work, has_polygon, cardinal_wall_miss)


@dataclass(frozen=True, slots=True)
class _Plan:
    variant: str
    allowance: float
    kernel_reason: str


class _Controller:
    def __init__(self, problem: Problem, upper: int, mechanisms: Mechanisms):
        self.schedule = packing._Schedule(upper, min(2, upper), growth="bound")
        self.mechanisms = mechanisms
        self.geometry = _Geometry.inspect(problem) if any((
            mechanisms.adaptive_orthogonal_duration, mechanisms.cardinal_escalation,
            mechanisms.geometry_informed,
        )) else _Geometry(0, False, False)
        self.auto_misses = 0
        self.cardinal_retry_pending = False
        self.target_reason = "frozen_bound_schedule"

    def plan(self, remaining: float) -> _Plan:
        schedule = self.schedule
        variant, allowance = schedule.variant, schedule.allowance()
        retry_seconds = 3.9
        if (self.cardinal_retry_pending and self.geometry.has_polygon
                and remaining >= retry_seconds + allowance):
            return _Plan("orthogonal", retry_seconds, "cardinal_retry")
        if variant == "orthogonal" and self.mechanisms.geometry_informed and self.geometry.cardinal_wall_miss:
            # The span test selects a native kernel. It never prunes a target.
            auto_allowance = 5.0 if schedule.best == 0 else 8.0
            return _Plan("auto", min(remaining, auto_allowance), "polygon_cardinal_wall_miss")
        if variant == "orthogonal" and self.mechanisms.adaptive_orthogonal_duration:
            work = self.geometry.kit_work * schedule.target
            allowance = 2.0 if work <= 12 else 3.8 if work > 48 else allowance
        if (variant == "auto" and self.mechanisms.stagnation and self.auto_misses >= 2
                and schedule.target == schedule.best + 1):
            allowance = min(24.0, allowance * 1.4)
        return _Plan(variant, min(remaining, allowance), "frozen_kernel")

    def record(self, plan: _Plan, result: packing.PackingActionResult, committed: bool) -> None:
        schedule = self.schedule
        clean_miss = (result.cleanup_confirmed and result.native_started_at is not None
                      and result.outcome in _SEARCH_MISSES)
        retry = plan.kernel_reason == "cardinal_retry"
        self.cardinal_retry_pending = (
            self.mechanisms.cardinal_escalation and not committed and clean_miss and not retry
            and plan.variant == "orthogonal" and schedule.target == schedule.best + 1
        )
        if retry and not committed:
            return  # Preserve the already planned full-angle fallback.
        schedule.variant = plan.variant
        schedule.record(committed)
        self.target_reason = "frozen_bound_schedule"
        if committed:
            target = schedule.target
            if self.mechanisms.near_bound and schedule.upper - schedule.best <= 5:
                schedule.target = min(schedule.target, schedule.best + 1)
                if schedule.target != target:
                    self.target_reason = "near_bound_adjacent"
            elif self.mechanisms.stagnation and self.auto_misses >= 2:
                schedule.target = min(schedule.target, schedule.best + 2)
                if schedule.target != target:
                    self.target_reason = "stagnation_smaller_jump"
            if schedule.target != target:
                schedule.variant = "auto" if schedule.target == schedule.soft_miss else schedule.first_kernel
            self.auto_misses = 0
        elif plan.variant == "auto" and clean_miss:
            self.auto_misses += 1


def scan(solver: AdaptivePackingSolver, *, seed: int, started: float, deadline: float,
         mechanisms: Mechanisms) -> tuple[bytes, int]:
    """Run serial cold quota actions and return the last admitted wire snapshot."""
    controller = _Controller(solver.problem, solver.upper, mechanisms)
    schedule = controller.schedule
    output = empty_output()
    action_id = 0
    while schedule.target > schedule.best:
        dispatched = monotonic()
        remaining = deadline - dispatched - packing._SCAN_DRAIN_SECONDS
        if remaining < packing.MIN_ACTION_SECONDS:
            break
        action_id += 1
        plan = controller.plan(remaining)
        action_deadline = dispatched + plan.allowance
        action_seed = seed + action_id - 1
        _event("dispatch", engine=ENGINE, action_id=action_id, target_k=schedule.target,
               variant=plan.variant, allocation_seconds=plan.allowance, at=dispatched,
               elapsed_seconds=dispatched - started, deadline=action_deadline, seed=action_seed,
               best=schedule.best, upper=schedule.upper, soft_miss=schedule.soft_miss,
               auto_search_misses=controller.auto_misses, kernel_reason=plan.kernel_reason,
               target_reason=controller.target_reason)
        result = solver.run_action(target_k=schedule.target, seed=action_seed,
                                   deadline=action_deadline, variant=plan.variant)
        committed = (
            result.output is not None and result.n == schedule.target and result.verified_at is not None
            and dispatched <= result.verified_at < action_deadline and result.cleanup_confirmed
        )
        if committed:
            output = result.output
            _event("verification", action_id=action_id, outcome="committed", b_before=schedule.best,
                   b_after=result.n, at=result.verified_at, elapsed_seconds=result.verified_at - started,
                   header={"byte_sha256": sha256(output).hexdigest()})
        finished = monotonic()
        _event("action_outcome", engine=ENGINE, action_id=action_id, outcome=result.outcome,
               gain=result.n - schedule.best if committed else 0, seconds=finished - dispatched,
               cleanup_confirmed=result.cleanup_confirmed, receipt_path=str(result.receipt_path), at=finished)
        if not result.cleanup_confirmed:
            break
        controller.record(plan, result, committed)
    return output, schedule.best


def main() -> int:
    started = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--backend-path", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--memory-limit-bytes", type=int, default=packing.DEFAULT_MEMORY_LIMIT_BYTES)
    parser.add_argument("--job-affinity-mask", type=lambda value: int(value, 0))
    parser.add_argument("--anytime", action="store_true")
    parser.add_argument("--engine", choices=(ENGINE,))
    parser.add_argument("--adaptive-verifier-reserve", action="store_true", help="Use recent verifier exposure")
    parser.add_argument("--adaptive-orthogonal-duration", action="store_true", help="Scale slice by target work")
    parser.add_argument("--near-bound", action="store_true", help="Try adjacent quotas near the bound")
    parser.add_argument("--stagnation", action="store_true", help="Spend more on stalled adjacent targets")
    parser.add_argument("--cardinal-escalation", action="store_true", help="Retry cardinal once before full-angle")
    parser.add_argument("--geometry-informed", action="store_true", help="Use full-angle for cardinal wall misfit")
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or args.seconds <= 0:
        parser.error("--seconds must be finite and positive")
    if args.anytime != (args.engine is not None):
        parser.error("--anytime and --engine must be supplied together")
    mechanisms = Mechanisms(**{name: getattr(args, name) for name in Mechanisms.__dataclass_fields__})
    try:
        solver = AdaptivePackingSolver(
            args.input, backend_path=args.backend_path, work_dir=args.work_dir,
            memory_limit_bytes=args.memory_limit_bytes, job_affinity_mask=args.job_affinity_mask,
            adaptive_verifier_reserve=mechanisms.adaptive_verifier_reserve,
        )
        _event("adaptive_config", engine=ENGINE, mechanisms=asdict(mechanisms), upper=solver.upper, at=monotonic())
        output, n = scan(solver, seed=args.seed, started=started, deadline=started + args.seconds,
                         mechanisms=mechanisms)
    except (OSError, ContractError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(output)
    sys.stdout.buffer.flush()
    _event("final", engine=ENGINE, n=n, byte_sha256=sha256(output).hexdigest(),
           engine_outcome="committed" if n else "no_proposal", at=monotonic())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
