"""Emit at most one unverified exact next-kit proposal and a JSON diagnostic."""

import argparse
from math import isfinite
from pathlib import Path
import re
import sys
from time import monotonic

from .finite import _Deadline, _check_time
from .framing import read_bounded_file
from .problem import ContractError, MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, parse
from .v05_external import _event
from .v064_search import OPERATOR, run_escape


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("source", type=Path, help="Exact snapshot bytes previously admitted by the controller")
    parser.add_argument("target", type=int)
    parser.add_argument("seed", type=int)
    parser.add_argument("deadline", type=float, help="Absolute monotonic worker deadline")
    parser.add_argument("--source-sha256", required=True, help="Digest from the admitted source receipt")
    args = parser.parse_args(argv)
    if not isfinite(args.deadline) or args.target < 1:
        parser.error("a positive target and finite deadline are required")
    if not re.fullmatch(r"[0-9a-f]{64}", args.source_sha256):
        parser.error("--source-sha256 must be a lowercase SHA-256 digest")

    report = dict(operator=OPERATOR, target_k=args.target, seed=args.seed,
                  expected_source_sha256=args.source_sha256)
    phase = "input"
    candidate = None
    try:
        _check_time(args.deadline)
        problem = parse(read_bounded_file(args.problem, MAX_INPUT_BYTES))
        phase = "source_read"
        _check_time(args.deadline)
        raw = read_bounded_file(args.source, MAX_OUTPUT_BYTES)
    except _Deadline:
        report.update(status="deadline", phase=phase, reason="search_deadline")
    except (ContractError, OSError):
        report.update(status="import_failed", phase=phase, reason=f"{phase}_failed")
    else:
        candidate = run_escape(problem, raw=raw, source_sha256=args.source_sha256,
                               target_k=args.target, seed=args.seed, deadline=args.deadline, diagnostic=report)

    if candidate is not None:
        if monotonic() < args.deadline:
            sys.stdout.buffer.write(candidate)
            sys.stdout.buffer.flush()
            _event("escape_proposal", emitted_at=monotonic(), **report)
            return 0
        report.update(status="deadline", phase="emit", reason="search_deadline")
    _event("escape_miss", **report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
