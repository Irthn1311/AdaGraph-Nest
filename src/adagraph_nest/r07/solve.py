"""Run fixed-target or anytime R0.7 engines under one Windows invocation budget."""

import argparse
from contextlib import nullcontext
from dataclasses import asdict
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory, mkdtemp
from time import monotonic, sleep

from .bounds import judge_model_bounds
from .engine_worker import ENGINES
from .framing import read_bounded_file, read_proposal_body, read_proposal_header
from .isolated_verify import IsolatedVerifier
from .phase_profile import PhaseProfile
from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, parse
from .runner import run_invocation
from .supervisor import Budget, Limits, Phase, ProtocolError, Supervisor
from .target_schedule import ScheduledAction, TargetSchedule


def _log(event, **data):
    data.setdefault("at", monotonic())
    print(json.dumps({"event": event, **data}, separators=(",", ":")), file=sys.stderr, flush=True)


def _run_action(args, supervisor, sandbox, problem_path, action, lease, worker_end, search_end,
                source_path, started, phases):
    argv = [
        sys.executable, "-m", "adagraph_nest.r07.engine_worker", str(problem_path),
        "--engine", action.engine, "--target-k", str(action.target_k), "--seed", str(action.seed),
        "--deadline", str(search_end), "--action-id", str(lease.action_id),
        "--native-profile", args.native_profile,
    ]
    if action.engine in args.backends:
        argv.extend(("--backend-path", str(args.backends[action.engine])))
    if source_path is not None:
        argv.extend(("--source-snapshot", str(source_path)))
    if phases.enabled:
        argv.append("--phase-profile")
    if action.engine == "D5":
        argv.extend(("--d5-search", args.d5_search))
    frame_path = sandbox / "proposal.bin"
    remaining = worker_end - monotonic()
    queued = False
    cleanup_confirmed = True
    outcome = "skipped"
    commit_at = None
    if remaining > 0:
        with phases.measure("worker_job"):
            result = run_invocation(
                argv, cwd=sandbox, stdout_path=frame_path, stderr_path=sandbox / "engine.stderr",
                wall_seconds=remaining, job_memory_limit_bytes=args.job_memory_mib << 20,
            )
        cleanup_confirmed = result.cleanup_confirmed
        if not cleanup_confirmed or result.status == "error" or result.returncode not in (0, None):
            outcome = "worker_failure"
        elif result.status == "timed_out":
            outcome = "worker_timeout"
        else:
            outcome = "no_proposal"
        (sandbox / "engine-invocation.json").write_text(
            json.dumps({**asdict(result), "deadline_met": result.deadline_met}, indent=2), encoding="utf-8",
        )
        _log(
            "worker_finished", engine=action.engine, action_id=lease.action_id, b_j=lease.b_j,
            status=result.status, returncode=result.returncode, cleanup_confirmed=cleanup_confirmed,
            wall_seconds=result.elapsed_seconds, cpu_seconds=result.cpu_seconds,
            reported_peak_job_memory_bytes=result.reported_peak_job_memory_bytes,
        )
        if cleanup_confirmed and result.status != "error" and frame_path.is_file() and frame_path.stat().st_size:
            try:
                with phases.measure("frame_read_admit"), frame_path.open("rb") as frame:
                    header = read_proposal_header(frame)
                    if header.action_id != lease.action_id:
                        raise ContractError("proposal action does not match active worker")
                    disposition = supervisor.offer(header, lambda length: read_proposal_body(frame, length))
                _log("proposal", engine=action.engine, action_id=lease.action_id, b_H=supervisor.best.n,
                     disposition=disposition, byte_sha256=header.byte_sha256)
                queued = disposition == "queued"
                if not queued:
                    outcome = disposition
            except (OSError, ContractError) as exc:
                outcome = "malformed_proposal"
                _log("proposal_rejected", action_id=lease.action_id, diagnostic=str(exc))
    if cleanup_confirmed:
        supervisor.reaped(lease.action_id)
    if queued:
        with phases.measure("verification_drain"):
            while supervisor.phase is not Phase.FINALIZE:
                decision = supervisor.poll()
                if decision is not None:
                    _log("verification", elapsed_seconds=decision.at - started, **asdict(decision))
                    outcome = decision.outcome
                    if outcome == "committed":
                        commit_at = decision.at
                    break
                sleep(0.001)
            else:
                outcome = "verification_cutoff"
    return outcome, commit_at


