"""Independent PackingSolver fixed-sheet quota ladder for the R0.7 harness."""

import argparse
from hashlib import sha256
from math import isfinite
from pathlib import Path
import sys
from time import monotonic

from adagraph_nest.r07.bounds import judge_model_bounds
from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.problem import MAX_INPUT_BYTES, empty_output, parse
from adagraph_nest.r07.v05_external import _event, run_external


def ladder(input_path, backend, work_dir, duration, seed):
    started = monotonic()
    deadline = started + duration
    problem = parse(read_bounded_file(input_path, MAX_INPUT_BYTES))
    upper = judge_model_bounds(problem).upper
    best, output = 0, empty_output()
    target = min(2, upper)
    action_id = 0
    failed_at_target = 0
    while target > best:
        remaining = deadline - monotonic() - 0.45
        if remaining < 2.0:
            break
        action_id += 1
        allowance = min(remaining, (7.0 if best < 1 else 10.0) * (1.0 + 0.65 * min(4, failed_at_target)))
        _event("dispatch", action_id=action_id, engine="PackingSolver-ladder", target_k=target,
               allocation_seconds=allowance, at=monotonic())
        result = run_external(input_path, mode="packing-fixed", seconds=allowance, seed=seed + action_id - 1,
                              work_dir=work_dir, backend_path=backend, target_k=target)
        if result.n != target or result.verified_at is None:
            failed_at_target += 1
            if best == 0 and target > 1:
                target = 1
            continue
        if result.verified_at >= deadline:
            break
        _event("verification", action_id=action_id, outcome="committed", b_before=best, b_after=result.n,
               at=result.verified_at, elapsed_seconds=result.verified_at - started,
               header={"byte_sha256": sha256(result.output).hexdigest()})
        best, output = result.n, result.output
        if best == upper:
            break
        target = best + 1
        failed_at_target = 0
    return output, best


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("--backend-path", required=True, type=Path)
    cli.add_argument("--work-dir", required=True, type=Path)
    cli.add_argument("--seconds", required=True, type=float)
    cli.add_argument("--seed", required=True, type=int)
    args = cli.parse_args()
    if not isfinite(args.seconds) or args.seconds <= 0:
        cli.error("deadline must be finite and positive")
    output, best = ladder(args.input, args.backend_path, args.work_dir, args.seconds, args.seed)
    sys.stdout.buffer.write(output)
    sys.stdout.buffer.flush()
    _event("final", n=best, byte_sha256=sha256(output).hexdigest(), engine_outcome="committed" if best else "no_proposal")


if __name__ == "__main__":
    main()
