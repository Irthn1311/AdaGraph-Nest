"""Run an opt-in Team-native phase receipt with isolated reference recheck."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import math
from pathlib import Path
from time import monotonic

from adagraph_nest.r07.isolated_verify import IsolatedVerifier
from adagraph_nest.r07.problem import MAX_OUTPUT_BYTES
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.v05_external import _json
from adagraph_nest.r07.v064_team import TeamSolver, _proposal_bytes


def probe(input_path, binary, output, *, seconds, seed, affinity, enabled):
    output.mkdir()
    memory = 768 << 20
    before_stage = monotonic()
    solver = TeamSolver(input_path, backend_path=binary, work_dir=output, threads=1, memory_bytes=memory)
    instance = output / "native.json"
    instance.write_bytes(solver._native_input)
    staged_at = monotonic()
    argv = [str(solver.backend), str(instance), "--seconds", str(seconds), "--seed", str(seed),
            "--threads", "1", "--checkpoint", "previous.json", "--first-proposal", "first.json",
            "--admission-headroom", "off", "--gls-mode", "sparrow", "--swap-mode", "random",
            "--move-mode", "legacy", "--profile-phases", "on" if enabled else "off"]
    stderr, stdout = output / "native.stderr", output / "native.stdout"
    invocation = run_invocation(
        argv, cwd=output, stdout_path=stdout, stderr_path=stderr, wall_seconds=seconds + 1.5,
        cleanup_reserve_seconds=0.3, job_memory_limit_bytes=memory, job_affinity_mask=affinity,
        sample_working_set=True,
    )
    _json(output / "invocation.json", {**asdict(invocation), "deadline_met": invocation.deadline_met})
    if not (invocation.deadline_met and invocation.cleanup_confirmed and invocation.status == "exited"
            and invocation.returncode == 0 and not invocation.errors):
        raise ValueError("profiling native Job failed")

    profiles = [row for line in stderr.read_bytes().splitlines() if b'"team_phase_profile"' in line
                for row in (json.loads(line),) if row["event"] == "team_phase_profile"]
    if len(profiles) != int(enabled) or enabled and profiles[0]["schema_version"] != 1:
        raise ValueError("unexpected native profiling receipt")
    converted_at = monotonic()
    proposal = _proposal_bytes(solver.problem, stdout, seed_n=0, max_k=None)
    conversion_seconds = monotonic() - converted_at
    if proposal is None:
        raise ValueError("expected a positive profiled proposal")
    n, raw = proposal
    recheck = IsolatedVerifier(input_path, output, 384 << 20, affinity_mask=affinity)
    recheck_started = monotonic()
    token = recheck(solver.problem, raw, MAX_OUTPUT_BYTES, recheck_started + 24)
    recheck_seconds = monotonic() - recheck_started
    if token.verdict != "VALID" or token.n != n or token.byte_sha256 != sha256(raw).hexdigest():
        raise ValueError("profiled output differs from the independently verified bytes")
    if profiles and profiles[0]["writes"]["final_stdout"]["n"] != n:
        raise ValueError("native profiling quota disagrees with external recheck")
    result = {
        "input": input_path.name, "seed": seed, "profiling": enabled, "verified_kits": token.n,
        "backend_sha256": solver.backend_sha256, "stage_seconds": staged_at - before_stage,
        "native_job_wall_seconds": invocation.elapsed_seconds, "native_job_cpu_seconds": invocation.cpu_seconds,
        "proposal_conversion_seconds": conversion_seconds, "reference_recheck_seconds": recheck_seconds,
        "affinity_mask": affinity, "profile": profiles[0] if profiles else None,
    }
    _json(output / "phase-summary.json", result)
    print(f"{input_path.name}: VALID {token.n} kits")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=6)
    parser.add_argument("--seed", type=int, default=406453)
    parser.add_argument("--affinity", required=True, type=lambda value: int(value, 0))
    parser.add_argument("--no-profile", action="store_true")
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or args.seconds <= 0 or args.affinity <= 0:
        parser.error("positive finite budget and an explicit core mask are required")
    try:
        probe(args.input.resolve(strict=True), args.binary, args.output.resolve(), seconds=args.seconds,
              seed=args.seed, affinity=args.affinity, enabled=not args.no_profile)
    except (OSError, ValueError, TimeoutError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
