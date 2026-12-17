"""Run one D6 action on a frozen input and optional worker source snapshot.

Invoke separately for base and ils with identical target, seed, budget and
source bytes. Use ordinary runs for speed and --counters or --cprofile for
diagnosis. Independent verification runs after the measured search interval.
"""

import argparse
import cProfile
from hashlib import sha256
import json
import math
from pathlib import Path
from time import monotonic, process_time_ns

from adagraph_nest.r07.continuous import run_d6
from adagraph_nest.r07.d6_ils import D6Profile
from adagraph_nest.r07.engine_worker import _read_source
from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.problem import MAX_INPUT_BYTES, parse, serialize
from adagraph_nest.r07.verifier import verify_bytes


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("--source-snapshot", type=Path)
    cli.add_argument("--variant", choices=("base", "ils", "grid"), required=True)
    cli.add_argument("--target-k", type=int, required=True)
    cli.add_argument("--seed", type=int, required=True)
    cli.add_argument("--seconds", type=float, required=True)
    cli.add_argument("--candidate", type=Path, help="Optional output path for a verified proposal")
    instrument = cli.add_mutually_exclusive_group()
    instrument.add_argument("--counters", action="store_true", help="Collect D6 stage times and work counts")
    instrument.add_argument("--cprofile", type=Path, help="Write Python call profile data")
    args = cli.parse_args()
    if args.target_k < 1 or not math.isfinite(args.seconds) or args.seconds <= 0:
        cli.error("target and seconds must be positive, with a finite budget")

    problem = parse(read_bounded_file(args.input, MAX_INPUT_BYTES))
    source, source_digest = _read_source(problem, args.source_snapshot)
    profile = D6Profile() if args.counters else None
    tracer = cProfile.Profile() if args.cprofile else None
    cpu_started = process_time_ns()
    started = monotonic()
    options = dict(
        target_k=args.target_k, deadline=started + args.seconds, seed=args.seed,
        source=source, variant=args.variant, profile=profile,
    )
    poses = run_d6(problem, **options) if tracer is None else tracer.runcall(run_d6, problem, **options)
    elapsed = monotonic() - started
    cpu_ns = process_time_ns() - cpu_started
    if tracer is not None:
        tracer.dump_stats(str(args.cprofile))

    raw = serialize(problem, poses) if poses else None
    result = verify_bytes(problem, raw) if raw is not None else None
    valid = result is not None and result.verdict == "VALID" and result.n == args.target_k
    if valid and args.candidate is not None:
        args.candidate.write_bytes(raw)
    placed = {pose.uid: pose for pose in poses}
    print(json.dumps({
        "variant": args.variant,
        "target_k": args.target_k,
        "seed": args.seed,
        "seconds": args.seconds,
        "wall_seconds": elapsed,
        "process_cpu_ns": cpu_ns,
        "input_sha256": problem.source_sha256,
        "source_sha256": source_digest,
        "source_poses": len(source),
        "source_poses_unchanged": sum(placed.get(pose.uid) == pose for pose in source),
        "proposal_sha256": sha256(raw).hexdigest() if raw is not None else None,
        "verification": result.verdict if result is not None else None,
        "verified_n": result.n if valid else None,
        "diagnostic": result.diagnostic if result is not None and not valid else None,
        "profile_mode": "counters" if args.counters else "cprofile" if tracer is not None else "none",
        "profile": profile.as_dict() if profile is not None else None,
    }, allow_nan=False))
    return int(result is not None and not valid)


if __name__ == "__main__":
    raise SystemExit(main())
