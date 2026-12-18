"""Separate PackingSolver rotation domains from feasible native dispatch choices."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from time import monotonic

from .problem import empty_output
from .v05_external import _event
from .v06_packing import PackingSolver, _instance, scan


ENGINE_FLAGS = {
    "auto": (),
    "tree": ("--use-tree-search", "true"),
    "direct": ("--use-local-search-direct-trigonometry", "true"),
    # On the pinned feasibility dispatcher maximal spaces alone leaves auto enabled.
    "tree-plus-maximal": ("--use-tree-search", "true", "--use-tree-search-maximal-spaces", "true"),
}


class FactorialSolver(PackingSolver):
    def __init__(self, *args, rotation, native_engine, **kwargs):
        flags = ENGINE_FLAGS[native_engine]
        if rotation not in {"cardinal", "continuous"}:
            raise ValueError("unknown rotation domain")
        self.rotation = rotation
        self.flags = flags
        super().__init__(*args, **kwargs)

    def _native_recipe(self, target_k, variant):
        domain = "orthogonal" if self.rotation == "cardinal" else "auto"
        return _instance(self.problem, target_k, domain), self.flags


def main():
    started = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--backend-path", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--rotation", choices=("cardinal", "continuous"), required=True)
    parser.add_argument("--native-engine", choices=ENGINE_FLAGS, required=True)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--target-k", type=int)
    modes.add_argument("--anytime", action="store_true")
    parser.add_argument("--engine", choices=("packing-v061-factorial",))
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or args.seconds <= 0 or args.anytime != bool(args.engine):
        parser.error("a finite positive budget is required, and --engine is paired with --anytime")
    try:
        solver = FactorialSolver(args.input, backend_path=args.backend_path, work_dir=args.work_dir,
                                 rotation=args.rotation, native_engine=args.native_engine)
        deadline = started + args.seconds
        _event("factorial_recipe", requested_rotation=args.rotation, native_engine=args.native_engine,
               native_flags=list(solver.flags), at=monotonic())
        if args.anytime:
            # Keep allowance/retry schedule constant across fixed rotation domains.
            output, n = scan(solver, seed=args.seed, started=started, deadline=deadline, growth="bound",
                             first_kernel="auto")
        else:
            action = solver.run_action(target_k=args.target_k, seed=args.seed, deadline=deadline - 0.25)
            output = action.output if action.output is not None and action.cleanup_confirmed else empty_output()
            n = action.n if action.output is not None and action.cleanup_confirmed else 0
            _event("fixed_target_result", n=n, outcome=action.outcome, cleanup_confirmed=action.cleanup_confirmed,
                   verified_at=action.verified_at, at=monotonic())
            if not action.cleanup_confirmed:
                return 2
            if n:
                _event("verification", outcome="committed", b_before=0, b_after=n, at=action.verified_at,
                       elapsed_seconds=action.verified_at - started, header={"byte_sha256": sha256(output).hexdigest()})
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(output)
    sys.stdout.buffer.flush()
    _event("final", engine="packing-v061-factorial", n=n, byte_sha256=sha256(output).hexdigest(),
           engine_outcome="committed" if n else "no_proposal", at=monotonic())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
