"""Standalone v0.6 PackingSolver exact-quota scan and verified action API."""

import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from tempfile import mkdtemp
from threading import Event, Thread
from time import monotonic

from .bounds import judge_model_bounds
from .framing import read_bounded_file
from .isolated_verify import _read_token
from .native_engines import _digest, _zero_angle_half_turns
from .packing_direct import (
    MAX_CERTIFICATE_BYTES, RELEASE_COMMIT, WINDOWS_BINARY_SHA256,
    complete_candidate, fixed_sheet_instance,
)
from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, Problem, empty_output, parse, serialize
from .runner import InvocationResult, run_invocation
from .v05_external import _event, _isolated_python, _json

ENGINE = "packing-v06"
DEFAULT_MEMORY_LIMIT_BYTES = 2 << 30
MIN_ACTION_SECONDS = 1.8
_SCAN_DRAIN_SECONDS = 0.25
_VERIFIER_DRAIN_SECONDS = 0.1
_ORTHOGONAL_SECONDS = 2.6
_NATIVE_FAILURES = (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError)


@dataclass(frozen=True, slots=True)
class PackingActionResult:
    output: bytes | None
    n: int
    verified_at: float | None
    outcome: str
    receipt_path: Path
    native_started_at: float | None
    cleanup_confirmed: bool


@dataclass(frozen=True, slots=True)
class PackingProposal:
    """Projected bytes with no claim of independent validity."""

    raw: bytes | None
    target_k: int
    outcome: str
    receipt_path: Path
    native_started_at: float | None
    cleanup_confirmed: bool


@dataclass(slots=True)
class _ActionState:
    output: bytes | None = None
    verified_at: float | None = None
    native_started_at: float | None = None
    outcome: str = "no_proposal"
    cleanup_confirmed: bool = True
    project_only: bool = False


def _instance(problem: Problem, target_k: int, variant: str) -> bytes:
    raw = fixed_sheet_instance(problem, target_k)
    if variant == "auto":
        return raw
    data = json.loads(raw)
    for item in data["item_types"]:
        if item["type"] == "polygon":
            item["allowed_rotations"] = [
                {"start": angle, "end": angle, "mirror": False} for angle in (0, 90, 180, 270)
            ]
    return json.dumps(data, allow_nan=False, separators=(",", ":")).encode("ascii")


def _watch_certificate(path: Path, stop: Event, snapshot: list[bytes], item_count: int) -> None:
    """Keep a quota-sized complete JSON snapshot across native overwrites."""
    seen = None
    while not stop.wait(0.15):
        try:
            before = path.stat()
            signature = before.st_size, before.st_mtime_ns
            if signature == seen or not 0 < before.st_size <= MAX_CERTIFICATE_BYTES:
                continue
            raw = read_bounded_file(path, MAX_CERTIFICATE_BYTES)
            after = path.stat()
            if signature != (after.st_size, after.st_mtime_ns):
                continue
            bins = json.loads(raw)["bins"]
            seen = signature
            if (type(bins) is list and len(bins) == 1 and type(bins[0]["items"]) is list
                    and len(bins[0]["items"]) == item_count):
                snapshot[:] = [raw]
        except _NATIVE_FAILURES:
            continue


def _run_until(argv: list[str], *, deadline: float, folder: Path, stdout: str, stderr: str,
               memory: int, affinity: int | None) -> InvocationResult:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError("child deadline passed before launch")
    return run_invocation(
        argv, cwd=folder, stdout_path=folder / stdout, stderr_path=folder / stderr,
        wall_seconds=remaining, job_memory_limit_bytes=memory, job_affinity_mask=affinity,
    )


