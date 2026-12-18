"""Matched fixed-budget repair or D6 kernel replay of A1 development snapshots."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sys
from tempfile import mkdtemp
from time import monotonic

from adagraph_nest.r07.problem import parse, serialize
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.v05_external import _isolated_python
from adagraph_nest.r07.v06_parallel import _atomic, _exclusive

from v062_kernel_build import checked_affinity
from v062_repair_audit import PHASES, archived_run, read


_KERNEL = ("d6-legacy", "d6-python", "d6-native")
_REPAIR = ("D4:baseline", "D4:frontier", "D5:baseline", "D5:frontier", "D6:baseline", "D6:frontier")
_STRICT_SEED = ("D4:frontier", "D4:frontier-clean", "D5:frontier", "D5:frontier-clean")
_MEMORY_LIMIT = 768 * 1024**2


def write(path, data):
    _atomic(path, (json.dumps(data, indent=2, allow_nan=False) + "\n").encode("utf-8"))


def worker(argv):
    cli = argparse.ArgumentParser()
    cli.add_argument("input", type=Path)
    cli.add_argument("snapshot", type=Path)
    cli.add_argument("arm", choices=tuple(dict.fromkeys((*_KERNEL, *_REPAIR, *_STRICT_SEED))))
    cli.add_argument("target", type=int)
    cli.add_argument("seed", type=int)
    cli.add_argument("deadline", type=float)
    cli.add_argument("--library", type=Path)
    args = cli.parse_args(argv)
    start = monotonic()
    from adagraph_nest.r07.v062_repair import recover_source, run_repair

    problem = parse(args.input.read_bytes())
    source = recover_source(problem, args.snapshot.read_bytes())
    recovery_finished = monotonic()
    settings = dict(target_k=args.target, deadline=args.deadline, seed=args.seed, source=source)
    profile = None
    repair_diagnostic = {}
    if args.arm == "d6-legacy":
        from adagraph_nest.r07.continuous import run_d6
        from adagraph_nest.r07.d6_ils import D6Profile

        profile = D6Profile()
        poses = run_d6(problem, **settings, variant="ils", profile=profile)
    elif args.arm in _KERNEL:
        from adagraph_nest.r07.v062_kernel import BatchProfile, run_d6_batch

        profile = BatchProfile(args.library if args.arm == "d6-native" else None)
        poses = run_d6_batch(problem, **settings, profile=profile)
    else:
        engine, operator = args.arm.split(":")
        poses = run_repair(problem, **settings, engine=engine, operator=operator, diagnostic=repair_diagnostic)
    finished = monotonic()
    raw = serialize(problem, poses) if poses else None
    if raw is not None:
        Path("proposal.json").write_bytes(raw)
    write(Path("search.json"), {
        "source_poses": len(source), "proposed_poses": len(poses), "entry_at": start,
        "source_ready_at": recovery_finished, "search_finished_at": finished,
        "staged_at": monotonic(), "search_deadline": args.deadline,
        "phases": profile.as_dict() if profile is not None else None,
        "repair": repair_diagnostic,
    })
    return 0


def invocation(argv, folder, stem, deadline, affinity):
    remaining = deadline - monotonic()
    if remaining <= 0:
        return None
    run = run_invocation(
        argv, cwd=folder, stdout_path=folder / f"{stem}.stdout", stderr_path=folder / f"{stem}.stderr",
        wall_seconds=remaining, job_memory_limit_bytes=_MEMORY_LIMIT, job_affinity_mask=affinity,
    )
    write(folder / f"{stem}.json", {**asdict(run), "deadline_met": run.deadline_met})
    return run


def completed(run, deadline):
    return (run is not None and run.returncode == 0 and run.cleanup_confirmed and run.deadline_met
            and run.finished_at <= deadline and not run.errors)


def action(args, row, source, folder, arm, seed):
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise ValueError("repair action needs a fresh evidence directory")
    selection_at = monotonic()
    outer_deadline = selection_at + args.seconds
    search_deadline = selection_at + args.seconds * args.search_fraction
    target = row["verified_n"] + 1
    raw_path = folder / "proposal.json"
    input_path = source / "input.json"
    argv = [sys.executable, str(Path(__file__).resolve()), "worker", str(input_path),
            str(source / "stdout.bin"), arm, str(target), str(seed), str(search_deadline)]
    if arm == "d6-native":
        argv += ["--library", str(args.library)]
    search = invocation(argv, folder, "worker", min(search_deadline + 0.5, outer_deadline), args.affinity)
    worker_finished = completed(search, outer_deadline)
    diagnostic = read(folder / "search.json") if (folder / "search.json").exists() else None
    raw_sha = sha256(raw_path.read_bytes()).hexdigest() if raw_path.exists() else None
    counts = ((diagnostic or {}).get("phases") or {}).get("counts", {})
    if arm == "d6-native" and counts.get("python_layouts"):
        verdict = "native_unavailable"
    elif not worker_finished:
        verdict = "worker_incomplete"
    elif raw_sha is None:
        verdict = "no_proposal"
    else:
        verifier = _isolated_python(Path(sys.executable), "isolated_verify", "main")
        check = invocation([*verifier, str(input_path), str(raw_path)], folder, "verify",
                           outer_deadline, args.affinity)
        if not completed(check, outer_deadline):
            verdict = "verification_incomplete"
        else:
            token = read(folder / "verify.stdout")
            if (token["problem_digest"], token["byte_sha256"]) != (row["problem_digest"], raw_sha):
                raise ValueError("independent verifier token mismatch")
            if token["verdict"] == "VALID" and token["n"] != target:
                raise ValueError("verified quota differs from replay target")
            verdict = token["verdict"]
    result = {
        "arm": arm, "input": Path(row["source_input_path"]).name, "source_run": row["run"],
        "seed": seed, "snapshot_sha256": row["output_sha256"],
        "problem_digest": row["problem_digest"], "incumbent_n": row["verified_n"],
        "target_k": target, "outer_seconds": args.seconds, "search_fraction": args.search_fraction,
        "job_affinity_mask": args.affinity, "memory_limit_bytes": _MEMORY_LIMIT,
        "proposal_sha256": raw_sha, "correctness_probe_verdict": verdict,
        "verified_proposal_n": target if verdict == "VALID" else None,
        "elapsed_seconds": monotonic() - selection_at, "search": diagnostic,
    }
    write(folder / "action.json", result)
    return result


def recover_action(args, row, folder, arm):
    receipts = list(folder.glob("action.json")) + list(folder.glob("retry-*/action.json"))
    if not receipts:
        return None
    if len(receipts) != 1:
        raise ValueError("duplicate saved attempts for a finished repair action")
    path = receipts[0]
    data = read(path)
    expected = {
        "arm": arm, "source_run": row["run"], "seed": row["seed"], "snapshot_sha256": row["output_sha256"],
        "problem_digest": row["problem_digest"], "incumbent_n": row["verified_n"], "target_k": row["verified_n"] + 1,
        "outer_seconds": args.seconds, "search_fraction": args.search_fraction, "job_affinity_mask": args.affinity,
        "memory_limit_bytes": _MEMORY_LIMIT,
    }
    if any(data.get(key) != value for key, value in expected.items()):
        raise ValueError("saved repair action differs from replay protocol")
    worker = read(path.parent / "worker.json")
    if not worker["cleanup_confirmed"] or worker["job_affinity_mask"] != args.affinity:
        raise ValueError("saved repair worker cleanup or affinity is unconfirmed")
    if data["correctness_probe_verdict"] == "VALID":
        proposal = (path.parent / "proposal.json").read_bytes()
        token = read(path.parent / "verify.stdout")
        job = read(path.parent / "verify.json")
        if (data["proposal_sha256"] != sha256(proposal).hexdigest()
                or (token["verdict"], token["n"], token["byte_sha256"], token["problem_digest"])
                != ("VALID", expected["target_k"], data["proposal_sha256"], row["problem_digest"])
                or not job["deadline_met"] or not job["cleanup_confirmed"]
                or job["job_affinity_mask"] != args.affinity):
            raise ValueError("saved verified proposal lacks exact proof")
    return data


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--phase", choices=PHASES, default="horizon300")
    cli.add_argument("--run", action="append", type=int, required=True)
    cli.add_argument("--mode", choices=("kernel", "repair", "strict-seed"), required=True)
    cli.add_argument("--library", type=lambda p: Path(p).resolve(strict=True))
    cli.add_argument("--affinity", type=lambda s: int(s, 0), required=True)
    cli.add_argument("--host-lock", type=Path, required=True)
    cli.add_argument("--seconds", type=float, required=True)
    cli.add_argument("--search-fraction", type=float, default=0.7)
    cli.add_argument("--output", type=lambda p: Path(p).resolve(), required=True)
    cli.add_argument("--resume", action="store_true", help="preserve finished action receipts after an interrupted replay")
    args = cli.parse_args()
    if not math.isfinite(args.seconds) or args.seconds < 1 or not 0 < args.search_fraction < 1:
        cli.error("use finite budgets of at least one second and a search fraction in (0,1)")
    if len(args.run) != len(set(args.run)):
        cli.error("duplicate run")
    if args.mode == "kernel" and args.library is None:
        cli.error("kernel ablation requires a DLL for the native arm")
    checked_affinity(args.affinity)
    phase = args.archive.resolve() / args.phase
    rows = {row["run"]: row for row in map(json.loads, (phase / "runs.jsonl").read_bytes().splitlines())}
    sources = [(rows[i], archived_run(phase, rows[i])[0]) for i in args.run]
    arms = {"kernel": _KERNEL, "repair": _REPAIR, "strict-seed": _STRICT_SEED}[args.mode]
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
        os.environ[name] = "1"
    with _exclusive(args.host_lock.resolve(strict=True)):
        args.output.mkdir(parents=True, exist_ok=args.resume)
        results = []
        for block, (row, source) in enumerate(sources):
            # Counterbalance operator order on successive blocks.
            rotation = block % len(arms)
            ordered = (*arms[rotation:], *arms[:rotation])
            for arm in (ordered if block % 2 == 0 else reversed(ordered)):
                folder = args.output / f"{row['run']:06d}" / arm.replace(":", "-")
                recovered = recover_action(args, row, folder, arm) if args.resume and folder.exists() else None
                if recovered is not None:
                    results.append(recovered)
                    continue
                if folder.exists():
                    folder = Path(mkdtemp(prefix="retry-", dir=folder))
                results.append(action(args, row, source, folder, arm, row["seed"]))
                write(args.output / "results.json", results)
        write(args.output / "results.json", results)


if __name__ == "__main__":
    if sys.argv[1:2] == ["worker"]:
        raise SystemExit(worker(sys.argv[2:]))
    main()