def _policy_model(path):
    if path is None:
        return None
    from .learning import load_model

    return load_model(path)


def _action_menu(args, planned, best_n, upper, allocation, archive):
    from .adaptive import Action

    def source_available(engine, target):
        raw, receipt = archive.select(
            engine, target, enabled=args.sharing != "off", same_engine=args.sharing == "own",
        )
        return raw is not None, receipt.source_n or 0

    available, best_source_n = source_available(planned.engine, planned.target_k)
    first = Action(planned.engine, planned.target_k, planned.prefer_source and available, allocation)
    if args.policy == "E0":
        return (first,), best_source_n
    options = [first]
    for engine in args.engine_list:
        warm, source_n = source_available(engine, planned.target_k)
        best_source_n = max(best_source_n, source_n)
        options.append(Action(engine, planned.target_k, False, allocation))
        if warm:
            options.append(Action(engine, planned.target_k, True, allocation))
    alternate = min(upper, best_n + (2 if planned.target_k == best_n + 1 and best_n else 1))
    if alternate > best_n and alternate != planned.target_k:
        warm, source_n = source_available(planned.engine, alternate)
        best_source_n = max(best_source_n, source_n)
        options.append(Action(planned.engine, alternate, warm, allocation))
    short = round(0.72 * allocation, 6)
    if short >= (2.2 if planned.engine == "D3" else 1.0):
        options.append(Action(planned.engine, planned.target_k, first.prefer_source, short))
    return tuple(dict.fromkeys(options)), best_source_n