class PackingSolver:
    """Reuse one parsed input and pinned executable across cold quota actions.

    Each action uses a private work directory. The caller owns resource
    allocation, action deadlines and the incumbent across actions.
    The pinned CLI has no incumbent import option. Its fixed items lock
    placements into the input and would restrict the next quota's search.
    """

    def __init__(self, input_path: Path, *, backend_path: Path, work_dir: Path,
                 memory_limit_bytes: int = DEFAULT_MEMORY_LIMIT_BYTES,
                 job_affinity_mask: int | None = None):
        if type(memory_limit_bytes) is not int or memory_limit_bytes <= 0:
            raise ContractError("memory_limit_bytes must be a positive integer")
        if job_affinity_mask is not None and (type(job_affinity_mask) is not int or job_affinity_mask <= 0):
            raise ContractError("job_affinity_mask must be a positive integer")
        self.backend_path = Path(backend_path).resolve(strict=True)
        self.backend_sha256 = _digest(self.backend_path)
        if self.backend_sha256 != WINDOWS_BINARY_SHA256:
            raise ContractError("PackingSolver executable does not match the pin")
        raw = read_bounded_file(Path(input_path), MAX_INPUT_BYTES)
        self.problem = parse(raw)
        self.upper = judge_model_bounds(self.problem).upper
        root = Path(work_dir).resolve()
        root.mkdir(parents=True, exist_ok=True)
        self.work_dir = Path(mkdtemp(prefix=f"{ENGINE}-", dir=root))
        self.input_path = self.work_dir / "problem.json"
        self.input_path.write_bytes(raw)
        self.memory_limit_bytes = memory_limit_bytes
        self.job_affinity_mask = job_affinity_mask

    def _verify(self, raw: bytes, folder: Path, deadline: float) -> InvocationResult:
        folder.mkdir()
        candidate = folder / "candidate.json"
        candidate.write_bytes(raw)
        argv = _isolated_python(Path(sys.executable), "isolated_verify", "main")
        return _run_until(
            [*argv, str(self.input_path), str(candidate)], deadline=deadline, folder=folder,
            stdout="token.json", stderr="verifier.stderr", memory=self.memory_limit_bytes,
            affinity=self.job_affinity_mask,
        )

    def run_action(self, *, target_k: int, seed: int, deadline: float,
                   variant: str = "auto") -> PackingActionResult:
        """Return the exact verified proposal bytes, if admitted before deadline."""
        state, path = self._run_action(target_k, seed, deadline, variant, project_only=False)
        return PackingActionResult(
            state.output, target_k if state.output is not None else 0, state.verified_at, state.outcome, path,
            state.native_started_at, state.cleanup_confirmed,
        )

    def run_proposal(self, *, target_k: int, seed: int, deadline: float,
                     variant: str = "auto") -> PackingProposal:
        """Project one candidate for an independent coordinator to examine."""
        state, path = self._run_action(target_k, seed, deadline, variant, project_only=True)
        return PackingProposal(state.output, target_k, state.outcome, path,
                               state.native_started_at, state.cleanup_confirmed)

    def _run_action(self, target_k, seed, deadline, variant, *, project_only):
        started = monotonic()
        if (type(target_k) is not int or not 0 < target_k <= self.upper or type(seed) is not int
                or not math.isfinite(deadline) or variant not in ("auto", "orthogonal")):
            raise ContractError("invalid PackingSolver target, seed, deadline or variant")
        folder = Path(mkdtemp(prefix="action-", dir=self.work_dir))
        allowance = deadline - started
        verification_reserve = min(6.0, max(0.65, allowance * 0.12))
        native_deadline = deadline - verification_reserve
        receipt = {
            "version": 1, "engine": ENGINE, "variant": variant, "target_k": target_k,
            "problem_digest": self.problem.problem_digest, "input_sha256": self.problem.source_sha256,
            "backend": {"commit": RELEASE_COMMIT, "sha256": self.backend_sha256},
            "seed": seed, "backend_seed": seed % (1 << 31), "started_at": started,
            "deadline": deadline, "native_deadline": native_deadline,
            "verification_reserve_seconds": verification_reserve,
        }
        if project_only:
            receipt.update(admission="coordinator", action_return_reserve_seconds=verification_reserve,
                           verification_reserve_seconds=0.0)
        path = folder / "receipt.json"
        state = _ActionState(project_only=project_only)
        try:
            self._run_native(folder, receipt, state, target_k, variant, native_deadline, deadline)
        except TimeoutError as exc:
            state.outcome = "action_timeout"
            receipt["diagnostic"] = str(exc)
        except _NATIVE_FAILURES as exc:
            state.outcome = "adapter_failure"
            receipt["diagnostic"] = str(exc)
        receipt.update(
            outcome=state.outcome, verified_at=state.verified_at, native_started_at=state.native_started_at,
            n=target_k if state.output is not None and not project_only else 0,
            cleanup_confirmed=state.cleanup_confirmed,
            output_sha256=sha256(state.output).hexdigest() if state.output is not None else None,
        )
        _json(path, receipt)
        return state, path

    def _native_recipe(self, target_k: int, variant: str) -> tuple[bytes, tuple[str, ...]]:
        flags = ("--use-tree-search", "true") if variant == "orthogonal" else ()
        return _instance(self.problem, target_k, variant), flags

    def _run_native(self, folder: Path, receipt: dict, state: _ActionState, target_k: int, variant: str,
                    native_deadline: float, deadline: float) -> None:
        if native_deadline - monotonic() < 0.55:
            raise TimeoutError("insufficient native budget after verification reserve")
        instance = folder / "instance.json"
        instance_bytes, engine_flags = self._native_recipe(target_k, variant)
        instance.write_bytes(instance_bytes)
        receipt["native_input_sha256"] = sha256(instance_bytes).hexdigest()
        certificate = folder / "backend-result.json"
        native_seconds = native_deadline - monotonic() - 0.4
        if native_seconds <= 0:
            raise TimeoutError("insufficient native budget after instance staging")
        argv = [
            str(self.backend_path), "--input", str(instance), "--certificate", str(certificate),
            "--time-limit", f"{native_seconds:.6f}", "--seed", str(receipt["backend_seed"]),
            "--optimization-mode", "anytime", "--verbosity-level", "0", *engine_flags,
        ]
        stop = Event()
        snapshot: list[bytes] = []
        item_count = target_k * sum(piece.quantity for piece in self.problem.pieces)
        watcher = Thread(target=_watch_certificate, args=(certificate, stop, snapshot, item_count), daemon=True)
        watcher.start()
        try:
            invocation = _run_until(
                argv, deadline=native_deadline, folder=folder, stdout="native.stdout", stderr="native.stderr",
                memory=self.memory_limit_bytes, affinity=self.job_affinity_mask,
            )
        finally:
            stop.set()
        state.native_started_at = invocation.started_at
        state.cleanup_confirmed = invocation.cleanup_confirmed
        receipt["native_invocation"] = {**asdict(invocation), "deadline_met": invocation.deadline_met}
        if not invocation.cleanup_confirmed or invocation.errors:
            state.outcome = "backend_failure"
            return
        timed_out = invocation.status == "timed_out"
        if not timed_out and not (invocation.status == "exited" and invocation.returncode == 0):
            state.outcome = "backend_failure"
            return
        state.outcome = "backend_timeout" if timed_out else "no_proposal"
        try:
            final = read_bounded_file(certificate, MAX_CERTIFICATE_BYTES) if certificate.is_file() else None
        except (OSError, ContractError) as exc:
            final = None
            receipt["final_certificate_diagnostic"] = str(exc)
        if final is not None:
            receipt["final_certificate_sha256"] = sha256(final).hexdigest()
        saved = snapshot[0] if snapshot else None
        for source, raw in (("final", final), ("snapshot", saved)):
            if raw is None or (source == "snapshot" and raw == final):
                continue
            if self._check_certificate(raw, source, folder, receipt, state, target_k, deadline):
                break

    def _check_certificate(self, raw: bytes, source: str, folder: Path, receipt: dict, state: _ActionState,
                           target_k: int, deadline: float) -> bool:
        if monotonic() >= deadline - _VERIFIER_DRAIN_SECONDS:
            state.outcome = "action_timeout"
            return True
        evidence = {"source": source, "certificate_sha256": sha256(raw).hexdigest()}
        receipt.setdefault("certificate_checks", []).append(evidence)
        try:
            if json.loads(raw)["bins"] == []:
                evidence["outcome"] = "empty"
                return False
            poses = complete_candidate(self.problem, target_k, raw)
            candidate = serialize(self.problem, _zero_angle_half_turns(self.problem, poses))
            if len(candidate) > MAX_OUTPUT_BYTES:
                raise ContractError("proposal exceeds verifier byte limit")
        except _NATIVE_FAILURES as exc:
            evidence.update(outcome="certificate_rejected", diagnostic=str(exc))
            state.outcome = "certificate_rejected"
            return False
        if source == "snapshot":
            (folder / "recovered-certificate.json").write_bytes(raw)
        if state.project_only:
            if monotonic() >= deadline - _VERIFIER_DRAIN_SECONDS:
                evidence["outcome"] = state.outcome = "action_timeout"
                return True
            evidence["outcome"] = state.outcome = "projected"
            state.output = candidate
            return True
        trial = folder / f"verify-{source}"
        invocation = self._verify(candidate, trial, deadline - _VERIFIER_DRAIN_SECONDS)
        state.cleanup_confirmed = invocation.cleanup_confirmed
        _json(trial / "invocation.json", {**asdict(invocation), "deadline_met": invocation.deadline_met})
        if invocation.status != "exited" or invocation.returncode != 0 or invocation.errors or not invocation.deadline_met:
            evidence["outcome"] = state.outcome = "verifier_failure"
            return True
        token = _read_token(trial / "token.json")
        verified_at = monotonic()
        if (token.problem_digest != self.problem.problem_digest or token.byte_sha256 != sha256(candidate).hexdigest()
                or token.verdict != "VALID" or token.n != target_k):
            evidence["outcome"] = state.outcome = "verification_rejected"
            return False
        if verified_at >= deadline - _VERIFIER_DRAIN_SECONDS:
            evidence["outcome"] = state.outcome = "action_timeout"
            return True
        evidence["outcome"] = state.outcome = "verified"
        state.output, state.verified_at = candidate, verified_at
        return True


