"""Run D6 and fixed-quota PackingSolver sequentially against one verified incumbent.

Use --engine D6 or --engine Packing for matching single-engine controls.
--action-seconds covers the worker, cleanup and coordinator verification.
The phase schedules divide the dispatchable wall window at --phase-fraction.
"""

import argparse
from collections import Counter
from contextlib import nullcontext
from dataclasses import asdict
from hashlib import sha256
from importlib.util import find_spec
import json
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory, mkdtemp
from time import monotonic, sleep

from .framing import read_bounded_file, read_proposal_body, read_proposal_header
from .isolated_verify import _read_token
from .phase_profile import PhaseProfile
from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, parse
from .runner import run_invocation
from .runtime_budget import invocation_budget
from .supervisor import Limits, Phase, ProtocolError, Supervisor
from .transfer import CandidateArchive


_MODES = {"dual": ("D6", "Packing"), "d6-only": ("D6",), "packing-only": ("Packing",)}
_ENGINE_MODES = {"dual": "dual", "D6": "d6-only", "Packing": "packing-only"}
_MIN_ALLOCATION = {"D6": 1.35, "Packing": 2.5}


def _log(event, **fields):
    fields.setdefault("at", monotonic())
    print(json.dumps({"event": event, **fields}, allow_nan=False, separators=(",", ":")),
          file=sys.stderr, flush=True)


def _record_job(trial, name, result):
    (trial / name).write_text(
        json.dumps({**asdict(result), "deadline_met": result.deadline_met}, indent=2), encoding="utf-8",
    )


class _VerifyAction:
    """The coordinator verifier owns a separate job and checks the exact quota."""

    def __init__(self, problem_path, memory, profile):
        self.problem_path = problem_path
        self.memory = memory
        self.profile = profile
        self.trial = None
        self.target_k = None
        self.action_end = None
        self.cleanup_confirmed = True

    def __call__(self, _problem, raw, limit, due):
        trial = self.trial
        target_k = self.target_k
        cutoff = min(due, self.action_end)
        candidate = trial / "candidate.json"
        candidate.write_bytes(raw)
        token_path = trial / "token.json"
        argv = [sys.executable, "-m", "adagraph_nest.r07.isolated_verify", str(self.problem_path),
                str(candidate), "--limit", str(limit)]
        if self.profile:
            argv.append("--phase-profile")
        remaining = cutoff - monotonic()
        if remaining <= 0:
            raise TimeoutError("coordinator verifier deadline passed before spawn")
        self.cleanup_confirmed = False
        result = run_invocation(
            argv, cwd=trial, stdout_path=token_path, stderr_path=trial / "verifier.stderr",
            wall_seconds=remaining, job_memory_limit_bytes=self.memory,
        )
        self.cleanup_confirmed = result.cleanup_confirmed
        _record_job(trial, "verify-invocation.json", result)
        if result.status == "timed_out" or not result.deadline_met:
            raise TimeoutError("coordinator verifier deadline or cleanup")
        if result.status != "exited" or result.returncode != 0 or result.errors:
            raise ContractError("coordinator verifier process failure")
        token = _read_token(token_path)
        if token.verdict == "VALID" and token.n != target_k:
            raise ContractError("verified kit count does not match the dispatched target")
        if monotonic() >= cutoff:
            raise TimeoutError("coordinator verification finished after the action deadline")
        return token


class _ActionAdmissionSupervisor(Supervisor):
    """Use the local action cutoff during the inherited commit check."""

    action_admission_end = math.inf

    def _cutoff(self, length):
        return min(super()._cutoff(length), self.action_admission_end)

    def _refresh(self, now):
        # A short action may finish while the invocation can still dispatch.
        local = self.action_admission_end
        self.action_admission_end = math.inf
        try:
            super()._refresh(now)
        finally:
            self.action_admission_end = local


