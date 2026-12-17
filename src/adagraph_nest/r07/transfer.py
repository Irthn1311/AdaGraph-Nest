"""Bounded archive of parent-verified pose sources for R0.7 warm starts."""

from dataclasses import dataclass, field, fields, replace
from hashlib import sha256
import json
import math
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
SourceRanking = Literal["incumbent", "pose_space"]
_BASIS_POINTS = 10_000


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
class RetentionObservation:
    action_id: int
    target_k: int
    passed_pose_count: int
    retained_positions_in_proposal: int


@dataclass(frozen=True, slots=True)
class SourceOption:
    action_id: int
    engine: str
    target_k: int
    n: int
    snapshot_digest: str
    free_x_bp: int
    free_y_bp: int
    retention: RetentionObservation | None


@dataclass(frozen=True, slots=True)
class SourceSelection:
    """Versioned pre-dispatch menu of verified source summaries."""

    version: int
    problem_digest: str
    engine: str
    target_k: int
    ranking: SourceRanking
    candidates: tuple[SourceOption, ...]
    selected_action_id: int | None = None


def _incumbent_key(n: int, target_k: int, action_id: int) -> tuple[int, int, int]:
    return n, target_k, -action_id


def _pose_space_key(option: SourceOption, target_k: int) -> tuple[bool, int, tuple[int, int, int]]:
    # Evaluate a source as a starting point for extension. A complete seed
    # takes precedence, otherwise a clear strip is worth up to 1.5 kits.
    # Measured retention shifts the score by at most 1/8 kit either way.
    retention = option.retention
    adjustment = 0 if retention is None else (
        2 * _BASIS_POINTS * retention.retained_positions_in_proposal
        // retention.passed_pose_count - _BASIS_POINTS
    )
    score = 8 * _BASIS_POINTS * option.n + 12 * max(option.free_x_bp, option.free_y_bp) + adjustment
    return option.n == target_k, score, _incumbent_key(option.n, option.target_k, option.action_id)


def replay_source_selection(
    selection: SourceSelection | dict, *, ranking: SourceRanking | None = None,
) -> int | None:
    """Re-rank only the recorded menu, including after a JSON round trip.

    This replays a decision at a fixed destination and archive prefix. It
    does not estimate how a destination would perform with a different source.
    """
    if isinstance(selection, dict):
        candidates = []
        for candidate in selection["candidates"]:
            retention = candidate["retention"]
            candidates.append(SourceOption(**{
                **candidate, "retention": None if retention is None else RetentionObservation(**retention),
            }))
        selection = SourceSelection(**{**selection, "candidates": tuple(candidates)})
    if selection.version != 1:
        raise ValueError("unsupported source selection version")
    ranking = selection.ranking if ranking is None else ranking
    if ranking == "incumbent":
        best = max(selection.candidates, key=lambda opt: _incumbent_key(opt.n, opt.target_k, opt.action_id),
                   default=None)
    elif ranking == "pose_space":
        best = max(selection.candidates, key=lambda opt: _pose_space_key(opt, selection.target_k),
                   default=None)
    else:
        raise ValueError("unknown source ranking")
    return None if best is None else best.action_id


@dataclass(slots=True)
class _Source:
    raw: bytes
    snapshot_digest: str
    verified_digest: str
    state_digest: str
    engine: str
    target_k: int
    n: int
    pose_count: int
    free_strips_bp: tuple[int, int] | None = None
    retention: dict[str, RetentionObservation] = field(default_factory=dict)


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


def _largest_gap_bp(intervals: list[tuple[float, float]], extent: int) -> int:
    right = 0.0
    largest = 0.0
    for start, end in sorted(intervals):
        largest = max(largest, min(extent, start) - right)
        right = max(right, min(extent, end))
    return round(_BASIS_POINTS * max(largest, extent - right) / extent)


