"""Bounded archive of parent-verified pose sources for R0.7 warm starts."""

from dataclasses import dataclass, fields, replace
from hashlib import sha256
import json
from types import MappingProxyType
from typing import Literal

from .problem import (
    CONTRACT_VERSION, MAX_OUTPUT_BYTES, ContractError, Pose, Problem, _nonfinite,
    _unique_object, serialize,
)
from .state import GeometryPolicy, snapshot


# These entries describe the pinned worker adapters' canonical pose inputs.
# Either cold adapter can still produce a layout for another engine to import.
CAPABILITIES = MappingProxyType({
    "D0": "canonical_source",
    "D1": "canonical_source",
    "D2": "pinned_packingsolver_cold",
    "D3": "pinned_spyrrow_cold",
    "D4": "canonical_source",
    "D5": "canonical_source",
    "D6": "canonical_source",
})
_SNAPSHOT_FIELDS = {"contract_version", "problem_digest", "engine", "target_k", "poses"}
_POSE_FIELDS = frozenset(field.name for field in fields(Pose))
TransferMode = Literal["cold", "source_requested", "unsupported", "imported"]


@dataclass(frozen=True, slots=True)
class TransferReceipt:
    engine: str
    target_k: int
    contract_version: str
    problem_digest: str
    capability: str
    mode: TransferMode
    reason: str
    source_engine: str | None = None
    source_action_id: int | None = None
    source_target_k: int | None = None
    source_n: int | None = None
    source_snapshot_digest: str | None = None
    source_verified_digest: str | None = None
    source_state_digest: str | None = None

    def as_imported(self) -> "TransferReceipt":
        """Return a new receipt after the caller observes a destination import."""
        if self.mode != "source_requested":
            raise ValueError("an import requires a requested source")
        return replace(self, mode="imported", reason="destination_import_confirmed")


@dataclass(frozen=True, slots=True)
class _Source:
    raw: bytes
    snapshot_digest: str
    verified_digest: str
    state_digest: str
    engine: str
    target_k: int
    n: int


def _read_snapshot(problem: Problem, raw: bytes) -> tuple[str, int, list]:
    data = json.loads(
        raw.decode("utf-8"), parse_constant=_nonfinite, object_pairs_hook=_unique_object,
    )
    if type(data) is not dict or data.keys() != _SNAPSHOT_FIELDS:
        raise ContractError("invalid source snapshot fields")
    if data["contract_version"] != CONTRACT_VERSION or data["problem_digest"] != problem.problem_digest:
        raise ContractError("source snapshot belongs to a different contract or problem")
    engine, target_k, records = data["engine"], data["target_k"], data["poses"]
    if type(engine) is not str or engine not in CAPABILITIES:
        raise ContractError("invalid source engine")
    if type(target_k) is not int or target_k < 1 or type(records) is not list:
        raise ContractError("invalid source target or poses container")
    return engine, target_k, records


class CandidateArchive:
    """Keep exact worker sidecars, bounded by count and total sidecar bytes.

    The invocation's single parent owns this archive and supplies the action
    ID, n, and digest from a matching independent VALID result. It associates
    the sidecar with that action's sandbox and tracks dispatch/import/commit.
    The archive leaves selected bytes and receipts usable after FIFO eviction.
    """

    def __init__(
        self, problem: Problem, capacity: int = 8, *, max_bytes: int = MAX_OUTPUT_BYTES,
    ) -> None:
        if type(capacity) is not int or capacity < 0 or type(max_bytes) is not int or max_bytes < 1:
            raise ValueError("invalid source archive capacity")
        self._problem = problem
        self._policy = GeometryPolicy("sheet", (0, 0, problem.L, problem.W))
        self._capacity = capacity
        self._max_bytes = max_bytes
        self._sources: dict[int, _Source] = {}
        self._total_bytes = 0

    def __len__(self) -> int:
        return len(self._sources)

    def record(
        self, raw: bytes, snapshot_bytes: bytes, *, verified_digest: str, n: int, action_id: int,
    ) -> bool:
        """Admit a nonempty, complete source only after exact-byte replay."""
        if (
            self._capacity == 0
            or type(raw) is not bytes or not 0 < len(raw) <= MAX_OUTPUT_BYTES
            or type(snapshot_bytes) is not bytes
            or not 0 < len(snapshot_bytes) <= min(self._max_bytes, MAX_OUTPUT_BYTES)
            or type(n) is not int or n < 1
            or type(action_id) is not int or action_id < 1 or action_id in self._sources
            or type(verified_digest) is not str or sha256(raw).hexdigest() != verified_digest
        ):
            return False
        problem = self._problem
        try:
            engine, target_k, records = _read_snapshot(problem, snapshot_bytes)
            quota = tuple(n * piece.quantity for piece in problem.pieces)
            if n > target_k or len(records) != sum(quota):
                return False
            if any(type(record) is not dict or record.keys() != _POSE_FIELDS for record in records):
                return False
            poses = tuple(Pose(**record) for record in records)
            state = snapshot(problem, self._policy, poses, target_k=target_k, action_id=str(action_id))
            if state.counts != quota or serialize(problem, poses) != raw:
                return False
        except (ValueError, ArithmeticError, RecursionError):
            return False

        source = _Source(
            snapshot_bytes, sha256(snapshot_bytes).hexdigest(), verified_digest,
            state.snapshot_digest, engine, target_k, n,
        )
        while (
            len(self._sources) >= self._capacity
            or self._total_bytes + len(snapshot_bytes) > self._max_bytes
        ):
            evicted = self._sources.pop(next(iter(self._sources)))
            self._total_bytes -= len(evicted.raw)
        self._sources[action_id] = source
        self._total_bytes += len(snapshot_bytes)
        return True

    def select(
        self, engine: str, target_k: int, *, enabled: bool, same_engine: bool = False,
    ) -> tuple[bytes | None, TransferReceipt]:
        """Choose highest verified n, then closest origin target, then earliest action."""
        if type(engine) is not str or type(target_k) is not int or target_k < 1:
            raise ValueError("invalid transfer destination")
        capability = CAPABILITIES.get(engine, "unknown")
        receipt = TransferReceipt(
            engine, target_k, CONTRACT_VERSION, self._problem.problem_digest,
            capability, "cold", "transfer_disabled",
        )
        if not enabled:
            return None, receipt
        if capability != "canonical_source":
            return None, replace(receipt, mode="unsupported", reason="canonical_source_unsupported")
        eligible = ((action, source) for action, source in self._sources.items()
                    if source.target_k <= target_k and (not same_engine or source.engine == engine))
        best = max(eligible, key=lambda entry: (entry[1].n, entry[1].target_k, -entry[0]), default=None)
        if best is None:
            return None, replace(receipt, reason="no_eligible_source")
        action_id, source = best
        return source.raw, replace(
            receipt, mode="source_requested", reason="verified_pose_source_selected",
            source_engine=source.engine, source_action_id=action_id, source_target_k=source.target_k,
            source_n=source.n, source_snapshot_digest=source.snapshot_digest,
            source_verified_digest=source.verified_digest, source_state_digest=source.state_digest,
        )
