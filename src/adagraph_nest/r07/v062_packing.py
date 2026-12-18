"""Explore verifier reserves and quota scheduling with the pinned PackingSolver."""

import argparse
from collections import deque
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from time import monotonic

from .problem import ContractError, empty_output
from .v05_external import _event
from .v06_packing import MIN_ACTION_SECONDS, _Schedule, _SCAN_DRAIN_SECONDS, _instance
from .v061_adaptive import AdaptivePackingSolver
from .v061_factorial import FactorialSolver
from .v062_orientation import OrientationConfig, PreparedAngles, select_target


ENGINE = "packing-v062"
RESERVES = ("static", "a1", "shape")
TARGET_POLICIES = ("bound", "linear", "near-bound", "jump-backfill")
ANGLE_POLICIES = ("cardinal", "adaptive")


def _encode(value) -> bytes:
    return json.dumps(value, allow_nan=False, separators=(",", ":")).encode("ascii")


class _InstanceEncoding:
    """Cache encoded geometry and headers within one immutable solver problem."""

    def __init__(self, problem, domains=None):
        instance = json.loads(_instance(problem, 1, "orthogonal" if domains is None else "auto"))
        if domains is not None:
            _apply_domains(instance, domains)
        items = instance["item_types"]
        instance["item_types"] = []
        encoded = _encode(instance)
        if not encoded.endswith(b"[]}"):
            raise ValueError("unexpected native instance wire format")
        self.prefix = encoded[:-2]
        self.fragments = tuple(_encode({key: value for key, value in item.items() if key != "copies"})[1:]
                               for item in items)
        self.quantities = tuple(piece.quantity for piece in problem.pieces)

    def encode(self, target_k: int) -> bytes:
        if type(target_k) is not int or target_k < 1:
            raise ContractError("target quota must be a positive integer")
        items = (b'{"copies":' + str(target_k * quantity).encode("ascii") + b"," + fragment
                 for quantity, fragment in zip(self.quantities, self.fragments, strict=True))
        return self.prefix + b",".join(items) + b"]}"


def _apply_domains(instance, domains):
    for item, domain in zip(instance["item_types"], domains, strict=True):
        if item["type"] == "polygon" and domain is not None:
            item["allowed_rotations"] = [{"start": angle, "end": angle, "mirror": False} for angle in domain]


@dataclass(frozen=True, slots=True)
class _Work:
    placements: int
    vertices: int
    polygons: int
    bytes: int

    @property
    def scale(self) -> float:
        # A proxy for exact fit, sweep and shape construction. Timings correct
        # the proxy within each invocation as actual proposals arrive.
        return self.placements + 0.2 * self.vertices + 0.5 * self.polygons + self.bytes / 180


@dataclass(frozen=True, slots=True)
class _Exposure:
    work: _Work
    seconds: float
    censored: bool


def _shape_reserve(base: float, allowance: float, work: _Work, observations: deque) -> float:
    if allowance <= 0:
        return base
    # Bound extrapolation beyond the observed quota and favor recent data.
    # A censored sample gives a lower bound, never a completed fast check.
    scale = max(1.0, work.scale)
    neighbors = sorted(
        reversed(observations),
        key=lambda obs: abs(math.log(max(1.0, obs.work.scale) / scale)),
    )[:4]
    predicted = min(2.8, 0.42 + 0.0012 * work.vertices + 0.002 * work.placements)
    for obs in neighbors:
        factor = min(2.5, max(0.55, scale / max(1.0, obs.work.scale)))
        projected = obs.seconds * factor
        predicted = max(predicted, (max(projected, obs.seconds) * 1.45 if obs.censored
                                   else projected * 1.22) + 0.15)
    return max(base, min(8.0, allowance * 0.60, allowance - 1.0, predicted))


