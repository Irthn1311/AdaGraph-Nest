"""Run one conditioned k-to-k+1 action with common independent admission."""

from argparse import ArgumentParser
from dataclasses import asdict
from hashlib import sha256
import math
from pathlib import Path
import sys
from tempfile import mkdtemp
from time import monotonic

from .isolated_verify import _read_token
from .problem import ContractError, empty_output
from .runner import run_invocation
from .v05_external import _event, _isolated_python
from .v061_factorial import FactorialSolver
from .v062_warm import _exited, _json_bytes
from .v063_warm import (
    DEFAULT_MEMORY_LIMIT, ROTATIONS, VARIANTS, WarmProposalSolver, _ADAPTER_ERRORS, _bind_source,
)


DIRECT_ARM = "continue-direct"
_OUTPUT_RESERVE_SECONDS = 0.15


def _admit(solver, raw, target_k, deadline, folder, receipt):
    candidate = folder / "candidate.r07.json"
    candidate.write_bytes(raw)
    token_path = folder / "candidate.token.json"
    argv = _isolated_python(Path(sys.executable), "isolated_verify", "main")
    remaining = deadline - monotonic()
    if remaining <= 0:
        return "verification_timeout", None
    result = run_invocation(
        [*argv, str(solver.input_path), str(candidate)], cwd=folder,
        stdout_path=token_path, stderr_path=folder / "verifier.stderr", wall_seconds=remaining,
        cleanup_reserve_seconds=min(remaining / 4, 0.5), job_memory_limit_bytes=solver.memory_limit_bytes,
        job_affinity_mask=solver.job_affinity_mask,
    )
    receipt["verification_invocation"] = asdict(result) | {"deadline_met": result.deadline_met}
    receipt["cleanup_confirmed"] = result.cleanup_confirmed
    if not result.cleanup_confirmed:
        return "verification_cleanup_unconfirmed", None
    if result.status == "timed_out" or not result.deadline_met:
        return "verification_timeout", None
    if not _exited(result, 0):
        return "verifier_failure", None
    token = _read_token(token_path)
    if (token.byte_sha256 != sha256(raw).hexdigest() or token.problem_digest != solver.problem.problem_digest
            or token.verdict != "VALID" or token.n != target_k):
        return "verification_rejected", None
    admitted_at = monotonic()
    if admitted_at >= deadline:
        return "verification_timeout", None
    return "verified_target", admitted_at


def _conditioned(args, started, folder):
    deadline = started + args.seconds
    search_deadline = deadline - args.admission_seconds
    direct = args.arm == DIRECT_ARM
    receipt = {
        "version": 1, "arm": args.arm, "seed": args.seed, "target_k": args.target_k,
        "started_at": started, "deadline": deadline, "search_deadline": search_deadline,
        "admission_seconds": args.admission_seconds, "cleanup_confirmed": True, "gain": 0,
        "rotation": "cardinal" if direct else args.rotation,
        "job_affinity_mask": args.job_affinity_mask, "memory_limit_bytes": args.memory_limit_bytes,
    }
    output, n, code = empty_output(), 0, 0
    try:
        shared = dict(backend_path=args.backend_path, work_dir=folder, job_affinity_mask=args.job_affinity_mask,
                      memory_limit_bytes=args.memory_limit_bytes)
        if direct:
            solver = FactorialSolver(args.input, rotation="cardinal", native_engine="direct", **shared)
        else:
            solver = WarmProposalSolver(args.input, **shared)
        receipt.update(input_sha256=solver.problem.source_sha256, problem_digest=solver.problem.problem_digest,
                       backend_sha256=solver.backend_sha256)
        wire, token = _bind_source(solver.problem, args.source, args.source_token, args.target_k, receipt)
        if args.target_k != token.n + 1 or args.target_k > solver.upper:
            raise ContractError("conditioned target must be source quota plus one and within the certified bound")
        output, n = wire, token.n
        if monotonic() >= search_deadline:
            raise TimeoutError("conditioning exhausted the search allowance")
        if direct:
            proposal = solver.run_proposal(target_k=args.target_k, seed=args.seed, deadline=search_deadline)
            raw = proposal.raw
        else:
            proposal = solver.run_action(
                target_k=args.target_k, seed=args.seed, deadline=search_deadline, source=wire, source_token=token,
                variant=args.arm, slices=args.slices, rotation=args.rotation, native_seconds=args.native_seconds,
            )
            raw = proposal.output
        receipt.update(search_outcome=proposal.outcome, proposal_receipt=str(proposal.receipt_path),
                       cleanup_confirmed=proposal.cleanup_confirmed, search_returned_at=monotonic())
        if not proposal.cleanup_confirmed:
            code = 2
            receipt["outcome"] = "cleanup_unconfirmed"
        elif raw is None:
            receipt["outcome"] = proposal.outcome
        elif receipt["search_returned_at"] >= search_deadline:
            receipt["outcome"] = "late_proposal"
        else:
            outcome, verified_at = _admit(solver, raw, args.target_k, deadline - _OUTPUT_RESERVE_SECONDS, folder, receipt)
            receipt.update(outcome=outcome, verified_at=verified_at, proposal_sha256=sha256(raw).hexdigest())
            if verified_at is not None:
                output, n = raw, args.target_k
                receipt["gain"] = n - token.n
            elif not receipt["cleanup_confirmed"]:
                code = 2
    except TimeoutError as exc:
        receipt.update(outcome="action_timeout", diagnostic=str(exc))
    except _ADAPTER_ERRORS as exc:
        receipt.update(outcome="adapter_failure", diagnostic=str(exc))
        if n == 0:
            code = 2
    receipt.update(n=n, output_sha256=sha256(output).hexdigest(), ended_at=monotonic())
    return output, code, receipt


def main(argv=None) -> int:
    started = monotonic()
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--arm", choices=(DIRECT_ARM, *VARIANTS), required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--source-token", type=Path, required=True)
    parser.add_argument("--target-k", type=int, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--admission-seconds", type=float, required=True)
    parser.add_argument("--backend-path", type=Path, help="release binary for continue-direct; A2 pin by default for warm arms")
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--job-affinity-mask", type=lambda value: int(value, 0))
    parser.add_argument("--memory-limit-bytes", type=int, default=DEFAULT_MEMORY_LIMIT)
    parser.add_argument("--rotation", choices=ROTATIONS, default="source")
    parser.add_argument("--slices", type=int)
    parser.add_argument("--native-seconds", type=float)
    args = parser.parse_args(argv)
    if (not math.isfinite(args.seconds) or not _OUTPUT_RESERVE_SECONDS < args.admission_seconds < args.seconds):
        parser.error("the admission allowance must fit inside the finite action budget and leave time for output")
    if args.arm == DIRECT_ARM and (args.backend_path is None or args.slices is not None
                                  or args.native_seconds is not None or args.rotation != "source"):
        parser.error("continue-direct requires the pinned release backend and uses its frozen cardinal-direct recipe")
    args.work_dir.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix="conditioned-", dir=args.work_dir.resolve()))
    output, code, receipt = _conditioned(args, started, folder)
    path = folder / "conditioned-receipt.json"
    path.write_bytes(_json_bytes(receipt))
    sys.stdout.buffer.write(output)
    sys.stdout.buffer.flush()
    _event("conditioned_action", arm=args.arm, outcome=receipt["outcome"], n=receipt["n"], gain=receipt["gain"],
           cleanup_confirmed=receipt["cleanup_confirmed"], receipt_path=str(path), at=monotonic())
    return code


if __name__ == "__main__":
    raise SystemExit(main())
