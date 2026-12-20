"""Run the A5 serial portfolio with independent exact-byte admission."""

import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys
from threading import Event, Thread
from time import monotonic

from .framing import read_bounded_file
from .isolated_verify import _read_token
from .problem import MAX_OUTPUT_BYTES, ContractError, empty_output, waste_area_interval
from .runner import InvocationResult
from .v05_external import _event, _isolated_python, _json
from .v062_orientation import OrientationConfig, PreparedAngles, cardinal_blocked_types
from .v063_hybrid import DirectSolver, Incumbent, _announce
from .v06_packing import MAX_CERTIFICATE_BYTES, _ActionState, _Schedule, _watch_certificate
from .v064_policy import Action, Context, Policy, PolicyConfig, geometry_features
from .v064_reliability import HybridFitAdmission, LeasePlanner, ReservePolicy, commit_incumbent, run_leased

ENGINE = "portfolio-v064"
PROFILES = tuple(f"P{index}" for index in range(7))
WARM = ("cold", "full", "selective", "destroy", "persistent")
CONDITIONED = {
    "direct": ("direct", "cold"), "widen": ("widen", "cold"),
    "team-cold": ("team", "cold"), "team-warm": ("team", "full"),
    "repair": ("repair", "full"), "geometry": ("geometry", "full"),
    **{f"warm-{mode}": ("warm", mode) for mode in WARM},
}
FAULTS = (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError)


@dataclass(frozen=True, slots=True)
class Proposal:
    raw: bytes | None
    outcome: str
    cleanup_confirmed: bool
    job: InvocationResult | None = None
    conversion_seconds: float | None = None
    alternatives: tuple[bytes, ...] = ()