class StudySolver(FactorialSolver, AdaptivePackingSolver):
    """Preserve exact-byte admission and change only the requested search factors."""

    def __init__(self, *args, reserve="static", reuse_instance_encoding=False, **kwargs):
        super().__init__(*args, rotation="cardinal", native_engine="direct",
                         adaptive_verifier_reserve=reserve == "a1", **kwargs)
        self.reserve = reserve
        self.exposures: deque[_Exposure] = deque(maxlen=12)
        self._action_work = None
        self._action_measurement = None
        self._domains = None
        self.reuse_instance_encoding = reuse_instance_encoding
        self._encodings = {}
        self._per_kit = (
            sum(piece.quantity for piece in self.problem.pieces),
            sum(piece.quantity * len(piece.vertices) for piece in self.problem.pieces if piece.vertices),
            sum(piece.quantity for piece in self.problem.pieces if piece.vertices),
        )

    def _work(self, target: int) -> _Work:
        positions, vertices, polygons = (amount * target for amount in self._per_kit)
        return _Work(positions, vertices, polygons, vertices * 32 + positions * 32 + 32)

    def _native_recipe(self, target_k, variant):
        if self.reuse_instance_encoding:
            encoding = self._encodings.get(self._domains)
            if encoding is None:
                # The policy exposes a small finite set of domains. Leave the
                # cache bounded even if a caller adds a new per-action domain.
                encoding = _InstanceEncoding(self.problem, self._domains)
                if len(self._encodings) == 8:
                    self._encodings.clear()
                self._encodings[self._domains] = encoding
            return encoding.encode(target_k), self.flags
        if self._domains is None:
            return super()._native_recipe(target_k, variant)
        instance = json.loads(_instance(self.problem, target_k, "auto"))
        _apply_domains(instance, self._domains)
        return _encode(instance), self.flags

    def _run_native(self, folder, receipt, state, target_k, variant, native_deadline, deadline):
        if self.reserve != "shape":
            return super()._run_native(folder, receipt, state, target_k, variant, native_deadline, deadline)
        work = self._work(target_k)
        self._action_work, self._action_measurement = work, []
        base = receipt["verification_reserve_seconds"]
        adjusted = _shape_reserve(base, deadline - receipt["started_at"], work, self.exposures)
        receipt.update(
            reserve_profile="shape", base_verification_reserve_seconds=base,
            verification_reserve_seconds=adjusted, native_deadline=deadline - adjusted,
            reserve_placements=work.placements, reserve_vertices=work.vertices,
            reserve_polygon_placements=work.polygons, reserve_predicted_bytes=work.bytes,
            verifier_observations=self._action_measurement, reserve_history_size=len(self.exposures),
        )
        try:
            return super()._run_native(folder, receipt, state, target_k, variant, deadline - adjusted, deadline)
        finally:
            self._action_work, self._action_measurement = None, None

    def _verify(self, raw, folder, deadline):
        started = monotonic()
        result = super()._verify(raw, folder, deadline)
        work = self._action_work
        if work is not None and result.deadline_met and not result.errors:
            elapsed = max(0.0, result.finished_at - started)
            censored = result.status == "timed_out"
            if censored or (result.status == "exited" and result.returncode == 0):
                self.exposures.append(_Exposure(_Work(work.placements, work.vertices, work.polygons, len(raw)),
                                                elapsed, censored))
                self._action_measurement.append({"seconds": elapsed, "censored": censored,
                                                 "candidate_bytes": len(raw)})
        return result


