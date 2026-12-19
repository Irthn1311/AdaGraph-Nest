"""Project movable warm-start candidates for independent coordinator admission."""

from dataclasses import dataclass
from hashlib import sha256
import math
from os import PathLike
from pathlib import Path
from tempfile import mkdtemp
from threading import Lock
from time import monotonic

from .framing import read_bounded_file
from .isolated_verify import _read_token
from .packing_direct import RELEASE_COMMIT
from .problem import MAX_OUTPUT_BYTES, ContractError
from .v062_warm import (
    DEFAULT_MEMORY_LIMIT, VARIANTS as A2_VARIANTS, WarmPackingSolver, _Action,
    _MIN_NATIVE_SECONDS, _NATIVE_STOP_MARGIN_SECONDS,
    _json_bytes, _source_rows, _template,
)
from .v062_warm_insert import blocker_seed
from .verifier import MODEL_ID, VERIFIER_VERSION, VerifyResult


ENGINE = "packing-warm-v063"
PINNED_BACKEND_SHA256 = "82d060feb34aa511f90075bed828999654a1aaacfd053f3ed1d20bd7a2d2b21a"
_BACKEND_RELATIVE_PATH = Path("experiments/V062/a2-warm-build-final/v062_warm.exe")
VARIANTS = A2_VARIANTS + ("restart", "persistent", "blocker")
ROTATIONS = ("source", "source-plus-cardinal")
_ADAPTER_ERRORS = (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError)


@dataclass(frozen=True, slots=True)
class WarmProposal:
    """`n` describes the proposed quota. The parent decides admission."""

    output: bytes | None
    n: int
    proposed_at: float | None
    outcome: str
    receipt_path: Path
    native_started_at: float | None
    cleanup_confirmed: bool


@dataclass(frozen=True, slots=True)
class _PreparedSource:
    byte_sha256: str
    n: int
    rows: list[dict]
    residual_mm: float


def _default_backend_path() -> Path:
    for directory in Path(__file__).resolve().parents:
        candidate = directory / _BACKEND_RELATIVE_PATH
        if candidate.is_file():
            return candidate
    raise ContractError(f"pinned A2 warm executable unavailable ({_BACKEND_RELATIVE_PATH}); supply backend_path")


def _bind_source(problem, source, token, target_k, receipt) -> tuple[bytes, VerifyResult]:
    """Bind already admitted bytes to a trusted local reference token."""
    if isinstance(source, (str, PathLike)):
        source = read_bounded_file(Path(source), MAX_OUTPUT_BYTES)
    if type(source) is not bytes or not 0 < len(source) <= MAX_OUTPUT_BYTES:
        raise ContractError("expected bounded admitted source bytes or a source file")
    digest = sha256(source).hexdigest()
    receipt["source_sha256"] = digest
    if isinstance(token, (str, PathLike)):
        token = _read_token(Path(token))
    if (not isinstance(token, VerifyResult) or token.verdict != "VALID"
            or token.model_id != MODEL_ID or token.verifier_version != VERIFIER_VERSION
            or token.problem_digest != problem.problem_digest or token.byte_sha256 != digest or token.wa_interval is None
            or type(token.n) is not int or not 0 < token.n < target_k):
        raise ContractError("source token must bind the exact bytes, reference model, problem and smaller VALID quota")
    receipt.update(source_n=token.n, source_verifier_version=token.verifier_version, source_model_id=token.model_id)
    return source, token