class Engines:
    def __init__(self, args):
        self.args = args
        self.root = args.work_dir.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.direct = DirectSolver(
            args.input, backend_path=args.backend_path, work_dir=self.root,
            memory_limit_bytes=args.memory_limit_bytes, verifier="hybrid-fit", native_library=args.native_library,
        )
        self.problem = self.direct.problem
        self.upper = self.direct.upper
        uses_shared_menu = args.shared_menu or args.profile in ("P2", "P3", "P4", "P5")
        blocked = len(cardinal_blocked_types(self.problem)) if uses_shared_menu else 0
        self.shape = geometry_features(self.problem, cardinal_blocked_types=blocked)
        self.verifier = HybridFitAdmission(
            self.direct.input_path, self.problem, upper=self.upper, native_library=args.native_library,
            native_library_sha256=self.direct.library_digest,
            job_memory_limit_bytes=args.memory_limit_bytes, profile_phases=args.profile_admission,
        )
        self.angles = None
        self.warm = None
        self.team = None
        self.nest = None

    def admission_floor(self, action, *, conditioned=False):
        # Free-target engines can return their first large layout in one action.
        # Use the certified upper for that size estimate, including at n=0.
        estimated_k = self.upper if action.operator in ("team", "nestcore") and not conditioned else action.target_k
        vertices = estimated_k * self.shape.vertex_count
        placements = estimated_k * self.shape.kit_pieces
        return min(12.0, 0.85 + placements / 650 + vertices / 16000)

    def _packing(self, action, seed, lease, folder):
        target = action.target_k
        if action.operator == "widen":
            if self.angles is None:
                self.angles = PreparedAngles(self.problem)
            plan = self.angles.select(target_misses=self.args.angle_misses, config=OrientationConfig(angle_policy="adaptive"))
            self.direct.angle_domains = plan.domains
            _event("angle_plan", target_k=target, stage=plan.stage, reason=plan.reason)
        try:
            instance, flags = self.direct._native_recipe(target, "auto")
        finally:
            self.direct.angle_domains = None
        instance_path = folder / "instance.json"
        instance_path.write_bytes(instance)
        certificate = folder / "backend-result.json"
        search_seconds = lease.search_cutoff - monotonic() - 0.20
        if search_seconds <= 0.15:
            return Proposal(None, "packing_launch_cutoff", True)
        argv = [str(self.direct.backend_path), "--input", str(instance_path), "--certificate", str(certificate),
                "--time-limit", f"{search_seconds:.6f}", "--seed", str(seed % (1 << 31)), "--optimization-mode",
                "anytime", "--verbosity-level", "0", *flags]
        stop = Event()
        snapshots: list[bytes] = []
        items = target * sum(piece.quantity for piece in self.problem.pieces)
        watcher = Thread(target=_watch_certificate, args=(certificate, stop, snapshots, items), daemon=True)
        watcher.start()
        try:
            job = run_leased(argv, cwd=folder, stdout_path=folder / "native.stdout", stderr_path=folder / "native.stderr",
                             execution_cutoff=lease.search_cutoff, cleanup_deadline=lease.search_cleanup_deadline,
                             job_memory_limit_bytes=self.args.memory_limit_bytes)
        except TimeoutError:
            return Proposal(None, "packing_launch_cutoff", True)
        finally:
            stop.set()
        _json(folder / "native-invocation.json", {**asdict(job), "deadline_met": job.deadline_met})
        if not job.cleanup_confirmed:
            return Proposal(None, "packing_cleanup_unconfirmed", False, job)
        if not job.deadline_met or job.errors or not (job.status == "timed_out" or
                                                      (job.status == "exited" and job.returncode == 0)):
            return Proposal(None, "packing_job_failure", True, job)
        conversion_at = monotonic()
        if conversion_at >= lease.conversion_cutoff:
            return Proposal(None, "packing_conversion_cutoff", True, job)
        try:
            final = read_bounded_file(certificate, MAX_CERTIFICATE_BYTES)
        except FAULTS:
            final = None
        snapshot = snapshots[-1] if snapshots else None
        receipt = {}
        outcome = "native_search_timeout" if job.status == "timed_out" else "native_no_certificate"
        state = _ActionState(project_only=True, outcome=outcome)
        for source, raw in (("final", final), ("snapshot", snapshot)):
            if raw is None or (source == "snapshot" and raw == final):
                continue
            if raw.strip() == b"null":
                continue
            if self.direct._check_certificate(raw, source, folder, receipt, state, target, lease.conversion_cutoff):
                break
        _json(folder / "projection.json", {**receipt, "outcome": state.outcome})
        converted = monotonic()
        return Proposal(state.output, state.outcome, True, job, converted - conversion_at)

    def _warm(self, action, incumbent, seed, lease, folder):
        from .v063_warm import WarmProposalSolver

        if self.warm is None:
            self.warm = WarmProposalSolver(self.direct.input_path, backend_path=self.args.warm_backend,
                                           work_dir=self.root, memory_limit_bytes=self.args.memory_limit_bytes)
        result = self.warm.run_action(target_k=action.target_k, seed=seed, deadline=lease.conversion_cutoff,
                                      variant=action.source_mode, source=incumbent.raw, source_token=incumbent.token)
        _json(folder / "origin.json", {"receipt": str(result.receipt_path)})
        return Proposal(result.output, result.outcome, result.cleanup_confirmed)

    def _repair(self, action, incumbent, seed, lease, folder):
        geometry = action.operator == "geometry"
        worker = "v064_search_worker" if geometry else "v063_repair_worker"
        prefix = action.operator
        source = folder / "source.json"
        source.write_bytes(incumbent.raw)
        candidate = folder / "candidate.json"
        report = folder / "repair.json"
        argv = [*_isolated_python(Path(sys.executable), worker, "main"), str(self.direct.input_path), str(source)]
        if not geometry:
            argv.append("D4")
        argv.extend((str(action.target_k), str(seed), str(lease.search_cutoff - 0.15)))
        if geometry:
            argv.extend(("--source-sha256", incumbent.token.byte_sha256))
        try:
            job = run_leased(argv, cwd=folder, stdout_path=candidate, stderr_path=report,
                             execution_cutoff=lease.search_cutoff, cleanup_deadline=lease.search_cleanup_deadline,
                             job_memory_limit_bytes=self.args.memory_limit_bytes)
        except TimeoutError:
            return Proposal(None, prefix + "_launch_cutoff", True)
        _json(folder / "invocation.json", {**asdict(job), "deadline_met": job.deadline_met})
        if not job.cleanup_confirmed or job.status != "exited" or job.returncode != 0 or job.errors:
            return Proposal(None, prefix + "_" + job.status, job.cleanup_confirmed, job)
        try:
            raw = read_bounded_file(candidate, MAX_OUTPUT_BYTES)
        except FAULTS:
            return Proposal(None, prefix + "_output_failure", True, job)
        if raw:
            return Proposal(raw, "projected", True, job)
        try:
            reason = json.loads(read_bounded_file(report, 128 << 10))["status"]
        except FAULTS:
            reason = "no_proposal"
        return Proposal(None, prefix + "_" + reason, True, job)

    def _team(self, action, incumbent, seed, lease, folder, *, conditioned):
        from .v064_team import TeamSolver

        if self.team is None:
            self.team = TeamSolver(self.direct.input_path, backend_path=self.args.team_backend, work_dir=self.root,
                                   threads=self.args.team_threads, memory_bytes=self.args.memory_limit_bytes,
                                   move_mode=self.args.team_move_mode)
        warm = action.source_mode != "cold"
        try:
            result = self.team.run_action(
                seed=seed, target_k=action.target_k if conditioned else None, seed_raw=incumbent.raw if warm else None,
                seed_token=incumbent.token if warm else None, mode="single", search_cutoff=lease.search_cutoff,
                search_cleanup_deadline=lease.search_cleanup_deadline, conversion_cutoff=lease.conversion_cutoff,
            )
        except ContractError as exc:
            _json(folder / "team-import.json", {"diagnostic": str(exc)})
            return Proposal(None, "team_source_import_rejected", True)
        _json(folder / "origin.json", {"receipt": str(result.receipt_path)})
        last_job = result.slices[-1].job if result.slices else None
        conversion = None if last_job is None else max(0.0, monotonic() - last_job.finished_at)
        candidates = sorted((p for p in result.proposals if p.declared_n > incumbent.n
                             and (not conditioned or p.declared_n == action.target_k)),
                            key=lambda p: (-p.declared_n, p.sequence))
        if not result.cleanup_confirmed or not candidates:
            outcome = ("team_no_gain" if result.proposals else result.outcome)
            if last_job is not None and last_job.status == "timed_out":
                outcome = "team_native_timeout"
            return Proposal(None, outcome, result.cleanup_confirmed, last_job, conversion)
        return Proposal(candidates[0].raw, result.outcome, True, last_job, conversion,
                        alternatives=tuple(p.raw for p in candidates[1:]))

    def _nestcore(self, action, seed, lease, folder, *, conditioned):
        from .v064_nestcore import NestCoreSolver

        if self.nest is None:
            self.nest = NestCoreSolver(self.direct.input_path, backend_path=self.args.nestcore_backend,
                                       work_dir=self.root, memory_limit_bytes=self.args.memory_limit_bytes)
        result = self.nest.run_proposal(seed=seed, deadline=lease.conversion_cutoff,
                                        target_k=action.target_k if conditioned else None)
        _json(folder / "origin.json", {"receipt": str(result.receipt_path)})
        return Proposal(result.raw, result.outcome, result.cleanup_confirmed)

    def dispatch(self, action, incumbent, seed, lease, folder, *, conditioned=False):
        if action.operator in ("direct", "widen"):
            return self._packing(action, seed, lease, folder)
        if action.operator == "warm":
            return self._warm(action, incumbent, seed, lease, folder)
        if action.operator in ("repair", "geometry"):
            return self._repair(action, incumbent, seed, lease, folder)
        if action.operator == "team":
            return self._team(action, incumbent, seed, lease, folder, conditioned=conditioned)
        return self._nestcore(action, seed, lease, folder, conditioned=conditioned)