def _run_worker(args, problem_path, trial, engine, target, seed, lease, source, problem_digest):
    # End the process job before the lease ends so a complete frame can be admitted.
    remaining = lease.until - monotonic()
    worker_end = lease.until - min(0.12, 0.12 * max(0, remaining))
    worker_budget = worker_end - monotonic()
    if worker_budget <= 0.1:
        return None
    # Match the Job Object runner's execution reserve and leave time for frame output.
    search_end = worker_end - min(worker_budget / 4, 0.25) - 0.08
    common = [str(problem_path), "--target-k", str(target), "--seed", str(seed),
              "--action-id", str(lease.action_id), "--deadline", str(search_end)]
    if engine == "D6":
        argv = [sys.executable, "-m", "adagraph_nest.r07.engine_worker", *common,
                "--engine", "D6", "--d6-variant", args.d6_variant]
        if source is not None:
            argv.extend(("--source-snapshot", str(source)))
        if args.phase_profile:
            argv.append("--phase-profile")
    else:
        argv = [sys.executable, "-m", "adagraph_nest.r07.v06_dual_packing", *common,
                "--backend-path", str(args.backend_path), "--gap-mm", str(args.gap_mm),
                "--problem-digest", problem_digest, "--packing-backend", args.packing_backend,
                "--job-memory-mib", str(args.job_memory_mib)]
        if args.packing_admission == "parent":
            argv.extend(("--packing-admission", "parent"))
        if args.packing_recipe != "auto":
            argv.extend(("--packing-recipe", args.packing_recipe))
    remaining = worker_end - monotonic()
    if remaining <= 0:
        return None
    return run_invocation(
        argv, cwd=trial, stdout_path=trial / "proposal.bin", stderr_path=trial / "worker.stderr",
        wall_seconds=remaining, job_memory_limit_bytes=args.job_memory_mib << 20,
    )


def _worker_outcome(result, trial, engine, lease, supervisor, *, packing_admission="adapter", target_k=None):
    if result is None:
        return "skipped"
    _log("worker_finished", action_id=lease.action_id, engine=engine, status=result.status,
         cleanup_confirmed=result.cleanup_confirmed, returncode=result.returncode,
         wall_seconds=result.elapsed_seconds, cpu_seconds=result.cpu_seconds,
         reported_peak_job_memory_bytes=result.reported_peak_job_memory_bytes)
    _record_job(trial, "worker-invocation.json", result)
    if (not result.cleanup_confirmed or result.status not in ("exited", "timed_out")
            or result.errors or result.returncode not in (None, 0)):
        return "worker_failure"
    if not result.deadline_met:
        return "worker_deadline"
    report = None
    proposal_ready = False
    if engine == "Packing" and (trial / "packing-result.json").is_file():
        report = json.loads(read_bounded_file(trial / "packing-result.json", 4096))
        _log("packing_result", action_id=lease.action_id, **report)
        if report["cleanup_confirmed"] is False:
            return "native_cleanup_unconfirmed"
        if packing_admission == "parent":
            proposal_ready = (
                report.get("packing_backend") == "v06" and report.get("packing_admission") == "parent"
                and report["cleanup_confirmed"] is True and report.get("proposal_ready") is True
                and report.get("outcome") == "projected" and report.get("proposed_k") == target_k
            )
        else:
            proposal_ready = report["accepted_by_adapter"]
    frame = trial / "proposal.bin"
    if not frame.is_file() or not frame.stat().st_size:
        if result.status == "timed_out":
            return "worker_timeout"
        if report is not None:
            return "missing_proposal" if proposal_ready else report["outcome"]
        return "no_proposal"
    if engine == "Packing" and not proposal_ready:
        return "unexpected_proposal"
    with frame.open("rb") as stream:
        header = read_proposal_header(stream)
        if header.action_id != lease.action_id:
            raise ContractError("proposal does not belong to the current action")
        disposition = supervisor.offer(header, lambda size: read_proposal_body(stream, size))
    _log("proposal", action_id=lease.action_id, engine=engine, disposition=disposition,
         byte_sha256=header.byte_sha256)
    return disposition


def _drain(supervisor, started):
    while supervisor.phase is not Phase.FINALIZE:
        decision = supervisor.poll()
        if decision is not None:
            _log("verification", elapsed_seconds=decision.at - started, **asdict(decision))
            return decision.outcome, decision.at if decision.outcome == "committed" else None
        sleep(0.001)
    return "verification_cutoff", None


