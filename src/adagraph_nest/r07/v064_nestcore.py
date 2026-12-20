"""Opt-in NestCore comparator with independently verified R0.7 admission."""

import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import math
from pathlib import Path
import sys
from tempfile import mkdtemp
from time import monotonic

from .bounds import judge_model_bounds
from .framing import read_bounded_file
from .isolated_verify import _read_token
from .native_engines import _digest
from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, empty_output, parse, waste_area_interval
from .runner import InvocationResult, run_invocation
from .sota_native import _stage_problem
from .v05_external import _event, _isolated_python, _json
from .verifier import VerifyResult

ENGINE = "nestcore-v064"
SOURCE_COMMIT = "fd69e1b1f7e53239e8779e394c378699c0ade402"
DEFAULT_MEMORY_LIMIT_BYTES = 2 << 30


@dataclass(frozen=True, slots=True)
class NestCoreProposal:
    """Unscored bytes from a drained native Job, for coordinator admission."""

    raw: bytes | None
    target_k: int | None
    outcome: str
    receipt_path: Path
    native_started_at: float | None
    cleanup_confirmed: bool


@dataclass(frozen=True, slots=True)
class NestCoreActionResult:
    output: bytes | None
    n: int
    verified_at: float | None
    outcome: str
    receipt_path: Path
    native_started_at: float | None
    cleanup_confirmed: bool
    token: VerifyResult | None


def _job_failure(job: InvocationResult, deadline: float, stage: str) -> str | None:
    if not job.cleanup_confirmed:
        return f"{stage}_cleanup_unconfirmed"
    if job.status == "timed_out" or not job.deadline_met or job.finished_at >= deadline:
        return f"{stage}_timeout"
    if job.status != "exited" or job.returncode != 0 or job.errors:
        return f"{stage}_process_failure"
    return None