@dataclass(slots=True)
class _Schedule:
    upper: int
    target: int
    best: int = 0
    soft_miss: int | None = None
    auto_attempts: int = 0
    variant: str = "orthogonal"
    growth: str = "adaptive"
    first_kernel: str = "orthogonal"

    def allowance(self) -> float:
        if self.variant == "orthogonal":
            return _ORTHOGONAL_SECONDS
        return min(24.0, (5.0 if self.best == 0 else 8.0) * (1 + 0.65 * self.auto_attempts))

    def record(self, verified: bool) -> None:
        if verified:
            gain = self.target - self.best
            self.best = self.target
            if self.soft_miss is not None and self.best >= self.soft_miss:
                self.soft_miss = None
            step = min(8, gain * 2)
            if self.growth == "linear":
                step = 1
            elif self.growth == "exponential":
                step = max(1, self.best)
            elif self.growth == "bound":
                step = min(8, max(1, (self.upper - self.best + 2) // 3))
            if self.soft_miss is not None:
                step = min(step, max(1, (self.soft_miss - self.best) // 2))
            self.target = min(self.upper, self.best + step)
            self.variant = "auto" if self.target == self.soft_miss else self.first_kernel
            self.auto_attempts = 0
        elif self.variant == "orthogonal":
            self.variant = "auto"
        elif self.target > self.best + 1:
            self.soft_miss = self.target
            self.target = self.best + (self.target - self.best) // 2
            self.auto_attempts = 0
        else:
            # A missed adjacent target stays eligible with a new seed and more
            # time. A native miss is never an infeasibility certificate.
            self.auto_attempts = min(4, self.auto_attempts + 1)


def scan(solver: PackingSolver, *, seed: int, started: float, deadline: float, growth="adaptive",
         first_kernel="orthogonal") -> tuple[bytes, int]:
    """Run the accelerated target schedule and emit R0.7 gain events."""
    if growth not in ("linear", "adaptive", "exponential", "bound") or first_kernel not in ("orthogonal", "auto"):
        raise ValueError("unsupported target schedule or initial kernel")
    schedule = _Schedule(solver.upper, min(2, solver.upper), variant=first_kernel, growth=growth, first_kernel=first_kernel)
    output = empty_output()
    action_id = 0
    while schedule.target > schedule.best:
        dispatched = monotonic()
        remaining = deadline - dispatched - _SCAN_DRAIN_SECONDS
        if remaining < MIN_ACTION_SECONDS:
            break
        action_id += 1
        allocation = min(remaining, schedule.allowance())
        _event("dispatch", engine=ENGINE, action_id=action_id, target_k=schedule.target,
               variant=schedule.variant, allocation_seconds=allocation, at=dispatched,
               elapsed_seconds=dispatched - started)
        result = solver.run_action(
            target_k=schedule.target, seed=seed + action_id - 1, deadline=dispatched + allocation,
            variant=schedule.variant,
        )
        committed = (
            result.output is not None and result.n == schedule.target and result.verified_at is not None
            and dispatched <= result.verified_at < dispatched + allocation and result.cleanup_confirmed
        )
        if committed:
            output = result.output
            _event("verification", action_id=action_id, outcome="committed",
                   b_before=schedule.best, b_after=result.n, at=result.verified_at,
                   elapsed_seconds=result.verified_at - started, header={"byte_sha256": sha256(output).hexdigest()})
        finished = monotonic()
        _event("action_outcome", engine=ENGINE, action_id=action_id, outcome=result.outcome,
               gain=result.n - schedule.best if committed else 0, seconds=finished - dispatched,
               cleanup_confirmed=result.cleanup_confirmed, receipt_path=str(result.receipt_path), at=finished)
        if not result.cleanup_confirmed:
            break
        schedule.record(committed)
    return output, schedule.best


def main() -> int:
    started = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--backend-path", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--memory-limit-bytes", type=int, default=DEFAULT_MEMORY_LIMIT_BYTES)
    parser.add_argument("--job-affinity-mask", type=lambda value: int(value, 0))
    parser.add_argument("--growth", choices=("adaptive", "linear", "exponential", "bound"), default="adaptive")
    parser.add_argument("--first-kernel", choices=("orthogonal", "auto"), default="orthogonal")
    parser.add_argument("--anytime", action="store_true", help="Declare anytime mode to the R0.7 harness")
    parser.add_argument("--engine", choices=(ENGINE,))
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or args.seconds <= 0:
        parser.error("--seconds must be finite and positive")
    if args.anytime != (args.engine is not None):
        parser.error("--anytime and --engine must be supplied together")
    try:
        solver = PackingSolver(args.input, backend_path=args.backend_path, work_dir=args.work_dir,
                               memory_limit_bytes=args.memory_limit_bytes, job_affinity_mask=args.job_affinity_mask)
        output, n = scan(solver, seed=args.seed, started=started, deadline=started + args.seconds,
                         growth=args.growth, first_kernel=args.first_kernel)
    except (OSError, ContractError) as exc:
        parser.error(str(exc))
    digest = sha256(output).hexdigest()
    sys.stdout.buffer.write(output)
    sys.stdout.buffer.flush()
    _event("final", engine=ENGINE, n=n, byte_sha256=digest, engine_outcome="committed" if n else "no_proposal",
           at=monotonic())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