def _archive_source(archive, supervisor, trial, lease):
    try:
        return archive.record(
            supervisor.best.raw, read_bounded_file(trial / "proposal-snapshot.json", MAX_OUTPUT_BYTES),
            verified_digest=supervisor.best.token.byte_sha256, n=supervisor.best.n, action_id=lease.action_id,
        )
    except (OSError, ContractError):
        return False


def _source_handoff(trial, lease, source_raw, receipt):
    try:
        observed = json.loads(read_bounded_file(trial / "source-receipt.json", 4096))
        if (observed["action_id"] != lease.action_id
                or observed["source_snapshot_sha256"] != sha256(source_raw).hexdigest()):
            raise ContractError("source receipt does not match dispatch")
    except (OSError, ValueError, KeyError, TypeError):
        _log("transfer_result", action_id=lease.action_id, status="unconfirmed")
        return False
    _log("transfer_result", status="passed_to_engine", transfer=asdict(receipt.as_imported()), **observed)
    return True


def _phase_menu(engines, schedule, index, now, phase_end, search_end, action_seconds):
    if len(engines) == 1:
        return engines, search_end, "single"
    if schedule == "switch":
        return engines, search_end, "switch"
    if schedule in ("alternate", "adaptive"):
        shift = index % len(engines)
        return engines[shift:] + engines[:shift], search_end, schedule
    first, second = engines if schedule == "d6-first" else engines[::-1]
    if min(phase_end - now, action_seconds) >= _MIN_ALLOCATION[first]:
        return (first,), phase_end, "first"
    return (second,), search_end, "second"


