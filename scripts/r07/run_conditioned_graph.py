"""Compare D4/D5 graph profiles on a frozen pool, one Windows job per arm.

Use --source for a saved proposal snapshot and --pool for a JSON pose array
or an object with a poses array. Without --pool the reference generator runs
once. --prime runs an unverified warm-up in each arm. By default that uses
the measured domain. --prior-* replaces fields to test a revised domain.
Use --d5-search ordered quorum to compare both D5 strategies on that pool.
"""

import argparse
from dataclasses import asdict
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import subprocess
import sys
from time import monotonic, perf_counter_ns

from adagraph_nest.r07.finite import D5_SEARCH_STRATEGIES, _Deadline, build_repair_graph, solve_d5_fixed_pool
from adagraph_nest.r07.graph_profiles import GRAPH_MODES, GraphMetrics, GraphWorkspace
from adagraph_nest.r07.isolated_verify import _read_token
from adagraph_nest.r07.problem import MAX_OUTPUT_BYTES, ContractError, Pose, parse, serialize
from adagraph_nest.r07.repair import _generated_pool, solve_d4_fixed_pool
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.search_geometry import SearchGeometry
from adagraph_nest.r07.state import GeometryPolicy

ENGINES = {"D4": solve_d4_fixed_pool, "D5": solve_d5_fixed_pool}
PROFILES = ("reference", *GRAPH_MODES)


def _write(path, value):
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(value, indent=2, default=str, allow_nan=False) + "\n", encoding="utf-8")
    pending.replace(path)


def _read_poses(path, problem):
    raw = path.read_bytes()
    value = json.loads(raw)
    if isinstance(value, dict):
        if value.get("problem_digest", problem.problem_digest) != problem.problem_digest:
            raise ContractError(f"pose input problem digest mismatch in {path}")
        revision, records = value.get("revision", 0), value["poses"]
    else:
        revision, records = 0, value
    if not isinstance(records, list):
        raise ContractError(f"expected a pose array in {path}")
    return tuple(Pose(**p) for p in records), revision, {"path": str(path.resolve()), "sha256": sha256(raw).hexdigest()}


def _domain(problem, policy, args, deadline):
    receipts = {}
    fields = {"target_k": args.target_k}
    revision = 0
    for name, path in (("fixed", args.fixed), ("old", args.source), ("pool", args.pool)):
        if path is None:
            fields[name] = ()
            continue
        fields[name], supplied_revision, receipts[name] = _read_poses(path, problem)
        if name == "old":
            revision = supplied_revision
    fields["revision"] = revision if args.revision is None else args.revision
    if args.pool is None:
        fields["pool"] = _generated_pool(
            problem, policy, SearchGeometry(problem, policy), fields["fixed"] + fields["old"],
            args.target_k, deadline, args.seed,
        )
    prime = None
    if args.prime:
        prime = dict(fields)
        for name, path in (("fixed", args.prior_fixed), ("old", args.prior_source), ("pool", args.prior_pool)):
            if path is not None:
                prime[name], prior_revision, receipts["prior_" + name] = _read_poses(path, problem)
                if name == "old":
                    prime["revision"] = prior_revision
        if args.prior_revision is not None:
            prime["revision"] = args.prior_revision
        if args.prior_target_k is not None:
            prime["target_k"] = args.prior_target_k
    if not monotonic() < deadline:
        raise _Deadline
    return fields, prime, receipts


def _verify(directory, problem_path, problem, poses, target_k, seconds):
    started = perf_counter_ns()
    try:
        raw = serialize(problem, poses)
    except ContractError:
        return {"verdict": "UNKNOWN", "reason": "serialization_failed", "token": None,
                "serialize_wall_ns": perf_counter_ns() - started, "wall_ns": None}
    candidate = directory / "candidate.json"
    candidate.write_bytes(raw)
    byte_sha256 = sha256(raw).hexdigest()
    serialization_ns = perf_counter_ns() - started
    started = perf_counter_ns()
    verdict, token, reason = "UNKNOWN", None, "verifier_process_failure"
    try:
        process = subprocess.run(
            [sys.executable, "-m", "adagraph_nest.r07.isolated_verify", str(problem_path),
             str(candidate), "--limit", str(MAX_OUTPUT_BYTES)],
            capture_output=True, timeout=seconds, check=False,
        )
        (directory / "verifier.stderr").write_bytes(process.stderr)
        if process.returncode == 0:
            token_path = directory / "verifier-token.json"
            token_path.write_bytes(process.stdout)
            verified = _read_token(token_path)
            token = asdict(verified)
            if verified.byte_sha256 != byte_sha256 or verified.problem_digest != problem.problem_digest:
                reason = "verifier_identity_mismatch"
            elif verified.verdict == "VALID" and verified.n != target_k:
                verdict, reason = "INVALID", "verifier_target_mismatch"
            else:
                verdict, reason = verified.verdict, verified.diagnostic
    except subprocess.TimeoutExpired:
        reason = "verifier_deadline"
    except (OSError, ContractError):
        reason = "verifier_receipt_unavailable"
    return {
        "verdict": verdict, "reason": reason, "token": token, "candidate_sha256": byte_sha256,
        "serialize_wall_ns": serialization_ns, "wall_ns": perf_counter_ns() - started,
    }