class NestCoreSolver:
    """One parsed input and cold native search per action. The caller owns the incumbent."""

    def __init__(self, input_path: Path, *, backend_path: Path, work_dir: Path,
                 memory_limit_bytes: int = DEFAULT_MEMORY_LIMIT_BYTES, job_affinity_mask: int | None = None,
                 expected_backend_sha256: str | None = None, native_library: Path | None = None):
        if type(memory_limit_bytes) is not int or not 0 < memory_limit_bytes <= sys.maxsize:
            raise ContractError("memory_limit_bytes must be a positive platform integer")
        if job_affinity_mask is not None and (
            type(job_affinity_mask) is not int or not 0 < job_affinity_mask <= 2 * sys.maxsize + 1
        ):
            raise ContractError("job_affinity_mask must be a positive platform mask")
        self.backend_path = Path(backend_path).resolve(strict=True)
        if not self.backend_path.is_file() or self.backend_path.suffix.lower() != ".exe":
            raise ContractError("expected a prebuilt NestCore Windows executable")
        self.backend_sha256 = _digest(self.backend_path)
        if expected_backend_sha256 is not None and self.backend_sha256 != expected_backend_sha256.lower():
            raise ContractError("NestCore executable does not match the expected SHA-256")
        self.native_library = Path(native_library).resolve(strict=True) if native_library is not None else None
        if self.native_library is not None and not self.native_library.is_file():
            raise ContractError("expected a native verifier library file")
        self.library_sha256 = _digest(self.native_library) if self.native_library is not None else None

        self._input_bytes = read_bounded_file(Path(input_path), MAX_INPUT_BYTES)
        self.problem = parse(self._input_bytes)
        self.upper = judge_model_bounds(self.problem).upper
        # A fitting polygon's relative coordinate range is bounded by the sheet
        # diagonal. Check it exactly before conversion to the native double model.
        span = self.problem.L + self.problem.W
        supported = all(
            piece.vertices is None or all(
                abs(x - piece.vertices[0][0]) <= span and abs(y - piece.vertices[0][1]) <= span
                for x, y in piece.vertices
            )
            for piece in self.problem.pieces
        )
        self._native_input = _stage_problem(self.problem) if self.upper and supported else None
        root = Path(work_dir).resolve()
        root.mkdir(parents=True, exist_ok=True)
        self.work_dir = Path(mkdtemp(prefix=f"{ENGINE}-", dir=root))
        self.memory_limit_bytes = memory_limit_bytes
        self.job_affinity_mask = job_affinity_mask

    def _start_job(self, argv: list[str], folder: Path, stdout: str, stderr: str,
                   deadline: float) -> InvocationResult:
        return run_invocation(
            argv, cwd=folder, stdout_path=folder / stdout, stderr_path=folder / stderr,
            wall_seconds=deadline - monotonic(), job_memory_limit_bytes=self.memory_limit_bytes,
            job_affinity_mask=self.job_affinity_mask,
        )

    def run_proposal(self, *, seed: int, deadline: float, target_k: int | None = None) -> NestCoreProposal:
        """Run a cold exact-target or anytime search before an absolute monotonic lease expires."""
        if (type(seed) is not int or not math.isfinite(deadline)
                or (target_k is not None and (type(target_k) is not int or target_k <= 0))):
            raise ContractError("expected an integer seed, a finite deadline and an optional positive quota")
        started = monotonic()
        folder = Path(mkdtemp(prefix="action-", dir=self.work_dir))
        path = folder / "receipt.json"
        remaining = max(0.0, deadline - started)
        job_deadline = deadline - min(0.15, remaining * 0.16)
        receipt = {
            "version": 1, "engine": ENGINE, "admission": "coordinator", "target_k": target_k,
            "source_commit": SOURCE_COMMIT, "backend_sha256": self.backend_sha256,
            "problem_digest": self.problem.problem_digest, "input_sha256": self.problem.source_sha256,
            "seed": seed, "backend_seed": seed % (1 << 64), "started_at": started,
            "deadline": deadline, "native_job_deadline": job_deadline,
        }
        raw = None
        clean = True
        native_started_at = None
        outcome = "no_proposal"
        try:
            if monotonic() >= job_deadline:
                outcome = "proposal_cutoff"
            elif self.upper == 0 or (target_k is not None and target_k > self.upper):
                outcome = "quota_above_bound"
            elif self._native_input is None:
                outcome = "native_geometry_unsupported"
            elif _digest(self.backend_path) != self.backend_sha256:
                outcome = "backend_digest_changed"
            else:
                staged = folder / "native-input.json"
                staged.write_bytes(self._native_input)
                receipt["native_input_sha256"] = sha256(self._native_input).hexdigest()
                wall = job_deadline - monotonic()
                # Allow for Job setup/cleanup and native final output after the soft cutoff.
                seconds = wall - min(0.25, wall / 4) - min(0.25, wall / 4)
                if seconds < 0.12:
                    outcome = "proposal_cutoff"
                else:
                    argv = [str(self.backend_path), staged.name, "--time", f"{seconds:.9f}",
                            "--seed", str(receipt["backend_seed"])]
                    if target_k is not None:
                        argv.extend(("--target-k", str(target_k)))
                    clean = False
                    job = self._start_job(argv, folder, "candidate.json", "native.stderr", job_deadline)
                    clean = job.cleanup_confirmed
                    native_started_at = job.started_at if job.pid is not None else None
                    _json(folder / "native-invocation.json", {**asdict(job), "deadline_met": job.deadline_met})
                    failure = _job_failure(job, job_deadline, "native")
                    if failure is not None:
                        outcome = failure
                    elif monotonic() >= deadline:
                        outcome = "proposal_cutoff"
                    else:
                        observed = read_bounded_file(folder / "candidate.json", MAX_OUTPUT_BYTES)
                        if not observed:
                            outcome = "native_output_failure"
                        elif observed != empty_output():
                            raw, outcome = observed, "proposal"
        except (OSError, ValueError) as exc:
            outcome = "native_adapter_failure"
            receipt["diagnostic"] = str(exc)
        receipt.update(
            outcome=outcome, cleanup_confirmed=clean, native_started_at=native_started_at,
            output_sha256=sha256(raw).hexdigest() if raw is not None else None,
            output_bytes=len(raw) if raw is not None else 0,
        )
        _json(path, receipt)
        if raw is not None and monotonic() >= deadline:
            raw, outcome = None, "proposal_cutoff"
            _json(path, {**receipt, "outcome": outcome, "output_sha256": None, "output_bytes": 0})
        return NestCoreProposal(raw, target_k, outcome, path, native_started_at, clean)

    def run_action(self, *, seed: int, deadline: float, target_k: int | None = None) -> NestCoreActionResult:
        """Admit a proposal through a separate R0.7 verifier Job within the action's lease."""
        if not math.isfinite(deadline):
            raise ContractError("expected a finite action deadline")
        remaining = max(0.0, deadline - monotonic())
        reserve = min(16.0, max(1.0, remaining * 0.22), remaining * 0.55)
        cutoff = deadline - min(0.15, remaining * 0.05)
        proposal = self.run_proposal(seed=seed, deadline=cutoff - reserve, target_k=target_k)
        raw = proposal.raw
        clean = proposal.cleanup_confirmed
        folder = proposal.receipt_path.parent
        path = folder / "action-receipt.json"
        outcome = proposal.outcome
        token = None
        checked_at = None
        candidate_sha = sha256(raw).hexdigest() if raw is not None else None
        diagnostic = None

        if raw is not None and clean:
            admission = folder / "admission"
            try:
                admission.mkdir()
                (admission / "problem.json").write_bytes(self._input_bytes)
                (admission / "candidate.json").write_bytes(raw)
                module = "isolated_verify" if self.native_library is None else "v063_verify_worker"
                argv = [*_isolated_python(Path(sys.executable), module, "main"), "problem.json", "candidate.json"]
                if self.native_library is not None:
                    argv.extend(("--variant", "hybrid-fit", "--native-library", str(self.native_library),
                                 "--native-library-sha256", self.library_sha256))
                if monotonic() >= cutoff:
                    outcome = "admission_cutoff"
                else:
                    clean = False
                    job = self._start_job(argv, admission, "token.json", "verifier.stderr", cutoff)
                    clean = job.cleanup_confirmed
                    _json(admission / "invocation.json", {**asdict(job), "deadline_met": job.deadline_met})
                    failure = _job_failure(job, cutoff, "admission")
                    if failure is not None:
                        outcome = failure
                    else:
                        observed = _read_token(admission / "token.json")
                        if (observed.problem_digest != self.problem.problem_digest
                                or observed.byte_sha256 != candidate_sha):
                            outcome = "admission_identity_failure"
                        elif (observed.verdict != "VALID" or not 0 < observed.n <= self.upper
                              or (target_k is not None and observed.n != target_k)
                              or observed.wa_interval != waste_area_interval(self.problem, observed.n)):
                            outcome = "admission_rejected"
                        elif monotonic() >= cutoff:
                            outcome = "admission_cutoff"
                        else:
                            token, checked_at, outcome = observed, monotonic(), "verified"
            except (OSError, ValueError) as exc:
                outcome = "admission_failure"
                diagnostic = str(exc)

        receipt = {
            "version": 1, "engine": ENGINE, "target_k": target_k, "deadline": deadline, "admission_cutoff": cutoff,
            "proposal_receipt": proposal.receipt_path.name, "candidate_sha256": candidate_sha,
            "verifier": "reference" if self.native_library is None else "hybrid-fit",
            "native_library_sha256": self.library_sha256, "cleanup_confirmed": clean,
            "outcome": outcome, "verified_at": checked_at, "n": token.n if token is not None else 0,
        }
        if diagnostic is not None:
            receipt["diagnostic"] = diagnostic
        _json(path, receipt)
        if token is not None and monotonic() >= cutoff:
            token, checked_at, outcome = None, None, "admission_cutoff"
            _json(path, {**receipt, "outcome": outcome, "verified_at": None, "n": 0})
        return NestCoreActionResult(
            raw if token is not None else None, token.n if token is not None else 0, checked_at,
            outcome, path, proposal.native_started_at, clean, token,
        )


