"""Run the v0.6.3 Cardinal-Direct admission and shared-state experiments."""

import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys
from time import monotonic

from . import sota_native
from .framing import read_bounded_file
from .isolated_verify import _read_token
from .problem import MAX_OUTPUT_BYTES, ContractError, empty_output, waste_area_interval
from .v05_external import _event, _isolated_python, _json
from .v061_factorial import FactorialSolver
from .v062_orientation import OrientationConfig, PreparedAngles
from .v062_packing import _apply_domains
from .v06_packing import (
    MIN_ACTION_SECONDS, _SCAN_DRAIN_SECONDS, _VERIFIER_DRAIN_SECONDS,
    _Schedule, _instance, _run_until,
)
from .verifier import VerifyResult

ENGINE = "packing-v063"
POLICIES = ("static", "warm", "stagnation-warm", "repair", "hybrid")
VERIFIERS = ("reference", "hybrid", "hybrid-fit")
WARM_OPERATORS = ("cold", "full", "selective", "destroy", "perturbed", "restart", "persistent", "blockers", "team-warm")
REPAIR_OPERATORS = ("D4", "D5", "D6", "D4-frontier", "D5-frontier")
OPERATORS = ("direct", "widen", *WARM_OPERATORS, *REPAIR_OPERATORS)


@dataclass(frozen=True, slots=True)
class Incumbent:
    raw: bytes
    n: int
    verified_at: float
    token: VerifyResult | None = None


@dataclass(frozen=True, slots=True)
class Action:
    output: bytes | None
    n: int
    verified_at: float | None
    outcome: str
    receipt_path: Path
    cleanup_confirmed: bool
    token: VerifyResult | None = None


def choose_operator(policy, *, n, target, misses, stagnant_seconds, miss_trigger, time_trigger,
                    warm_operator="persistent", repair_operator="D4"):
    if n == 0 or policy == "static":
        return "direct"
    if policy == "warm":
        return warm_operator
    if target != n + 1 or misses < miss_trigger or stagnant_seconds < time_trigger:
        return "direct"
    step = misses - miss_trigger
    if policy == "stagnation-warm":
        cycle = (warm_operator, "direct")
    elif policy == "repair":
        cycle = (repair_operator, "direct")
    else:
        cycle = (warm_operator, "direct", "blockers", "direct", "widen", "direct")
        if repair_operator != "none":
            cycle += (repair_operator, "direct")
    return cycle[step % len(cycle)]


def _within_lease(action, *, before, target, dispatched, cutoff, deadline):
    return (action.cleanup_confirmed and type(action.output) is bytes and 0 < len(action.output) <= MAX_OUTPUT_BYTES
            and action.n == target and target > before and action.verified_at is not None
            and dispatched <= action.verified_at < cutoff and monotonic() < min(cutoff, deadline))