def _metrics(profile):
    return {**asdict(profile), "non_pair_ns": profile.non_pair_ns}


def _measure(problem, policy, domain, workspace, engine, config, search_strategy):
    started = perf_counter_ns()
    fixed, old, pool = (tuple(Pose(**p) for p in domain[name]) for name in ("fixed", "old", "pool"))
    decode_ns = perf_counter_ns() - started
    graph_metrics = GraphMetrics()
    search_metrics = GraphMetrics()
    graph = build_repair_graph(
        problem, policy, target_k=domain["target_k"], revision=domain["revision"],
        fixed=fixed, old=old, candidates=pool,
        workspace=workspace, metrics=graph_metrics, deadline=monotonic() + config["graph_seconds"],
    )
    report = {"domain_decode_wall_ns": decode_ns, "graph": _metrics(graph_metrics), "graph_digest": None, "search": None,
              "status": "UNKNOWN", "reason": "graph_deadline"}
    if graph is None:
        return report, ()
    kwargs = {"search_strategy": search_strategy} if engine == "D5" else {}
    result = ENGINES[engine](
        graph, max_removed=config["max_removed"], deadline=monotonic() + config["search_seconds"],
        metrics=search_metrics, **kwargs,
    )
    report.update(
        graph_digest=graph.digest, reference=graph.reference, graph_nodes=len(graph.candidates),
        scope=asdict(result.scope), scope_digest=result.scope.digest, search=_metrics(search_metrics),
        status=result.status, reason=result.reason,
        removed_old=result.removed_old if result.status == "SAT" else None,
    )
    return report, result.poses


def _worker(condition_path, engine, profile, search_strategy=None):
    condition = json.loads(condition_path.read_bytes())
    problem_path = condition_path.with_name("problem.json")
    problem = parse(problem_path.read_bytes())
    policy = GeometryPolicy("sheet", (0, 0, problem.L, problem.W))
    config = condition["config"]
    workspace = None if profile == "reference" else GraphWorkspace(profile, max_entries=config["max_entries"])
    if engine == "D5" and search_strategy is None:
        search_strategy = "ordered"
    priming = None
    if condition["prime"] is not None:
        priming, _ = _measure(problem, policy, condition["prime"], workspace, engine, config, search_strategy)
    measured, poses = _measure(problem, policy, condition["domain"], workspace, engine, config, search_strategy)
    measured.update(engine=engine, profile=profile, search_strategy=search_strategy, prime=priming, verifier=None)
    measured["outcome"] = measured["status"]
    if measured["status"] == "SAT":
        measured["verifier"] = _verify(
            Path.cwd(), problem_path, problem, poses, condition["domain"]["target_k"], config["verify_seconds"],
        )
        verdict = measured["verifier"]["verdict"]
        measured["outcome"] = "VERIFIED_SAT" if verdict == "VALID" else (
            "VERIFIER_REJECTED" if verdict == "INVALID" else "UNKNOWN"
        )
    print(json.dumps(measured, default=str, allow_nan=False))
    return 0