def _run_anytime(args, supervisor, budget, problem, problem_path, sandbox, started, invocation_phases):
    # Lazy import keeps the fixed-target invocation independent of the archive.
    from .adaptive import Policy
    from .transfer import CandidateArchive

    with invocation_phases.measure("target_bound"):
        bound = judge_model_bounds(problem)
    local_upper = bound.upper if bound.policy_id == supervisor.best.token.model_id else None
    upper = min(local_upper if local_upper is not None else sys.maxsize,
                args.max_target_k if args.max_target_k is not None else sys.maxsize)
    schedule = TargetSchedule(args.engine_list, start=args.target_k, upper=upper, seed=args.seed)
    archive = CandidateArchive(problem, capacity=4)
    policy = Policy(args.policy, args.seed, _policy_model(args.policy_model))
    static_features = {
        "kit_area_fraction": float(min(1, problem.a_kit_interval[0] / (problem.L * problem.W))),
        "piece_types": len(problem.pieces),
        "kit_pieces": sum(p.quantity for p in problem.pieces),
        "circle_fraction": sum(p.radius is not None for p in problem.pieces) / len(problem.pieces),
        "vertex_count": sum(len(p.vertices or ()) for p in problem.pieces),
        "upper": local_upper,
    }
    outcome = "skipped"
    stop_reason = "dispatch_reserve"
    while supervisor.phase is Phase.DISPATCH_OPEN:
        b_j = supervisor.best.n
        planned = schedule.next_action(b_j)
        if planned is None:
            stop_reason = "configured_target_cap" if upper == args.max_target_k else "local_model_bound"
            break
        now = monotonic()
        lease_end = min(now + args.action_seconds, budget.deadline - budget.verify_seconds
                        - budget.finish_reserve(len(supervisor.best.raw)) - 0.05)
        allocation = lease_end - now
        if allocation < 0.85:
            break
        phases = PhaseProfile(args.phase_profile)
        with phases.measure("policy_select"):
            options, source_n = _action_menu(args, planned, b_j, upper, allocation, archive)
            observed = {
                **static_features, "n": b_j,
                "gap_to_bound": None if local_upper is None else local_upper - b_j,
                "seconds_remaining": budget.deadline - now,
                "elapsed_fraction": min(1.0, (now - started) / args.seconds),
                "available_source_n": source_n,
            }
            decision = policy.choose(options, observed)
        selected = decision.action
        if selected not in options:
            raise ProtocolError("policy selected an action outside the legal menu")
        action = ScheduledAction(selected.engine, selected.target_k, planned.seed, selected.prefer_source)
        lease_end = now + selected.slice_seconds
        lease = supervisor.dispatch(until=lease_end, cpu_tokens=1, memory_bytes=args.job_memory_mib << 20)
        if lease is None:
            break
        trial = sandbox / f"action-{lease.action_id:04d}"
        trial.mkdir()
        with phases.measure("archive_select"):
            source_raw, receipt = archive.select(
                action.engine, action.target_k, enabled=args.sharing != "off" and action.prefer_source,
                same_engine=args.sharing == "own",
            )
        source_path = None
        source_confirmed = False
        if source_raw is not None:
            source_path = trial / "source-snapshot.json"
            with phases.measure("source_stage_write"):
                source_path.write_bytes(source_raw)
        _log("dispatch", action_id=lease.action_id, engine=action.engine, target_k=action.target_k,
             seed=action.seed, b_j=lease.b_j, allocation_seconds=selected.slice_seconds, transfer=asdict(receipt),
             policy_profile=args.policy, policy_features=decision.features, propensity=decision.propensity,
             policy_reason=decision.reason, eligible_action_count=len(options), selected_at=now,
             prior_probability=decision.prior_probability,
             offered_actions=[asdict(option) for option in options] if args.policy != "E0" else None)
        # Reserve a readback interval between job cleanup and lease expiry.
        harvest_reserve = min(0.10, selected.slice_seconds * 0.08)
        worker_end = lease.until - harvest_reserve
        search_end = worker_end - min(0.33, selected.slice_seconds * 0.22)
        outcome, commit_at = _run_action(args, supervisor, trial, problem_path, action, lease, worker_end,
                                         search_end, source_path, started, phases)
        if source_raw is not None:
            try:
                with phases.measure("source_receipt_read"):
                    observation = json.loads(read_bounded_file(trial / "source-receipt.json", 4096))
                if (observation["action_id"] != lease.action_id
                        or observation["source_snapshot_sha256"] != sha256(source_raw).hexdigest()):
                    raise ContractError("worker source receipt does not match dispatch")
                _log("transfer_result", status="passed_to_engine", transfer=asdict(receipt.as_imported()),
                     **observation)
                source_confirmed = True
            except (OSError, ValueError, TypeError, KeyError):
                _log("transfer_result", action_id=lease.action_id, status="unconfirmed")
        if outcome == "committed":
            try:
                with phases.measure("archive_validate_store"):
                    stored = archive.record(
                        supervisor.best.raw, read_bounded_file(trial / "proposal-snapshot.json", MAX_OUTPUT_BYTES),
                        verified_digest=supervisor.best.token.byte_sha256, n=supervisor.best.n, action_id=lease.action_id,
                    )
            except (OSError, ContractError):
                stored = False
            _log("commit", action_id=lease.action_id, engine=action.engine, target_k=action.target_k,
                 b_C=supervisor.best.n, elapsed_seconds=monotonic()-started, source_archived=stored,
                 byte_sha256=supervisor.best.token.byte_sha256)
        gain = supervisor.best.n - lease.b_j
        duration = monotonic() - now
        censored = outcome in (
            "worker_timeout", "verify_timeout", "worker_failure", "verify_error", "verification_cutoff", "skipped",
        )
        observation_seconds = commit_at - now if args.policy == "E4" and commit_at is not None else duration
        policy.observe(decision, gain=gain, seconds=observation_seconds, censored=censored)
        _log("action_outcome", action_id=lease.action_id, engine=action.engine, gain=gain, seconds=duration,
             time_to_gain=None if commit_at is None else commit_at - now, censored=censored, outcome=outcome,
             source_requested=source_raw is not None, source_handoff=source_confirmed)
        phases.write(trial / "parent-action-phases.json")
        if supervisor.has_cleanup_pending:
            stop_reason = "cleanup_pending"
            break
    supervisor.close_dispatch()
    _log("search_stopped", reason=stop_reason, observed_n=supervisor.best.n, local_bound=local_upper)
    return outcome


