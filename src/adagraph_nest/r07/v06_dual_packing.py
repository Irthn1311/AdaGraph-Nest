"""Bound one fixed-quota PackingSolver action by its absolute deadline."""

import argparse
import json
from pathlib import Path
import sys
from time import monotonic

from .framing import write_proposal
from .problem import ContractError


def _run(args, work_dir):
    if args.packing_backend == "v06":
        from .v06_packing import PackingSolver

        solver = PackingSolver(args.input, backend_path=args.backend_path, work_dir=work_dir,
                               memory_limit_bytes=args.job_memory_mib << 20)
        if solver.problem.problem_digest != args.problem_digest:
            raise ContractError("PackingSolver input does not match the dispatch")
        result = solver.run_action(target_k=args.target_k, seed=args.seed, deadline=args.deadline, variant="auto")
        accepted = (result.outcome == "verified" and result.cleanup_confirmed
                    and result.verified_at is not None and result.verified_at < args.deadline)
        return result, accepted, result.cleanup_confirmed

    from .v05_external import run_external

    remaining = args.deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError("PackingSolver deadline passed before action")
    result = run_external(
        args.input, mode="packing-fixed", seconds=remaining, seed=args.seed,
        work_dir=work_dir, backend_path=args.backend_path, target_k=args.target_k, gap_mm=args.gap_mm,
    )
    return result, result.outcome == "committed", None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--target-k", required=True, type=int)
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--action-id", required=True, type=int)
    parser.add_argument("--problem-digest", required=True)
    parser.add_argument("--backend-path", required=True, type=Path)
    parser.add_argument("--gap-mm", required=True, type=float)
    parser.add_argument("--deadline", required=True, type=float)
    parser.add_argument("--packing-backend", choices=("v05-fixed", "v06"), required=True)
    parser.add_argument("--job-memory-mib", type=int, required=True)
    args = parser.parse_args()
    if monotonic() >= args.deadline:
        return 0
    result, accepted, cleanup = _run(args, Path.cwd())
    Path("packing-result.json").write_text(json.dumps({
        "outcome": result.outcome, "n": result.n, "cleanup_confirmed": cleanup,
        "packing_backend": args.packing_backend, "accepted_by_adapter": accepted,
        "native_started_at": result.native_started_at, "adapter_verified_at": result.verified_at,
        "receipt": result.receipt_path.relative_to(Path.cwd()).as_posix(),
    }), encoding="utf-8")
    if accepted and result.output is not None and result.n == args.target_k:
        write_proposal(sys.stdout.buffer, args.action_id, args.problem_digest, result.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