def _run_arm(condition_path, engine, profile, search_strategy, args):
    directory = f"{engine}-{profile}"
    if search_strategy not in (None, "ordered"):
        directory += f"-{search_strategy}"
    trial = condition_path.parent / directory
    trial.mkdir()
    stdout = trial / "measurement.json"
    cutoff = (args.graph_seconds + args.search_seconds) * (2 if args.prime else 1)
    argv = [sys.executable, str(Path(__file__).resolve()), "--worker", str(condition_path), engine, profile]
    if search_strategy is not None:
        argv.append(search_strategy)
    invocation = run_invocation(
        argv,
        cwd=trial, stdout_path=stdout, stderr_path=trial / "worker.stderr",
        wall_seconds=cutoff + args.verify_seconds + args.arm_overhead_seconds,
        job_memory_limit_bytes=args.memory_mib * 1024 * 1024, job_affinity_mask=args.affinity_mask,
    )
    row = {"engine": engine, "profile": profile, "search_strategy": search_strategy,
           "status": "UNKNOWN", "outcome": "UNKNOWN",
           "reason": "arm_deadline" if invocation.status == "timed_out" or not invocation.deadline_met
           else "arm_process_failure"}
    if invocation.status == "exited" and invocation.returncode == 0 and invocation.deadline_met and not invocation.errors:
        try:
            row = json.loads(stdout.read_bytes())
        except (OSError, ValueError):
            row["reason"] = "arm_measurement_unavailable"
    return {**row, "invocation": {**asdict(invocation), "deadline_met": invocation.deadline_met}}


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if len(argv) in (4, 5) and argv[0] == "--worker":
        return _worker(Path(argv[1]), *argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True, help="new directory for frozen inputs and arm receipts")
    for flag in ("source", "fixed", "pool", "prior-source", "prior-fixed", "prior-pool"):
        parser.add_argument("--" + flag, type=Path)
    parser.add_argument("--prime", action="store_true")
    parser.add_argument("--revision", type=int)
    parser.add_argument("--prior-revision", type=int)
    parser.add_argument("--target-k", type=int, required=True)
    parser.add_argument("--prior-target-k", type=int)
    parser.add_argument("--max-removed", type=int, default=2)
    parser.add_argument("--max-entries", type=int, default=8192)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--engines", choices=ENGINES, nargs="+", default=list(ENGINES))
    parser.add_argument("--profiles", choices=PROFILES, nargs="+", default=PROFILES)
    parser.add_argument("--d5-search", choices=D5_SEARCH_STRATEGIES, nargs="+", default=["ordered"])
    parser.add_argument("--pool-seconds", type=float, default=30)
    parser.add_argument("--graph-seconds", type=float, default=15)
    parser.add_argument("--search-seconds", type=float, default=5)
    parser.add_argument("--verify-seconds", type=float, default=5)
    parser.add_argument("--arm-overhead-seconds", type=float, default=3)
    parser.add_argument("--memory-mib", type=int, default=768)
    parser.add_argument("--affinity-mask", type=lambda value: int(value, 0), default=1)
    args = parser.parse_args(argv)
    if any(not math.isfinite(v) or v <= 0 for v in (
        args.pool_seconds, args.graph_seconds, args.search_seconds, args.verify_seconds, args.arm_overhead_seconds,
    )):
        parser.error("budgets must be finite and positive")
    if any(v < 0 for v in (
        args.target_k, args.max_removed, args.revision or 0, args.prior_revision or 0, args.prior_target_k or 0,
    )) or min(args.max_entries, args.memory_mib, args.affinity_mask) < 1:
        parser.error("invalid scope or resource limit")
    if any(len(set(values)) != len(values) for values in (args.engines, args.profiles, args.d5_search)):
        parser.error("engine, profile and D5 search names must be unique")
    if any(v is not None for v in (
        args.prior_source, args.prior_fixed, args.prior_pool, args.prior_revision, args.prior_target_k,
    )):
        args.prime = True
    output = args.output_dir.resolve()
    problem_raw = args.problem.read_bytes()
    problem = parse(problem_raw)
    policy = GeometryPolicy("sheet", (0, 0, problem.L, problem.W))
    output.mkdir(parents=True, exist_ok=False)
    (output / "problem.json").write_bytes(problem_raw)
    config = {k: v for k, v in vars(args).items() if not isinstance(v, Path)}
    report = {"format": "agn.r07.conditioned-graph.v1", "config": config,
              "problem_sha256": problem.source_sha256, "problem_digest": problem.problem_digest,
              "geometry_policy_digest": policy.digest, "python_version": sys.version,
              "complete": False, "arms": []}
    arm_order = [
        (engine, profile, search_strategy)
        for engine, profile in product(args.engines, args.profiles)
        for search_strategy in (args.d5_search if engine == "D5" else (None,))
    ]
    started = perf_counter_ns()
    try:
        domain, prime, receipts = _domain(problem, policy, args, monotonic() + args.pool_seconds)
    except _Deadline:
        report["pool_prepare_wall_ns"] = perf_counter_ns() - started
        report["arms"] = [
            {"engine": engine, "profile": profile, "search_strategy": search_strategy,
             "status": "UNKNOWN", "outcome": "UNKNOWN", "reason": "pool_prepare_deadline"}
            for engine, profile, search_strategy in arm_order
        ]
        report["complete"] = True
        _write(output / "summary.json", report)
        return 0
    report["pool_prepare_wall_ns"] = perf_counter_ns() - started
    condition = output / "condition.json"
    for fields in (domain, prime):
        if fields is not None:
            for name in ("fixed", "old", "pool"):
                fields[name] = [asdict(p) for p in fields[name]]
    _write(condition, {"domain": domain, "prime": prime, "config": config})
    _write(output / "pool.json", {"problem_digest": problem.problem_digest, "poses": domain["pool"]})
    report.update(condition_sha256=sha256(condition.read_bytes()).hexdigest(),
                  pool_size=len(domain["pool"]), input_receipts=receipts)
    _write(output / "summary.json", report)
    for engine, profile, search_strategy in arm_order:
        report["arms"].append(_run_arm(condition, engine, profile, search_strategy, args))
        report["complete"] = len(report["arms"]) == len(arm_order)
        _write(output / "summary.json", report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
