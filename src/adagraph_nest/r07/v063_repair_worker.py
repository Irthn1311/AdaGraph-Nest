"""Run one bounded repair on a verified parent snapshot in an isolated job."""

import argparse
from pathlib import Path
import sys
from time import monotonic

from .framing import read_bounded_file
from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, parse, serialize
from .v05_external import _event


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("engine", choices=("D4", "D5", "D6"))
    parser.add_argument("target", type=int)
    parser.add_argument("seed", type=int)
    parser.add_argument("deadline", type=float)
    args = parser.parse_args(argv)
    problem = parse(read_bounded_file(args.problem, MAX_INPUT_BYTES))
    raw = read_bounded_file(args.source, MAX_OUTPUT_BYTES)
    diagnostic = {}
    from .v062_repair import recover_source, run_repair
    poses = run_repair(problem, source=recover_source(problem, raw), target_k=args.target, deadline=args.deadline,
                       seed=args.seed, engine=args.engine,
                       operator="frontier" if args.engine == "D6" else "frontier-clean", diagnostic=diagnostic)
    if poses and monotonic() < args.deadline:
        result = serialize(problem, poses)
        if 0 < len(result) <= MAX_OUTPUT_BYTES and monotonic() < args.deadline:
            sys.stdout.buffer.write(result)
            sys.stdout.buffer.flush()
            _event("repair_proposal", **diagnostic)
            return 0
    _event("repair_miss", **diagnostic)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