class DirectSolver(FactorialSolver):
    def __init__(self, *args, verifier, native_library, profile_admission=False, **kwargs):
        super().__init__(*args, rotation="cardinal", native_engine="direct", **kwargs)
        self.verifier = verifier
        self.native_library = native_library
        self.library_digest = _file_digest(native_library) if native_library and native_library.is_file() else None
        self.profile_admission = profile_admission
        self.angle_domains = None

    def _native_recipe(self, target_k, variant):
        if self.angle_domains is None:
            return super()._native_recipe(target_k, variant)
        instance = json.loads(_instance(self.problem, target_k, "auto"))
        _apply_domains(instance, self.angle_domains)
        return json.dumps(instance, allow_nan=False, separators=(",", ":")).encode("ascii"), self.flags

    def _verify(self, raw, folder, deadline, *, force_reference=False):
        selected = "reference" if force_reference else self.verifier
        if selected == "reference" and not self.profile_admission:
            return super()._verify(raw, folder, deadline)
        folder.mkdir()
        candidate = folder / "candidate.json"
        candidate.write_bytes(raw)
        module = "isolated_verify" if selected == "reference" else "v063_verify_worker"
        argv = [*_isolated_python(Path(sys.executable), module, "main"), str(self.input_path), str(candidate)]
        if selected != "reference":
            argv.extend(("--variant", selected, "--native-library", str(self.native_library)))
            if self.library_digest:
                argv.extend(("--native-library-sha256", self.library_digest))
        if self.profile_admission:
            argv.append("--phase-profile")
        return _run_until(argv, deadline=deadline, folder=folder, stdout="token.json", stderr="verifier.stderr",
                          memory=self.memory_limit_bytes, affinity=self.job_affinity_mask)

    def admit(self, raw, target, deadline, folder, *, force_reference=False):
        if type(raw) is not bytes or not 0 < len(raw) <= MAX_OUTPUT_BYTES:
            return Action(None, 0, None, "proposal_bytes_invalid", folder, True)
        cutoff = deadline - _VERIFIER_DRAIN_SECONDS
        if monotonic() >= cutoff:
            return Action(None, 0, None, "admission_cutoff", folder, True)
        path = folder / "invocation.json"
        try:
            invocation = self._verify(raw, folder, cutoff, force_reference=force_reference)
            _json(path, {**asdict(invocation), "deadline_met": invocation.deadline_met})
        except TimeoutError:
            return Action(None, 0, None, "admission_cutoff", path, True)
        if not invocation.cleanup_confirmed:
            return Action(None, 0, None, "admission_cleanup_failure", path, False)
        if not invocation.deadline_met or invocation.status == "timed_out":
            return Action(None, 0, None, "admission_timeout", path, True)
        if invocation.status != "exited" or invocation.returncode != 0 or invocation.errors:
            return Action(None, 0, None, "admission_process_failure", path, True)
        try:
            token = _read_token(folder / "token.json")
        except (OSError, ContractError):
            return Action(None, 0, None, "admission_token_failure", path, True)
        return self._bind_token(raw, token, target, cutoff, path)

    def _bind_token(self, raw, token, target, cutoff, path):
        if token.problem_digest != self.problem.problem_digest or token.byte_sha256 != sha256(raw).hexdigest():
            return Action(None, 0, None, "admission_identity_failure", path, True)
        if (token.verdict != "VALID" or not 0 < token.n <= self.upper or (target is not None and token.n != target)
                or token.wa_interval != waste_area_interval(self.problem, token.n)):
            return Action(None, 0, None, "admission_rejected", path, True)
        verified = monotonic()
        if verified >= cutoff:
            return Action(None, 0, None, "admission_cutoff", path, True)
        return Action(raw, token.n, verified, "verified", path, True, token)


def _file_digest(path):
    with path.open("rb") as stream:
        digest = sha256()
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
        return digest.hexdigest()


