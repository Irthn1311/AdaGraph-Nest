"""Read archived A2 development receipts and replay geometry repair on one E-core."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import monotonic

from adagraph_nest.r07.isolated_verify import IsolatedVerifier
from adagraph_nest.r07.problem import MAX_OUTPUT_BYTES, ContractError, parse, serialize
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.search_geometry import SearchGeometry
from adagraph_nest.r07.state import GeometryPolicy
from adagraph_nest.r07.v063_geometry import audit_layout, nudge_walls
from adagraph_nest.r07.v063_repair import _issue_counts, run_repair
from adagraph_nest.r07.v063_state import read_verified_wire, reconstruct_seed

from v062_kernel_build import checked_affinity
from v062_repair_audit import archived_run, read

_SCRIPT = Path(__file__).resolve()


def _json(path, payload):
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _worker(args):
    problem = parse(args.input.read_bytes())
    raw = args.source.read_bytes()
    if sha256(raw).hexdigest() != args.source_sha256:
        raise ValueError("worker source bytes differ from the authenticated archive")
    report = {}
    if args.engine == "audit":
        started = monotonic()
        geometry = SearchGeometry(problem, GeometryPolicy("sheet", (0, 0, problem.L, problem.W)))
        state = reconstruct_seed(problem, read_verified_wire(problem, raw), geometry, deadline=args.deadline)
        fit_at = monotonic()
        layout = audit_layout(problem, geometry, state.poses, deadline=args.deadline, seed=state)
        initial_at = monotonic()
        nudged = nudge_walls(problem, geometry, state, state.poses, deadline=args.deadline)
        after = audit_layout(problem, geometry, nudged, deadline=args.deadline, seed=state)
        report.update(
            source_n=state.wire.n, source_poses=len(state.poses),
            source_issues=_issue_counts(layout.issues), wall_nudge_issues=_issue_counts(after.issues),
            source_pair_checks=layout.pair_checks, wall_nudge_pair_checks=after.pair_checks,
            wire_to_fit_l1_upper_mm=float(max((f.wire_to_fit_upper_mm for f in state.fits), default=0)),
            fit_to_pose_upper_mm=float(max((f.fit_to_pose_upper_mm for f in state.fits), default=0)),
            fit_seconds=fit_at - started, source_audit_seconds=initial_at - fit_at,
            nudge_and_audit_seconds=monotonic() - initial_at, status="roundtrip",
        )
        poses = after.poses if after.strict_clean else state.poses
        report["roundtrip_state"] = "wall_nudged" if after.strict_clean else "fitted"
    else:
        poses = run_repair(problem, raw=raw, target_k=args.target, deadline=args.deadline, seed=args.seed,
                           engine=args.engine, operator=args.operator, diagnostic=report)
    if poses:
        candidate = serialize(problem, poses)
        if len(candidate) <= MAX_OUTPUT_BYTES and monotonic() < args.deadline:
            Path("proposal.json").write_bytes(candidate)
            report.update(candidate_sha256=sha256(candidate).hexdigest(), staged_at=monotonic())
        else:
            report.update(status="proposal_unstaged", reason="size_or_search_cutoff")
    _json(Path("geometry.json"), report)


def _action(source, row, history, out, affinity, operator, engine, seconds, fraction):
    out.mkdir()
    selected = monotonic()
    deadline = selected + seconds
    search_deadline = selected + seconds * fraction
    memory = history["memory_limit_bytes"]
    target = row["verified_n"] + (engine != "audit")
    invocation = run_invocation(
        [sys.executable, str(_SCRIPT), "worker", str(source / "input.json"), str(source / "stdout.bin"),
         row["output_sha256"], str(target), str(history["seed"]), str(search_deadline), engine, operator],
        cwd=out, stdout_path=out / "worker.stdout", stderr_path=out / "worker.stderr",
        wall_seconds=min(search_deadline + 0.5, deadline) - monotonic(),
        job_memory_limit_bytes=memory, job_affinity_mask=affinity,
    )
    _json(out / "worker.json", {**asdict(invocation), "deadline_met": invocation.deadline_met})
    report = read(out / "geometry.json") if (out / "geometry.json").is_file() else {}
    result = {
        "source_run": row["run"], "input": Path(row["source_input_path"]).name,
        "source_sha256": row["output_sha256"], "problem_digest": row["problem_digest"],
        "target_k": target, "incumbent_n": row["verified_n"], "seed": history["seed"],
        "outer_seconds": seconds, "search_fraction": fraction, "affinity": hex(affinity),
        "historical_search_reason": (history["search"]["repair"].get("reason")),
        "historical_affinity": hex(history["job_affinity_mask"]),
        "engine": engine, "operator": operator, "geometry": report, "verified_n": None,
    }
    if (invocation.returncode != 0 or not invocation.deadline_met or invocation.errors
            or invocation.finished_at > deadline):
        result["outcome"] = "worker_incomplete"
    elif report.get("staged_at", float("inf")) >= search_deadline:
        result["outcome"] = ("proposal_late" if report.get("candidate_sha256") else
                             report.get("status", "worker_receipt_missing"))
    else:
        raw = (out / "proposal.json").read_bytes()
        digest = sha256(raw).hexdigest()
        if digest != report["candidate_sha256"]:
            raise ValueError("worker proposal bytes differ from receipt")
        try:
            problem = parse((source / "input.json").read_bytes())
            if problem.problem_digest != row["problem_digest"]:
                raise ValueError("source problem changed during replay")
            token = IsolatedVerifier(source / "input.json", out, memory, affinity_mask=affinity)(
                problem, raw, MAX_OUTPUT_BYTES, deadline,
            )
        except TimeoutError:
            result["outcome"] = "verification_deadline"
        except ContractError as exc:
            result.update(outcome="verification_error", verification_diagnostic=str(exc))
        else:
            if token.byte_sha256 != digest:
                raise ValueError("independent verifier did not bind exact candidate bytes")
            result.update(proposal_sha256=digest, verification_verdict=token.verdict,
                          verification_diagnostic=token.diagnostic)
            if token.verdict == "VALID" and token.n == target and monotonic() < deadline:
                result.update(outcome="roundtrip_valid" if engine == "audit" else "next_kit_valid",
                              verified_n=token.n)
            elif monotonic() >= deadline:
                result["outcome"] = "verification_deadline"
            else:
                result["outcome"] = "proposal_rejected"
    result["elapsed_seconds"] = monotonic() - selected
    _json(out / "result.json", result)
    return result


def _replays(args):
    archive = args.archive.resolve(strict=True)
    output = args.output.resolve()
    if output.is_relative_to(archive) or any(output.is_relative_to(p.resolve().parent) for p in args.history):
        raise ValueError("use a fresh output directory outside the archived artifacts")
    affinity = checked_affinity(args.affinity)
    ledger = {row["run"]: row for row in map(json.loads, (archive / "runs.jsonl").read_bytes().splitlines())}
    tasks, sources = {}, {}
    for history_path in args.history:
        for prior in read(history_path):
            engine, operator = prior["arm"].split(":")
            run = prior["source_run"]
            if operator != "frontier" or engine not in ("D4", "D5") or (args.run and run not in args.run):
                continue
            row = ledger[run]
            if run not in sources:
                sources[run] = archived_run(archive, row)[0]
            if (prior["seed"], prior["snapshot_sha256"], prior["problem_digest"],
                prior["incumbent_n"], prior["target_k"]) != (
                row["seed"], row["output_sha256"], row["problem_digest"],
                row["verified_n"], row["verified_n"] + 1,
            ):
                raise ValueError("historical action does not match its verified snapshot")
            if prior["search"]["repair"].get("reason") != "reference_not_clean":
                continue
            key = run, prior["outer_seconds"], engine
            if key in tasks:
                raise ValueError("duplicate historical comparator")
            tasks[key] = prior
    if not tasks or (args.run and set(args.run) != {key[0] for key in tasks}):
        raise ValueError("selected historical mismatch rows are missing")
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    for (run, seconds, engine), prior in sorted(tasks.items()):
        for operator in args.operator or ("frontier", "blocker"):
            folder = output / f"{run:06d}-{seconds:g}-{engine}-{operator}"
            rows.append(_action(sources[run], ledger[run], prior, folder, affinity, operator, engine,
                                seconds, prior["search_fraction"]))
            _json(output / "results.json", rows)
            row = rows[-1]
            print(folder.name, row["outcome"], row["geometry"].get("reason", ""), flush=True)
    if args.audit:
        for run in sorted(sources):
            prior = next(tasks[key] for key in tasks if key[0] == run)
            folder = output / f"{run:06d}-wire-roundtrip"
            rows.append(_action(sources[run], ledger[run], prior, folder, affinity, "frontier", "audit", 30, .7))
            _json(output / "results.json", rows)
            print(folder.name, rows[-1]["outcome"], flush=True)
    for run, source in sources.items():
        if sha256((source / "stdout.bin").read_bytes()).hexdigest() != ledger[run]["output_sha256"]:
            raise ValueError("archived source changed during replay")


def main():
    if sys.argv[1:2] == ["worker"]:
        parser = argparse.ArgumentParser()
        parser.add_argument("input", type=Path)
        parser.add_argument("source", type=Path)
        parser.add_argument("source_sha256")
        parser.add_argument("target", type=int)
        parser.add_argument("seed", type=int)
        parser.add_argument("deadline", type=float)
        parser.add_argument("engine")
        parser.add_argument("operator")
        _worker(parser.parse_args(sys.argv[2:]))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True, help="Archived phase named in the historical repair receipts")
    parser.add_argument("--history", type=Path, action="append", required=True, help="A2 repair results.json")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--affinity", type=lambda mask: int(mask, 0), choices=(0x1000, 0x2000), required=True)
    parser.add_argument("--operator", choices=("blocker", "frontier"), action="append")
    parser.add_argument("--run", type=int, action="append")
    parser.add_argument("--audit", action="store_true", help="Independently verify same-quota round-trip diagnostics")
    _replays(parser.parse_args())


if __name__ == "__main__":
    main()