def menu_for(engines, planner, schedule, incumbent, remaining, team_actions, initial_remaining):
    args = engines.args
    if args.profile == "P2":
        for fraction_left in (2 / 3, 1 / 3):
            time_to_boundary = remaining - initial_remaining * fraction_left
            if time_to_boundary >= 5.0:
                remaining = time_to_boundary
                break
    guarded = args.shared_menu or args.profile in ("P3", "P4", "P5")
    alternatives_budget = max(0.0, remaining - args.late_guard_seconds) if guarded else remaining
    direct = Action("direct", schedule.target, min(remaining, schedule.allowance()))
    minimum = planner.minimum_action_seconds(admission_floor_seconds=engines.admission_floor(direct))
    direct = Action(direct.operator, direct.target_k, min(remaining, max(direct.slice_seconds, minimum + 0.15)))
    options = [direct]
    target = min(schedule.upper, incumbent.n + 1)
    if alternatives_budget >= 6.0 and args.team_backend is not None:
        if args.profile == "P1":
            span = min(remaining, 8.5) if team_actions == 0 and remaining >= 18 else remaining
            team = Action("team", target, span)
            minimum = planner.minimum_action_seconds(admission_floor_seconds=engines.admission_floor(team))
            span = min(remaining, max(span, minimum + 0.5))
        else:
            span = min(alternatives_budget, max(12.0, 0.40 * args.seconds))
        options.append(Action("team", target, span))
        if incumbent.n and (args.shared_menu or args.profile in ("P2", "P3", "P4", "P5")):
            options.append(Action("team", target, min(alternatives_budget, 24.0), "full"))
    if alternatives_budget >= 6.0 and args.nestcore_backend is not None:
        options.append(Action("nestcore", target, min(alternatives_budget, max(10.0, 0.28 * args.seconds))))
    if alternatives_budget >= 5.0 and (incumbent.n or engines.shape.cardinal_blocked_types):
        span = min(alternatives_budget, max(8.0, schedule.allowance()))
        options.append(Action("widen", target if incumbent.n else schedule.target, span))
    if alternatives_budget >= 5.0 and incumbent.n:
        if args.warm_backend is not None:
            options.extend(Action("warm", target, span, mode) for mode in WARM)
        options.extend(Action(name, target, min(alternatives_budget, 10.0), "full") for name in ("repair", "geometry"))
    return tuple(action for index, action in enumerate(options) if index == 0 or action.slice_seconds >=
                 planner.minimum_action_seconds(admission_floor_seconds=engines.admission_floor(action)) + 0.05)