class Session:
    """Run isolated workers against a single parent-owned exact-byte incumbent."""

    def __init__(self, args):
        self.args = args
        self.direct = DirectSolver(args.input, backend_path=args.backend_path, work_dir=args.work_dir,
                                   memory_limit_bytes=args.memory_limit_bytes, verifier=args.verifier,
                                   native_library=args.native_library, profile_admission=args.profile_admission)
        self.warm = None
        self.angles = None
        self.angle_config = OrientationConfig(angle_policy="adaptive")

    def _direct(self, operator, target, seed, cutoff, misses):
        if operator == "widen":
            if self.angles is None:
                self.angles = PreparedAngles(self.direct.problem)
            angle = self.angles.select(target_misses=max(1, misses), config=self.angle_config)
            self.direct.angle_domains = angle.domains
            _event("angle_plan", target_k=target, stage=angle.stage, reason=angle.reason)
        try:
            if self.args.admission == "adapter":
                result = self.direct.run_action(target_k=target, seed=seed, deadline=cutoff)
                return Action(result.output, result.n, result.verified_at, result.outcome,
                              result.receipt_path, result.cleanup_confirmed)
            proposal = self.direct.run_proposal(target_k=target, seed=seed, deadline=cutoff)
        finally:
            self.direct.angle_domains = None
        if proposal.raw is None or not proposal.cleanup_confirmed:
            return Action(None, 0, None, proposal.outcome, proposal.receipt_path, proposal.cleanup_confirmed)
        folder = proposal.receipt_path.parent / "coordinator-admission"
        return self.direct.admit(proposal.raw, target, cutoff, folder)

    def _warm(self, operator, target, seed, cutoff, incumbent):
        from .v063_warm import WarmProposalSolver

        if self.warm is None:
            self.warm = WarmProposalSolver(self.direct.input_path, backend_path=self.args.warm_backend,
                                           work_dir=self.direct.work_dir,
                                           memory_limit_bytes=self.args.memory_limit_bytes)
        allowance = cutoff - monotonic()
        reserve = min(6.0, max(0.65, allowance * 0.15))
        if incumbent.token is None:
            # An adapter-mode action can hold an exact-byte incumbent without a
            # token object in the parent. Authenticate it before warm conversion.
            folder = self.warm.work_dir / f"authenticate-source-{seed}"
            source = self.direct.admit(incumbent.raw, incumbent.n, cutoff - reserve, folder, force_reference=True)
            if source.token is None:
                return source
            token = source.token
        else:
            token = incumbent.token
        proposal = self.warm.run_action(target_k=target, seed=seed, deadline=cutoff - reserve,
                                        variant="blocker" if operator == "blockers" else operator,
                                        source=incumbent.raw, source_token=token)
        if proposal.output is None or not proposal.cleanup_confirmed:
            return Action(None, 0, None, proposal.outcome, proposal.receipt_path, proposal.cleanup_confirmed)
        return self.direct.admit(proposal.output, target, cutoff, proposal.receipt_path.parent / "coordinator-admission")

    def _repair(self, operator, target, seed, cutoff, incumbent, action_id):
        folder = self.direct.work_dir / f"repair-{action_id:04d}"
        folder.mkdir()
        source = folder / "source.json"
        source.write_bytes(incumbent.raw)
        start = monotonic()
        remaining = cutoff - start
        reserve = min(6.0, max(0.65, remaining * 0.16))
        invocation_path = folder / "invocation.json"
        argv = [*_isolated_python(Path(sys.executable), "v063_repair_worker", "main"),
                str(self.direct.input_path), str(source), operator, str(target), str(seed),
                str(cutoff - reserve - 0.2)]
        try:
            invocation = _run_until(argv, deadline=cutoff - reserve, folder=folder, stdout="candidate.json",
                                    stderr="repair.json", memory=self.args.memory_limit_bytes, affinity=None)
        except TimeoutError:
            return Action(None, 0, None, "repair_cutoff", invocation_path, True)
        _json(invocation_path, {**asdict(invocation), "deadline_met": invocation.deadline_met})
        if not invocation.cleanup_confirmed:
            return Action(None, 0, None, "repair_cleanup_failure", invocation_path, False)
        if invocation.status == "timed_out" or not invocation.deadline_met:
            return Action(None, 0, None, "repair_timeout", invocation_path, True)
        if invocation.status != "exited" or invocation.returncode != 0 or invocation.errors:
            return Action(None, 0, None, "repair_process_failure", invocation_path, True)
        try:
            raw = read_bounded_file(folder / "candidate.json", MAX_OUTPUT_BYTES)
        except (OSError, ContractError):
            return Action(None, 0, None, "repair_output_failure", invocation_path, True)
        if not raw:
            try:
                diagnostic = json.loads(read_bounded_file(folder / "repair.json", 128 << 10))
                status = diagnostic.get("status")
                if not isinstance(status, str):
                    status = None
            except (AttributeError, OSError, ValueError):
                status = None
            outcome = {"import_failed": "repair_import_failed", "search_miss": "repair_search_miss",
                       "deadline": "repair_search_cutoff"}.get(status, "repair_no_proposal")
            return Action(None, 0, None, outcome, invocation_path, True)
        return self.direct.admit(raw, target, cutoff, folder / "coordinator-admission")

    def _team_warm(self, target, seed, cutoff, incumbent, action_id):
        folder = self.direct.work_dir / f"team-warm-{action_id:04d}"
        folder.mkdir()
        allowance = cutoff - monotonic()
        reserve = min(4.0 if self.args.verifier != "reference" else 6.0, max(0.65, allowance * 0.16))
        proposal = sota_native.run_proposal(
            self.direct.input_path,
            backend_path=self.args.team_backend_path,
            work_dir=folder,
            seed=seed,
            deadline=cutoff - reserve,
            threads=1,
            memory_bytes=self.args.memory_limit_bytes,
            gls_mode=self.args.team_gls_mode,
            swap_mode=self.args.team_swap_mode,
            move_mode=self.args.team_move_mode,
            seed_raw=incumbent.raw,
            max_k=target,
        )
        if proposal.raw is None or not proposal.cleanup_confirmed:
            return Action(None, 0, None, proposal.outcome, proposal.receipt_path, proposal.cleanup_confirmed)
        return self.direct.admit(proposal.raw, target, cutoff, folder / "coordinator-admission")

    def dispatch(self, operator, *, target, seed, cutoff, incumbent, action_id, misses):
        if operator in ("direct", "widen"):
            return self._direct(operator, target, seed, cutoff, misses)
        if operator == "team-warm":
            return self._team_warm(target, seed, cutoff, incumbent, action_id)
        if operator in REPAIR_OPERATORS:
            return self._repair(operator, target, seed, cutoff, incumbent, action_id)
        return self._warm(operator, target, seed, cutoff, incumbent)


def _announce(previous, current, started, action_id, **extra):
    _event("verification", action_id=action_id, outcome="committed", b_before=previous.n, b_after=current.n,
           at=current.verified_at, elapsed_seconds=current.verified_at - started,
           header={"byte_sha256": sha256(current.raw).hexdigest()}, **extra)