def scan(solver: StudySolver, *, seed: int, started: float, deadline: float,
         target_policy: str, angle_policy: str) -> tuple[bytes, int, bool]:
    schedule = _Schedule(solver.upper, min(2, solver.upper), variant="auto", first_kernel="auto",
                         growth="linear" if target_policy == "linear" else "bound")
    raw = empty_output()
    action_id = 0
    misses: dict[int, int] = {}
    angles = PreparedAngles(solver.problem) if angle_policy == "adaptive" else None
    angle_config = OrientationConfig(angle_policy="adaptive") if angles is not None else None
    target_config = None if target_policy == "bound" else OrientationConfig(target_policy=target_policy)
    while schedule.target > schedule.best:
        dispatched = monotonic()
        remaining = deadline - dispatched - _SCAN_DRAIN_SECONDS
        if remaining < MIN_ACTION_SECONDS:
            break
        target = schedule.target
        target_reason = "bound_backfill"
        if target_config is not None:
            target_plan = select_target(n=schedule.best, upper=schedule.upper, locked_target=target,
                                        misses=misses, config=target_config)
            target = schedule.target = target_plan.target_k
            target_reason = target_plan.reason
        angle_trace = {}
        if angles is not None:
            count = misses.get(target, 0)
            plan = angles.select(target_misses=count, config=angle_config)
            solver._domains = plan.domains
            angle_trace = {"angle_stage": plan.stage, "angle_reason": plan.reason, "angle_prior_misses": count,
                           "cardinal_blocked_types": plan.cardinal_blocked_types, "kernel_reason": plan.reason}
        action_id += 1
        allocation = min(remaining, schedule.allowance())
        _event("dispatch", engine=ENGINE, action_id=action_id, target_k=target, reserve_profile=solver.reserve,
               target_policy=target_policy, target_reason=target_reason, angle_policy=angle_policy,
               seed=seed + action_id - 1, allocation_seconds=allocation, at=dispatched,
               elapsed_seconds=dispatched - started, **angle_trace)
        cutoff = dispatched + allocation
        result = solver.run_action(target_k=target, seed=seed + action_id - 1, deadline=cutoff)
        committed = (result.cleanup_confirmed and result.output is not None and result.n == target
                     and result.verified_at is not None and dispatched <= result.verified_at < cutoff
                     and monotonic() < deadline - _SCAN_DRAIN_SECONDS)
        if committed:
            raw = result.output
            _event("verification", action_id=action_id, outcome="committed", b_before=schedule.best,
                   b_after=result.n, at=result.verified_at, elapsed_seconds=result.verified_at - started,
                   header={"byte_sha256": sha256(raw).hexdigest()})
            misses.clear()
        elif result.outcome in {"backend_timeout", "no_proposal", "certificate_rejected", "verification_rejected"}:
            misses[target] = misses.get(target, 0) + 1
        finished = monotonic()
        _event("action_outcome", engine=ENGINE, action_id=action_id, outcome=result.outcome,
               gain=result.n - schedule.best if committed else 0, seconds=finished - dispatched,
               cleanup_confirmed=result.cleanup_confirmed, receipt_path=str(result.receipt_path), at=finished)
        if not result.cleanup_confirmed:
            return raw, schedule.best, False
        schedule.record(committed)
    return raw, schedule.best, True


def main() -> int:
    started = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--backend-path", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--reserve", choices=RESERVES, default="static")
    parser.add_argument("--target-policy", choices=TARGET_POLICIES, default="bound")
    parser.add_argument("--angle-policy", choices=ANGLE_POLICIES, default="cardinal")
    parser.add_argument("--reuse-instance-encoding", action="store_true")
    parser.add_argument("--anytime", action="store_true")
    parser.add_argument("--engine", choices=(ENGINE,))
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or args.seconds <= 0 or args.anytime != bool(args.engine):
        parser.error("a positive finite budget is required, and --engine is paired with --anytime")
    try:
        solver = StudySolver(args.input, backend_path=args.backend_path, work_dir=args.work_dir, reserve=args.reserve,
                             reuse_instance_encoding=args.reuse_instance_encoding)
        raw, n, cleanup = scan(solver, seed=args.seed, started=started, deadline=started + args.seconds,
                               target_policy=args.target_policy, angle_policy=args.angle_policy)
    except (OSError, ContractError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    _event("final", engine=ENGINE, n=n, byte_sha256=sha256(raw).hexdigest(), cleanup_confirmed=cleanup,
           engine_outcome="committed" if n else "no_proposal", at=monotonic())
    return 0 if cleanup else 2


if __name__ == "__main__":
    raise SystemExit(main())