class WarmProposalSolver(WarmPackingSolver):
    """One serial action session per problem, with a single prepared-source cache."""

    def __init__(self, input_path, *, work_dir, backend_path=None, backend_sha256=None,
                 job_affinity_mask=None, memory_limit_bytes=DEFAULT_MEMORY_LIMIT, gap_mm=1, wall_mm=0):
        if not math.isfinite(gap_mm) or gap_mm < 1 or not math.isfinite(wall_mm) or wall_mm < 0:
            raise ContractError("invalid warm search spacing")
        super().__init__(
            input_path, work_dir=work_dir, backend_path=_default_backend_path() if backend_path is None else backend_path,
            backend_sha256=PINNED_BACKEND_SHA256 if backend_sha256 is None else backend_sha256,
            job_affinity_mask=job_affinity_mask, memory_limit_bytes=memory_limit_bytes, gap_mm=gap_mm, wall_mm=wall_mm,
        )
        self._source_cache = None
        self._template_cache = None
        self._lock = Lock()
        self._cleanup_blocked = False

    def run_action(self, *, target_k, seed, deadline, variant="cold", source=None, source_token=None,
                   slices=None, persistent=None, native_seconds=None, rotation="source") -> WarmProposal:
        """Return raw exact-quota bytes after confirmed native cleanup, using the caller's absolute clock.

        Pass a reference VerifyResult or its token file for the exact admitted source. The coordinator
        must give its independent proposal verifier time outside this action deadline.
        """
        started = monotonic()
        sliced_mode = variant in ("restart", "persistent")
        if slices is None:
            slices = 3 if sliced_mode else 1
        if persistent is None:
            persistent = variant == "persistent"
        if (type(target_k) is not int or not 0 < target_k <= self.upper or type(seed) is not int
                or not math.isfinite(deadline) or variant not in VARIANTS or rotation not in ROTATIONS
                or type(slices) is not int or not 1 <= slices <= 64 or type(persistent) is not bool
                or (sliced_mode and (slices < 2 or persistent != (variant == "persistent")))
                or (native_seconds is not None and not 0 < native_seconds <= 3600)):
            raise ContractError("invalid warm proposal action")
        if not self._lock.acquire(blocking=False):
            raise ContractError("warm proposal session already has an active action")
        try:
            folder = Path(mkdtemp(prefix="proposal-", dir=self.work_dir))
            reserve = min(1.0, max(0.15, (deadline - started) * 0.10))
            native_end = deadline - reserve
            seed_mode = "full" if sliced_mode else variant
            receipt = {
                "version": 1, "engine": ENGINE, "admission": "coordinator",
                "variant": variant, "seed_mode": seed_mode, "rotation": rotation, "target_k": target_k,
                "problem_digest": self.problem.problem_digest, "input_sha256": self.problem.source_sha256,
                "native_source_commit": RELEASE_COMMIT, "backend_sha256": self.backend_sha256,
                "a2_pinned_binary": self.backend_sha256 == PINNED_BACKEND_SHA256,
                "gap_mm": self.gap_mm, "wall_mm": self.wall_mm, "seed": seed, "deadline": deadline,
                "started_at": started, "native_deadline": native_end, "return_reserve_seconds": reserve,
                "requested_slices": slices, "persistent": persistent, "requested_native_seconds": native_seconds,
                "memory_limit_bytes": self.memory_limit_bytes, "job_affinity_mask": self.job_affinity_mask,
                "cleanup_confirmed": not self._cleanup_blocked,
            }
            action = _ProposalAction(self, folder, receipt, deadline, target_k, seed, source_token, rotation)
            return self._project(action, seed_mode, source, slices, persistent, native_seconds, native_end)
        finally:
            self._lock.release()

    def _project(self, action, variant, source, slices, persistent, native_seconds, native_end):
        receipt, folder, deadline = action.receipt, action.folder, action.deadline
        output, proposed_at, digest = None, None, None
        try:
            now = monotonic()
            if self._cleanup_blocked:
                outcome = "session_cleanup_unconfirmed"
            elif now >= deadline:
                outcome = "action_timeout"
            elif native_end - now - _NATIVE_STOP_MARGIN_SECONDS < max(native_seconds or 0, _MIN_NATIVE_SECONDS):
                outcome = "insufficient_native_time"
            else:
                output, outcome = action.search(variant, source, slices, persistent, native_seconds,
                                                native_end=native_end)
                if output is not None:
                    digest = sha256(output).hexdigest()
                    if len(output) > MAX_OUTPUT_BYTES:
                        raise ContractError("projected bytes exceed the verifier limit")
                    if monotonic() < deadline:
                        (folder / "proposal.r07.json").write_bytes(output)
                        proposed_at = monotonic()
                    if proposed_at is None or proposed_at >= deadline:
                        output, proposed_at, outcome = None, None, "action_timeout"
        except TimeoutError as exc:
            output, proposed_at, outcome = None, None, "action_timeout"
            receipt["diagnostic"] = str(exc)
        except _ADAPTER_ERRORS as exc:
            output, proposed_at, outcome = None, None, "adapter_failure"
            receipt["diagnostic"] = str(exc)
        invocation = receipt.get("native_invocation", {})
        if not receipt["cleanup_confirmed"]:
            self._cleanup_blocked = True
            output, proposed_at = None, None
            if invocation:
                outcome = "cleanup_unconfirmed"
        elif outcome == "native_job_failed" and (invocation.get("status") == "timed_out"
                                                  or invocation.get("deadline_met") is False):
            outcome = "native_timeout"
        path = folder / "receipt.json"
        n = action.target if output is not None else 0
        ended = monotonic()
        receipt.update(proposed_n=n, proposed_at=proposed_at, outcome=outcome, ended_at=ended,
                       output_sha256=digest if output is not None else None,
                       deadline_met=receipt["cleanup_confirmed"] and ended < deadline)
        path.write_bytes(_json_bytes(receipt))
        if output is not None and monotonic() >= deadline:
            output, n, proposed_at, outcome = None, 0, None, "action_timeout"
            receipt.update(proposed_n=n, proposed_at=proposed_at, outcome=outcome, ended_at=monotonic(),
                           output_sha256=None, deadline_met=False)
            path.write_bytes(_json_bytes(receipt))
        return WarmProposal(output, n, proposed_at, outcome, path, invocation.get("started_at"),
                            receipt["cleanup_confirmed"])