def _action(session, operator, incumbent, *, started, dispatched, cutoff, deadline, target, seed, action_id, misses):
    _event("dispatch", action_id=action_id, engine=ENGINE, operator=operator, target_k=target, seed=seed,
           n=incumbent.n, misses=misses, at=dispatched, elapsed_seconds=dispatched - started,
           stagnation_seconds=dispatched - incumbent.verified_at, allocation_seconds=cutoff - dispatched,
           verifier=session.args.verifier, admission=session.args.admission)
    result = session.dispatch(operator, target=target, seed=seed, cutoff=cutoff,
                              incumbent=incumbent, action_id=action_id, misses=misses)
    current = incumbent
    if _within_lease(result, before=incumbent.n, target=target, dispatched=dispatched, cutoff=cutoff,
                     deadline=deadline - _SCAN_DRAIN_SECONDS):
        current = Incumbent(result.output, result.n, result.verified_at, result.token)
        _announce(incumbent, current, started, action_id)
    finished = monotonic()
    _event("action_outcome", action_id=action_id, engine=ENGINE, operator=operator, target_k=target,
           outcome=result.outcome, gain=current.n - incumbent.n, seconds=finished - dispatched,
           cleanup_confirmed=result.cleanup_confirmed, receipt_path=str(result.receipt_path),
           lease_met=finished < cutoff, at=finished)
    return current, result.cleanup_confirmed


def scan(session, *, started, deadline):
    args = session.args
    upper = session.direct.upper
    schedule = _Schedule(upper, min(2, upper), variant="auto", growth="bound", first_kernel="auto")
    incumbent = Incumbent(empty_output(), 0, started)
    misses = {}
    action_id = 0
    while schedule.target > incumbent.n:
        dispatched = monotonic()
        allowance = min(schedule.allowance(), deadline - dispatched - _SCAN_DRAIN_SECONDS)
        if allowance < MIN_ACTION_SECONDS:
            break
        target = schedule.target
        attempts = misses.get(target, 0)
        operator = choose_operator(args.policy, n=incumbent.n, target=target, misses=attempts,
                                   stagnant_seconds=dispatched - incumbent.verified_at,
                                   miss_trigger=args.miss_trigger, time_trigger=args.time_trigger,
                                   warm_operator=args.warm_operator, repair_operator=args.repair_operator)
        action_id += 1
        candidate, cleanup = _action(session, operator, incumbent, started=started, dispatched=dispatched,
                                     cutoff=dispatched + allowance, deadline=deadline, target=target,
                                     seed=args.seed + action_id - 1, action_id=action_id, misses=attempts)
        if not cleanup:
            return incumbent, False
        gain = candidate.n > incumbent.n
        incumbent = candidate
        if gain:
            misses.clear()
        else:
            misses[target] = attempts + 1
        schedule.record(gain)
    return incumbent, True


def conditioned(session, *, started, deadline):
    """Replay one historical source in an explicit, separate diagnostic mode."""
    args = session.args
    name = args.conditioned_case or args.input.name
    if not re.fullmatch(r"set_[0-9]{6}\.json", name):
        raise ContractError("conditioned inputs must retain their official filenames")
    source = read_bounded_file(args.conditioned_sources / name, MAX_OUTPUT_BYTES)
    empty = Incumbent(empty_output(), 0, started)
    source_cutoff = deadline - _SCAN_DRAIN_SECONDS
    if args.conditioned_tokens is None:
        admission = session.direct.admit(source, None, source_cutoff,
                                         session.direct.work_dir / "conditioned-source", force_reference=True)
        source_kind = "reference_rechecked"
    else:
        # Conditioned replay can charge the action from an independently verified
        # archive witness. Anytime never reads a source path or archive token.
        path = args.conditioned_tokens / name
        admission = session.direct._bind_token(source, _read_token(path), None, source_cutoff, path)
        source_kind = "verified_archive_token"
    if admission.output is None:
        _event("conditioned_source", outcome=admission.outcome, at=monotonic())
        return empty, admission.cleanup_confirmed
    incumbent = Incumbent(admission.output, admission.n, admission.verified_at, admission.token)
    _announce(empty, incumbent, started, 0, phase="conditioned_source")
    target = incumbent.n + 1
    _event("conditioned_source", outcome="verified", n=incumbent.n, target_k=target, source_kind=source_kind, at=monotonic())
    if target > session.direct.upper:
        return incumbent, True
    dispatched = monotonic()
    cutoff = dispatched + args.conditioned_allowance
    if cutoff > deadline - _SCAN_DRAIN_SECONDS:
        _event("conditioned_cutoff", target_k=target, allowance_seconds=args.conditioned_allowance, at=dispatched)
        return incumbent, True
    return _action(session, args.operator, incumbent, started=started, dispatched=dispatched, cutoff=cutoff,
                   deadline=deadline, target=target, seed=args.seed, action_id=1, misses=args.miss_trigger)