def main(argv=None) -> int:
    started = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--anytime", action="store_true")
    parser.add_argument("--engine", choices=(ENGINE,))
    parser.add_argument("--backend-path", required=True, type=Path)
    parser.add_argument("--backend-sha256")
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--memory-limit-bytes", type=int, default=DEFAULT_MEMORY_LIMIT_BYTES)
    parser.add_argument("--job-affinity-mask", type=lambda value: int(value, 0))
    parser.add_argument("--native-library", type=Path, help="opt in to the independent v0.6.3 hybrid-fit verifier")
    args = parser.parse_args(argv)
    if not math.isfinite(args.seconds) or args.seconds <= 0 or args.anytime != (args.engine is not None):
        parser.error("supply positive finite seconds and pair --anytime with --engine")

    deadline = started + args.seconds
    try:
        solver = NestCoreSolver(
            args.input, backend_path=args.backend_path, expected_backend_sha256=args.backend_sha256,
            work_dir=args.work_dir, memory_limit_bytes=args.memory_limit_bytes, job_affinity_mask=args.job_affinity_mask,
            native_library=args.native_library,
        )
        dispatched = monotonic()
        _event("dispatch", action_id=1, engine=ENGINE, seed=args.seed, b_j=0, at=dispatched,
               allocation_seconds=max(0.0, deadline - dispatched))
        result = solver.run_action(seed=args.seed, deadline=deadline)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    n = result.n
    outcome = result.outcome
    raw = result.output if result.output is not None else empty_output()
    digest = sha256(raw).hexdigest()
    if n:
        _event("verification", action_id=1, outcome="committed", b_before=0, b_after=n,
               at=result.verified_at, elapsed_seconds=result.verified_at - started,
               header={"byte_sha256": digest})
    _event("action_outcome", action_id=1, engine=ENGINE, outcome=outcome, gain=n,
           seconds=monotonic() - dispatched, cleanup_confirmed=result.cleanup_confirmed, at=monotonic())
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    _event("final", engine=ENGINE, n=n, byte_sha256=digest, cleanup_confirmed=result.cleanup_confirmed,
           engine_outcome="committed" if n else outcome, at=monotonic())
    return 0 if result.cleanup_confirmed else 2


if __name__ == "__main__":
    raise SystemExit(main())
