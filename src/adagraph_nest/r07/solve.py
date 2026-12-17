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
from .runtime_budget import VerificationTail, invocation_budget
from .supervisor import Limits, Phase, ProtocolError, Supervisor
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
        if args.d5_graph != "reference":
            argv.extend(("--d5-graph", args.d5_graph))
    variant = action.variant or args.d6_variant
    if action.engine == "D6" and variant != "base":
        argv.extend(("--d6-variant", variant))
    if args.bottleneck_profile and source_path is not None:
        argv.append("--bottleneck-profile")
    if action.engine == "D2" and args.d2_verifier_fallback:
        argv.append("--d2-verifier-fallback")
    if action.engine == "D3" and args.d3_retained_crop:
        argv.append("--d3-retained-crop")
    frame_path = sandbox / "proposal.bin"
    remaining = worker_end - monotonic()
    queued = False
    cleanup_confirmed = True
    outcome = "skipped"
    commit_at = None
    verify_elapsed = None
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
        verify_started = monotonic()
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
        verify_elapsed = monotonic() - verify_started
    return outcome, commit_at, verify_elapsed


def _policy_model(path):
    if path is None:
        return None
    from .learning import load_model

    return load_model(path)


def _action_menu(args, planned, best_n, upper, allocation, archive, completed_guides):
    from .adaptive import Action

    def source_available(engine, target):
        raw, receipt = archive.select(
            engine, target, enabled=args.sharing != "off", same_engine=args.sharing == "own",
            ranking=args.source_ranking,
        )
        mode = None
        if args.exploration_rate > 0 or args.policy_model is not None or args.action_menu != "legacy":
            mode = "cold" if raw is None else ("same_engine" if receipt.source_engine == engine else "cross_engine")
        return raw is not None, receipt.source_n or 0, mode

    def option(engine, target, warm, seconds, mode, variant=None):
        if mode is not None and not warm:
            mode = "cold"
        if variant is None and args.action_menu == "v05" and engine == "D6":
            variant = args.d6_variant
        return Action(engine, target, warm, seconds, source_mode=mode, variant=variant)

    available, best_source_n, mode = source_available(planned.engine, planned.target_k)
    first = option(planned.engine, planned.target_k, planned.prefer_source and available, allocation, mode)
    if args.action_menu == "d6-pair":
        # Target, source, and budget are shared by both variants, so matched
        # policy comparisons isolate the choice of search variant.
        return tuple(option("D6", first.target_k, first.prefer_source, allocation, mode, variant)
                     for variant in ("ils", "guided")), best_source_n, {}
    if args.policy == "E0" and args.exploration_rate == 0.0:
        if args.action_menu == "legacy":
            return (first,), best_source_n, {}
    options = [first]
    for engine in args.engine_list:
        warm, source_n, mode = source_available(engine, planned.target_k)
        best_source_n = max(best_source_n, source_n)
        options.append(option(engine, planned.target_k, False, allocation, mode))
        if warm:
            options.append(option(engine, planned.target_k, True, allocation, mode))
        short = round(0.65 * allocation, 6)
        if args.exploration_rate > 0 and short >= (2.2 if engine == "D3" else 1.0):
            options.append(option(engine, planned.target_k, False, short, mode))
            if warm:
                options.append(option(engine, planned.target_k, True, short, mode))
    alternate = min(upper, best_n + (2 if planned.target_k == best_n + 1 and best_n else 1))
    if alternate > best_n and alternate != planned.target_k:
        warm, source_n, mode = source_available(planned.engine, alternate)
        best_source_n = max(best_source_n, source_n)
        options.append(option(planned.engine, alternate, warm, allocation, mode))
    short = round(0.72 * allocation, 6)
    if short >= (2.2 if planned.engine == "D3" else 1.0):
        options.append(option(planned.engine, planned.target_k, first.prefer_source, short, first.source_mode))
    if args.action_menu == "v05" and "D6" in args.engine_list:
        short = round(0.72 * allocation, 6)
        for target in dict.fromkeys((planned.target_k, alternate)):
            if target <= best_n:
                continue
            warm, source_n, mode = source_available("D6", target)
            best_source_n = max(best_source_n, source_n)
            for variant in ("ils", "opportunity", "guided", "restart", "combined"):
                options.append(option("D6", target, False, allocation, mode, variant))
                if warm:
                    options.append(option("D6", target, True, allocation, mode, variant))
                if short >= 1.0:
                    options.append(option("D6", target, warm, short, mode, variant))
    menu = tuple(dict.fromkeys(options))
    guides = {}
    if completed_guides:
        for action in menu:
            if action.variant not in {"guided", "combined"} or not action.prefer_source:
                continue
            raw, receipt = archive.select(action.engine, action.target_k, enabled=True,
                                          same_engine=args.sharing == "own", ranking=args.source_ranking)
            if raw is None:
                continue
            summary = completed_guides.get((action.target_k, sha256(raw).hexdigest()))
            if summary is not None:
                guides[action] = summary
    return menu, best_source_n, guides