def _checkpoint(root, incumbent, result, folder):
    token = incumbent.token
    staged = result.receipt_path.with_name("candidate.json").resolve(strict=True)
    if not staged.is_relative_to(root):
        raise ValueError("incumbent pointer leaves the current invocation")
    scratch = folder / "incumbent-receipt.tmp"
    _json(scratch, {"n": incumbent.n, "problem_digest": token.problem_digest,
                    "candidate_sha256": token.byte_sha256, "candidate": staged.relative_to(root).as_posix(),
                    "verified_at": incumbent.verified_at})
    scratch.replace(root / "incumbent-receipt.json")


def execute(engines, planner, action, incumbent, ident, seed, started, *, conditioned=False):
    admission_floor = engines.admission_floor(action, conditioned=conditioned)
    lease = planner.next_action(action.slice_seconds, admission_floor_seconds=admission_floor)
    if lease is None:
        return incumbent, True, "insufficient_action_budget", 0.0, None
    folder = engines.root / f"a5-action-{ident:04d}"
    folder.mkdir()
    _event("dispatch", engine=ENGINE, action_id=ident, operator=action.operator, source_mode=action.source_mode,
           target_k=action.target_k, n=incumbent.n, seed=seed, at=lease.started_at,
           target_mode="minimum_gain" if action.operator in ("team", "nestcore") and not conditioned else "exact",
           size_based_admission_floor_seconds=admission_floor,
           allocation_seconds=lease.action_deadline - lease.started_at, lease=asdict(lease),
           elapsed_seconds=lease.started_at - started, stagnation_seconds=lease.started_at - incumbent.verified_at)
    proposal = engines.dispatch(action, incumbent, seed, lease, folder, conditioned=conditioned)
    if proposal.job is not None:
        planner.observe_job(proposal.job)
    result = None
    current, outcome, clean = incumbent, proposal.outcome, proposal.cleanup_confirmed
    if proposal.raw is not None and clean:
        target = None if action.operator in ("team", "nestcore") and not conditioned else action.target_k
        for index, raw in enumerate((proposal.raw, *proposal.alternatives), start=1):
            if index > 1 and monotonic() >= lease.conversion_cutoff:
                break
            result = engines.verifier.admit(raw, target, lease, folder / f"admission-{index}",
                                            proposal_cleanup_confirmed=clean)
            planner.observe(result, conversion_seconds=proposal.conversion_seconds if index == 1 else None)
            clean = result.cleanup_confirmed
            outcome = result.outcome
            current = commit_incumbent(incumbent, result, lease)
            if current.n > incumbent.n:
                _announce(incumbent, current, started, ident)
                try:
                    _checkpoint(engines.root, current, result, folder)
                except (OSError, ValueError) as exc:
                    _event("checkpoint_error", action_id=ident, diagnostic=str(exc), at=monotonic())
                break
            if not clean:
                break
            if result.outcome == "verified":
                outcome = "verified_without_gain"
    else:
        planner.observe(conversion_seconds=proposal.conversion_seconds)
    finished = monotonic()
    elapsed = finished - lease.started_at
    time_to_gain = current.verified_at - lease.started_at if current.n > incumbent.n else None
    censored = not clean or any(marker in outcome for marker in ("cutoff", "deadline", "timeout", "timed_out"))
    _event("action_outcome", engine=ENGINE, action_id=ident, operator=action.operator, source_mode=action.source_mode,
           target_k=action.target_k, outcome=outcome, gain=current.n - incumbent.n, seconds=elapsed,
           cleanup_confirmed=clean, censored=censored, at=finished, lease_met=finished < lease.action_deadline,
           receipt_path=str(result.receipt_path if result is not None else folder), time_to_gain=time_to_gain)
    return current, clean, outcome, elapsed, time_to_gain