def _switch_order(engines, misses, gap, switch_after, switch_bound_gap):
    """Prefer the near-bound engine unless it has stalled for more attempts."""
    preferred = "Packing" if gap <= switch_bound_gap else "D6"
    ordered = tuple(sorted(engines, key=lambda engine: (misses[engine] // switch_after, engine != preferred)))
    if preferred not in engines:
        return ordered, "time_mask"
    reason = "near_bound" if preferred == "Packing" else "default_d6"
    return ordered, reason if ordered[0] == preferred else "stagnation"


def _run(args, started, sandbox, sink):
    profile = PhaseProfile(args.phase_profile)
    with profile.measure("input_read_parse"):
        raw = read_bounded_file(args.input, MAX_INPUT_BYTES)
        problem = parse(raw)
        problem_path = sandbox / "problem.json"
        problem_path.write_bytes(raw)
    memory = args.job_memory_mib << 20
    budget = invocation_budget(started, args.seconds, anytime=True, measured=True)
    verifier = _VerifyAction(problem_path, memory, args.phase_profile)
    supervisor_type = _ActionAdmissionSupervisor if args.packing_admission == "parent" else Supervisor
    supervisor = supervisor_type(
        problem, budget=budget, limits=Limits(1, memory, max_pending=1), verify_candidate=verifier,
    )
    if args.bound_profile == "v06":
        from .v06_bounds import certified_bounds
    else:
        from .v05_bounds import certified_bounds

    with profile.measure("target_bound"):
        bound = certified_bounds(problem)
    if bound.policy_id != supervisor.best.token.model_id or bound.problem_digest != problem.problem_digest:
        raise ProtocolError("certified bound belongs to a different verifier model")
    upper = min(bound.upper, args.max_target_k) if args.max_target_k is not None else bound.upper
    archive = CandidateArchive(problem, capacity=1)
    engines = _MODES[args.mode]
    _log("invocation_start", mode="anytime", dual_mode=args.mode, engines=engines,
         schedule=args.schedule, sharing=args.sharing, upper=upper, certified_upper=bound.upper,
         bound_profile=args.bound_profile,
         bound_methods=[{"method": item.method, "upper": item.upper} for item in bound.certificates],
         problem_digest=problem.problem_digest, source_sha256=problem.source_sha256, seed=args.seed,
         solver_wall_budget=args.seconds, action_seconds=args.action_seconds, phase_fraction=args.phase_fraction,
         policy_profile=args.policy, d6_variant=args.d6_variant, packing_backend=args.packing_backend,
         switch_after=args.switch_after, switch_bound_gap=args.switch_bound_gap)
    adaptive = _adaptive_policy(args, problem)
    search_end = budget.deadline - budget.finish_reserve(MAX_OUTPUT_BYTES) - 0.05
    search_started = monotonic()
    phase_end = search_started + (search_end - search_started) * args.phase_fraction
    attempts = Counter()
    misses = Counter()
    last_phase = None
    last_outcome = "skipped"
    stopped = "dispatch_reserve"
    while supervisor.phase is Phase.DISPATCH_OPEN:
        n = supervisor.best.n
        if n >= upper:
            stopped = "certified_bound" if upper == bound.upper else "configured_target_cap"
            break
        target = n + 1
        now = monotonic()
        eligible, end, phase = _phase_menu(
            engines, args.schedule, attempts.total(), now, phase_end, search_end, args.action_seconds,
        )
        action_end = min(end, now + args.action_seconds)
        allocation = min(end - now, args.action_seconds)
        eligible = tuple(engine for engine in eligible if allocation >= _MIN_ALLOCATION[engine])
        if not eligible:
            break
        switch_reason = None
        if phase == "switch":
            eligible, switch_reason = _switch_order(
                eligible, misses, bound.upper - n, args.switch_after, args.switch_bound_gap,
            )
        if phase != last_phase:
            _log("phase", phase=phase, engines=eligible, scheduled_end=end, n=n)
            last_phase = phase
        source_raw, receipt = archive.select("D6", target, enabled=args.sharing == "own", same_engine=True)
        with profile.measure("policy_select"):
            decision = None if adaptive is None else adaptive.choose(
                eligible, target, allocation, source_raw is not None, n, upper, budget.deadline - now, memory,
            )
        engine = eligible[0] if decision is None else decision.action.engine
        if engine not in eligible:
            raise ProtocolError("policy selected an engine outside the legal menu")
        if engine != "D6":
            source_raw = None
        seed = args.seed + attempts[engine]
        verify_seconds = min(budget.verify_seconds, allocation * 0.35)
        supervisor.set_verification_reserve(verify_seconds)
        lease = supervisor.dispatch(until=action_end - verify_seconds, cpu_tokens=1, memory_bytes=memory)
        if lease is None:
            break
        attempts[engine] += 1
        trial = sandbox / f"action-{lease.action_id:04d}"
        trial.mkdir()
        source = None
        if source_raw is not None:
            source = trial / "source-snapshot.json"
            source.write_bytes(source_raw)
        _log("dispatch", action_id=lease.action_id, engine=engine, target_k=target, b_j=n, seed=seed,
             phase=phase, selected_at=now, allocation_seconds=allocation,
             verification_reserve_seconds=verify_seconds, offered_engines=eligible,
             transfer=None if engine == "Packing" else asdict(receipt),
             policy_profile=args.policy, propensity=1.0 if decision is None else decision.propensity,
             packing_backend=args.packing_backend if engine == "Packing" else None,
             packing_admission=args.packing_admission if engine == "Packing" else None,
             packing_recipe=args.packing_recipe if engine == "Packing" else None,
             switch_reason=switch_reason, gap_to_certified_bound=bound.upper - n,
             stagnation_by_engine={offered: misses[offered] for offered in engines})
        with profile.measure(f"{engine}_worker"):
            result = _run_worker(args, problem_path, trial, engine, target, seed, lease, source,
                                 problem.problem_digest)
        try:
            last_outcome = _worker_outcome(result, trial, engine, lease, supervisor,
                                           packing_admission=args.packing_admission, target_k=target)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            last_outcome = "malformed_proposal"
            _log("proposal_rejected", action_id=lease.action_id, diagnostic=str(exc))
        worker_reaped = result is None or result.cleanup_confirmed
        if worker_reaped:
            supervisor.reaped(lease.action_id)
        commit_at = None
        if last_outcome == "queued":
            verifier.trial, verifier.target_k, verifier.action_end = trial, target, action_end
            local_admission = isinstance(supervisor, _ActionAdmissionSupervisor) and engine == "Packing"
            if local_admission:
                supervisor.action_admission_end = action_end
            try:
                with profile.measure("verification_drain"):
                    last_outcome, commit_at = _drain(supervisor, started)
            finally:
                if local_admission:
                    supervisor.action_admission_end = math.inf
        source_confirmed = (worker_reaped and source_raw is not None
                            and _source_handoff(trial, lease, source_raw, receipt))
        if commit_at is not None:
            further_d6 = ("D6" in engines and supervisor.best.n < upper
                          and search_end - monotonic() >= _MIN_ALLOCATION["D6"])
            archived = (engine == "D6" and args.sharing == "own" and further_d6
                        and _archive_source(archive, supervisor, trial, lease))
            _log("commit", action_id=lease.action_id, engine=engine, target_k=target,
                 b_C=supervisor.best.n, byte_sha256=supervisor.best.token.byte_sha256, source_archived=archived)
        ended = monotonic()
        gain = supervisor.best.n - n
        if gain:
            misses.clear()
        else:
            misses[engine] += 1
        censored = not gain and last_outcome != "no_proposal"
        gain_time = None if commit_at is None else commit_at - now
        _log("action_outcome", action_id=lease.action_id, engine=engine, gain=gain,
             outcome=last_outcome, seconds=ended - now, time_to_gain=gain_time, censored=censored,
             source_requested=source_raw is not None, source_handoff=source_confirmed)
        if adaptive is not None:
            _log("policy_attempt", action_id=lease.action_id, decision=decision.as_dict(),
                 started_at=now, ended_at=ended, censored=censored,
                 commits=[] if commit_at is None else [{"at": commit_at, "n": supervisor.best.n}])
            adaptive.policy.observe(decision, gain=gain, seconds=ended - now,
                                    censored=censored, time_to_gain=gain_time)
        if (supervisor.has_cleanup_pending or not verifier.cleanup_confirmed
                or last_outcome == "native_cleanup_unconfirmed"):
            stopped = "cleanup_pending"
            break
    _log("search_stopped", reason=stopped, observed_n=supervisor.best.n, upper=upper)
    cleanup_until = supervisor.begin_finalize()
    if supervisor.has_cleanup_pending:
        sleep(max(0.0, cleanup_until - monotonic()))
    with profile.measure("emit_flush"):
        final = supervisor.emit(sink)
    profile.write(sandbox / "coordinator-phases.json")
    cleanup = asdict(final)
    cleanup["cleanup_overrun"] |= (not verifier.cleanup_confirmed or last_outcome == "native_cleanup_unconfirmed")
    _log("final", engine=args.engine, n=supervisor.best.n, byte_sha256=supervisor.best.token.byte_sha256,
         model_id=supervisor.best.token.model_id, engine_outcome=last_outcome,
         elapsed_seconds=monotonic() - started, **cleanup)
    return 2 if cleanup["cleanup_overrun"] or final.deadline_missed else 0


def _adaptive_policy(args, problem):
    if args.schedule not in ("adaptive", "switch"):
        return None
    if (args.schedule == "switch" and args.policy == "static"
            and find_spec("adagraph_nest.r07.v06_adaptive") is None):
        return None
    from .v06_dual_policy import AdaptivePolicy

    return AdaptivePolicy(args, problem)


def _arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--anytime", action="store_true", help="Declare anytime mode to the benchmark harness")
    parser.add_argument("--mode", choices=_MODES)
    parser.add_argument("--engine", choices=_ENGINE_MODES)
    parser.add_argument("--schedule", choices=("alternate", "d6-first", "packing-first", "switch", "adaptive"),
                        default="alternate")
    parser.add_argument("--phase-fraction", type=float, default=0.5)
    parser.add_argument("--switch-after", type=int, default=2, help="Misses per engine before changing priority")
    parser.add_argument("--switch-bound-gap", type=int, default=1,
                        help="Prefer Packing within this gap of the certified bound")
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--action-seconds", type=float, default=7.5)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--work-dir", type=Path)
    parser.add_argument("--backend-path", type=Path)
    parser.add_argument("--packing-backend", choices=("v05-fixed", "v06"), default="v05-fixed")
    parser.add_argument("--packing-admission", choices=("adapter", "parent"), default="adapter")
    parser.add_argument("--packing-recipe", choices=("auto", "cardinal-direct"), default="auto")
    parser.add_argument("--gap-mm", type=float, default=1.0)
    parser.add_argument("--job-memory-mib", type=int, default=768)
    parser.add_argument("--max-target-k", type=int)
    parser.add_argument("--bound-profile", choices=("v05", "v06"), default="v05")
    parser.add_argument("--d6-variant", choices=("base", "ils", "grid", "opportunity", "guided", "restart", "combined"),
                        default="ils")
    parser.add_argument("--sharing", choices=("off", "own"), default="own")
    parser.add_argument("--phase-profile", action="store_true")
    parser.add_argument("--policy", choices=("static", "bandit", "learned", "learned-online"), default="static")
    parser.add_argument("--policy-model", type=Path)
    parser.add_argument("--exploration-rate", type=float, default=0.0)
    args = parser.parse_args()
    if args.mode is None:
        args.mode = _ENGINE_MODES[args.engine] if args.engine else "dual"
    elif args.engine is not None and args.mode != _ENGINE_MODES[args.engine]:
        parser.error("--mode and --engine must identify the same coordinator arm")
    args.engine = next(engine for engine, mode in _ENGINE_MODES.items() if mode == args.mode)
    if (not math.isfinite(args.seconds) or args.seconds <= 0
            or not math.isfinite(args.action_seconds) or args.action_seconds <= 0):
        parser.error("budgets must be finite and positive")
    if (not 0 < args.phase_fraction < 1 or not math.isfinite(args.gap_mm) or args.gap_mm < 1
            or args.job_memory_mib <= 0 or (args.max_target_k is not None and args.max_target_k < 0)):
        parser.error("invalid phase fraction, native spacing, memory or target cap")
    if not 0 <= args.exploration_rate <= 1 or (args.policy == "static" and args.exploration_rate):
        parser.error("exploration rate must be within [0, 1] and static requires zero")
    if args.switch_after < 1 or args.switch_bound_gap < 0:
        parser.error("invalid switch miss threshold or bound gap")
    if args.schedule not in ("adaptive", "switch") and (args.policy != "static" or args.exploration_rate != 0):
        parser.error("policy selection and exploration require --schedule adaptive or switch")
    if (args.policy in ("learned", "learned-online")) != (args.policy_model is not None):
        parser.error("learned and learned-online require --policy-model")
    if args.bound_profile == "v06" and find_spec("adagraph_nest.r07.v06_bounds") is None:
        parser.error("--bound-profile v06 requires the S14 certified bounds module")
    if (args.packing_admission == "parent" or args.packing_recipe != "auto") and (
        args.packing_backend != "v06" or "Packing" not in _MODES[args.mode]
    ):
        parser.error("the requested admission or recipe requires an active v06 Packing arm")
    if "Packing" in _MODES[args.mode]:
        if args.packing_backend == "v06":
            if args.gap_mm != 1.0:
                parser.error("--gap-mm other than 1.0 requires --packing-backend v05-fixed")
            if find_spec("adagraph_nest.r07.v06_packing") is None:
                parser.error("--packing-backend v06 requires the S12 PackingSolver module")
        if args.backend_path is None and os.environ.get("AGN_R07_D2_EXE"):
            args.backend_path = Path(os.environ["AGN_R07_D2_EXE"])
        if args.backend_path is None or not args.backend_path.is_file():
            parser.error("Packing requires --backend-path pointing to the pinned native executable")
        args.backend_path = args.backend_path.resolve()
    return args


def main() -> int:
    started = monotonic()
    args = _arguments()
    try:
        if args.work_dir is not None:
            args.work_dir.mkdir(parents=True, exist_ok=True)
        context = (TemporaryDirectory(prefix="agn-dual-", dir=Path.cwd()) if args.work_dir is None
                   else nullcontext(mkdtemp(prefix="agn-dual-", dir=args.work_dir)))
        with context as path:
            sandbox = Path(path).resolve()
            if args.work_dir is not None:
                _log("sandbox", path=str(sandbox))
            return _run(args, started, sandbox, sys.stdout.buffer)
    except (OSError, ProtocolError, ValueError, NotImplementedError, ImportError) as exc:
        _log("invocation_failed", diagnostic=str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