def _run_anytime(args, supervisor, budget, problem, problem_path, sandbox, started, invocation_phases):
    # Lazy import keeps the fixed-target invocation independent of the archive.
    from .adaptive import Policy
    from .transfer import CandidateArchive

    with invocation_phases.measure("target_bound"):
        if args.bound_profile == "certified":
            from .v05_bounds import certified_bounds
            bound = certified_bounds(problem)
            _log("certified_bound", upper=bound.upper, model_id=bound.policy_id,
                 methods=[{"method": c.method, "upper": c.upper} for c in bound.certificates])
        else:
            bound = judge_model_bounds(problem)
    local_upper = bound.upper if bound.policy_id == supervisor.best.token.model_id else None
    upper = min(local_upper if local_upper is not None else sys.maxsize,
                args.max_target_k if args.max_target_k is not None else sys.maxsize)
    schedule = TargetSchedule(args.engine_list, start=args.target_k, upper=upper, seed=args.seed)
    archive = CandidateArchive(problem, capacity=4)
    policy = Policy(args.policy, args.seed, _policy_model(args.policy_model),
                    exploration_rate=args.exploration_rate, context_actions=args.action_menu != "legacy",
                    decision_objective=args.decision_objective)
    stagnant_actions = 0
    completed_guides = {}
    static_features = {
        "kit_area_fraction": float(min(1, problem.a_kit_interval[0] / (problem.L * problem.W))),
        "piece_types": len(problem.pieces),
        "kit_pieces": sum(p.quantity for p in problem.pieces),
        "circle_fraction": sum(p.radius is not None for p in problem.pieces) / len(problem.pieces),
        "vertex_count": sum(len(p.vertices or ()) for p in problem.pieces),
        "upper": local_upper,
    }
    tail = VerificationTail(budget.verify_seconds) if args.runtime_profile == "measured" else None
    outcome = "skipped"
    stop_reason = "dispatch_reserve"
    while supervisor.phase is Phase.DISPATCH_OPEN:
        b_j = supervisor.best.n
        planned = schedule.next_action(b_j)
        if planned is None:
            stop_reason = "configured_target_cap" if upper == args.max_target_k else "local_model_bound"
            break
        now = monotonic()
        verify_seconds = budget.verify_seconds if tail is None else tail.reserve(max(planned.target_k, min(upper, b_j + (1 if args.policy == "E0" else 2))))
        if tail is not None:
            supervisor.set_verification_reserve(verify_seconds)
        action_seconds = args.action_seconds
        if args.slice_profile == "adaptive" and b_j == 0:
            action_seconds = min(action_seconds, max(2.75, action_seconds * 0.65))
        lease_end = min(now + action_seconds, budget.deadline - verify_seconds
                        - budget.finish_reserve(len(supervisor.best.raw)) - 0.05)
        allocation = lease_end - now
        if allocation < 0.85:
            break
        phases = PhaseProfile(args.phase_profile)
        with phases.measure("policy_select"):
            menu_started = monotonic()
            options, source_n, guides = _action_menu(args, planned, b_j, upper, allocation, archive, completed_guides)
            observed = {
                **static_features, "n": b_j,
                "gap_to_bound": None if local_upper is None else local_upper - b_j,
                "seconds_remaining": budget.deadline - now,
                "elapsed_fraction": min(1.0, (now - started) / args.seconds),
                "available_source_n": source_n, "stagnation_actions": stagnant_actions, "guided_actions": guides,
            }
            inference_started = monotonic()
            decision = policy.choose(options, observed)
            inference_seconds = monotonic() - inference_started
        selected = decision.action
        if selected not in options:
            raise ProtocolError("policy selected an action outside the legal menu")
        action = ScheduledAction(selected.engine, selected.target_k, planned.seed, selected.prefer_source, selected.variant)
        lease_end = now + selected.slice_seconds
        lease = supervisor.dispatch(until=lease_end, cpu_tokens=1, memory_bytes=args.job_memory_mib << 20)
        if lease is None:
            break
        trial = sandbox / f"action-{lease.action_id:04d}"
        trial.mkdir()
        with phases.measure("archive_select"):
            enabled = args.sharing != "off" and action.prefer_source
            if args.source_ranking == "pose_space":
                source_raw, receipt, selection = archive.select_with_replay(
                    action.engine, action.target_k, enabled=enabled, same_engine=args.sharing == "own",
                    ranking=args.source_ranking,
                )
            else:
                source_raw, receipt = archive.select(
                    action.engine, action.target_k, enabled=enabled, same_engine=args.sharing == "own",
                )
                selection = None
        source_path = None
        source_confirmed = False
        if source_raw is not None:
            source_path = trial / "source-snapshot.json"
            with phases.measure("source_stage_write"):
                source_path.write_bytes(source_raw)
        _log("dispatch", action_id=lease.action_id, engine=action.engine, target_k=action.target_k,
             seed=action.seed, b_j=lease.b_j, allocation_seconds=selected.slice_seconds, transfer=asdict(receipt),
             verification_reserve_seconds=verify_seconds,
             policy_profile=args.policy, policy_features=decision.features, propensity=decision.propensity,
             policy_reason=decision.reason, eligible_action_count=len(options), selected_at=now,
             executed_variant=action.variant or (args.d6_variant if action.engine == "D6" else None),
             stagnation_actions=stagnant_actions,
             policy_seconds=inference_seconds, action_menu_seconds=inference_started - menu_started,
             rule_context=decision.rule_context, guide=decision.guided_intent,
             guided_option_count=len(guides),
             prior_probability=decision.prior_probability,
             action_probabilities=decision.action_probabilities, exploration_rate=decision.exploration_rate,
             exploration_selected=decision.exploration_selected, model_estimate=decision.model_estimate,
             source_selection=None if selection is None else asdict(selection),
             offered_actions=[asdict(option) for option in options]
             if args.policy != "E0" or args.exploration_rate > 0 or args.action_menu != "legacy" else None)
        # Reserve a readback interval between job cleanup and lease expiry.
        harvest_reserve = min(0.10, selected.slice_seconds * 0.08)
        worker_end = lease.until - harvest_reserve
        search_end = worker_end - min(0.33, selected.slice_seconds * 0.22)
        outcome, commit_at, verify_elapsed = _run_action(
            args, supervisor, trial, problem_path, action, lease, worker_end, search_end,
            source_path, started, phases,
        )
        if tail is not None:
            tail.record(action.target_k, verify_elapsed, outcome)
        if args.bottleneck_profile and source_raw is not None:
            with phases.measure("bottleneck_receipt_read"):
                try:
                    report = json.loads(read_bounded_file(trial / "bottleneck-summary.json", 65536))
                    summary = report["summary"]
                    source_digest = sha256(source_raw).hexdigest()
                    if (report["action_id"] != lease.action_id or report["source_sha256"] != source_digest
                            or report["target_k"] != action.target_k or report["problem_digest"] != problem.problem_digest):
                        raise ContractError("bottleneck summary identity mismatch")
                    if summary is not None:
                        intent = summary.get("recommendation", {}).get("action")
                        if intent in {"try_local_release", "expand_pool", "diversify_pool", "prioritize_supported"}:
                            completed_guides[action.target_k, source_digest] = summary
                    _log("bottleneck", **report)
                except (OSError, ValueError, TypeError, KeyError):
                    _log("bottleneck", action_id=lease.action_id, status="unavailable")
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
            if source_confirmed and args.source_ranking == "pose_space":
                archive.observe_retention(
                    receipt.as_imported(), action_id=lease.action_id,
                    passed_pose_count=observation.get("passed_pose_count"),
                    retained_positions_in_proposal=observation.get("retained_positions_in_proposal"),
                )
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
        stagnant_actions = 0 if gain else stagnant_actions + 1
        duration = monotonic() - now
        censored = outcome in (
            "worker_timeout", "verify_timeout", "worker_failure", "verify_error", "verification_cutoff", "verify_reserve", "skipped",
        )
        observation_seconds = commit_at - now if args.policy == "E4" and commit_at is not None else duration
        if args.action_menu != "legacy":
            policy.observe(decision, gain=gain, seconds=duration, censored=censored,
                           time_to_gain=None if commit_at is None else commit_at - now, mature=not censored)
        else:
            policy.observe(decision, gain=gain, seconds=observation_seconds, censored=censored)
        _log("action_outcome", action_id=lease.action_id, engine=action.engine, gain=gain, seconds=duration,
             time_to_gain=None if commit_at is None else commit_at - now, censored=censored, outcome=outcome,
             verification_drain_seconds=verify_elapsed,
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
         policy_profile=args.policy, d5_search=args.d5_search, d5_graph=args.d5_graph,
         d6_variant=args.d6_variant,
         problem_digest=problem.problem_digest, source_sha256=problem.source_sha256,
         solver_wall_budget=args.seconds, worker_memory_mib=args.job_memory_mib)
    problem_path = sandbox / "problem.json"
    with phases.measure("problem_stage_write"):
        problem_path.write_bytes(raw)
    span = args.seconds
    memory = args.job_memory_mib << 20
    budget = invocation_budget(started, span, anytime=args.anytime, measured=args.runtime_profile == "measured")
    _log("runtime_budget", profile=args.runtime_profile, slice_profile=args.slice_profile, **asdict(budget))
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
            outcome, _, _ = _run_action(args, supervisor, sandbox, problem_path, action, lease,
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
    cli.add_argument("--bound-profile", choices=("area", "certified"), default="area")
    cli.add_argument("--action-menu", choices=("legacy", "v05", "d6-pair"), default="legacy")
    cli.add_argument("--decision-objective", choices=("gain_rate", "expected_gain"), default="gain_rate")
    cli.add_argument("--bottleneck-profile", action="store_true")
    cli.add_argument("--policy", choices=("E0", "E1", "E2", "E3", "E4"), default="E0")
    cli.add_argument("--policy-model", type=Path)
    cli.add_argument("--exploration-rate", type=float, default=0.0)
    cli.add_argument("--source-ranking", choices=("incumbent", "pose_space"), default="incumbent")
    cli.add_argument("--d3-retained-crop", action="store_true")
    cli.add_argument("--d6-variant", choices=("base", "ils", "grid", "opportunity", "guided", "restart", "combined"), default="base")
    cli.add_argument("--runtime-profile", choices=("base", "measured"), default="base")
    cli.add_argument("--slice-profile", choices=("fixed", "adaptive"), default="fixed")
    cli.add_argument("--d2-verifier-fallback", action="store_true")
    cli.add_argument("--d5-graph", choices=("reference", "lazy", "spatial", "compact"), default="reference")
    cli.add_argument("--d5-search", choices=("ordered", "quorum", "compact"), default="ordered")
    cli.add_argument("--job-memory-mib", type=int, default=512)
    cli.add_argument("--backend-path", type=Path, help="Backend executable for one selected native engine")
    cli.add_argument("--d2-path", type=Path)
    cli.add_argument("--d3-path", type=Path)
    cli.add_argument("--native-profile", choices=("strict", "slack"), default="strict")
    cli.add_argument("--work-dir", type=Path, help="Existing directory for a retained run sandbox")
    cli.add_argument("--source-snapshot", type=Path, help="Source for a fixed-target action")
    args = cli.parse_args()
    if not 0 <= args.exploration_rate <= 1 or (args.exploration_rate and not args.anytime):
        cli.error("exploration requires anytime mode and a rate in [0, 1]")
    args.engine_list = (args.engine,) if args.engine else tuple(args.engines.split(","))
    if any(engine not in ENGINES for engine in args.engine_list) or len(set(args.engine_list)) != len(args.engine_list):
        cli.error("select distinct engine names from D0 through D6")
    if args.action_menu == "d6-pair" and (not args.anytime or args.engine_list != ("D6",)):
        cli.error("the matched variant menu requires standalone anytime D6")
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
