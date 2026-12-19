"""Run one bounded repair on a verified parent snapshot in an isolated job."""

import argparse
from pathlib import Path
import sys
from time import monotonic

from .framing import read_bounded_file
from .finite import _Deadline
from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, parse, serialize
from .search_geometry import SearchGeometry
from .state import GeometryPolicy
from .v05_external import _event


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("engine", choices=("D4", "D5", "D6", "D4-frontier", "D5-frontier"))
    parser.add_argument("target", type=int)
    parser.add_argument("seed", type=int)
    parser.add_argument("deadline", type=float)
    args = parser.parse_args(argv)
    problem = parse(read_bounded_file(args.problem, MAX_INPUT_BYTES))
    raw = read_bounded_file(args.source, MAX_OUTPUT_BYTES)
    diagnostic = {}
    engine, _, operator = args.engine.partition("-")
    if engine == "D6":
        from .v062_repair import run_repair
        from .v063_state import read_verified_wire, reconstruct_seed

        try:
            wire = read_verified_wire(problem, raw)
            geometry = SearchGeometry(problem, GeometryPolicy("sheet", (0, 0, problem.L, problem.W)))
            source = reconstruct_seed(problem, wire, geometry, deadline=args.deadline)
        except _Deadline:
            _event("repair_miss", status="deadline", reason="source_fit")
            return 0
        except ContractError as exc:
            _event("repair_miss", status="import_failed", reason=str(exc))
            return 0
        poses = run_repair(problem, source=source.poses, target_k=args.target, deadline=args.deadline,
                           seed=args.seed, engine=engine, operator="frontier", diagnostic=diagnostic)
    else:
        from .v063_repair import run_repair

        poses = run_repair(problem, raw=raw, target_k=args.target, deadline=args.deadline, seed=args.seed,
                           engine=engine, operator=operator or "blocker", diagnostic=diagnostic)
    if poses and monotonic() < args.deadline:
        result = serialize(problem, poses)
        if 0 < len(result) <= MAX_OUTPUT_BYTES and monotonic() < args.deadline:
            sys.stdout.buffer.write(result)
            sys.stdout.buffer.flush()
            _event("repair_proposal", **diagnostic)
            return 0
    diagnostic.setdefault("status", "deadline" if monotonic() >= args.deadline else "search_miss")
    _event("repair_miss", **diagnostic)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