def _conditioned(engines, planner, started, incumbent):
    args = engines.args
    name = args.conditioned_case
    if not re.fullmatch(r"set_[0-9]{6}\.json", name):
        raise ContractError("conditioned replay requires its official input name")
    raw = read_bounded_file(args.conditioned_sources / name, MAX_OUTPUT_BYTES)
    token = _read_token(args.conditioned_tokens / name)
    if (token.verdict != "VALID" or token.problem_digest != engines.problem.problem_digest
            or token.byte_sha256 != sha256(raw).hexdigest() or not 0 < token.n < engines.upper
            or token.wa_interval != waste_area_interval(engines.problem, token.n)):
        raise ContractError("conditioned replay source does not bind a positive exact verified result")
    source = Incumbent(raw, token.n, monotonic(), token)
    _announce(incumbent, source, started, 0, phase="conditioned_source")
    _event("conditioned_source", outcome="verified", n=source.n, target_k=source.n + 1,
           source_kind="verified_archive_token", at=monotonic())
    operator, mode = CONDITIONED[args.operator]
    action = Action(operator, source.n + 1, args.conditioned_allowance, mode)
    current, clean, _, _, _ = execute(engines, planner, action, source, 1, args.seed, started, conditioned=True)
    return current, clean


def scan(engines, planner, started):
    args = engines.args
    incumbent = Incumbent(empty_output(), 0, started)
    if args.operator is not None:
        return _conditioned(engines, planner, started, incumbent)
    schedule = _Schedule(engines.upper, min(2, engines.upper), variant="auto", growth="bound", first_kernel="auto")
    policy = Policy(args.profile, args.seed, config=PolicyConfig(miss_trigger=args.miss_trigger,
                                                                 stagnation_seconds=args.stagnation_seconds,
                                                                 late_guard_seconds=args.late_guard_seconds))
    ident = team_actions = 0
    initial_remaining = None
    while incumbent.n < engines.upper:
        remaining = planner.dispatch_deadline - monotonic()
        if remaining < 3.0:
            break
        if initial_remaining is None:
            initial_remaining = remaining
        options = menu_for(engines, planner, schedule, incumbent, remaining, team_actions, initial_remaining)
        decision = policy.choose(options, Context(incumbent.n, engines.upper, remaining, engines.shape))
        ident += 1
        _event("policy_decision", action_id=ident, decision=decision.as_dict(), at=monotonic())
        current, clean, outcome, elapsed, time_to_gain = execute(
            engines, planner, decision.action, incumbent, ident, args.seed + ident - 1, started)
        if outcome == "insufficient_action_budget" and elapsed == 0:
            policy.abandon(decision)
            _event("dispatch_stopped", reason=outcome, action_id=ident, seconds_remaining=remaining, at=monotonic())
            break
        gain = current.n - incumbent.n
        team_actions += decision.action.operator == "team"
        censored = not clean or any(marker in outcome for marker in ("cutoff", "deadline", "timeout", "timed_out"))
        policy.observe(decision, gain=gain, seconds=elapsed, censored=censored, time_to_gain=time_to_gain)
        if not clean:
            return current, False
        if gain:
            schedule.target = current.n
            schedule.record(True)
        elif decision.action.operator == "direct":
            schedule.record(False)
        incumbent = current
    return incumbent, planner.cleanup_confirmed