def _free_strips_bp(problem: Problem, raw: bytes, gap: float) -> tuple[int, int]:
    """Approximate longest empty strips using gap-padded pose projections."""
    _, _, records = _read_snapshot(problem, raw)
    offsets = []
    for piece in problem.pieces:
        vertices = piece.vertices
        offsets.append(() if vertices is None else tuple(
            (float(x - vertices[0][0]), float(y - vertices[0][1])) for x, y in vertices
        ))
    x_intervals, y_intervals = [], []
    for record in records:
        index = record["type_index"]
        x, y = record["anchor_x_mm"], record["anchor_y_mm"]
        radius = problem.pieces[index].radius
        if radius is not None:
            left, bottom, right, top = x - radius, y - radius, x + radius, y + radius
        else:
            theta = record["theta_rad"]
            c, s = math.cos(theta), math.sin(theta)
            xs, ys = zip(*((x + c * dx - s * dy, y + s * dx + c * dy) for dx, dy in offsets[index]))
            left, bottom, right, top = min(xs), min(ys), max(xs), max(ys)
        x_intervals.append((left - gap, right + gap))
        y_intervals.append((bottom - gap, top + gap))
    return _largest_gap_bp(x_intervals, problem.L), _largest_gap_bp(y_intervals, problem.W)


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
            state.snapshot_digest, engine, target_k, n, len(poses),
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
        ranking: SourceRanking = "incumbent",
    ) -> tuple[bytes | None, TransferReceipt]:
        """Choose a whole verified source for an eligible destination."""
        if ranking != "incumbent":
            raw, receipt, _ = self.select_with_replay(
                engine, target_k, enabled=enabled, same_engine=same_engine, ranking=ranking,
            )
            return raw, receipt
        receipt, eligible = self._source_menu(engine, target_k, enabled, same_engine)
        best = max(eligible, key=lambda action: _incumbent_key(
            eligible[action].n, eligible[action].target_k, action,
        ), default=None)
        return self._payload(receipt, eligible, best)

    def select_with_replay(
        self, engine: str, target_k: int, *, enabled: bool, same_engine: bool = False,
        ranking: SourceRanking = "incumbent",
    ) -> tuple[bytes | None, TransferReceipt, SourceSelection]:
        """Return the exact sidecar, its receipt, and the frozen selection menu."""
        receipt, eligible = self._source_menu(engine, target_k, enabled, same_engine)
        candidates = []
        for action, source in eligible.items():
            if source.free_strips_bp is None:
                source.free_strips_bp = _free_strips_bp(self._problem, source.raw, float(self._policy.gap_mm))
            x, y = source.free_strips_bp
            retention = source.retention.get(engine)
            candidates.append(SourceOption(
                action, source.engine, source.target_k, source.n, source.snapshot_digest, x, y,
                retention if retention is not None and retention.target_k == target_k else None,
            ))
        selection = SourceSelection(1, self._problem.problem_digest, engine, target_k, ranking, tuple(candidates))
        best = replay_source_selection(selection)
        raw, receipt = self._payload(receipt, eligible, best)
        return raw, receipt, replace(selection, selected_action_id=best)

    def _source_menu(
        self, engine: str, target_k: int, enabled: bool, same_engine: bool,
    ) -> tuple[TransferReceipt, dict[int, _Source]]:
        if type(engine) is not str or type(target_k) is not int or target_k < 1:
            raise ValueError("invalid transfer destination")
        capability = CAPABILITIES.get(engine, "unknown")
        receipt = TransferReceipt(
            engine, target_k, CONTRACT_VERSION, self._problem.problem_digest,
            capability, "cold", "transfer_disabled",
        )
        if not enabled:
            return receipt, {}
        if capability != "canonical_source":
            return replace(receipt, mode="unsupported", reason="canonical_source_unsupported"), {}
        eligible = {action: source for action, source in self._sources.items()
                    if source.target_k <= target_k and (not same_engine or source.engine == engine)}
        return replace(receipt, reason="no_eligible_source"), eligible

    @staticmethod
    def _request(receipt: TransferReceipt, source: _Source, action_id: int) -> TransferReceipt:
        return replace(
            receipt, mode="source_requested", reason="verified_pose_source_selected",
            source_engine=source.engine, source_action_id=action_id, source_target_k=source.target_k,
            source_n=source.n, source_snapshot_digest=source.snapshot_digest,
            source_verified_digest=source.verified_digest, source_state_digest=source.state_digest,
        )

    def _payload(
        self, receipt: TransferReceipt, eligible: dict[int, _Source], action_id: int | None,
    ) -> tuple[bytes | None, TransferReceipt]:
        if action_id is None:
            return None, receipt
        source = eligible[action_id]
        return source.raw, self._request(receipt, source, action_id)

    def observe_retention(
        self, receipt: TransferReceipt, *, action_id: int, passed_pose_count: int,
        retained_positions_in_proposal: int,
    ) -> bool:
        """Record a prior VALID destination proposal's exact-position retention.

        Call after matching the worker handoff and independently verifying
        its proposal, while the source is still in the archive. Keep the
        latest observation per source and destination engine.
        """
        source_id = receipt.source_action_id
        source = self._sources.get(source_id)
        if (
            source is None or receipt.mode != "imported"
            or receipt.contract_version != CONTRACT_VERSION or receipt.problem_digest != self._problem.problem_digest
            or receipt.capability != "canonical_source" or CAPABILITIES.get(receipt.engine) != receipt.capability
            or receipt.target_k < source.target_k or self._request(receipt, source, source_id).as_imported() != receipt
            or type(action_id) is not int or action_id <= source_id
            or type(passed_pose_count) is not int or passed_pose_count != source.pose_count
            or type(retained_positions_in_proposal) is not int
            or not 0 <= retained_positions_in_proposal <= passed_pose_count
        ):
            return False
        prior = source.retention.get(receipt.engine)
        if prior is not None and action_id <= prior.action_id:
            return False
        source.retention[receipt.engine] = RetentionObservation(
            action_id, receipt.target_k, passed_pose_count, retained_positions_in_proposal,
        )
        return True