def _run(args, started, sandbox):
    phases = PhaseProfile(args.phase_profile)
    with phases.measure("input_read_parse"):
        raw = read_bounded_file(args.input, MAX_INPUT_BYTES)
        problem = parse(raw)
    label = args.engine_list[0] if len(args.engine_list) == 1 else "portfolio"
    _log("invocation_start", engine=label, engines=args.engine_list, target_k=args.target_k, seed=args.seed,
         mode="anytime" if args.anytime else "fixed", native_profile=args.native_profile, sharing=args.sharing,
         policy_profile=args.policy, d5_search=args.d5_search,
         problem_digest=problem.problem_digest, source_sha256=problem.source_sha256,
         solver_wall_budget=args.seconds, worker_memory_mib=args.job_memory_mib)
    problem_path = sandbox / "problem.json"
    with phases.measure("problem_stage_write"):
        problem_path.write_bytes(raw)
    span = args.seconds
    memory = args.job_memory_mib << 20
    budget = Budget(
        deadline=started + span, dispatch_until=started + (0.90 if args.anytime else 0.40) * span,
        verify_seconds=min(6.0, span * 0.20) if args.anytime else 0.26 * span,
        reap_seconds=0.025 * span, emit_fixed_seconds=0.02 * span,
        emit_seconds_per_byte=1.0e-8, safety_seconds=0.025 * span,
    )
    with phases.measure("supervisor_bootstrap"):
        supervisor = Supervisor(
            problem, budget=budget, limits=Limits(worker_cpu_tokens=1, worker_memory_bytes=memory),
            verify_candidate=IsolatedVerifier(problem_path, sandbox, memory, profile_phases=args.phase_profile),
        )
    if args.anytime:
        outcome = _run_anytime(args, supervisor, budget, problem, problem_path, sandbox, started, phases)
    else:
        lease = supervisor.dispatch(until=started + span * 0.62, cpu_tokens=1, memory_bytes=memory)
        supervisor.close_dispatch()
        action = ScheduledAction(label, args.target_k, args.seed, args.source_snapshot is not None)
        outcome = "skipped"
        if lease is not None:
            source = args.source_snapshot.resolve() if args.source_snapshot is not None else None
            outcome, _ = _run_action(args, supervisor, sandbox, problem_path, action, lease,
                                     started + span * 0.58, started + span * 0.51, source, started, phases)
        else:
            _log("worker_skipped", reason="dispatch_reserve")
    cleanup_until = supervisor.begin_finalize()
    if supervisor.has_cleanup_pending:
        sleep(max(0.0, cleanup_until - monotonic()))
    with phases.measure("emit_flush"):
        final = supervisor.emit(sys.stdout.buffer)
    phases.write(sandbox / "parent-phases.json")
    _log("final", engine=label, n=supervisor.best.n, byte_sha256=supervisor.best.token.byte_sha256,
         model_id=supervisor.best.token.model_id, engine_outcome=outcome,
         elapsed_seconds=monotonic() - started, **asdict(final))
    return 2 if final.cleanup_overrun or final.deadline_missed else 0