class _ProposalAction(_Action):
    def __init__(self, solver, folder, receipt, deadline, target, seed, source_token, rotation):
        super().__init__(solver, folder, receipt, deadline, target, seed)
        self.source_token = source_token
        self.rotation = rotation

    def _prepare_source(self, source, native_end):
        if source is None and self.source_token is None:
            return []
        solver, receipt = self.solver, self.receipt
        started = monotonic()
        try:
            wire, token = _bind_source(solver.problem, source, self.source_token, self.target, receipt)
        except _ADAPTER_ERRORS as exc:
            receipt["source_diagnostic"] = str(exc)
            return None
        finally:
            receipt["source_binding_seconds"] = monotonic() - started
        if monotonic() >= native_end:
            raise TimeoutError("warm source binding exhausted the native budget")
        started = monotonic()
        cached = solver._source_cache
        hit = cached is not None and (cached.byte_sha256, cached.n) == (token.byte_sha256, token.n)
        try:
            if not hit:
                rows, residual = _source_rows(solver.problem, wire, token.n)
                cached = solver._source_cache = _PreparedSource(token.byte_sha256, token.n, rows, residual)
        except ContractError as exc:
            receipt["source_diagnostic"] = str(exc)
            return None
        finally:
            receipt.update(source_conversion_cache_hit=hit, source_conversion_seconds=monotonic() - started)
        if monotonic() >= native_end:
            raise TimeoutError("warm source conversion exhausted the native budget")
        receipt.update(source_poses=len(cached.rows), source_roundtrip_max_mm=cached.residual_mm)
        return cached.rows

    def _action_template(self, rows):
        solver = self.solver
        key = self.receipt.get("source_sha256"), self.rotation, solver.gap_mm, solver.wall_mm
        cached = solver._template_cache
        started = monotonic()
        hit = cached is not None and cached[0] == key
        if not hit:
            template = _template(solver.problem, rows, solver.gap_mm, solver.wall_mm,
                                 include_cardinal=self.rotation == "source-plus-cardinal")
            cached = solver._template_cache = (key, template)
        self.receipt.update(template_cache_hit=hit, template_encoding_seconds=monotonic() - started)
        return cached[1]

    def _action_seed(self, rows, variant, native_end):
        if variant != "blocker":
            return super()._action_seed(rows, variant, native_end)
        solver = self.solver
        started = monotonic()
        submitted, evidence = blocker_seed(
            solver.problem, rows, target_k=self.target, seed=self.seed,
            deadline=min(started + 0.2, native_end - 0.45), gap=solver.gap_mm, wall=solver.wall_mm,
        )
        self.receipt.update(blocker=evidence | {"seconds": monotonic() - started},
                            preinserted_poses=evidence["preinserted_poses"])
        return submitted