def main(argv=None):
    started = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--anytime", action="store_true", required=True)
    parser.add_argument("--engine", choices=(ENGINE,), required=True)
    for name in ("backend-path", "work-dir", "native-library"):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in ("warm-backend", "team-backend", "nestcore-backend", "conditioned-sources", "conditioned-tokens"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--conditioned-case")
    parser.add_argument("--conditioned-allowance", type=float, default=18.0)
    parser.add_argument("--operator", choices=tuple(CONDITIONED))
    parser.add_argument("--seconds", required=True, type=float)
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--memory-limit-bytes", type=int, default=768 << 20)
    parser.add_argument("--team-threads", type=int, choices=range(1, 65), default=1, metavar="1..64")
    parser.add_argument("--team-move-mode", choices=("legacy", "fits"), default="legacy")
    parser.add_argument("--profile", choices=PROFILES, default="P0")
    parser.add_argument("--shared-menu", action="store_true", help="offer the portfolio menu to the static control")
    parser.add_argument("--profile-admission", action="store_true")
    parser.add_argument("--miss-trigger", type=int, default=2)
    parser.add_argument("--stagnation-seconds", type=float, default=16.0)
    parser.add_argument("--late-guard-seconds", type=float, default=12.0)
    parser.add_argument("--angle-misses", type=int, default=3)
    parser.add_argument("--final-pad-seconds", type=float, default=0.75)
    args = parser.parse_args(argv)
    source_fields = (args.conditioned_sources, args.conditioned_tokens, args.conditioned_case)
    if (args.operator and (not all(source_fields) or args.profile != "P0")) or (not args.operator and any(source_fields)):
        parser.error("archived sources are accepted only in explicit single-action conditioned replay")
    if (args.profile == "P1" or args.operator in ("team-cold", "team-warm")) and args.team_backend is None:
        parser.error("the selected team action requires --team-backend")
    if args.operator and args.operator.startswith("warm-") and args.warm_backend is None:
        parser.error("the selected native warm action requires --warm-backend")
    if (not all(math.isfinite(value) and value > 0 for value in (args.seconds, args.conditioned_allowance,
                                                                 args.final_pad_seconds, args.stagnation_seconds,
                                                                 args.late_guard_seconds))
            or min(args.miss_trigger, args.angle_misses, args.memory_limit_bytes) < 1):
        parser.error("invalid finite budget, placement search trigger or memory cap")
    try:
        planner = LeasePlanner(started + args.seconds, policy=ReservePolicy(
            conversion_seconds=0.35, final_pad_seconds=args.final_pad_seconds))
        engines = Engines(args)
        result, clean = scan(engines, planner, started)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if clean and monotonic() < planner.final_deadline:
        sys.stdout.buffer.write(result.raw)
        sys.stdout.buffer.flush()
    end = monotonic()
    in_time = end < planner.final_deadline
    _event("final", engine=ENGINE, n=result.n, byte_sha256=sha256(result.raw).hexdigest(), cleanup_confirmed=clean,
           engine_outcome="committed" if result.n else "no_proposal", deadline_met=in_time, at=end)
    return 0 if clean and in_time else 2


if __name__ == "__main__":
    raise SystemExit(main())