def main(argv=None):
    started = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--anytime", action="store_true", required=True)
    parser.add_argument("--engine", choices=(ENGINE,), required=True)
    parser.add_argument("--backend-path", type=Path, required=True)
    parser.add_argument("--warm-backend", type=Path)
    parser.add_argument("--team-backend-path", type=Path)
    parser.add_argument("--team-gls-mode", choices=sota_native.GLS_MODES, default="sparrow")
    parser.add_argument("--team-swap-mode", choices=sota_native.SWAP_MODES, default="random")
    parser.add_argument("--team-move-mode", choices=sota_native.MOVE_MODES, default="legacy")
    parser.add_argument("--native-library", type=Path)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--memory-limit-bytes", type=int, default=768 << 20)
    parser.add_argument("--verifier", choices=VERIFIERS, default="reference")
    parser.add_argument("--admission", choices=("adapter", "parent"), default="parent")
    parser.add_argument("--profile-admission", action="store_true")
    parser.add_argument("--policy", choices=POLICIES, default="static")
    parser.add_argument("--miss-trigger", type=int, default=2)
    parser.add_argument("--time-trigger", type=float, default=16.0)
    parser.add_argument("--warm-operator", choices=WARM_OPERATORS, default="persistent")
    parser.add_argument("--repair-operator", choices=(*REPAIR_OPERATORS, "none"), default="D4")
    parser.add_argument("--conditioned-sources", type=Path)
    parser.add_argument("--conditioned-tokens", type=Path, help="trusted archived verifier tokens for conditioned replay")
    parser.add_argument("--conditioned-case", help="official source filename for a harness-staged input")
    parser.add_argument("--conditioned-allowance", type=float, default=16.0)
    parser.add_argument("--operator", choices=OPERATORS)
    args = parser.parse_args(argv)
    if (not math.isfinite(args.seconds) or args.seconds <= 0 or args.miss_trigger < 1
            or not math.isfinite(args.time_trigger) or args.time_trigger < 0
            or not math.isfinite(args.conditioned_allowance) or args.conditioned_allowance < MIN_ACTION_SECONDS):
        parser.error("invalid budget or plateau trigger")
    if (bool(args.conditioned_sources) != bool(args.operator) or (args.operator and args.policy != "static")
            or ((args.conditioned_case or args.conditioned_tokens) and not args.conditioned_sources)):
        parser.error("--operator and --conditioned-sources are paired with the static policy")
    if args.verifier != "reference" and args.native_library is None:
        parser.error("hybrid admission requires an explicitly selected native library")
    if args.policy == "repair" and args.repair_operator == "none":
        parser.error("the repair policy needs an operator")
    uses_team_warm = (
        (args.policy in ("warm", "stagnation-warm", "hybrid") and args.warm_operator == "team-warm")
        or args.operator == "team-warm"
    )
    if uses_team_warm and args.team_backend_path is None:
        parser.error("the team-warm operator requires --team-backend-path")
    needs_warm_backend = (
        args.policy == "hybrid"
        or (args.policy in ("warm", "stagnation-warm") and args.warm_operator != "team-warm")
        or (args.operator in WARM_OPERATORS and args.operator != "team-warm")
    )
    if needs_warm_backend and args.warm_backend is None:
        parser.error("the selected warm operator requires --warm-backend")
    if args.native_library is not None:
        args.native_library = args.native_library.resolve()
    if args.team_backend_path is not None:
        args.team_backend_path = args.team_backend_path.resolve()
    deadline = started + args.seconds
    try:
        session = Session(args)
        _event("hybrid_config", policy=args.policy, verifier=args.verifier, admission=args.admission,
               miss_trigger=args.miss_trigger, time_trigger=args.time_trigger, at=monotonic())
        run = conditioned if args.conditioned_sources else scan
        incumbent, cleanup = run(session, started=started, deadline=deadline)
    except (OSError, ContractError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(incumbent.raw)
    sys.stdout.buffer.flush()
    _event("final", engine=ENGINE, n=incumbent.n, byte_sha256=sha256(incumbent.raw).hexdigest(),
           cleanup_confirmed=cleanup, engine_outcome="committed" if incumbent.n else "no_proposal", at=monotonic())
    return 0 if cleanup else 2


if __name__ == "__main__":
    raise SystemExit(main())