def _arguments():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    engines = cli.add_mutually_exclusive_group(required=True)
    engines.add_argument("--engine", choices=ENGINES)
    engines.add_argument("--engines", help="Comma-separated distinct engines in dispatch order")
    cli.add_argument("--anytime", action="store_true")
    cli.add_argument("--target-k", type=int, help="Fixed target, or first target for anytime")
    cli.add_argument("--max-target-k", type=int, help="Optional experimental cap for anytime")
    cli.add_argument("--seconds", type=float, default=15)
    cli.add_argument("--action-seconds", type=float, default=4)
    cli.add_argument("--seed", type=int, default=0)
    cli.add_argument("--sharing", choices=("off", "own", "on"), default="on")
    cli.add_argument("--phase-profile", action="store_true")
    cli.add_argument("--policy", choices=("E0", "E1", "E2", "E3", "E4"), default="E0")
    cli.add_argument("--policy-model", type=Path)
    cli.add_argument("--d5-search", choices=("ordered", "quorum"), default="ordered")
    cli.add_argument("--job-memory-mib", type=int, default=512)
    cli.add_argument("--backend-path", type=Path, help="Backend executable for one selected native engine")
    cli.add_argument("--d2-path", type=Path)
    cli.add_argument("--d3-path", type=Path)
    cli.add_argument("--native-profile", choices=("strict", "slack"), default="strict")
    cli.add_argument("--work-dir", type=Path, help="Existing directory for a retained run sandbox")
    cli.add_argument("--source-snapshot", type=Path, help="Source for a fixed-target action")
    args = cli.parse_args()
    args.engine_list = (args.engine,) if args.engine else tuple(args.engines.split(","))
    if any(engine not in ENGINES for engine in args.engine_list) or len(set(args.engine_list)) != len(args.engine_list):
        cli.error("select distinct engine names from D0 through D6")
    if args.target_k is None:
        if not args.anytime:
            cli.error("fixed-target mode requires --target-k")
        args.target_k = 1
    if args.target_k < 1 or not math.isfinite(args.seconds) or args.seconds <= 0 or args.job_memory_mib <= 0:
        cli.error("target, wall budget and job memory limit must be positive")
    if (not math.isfinite(args.action_seconds) or args.action_seconds < 0.85
            or (args.max_target_k is not None and (not args.anytime or args.max_target_k < args.target_k))):
        cli.error("invalid anytime action budget or target cap")
    if args.anytime and args.source_snapshot is not None:
        cli.error("anytime sources are selected from commits of the current invocation")
    if not args.anytime and args.policy != "E0":
        cli.error("adaptive profiles require anytime mode")
    if (args.policy in ("E3", "E4")) != (args.policy_model is not None):
        cli.error("E3/E4 require a frozen --policy-model")
    if not args.anytime and len(args.engine_list) != 1:
        cli.error("fixed-target mode uses one engine")
    args.backends = {}
    for name, path in (("D2", args.d2_path), ("D3", args.d3_path)):
        if name in args.engine_list:
            if path is None and len(args.engine_list) == 1:
                path = args.backend_path
            if path is None or not path.is_file():
                cli.error(f"{name} requires its backend executable path")
            args.backends[name] = path.resolve()
    return args


def main() -> int:
    started = monotonic()
    args = _arguments()
    try:
        context = (
            TemporaryDirectory(prefix="agn-", dir=Path.cwd())
            if args.work_dir is None else nullcontext(mkdtemp(prefix="agn-", dir=args.work_dir))
        )
        with context as path:
            sandbox = Path(path).resolve()
            if args.work_dir is not None:
                _log("sandbox", path=str(sandbox))
            return _run(args, started, sandbox)
    except (OSError, ProtocolError, ValueError, NotImplementedError) as exc:
        _log("invocation_failed", diagnostic=str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
