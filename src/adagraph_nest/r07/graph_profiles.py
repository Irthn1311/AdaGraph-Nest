"""Opt-in fixed-pool graph ablations and per-phase counters."""

from bisect import bisect_left, bisect_right
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass
from fractions import Fraction
from sys import getsizeof
from time import perf_counter_ns
from typing import Callable, Generic, Literal, TypeVar

from .problem import ContractError, Pose
from .search_geometry import Relation, SearchGeometry, TransformedShape
from .state import _pose_bits

GraphMode = Literal["lazy", "eager", "spatial", "incremental", "reuse", "compact"]
GRAPH_MODES = ("lazy", "eager", "spatial", "incremental", "reuse", "compact")
COMPACT_MAX_VERTICES = 2048
COMPACT_MAX_PAIRS = 16384
K = TypeVar("K")
V = TypeVar("V")


@dataclass(slots=True)
class GraphMetrics:
    """Use one instance per build or search. Durations are wall nanoseconds.

    Pair time includes spatial index queries and cache lookups. An index
    prune certifies a pair without a pair-oracle request. Certificate counts
    cover fresh pair verdicts, and cache hits are reported separately.
    Search nodes count visited states and branches count attempted extensions.
    Forward prunes count new options dropped using previously observed conflicts.
    """

    wall_ns: int = 0
    pair_ns: int = 0
    pair_requests: int = 0
    geometry_pair_calls: int = 0
    graph_relation_hits: int = 0
    edge_cache_hits: int = 0
    primitive_pair_hits: int = 0
    spatial_certificates: int = 0
    spatial_index_prunes: int = 0
    compatible_certificates: int = 0
    conflict_certificates: int = 0
    unknown_evaluations: int = 0
    transform_calls: int = 0
    transform_hits: int = 0
    wall_calls: int = 0
    wall_hits: int = 0
    graph_hits: int = 0
    eager_pairs: int = 0
    search_keep_rounds: int = 0
    search_nodes: int = 0
    search_branches: int = 0
    search_max_depth: int = 0
    search_quota_prunes: int = 0
    search_keep_prunes: int = 0
    search_conflict_prunes: int = 0
    search_forward_prunes: int = 0
    search_unresolved_completions: int = 0
    compact_build_ns: int = 0
    compact_vertices: int = 0
    compact_pair_checks: int = 0
    compact_box_prunes: int = 0
    compact_cache_hits: int = 0
    compact_fallbacks: int = 0
    compact_fallback_reason: str | None = None
    compact_mask_bytes: int = 0
    compact_conflict_edges: int = 0
    compact_unknown_edges: int = 0
    compact_search_extensions: int = 0

    @property
    def non_pair_ns(self) -> int:
        return self.wall_ns - self.pair_ns

    def pair(self, evaluate: Callable[[], Relation]) -> Relation:
        start = perf_counter_ns()
        self.pair_requests += 1
        try:
            return evaluate()
        finally:
            self.pair_ns += perf_counter_ns() - start

    def record(self, verdict: Relation) -> None:
        if verdict == "COMPATIBLE":
            self.compatible_certificates += 1
        elif verdict == "CONFLICT":
            self.conflict_certificates += 1
        else:
            self.unknown_evaluations += 1


@contextmanager
def phase(metrics: GraphMetrics | None):
    start = perf_counter_ns() if metrics is not None else 0
    try:
        yield
    finally:
        if metrics is not None:
            metrics.wall_ns += perf_counter_ns() - start


class _BoundedCache(Generic[K, V]):
    def __init__(self, limit: int):
        self.limit = limit
        self.entries: OrderedDict[K, V] = OrderedDict()

    def get(self, key: K) -> V | None:
        if key in self.entries:
            self.entries.move_to_end(key)
            return self.entries[key]
        return None

    def put(self, key: K, value: V) -> None:
        self.entries[key] = value
        self.entries.move_to_end(key)
        if len(self.entries) > self.limit:
            self.entries.popitem(last=False)


class GraphWorkspace:
    """Serial, caller-owned retention for one experimental profile.

    Incremental retains immutable geometry only across builds. Reuse retains
    one graph with its own bounded edge table. A different exact domain evicts
    the retained graph. Compact combines spatial and primitive reuse, and
    retains one completed mask table keyed by the ordered eligible geometry.
    The entry limit applies independently to primitives and each edge cache.
    """

    def __init__(
        self, mode: GraphMode, *, max_entries: int = 8192,
        compact_max_vertices: int = COMPACT_MAX_VERTICES, compact_max_pairs: int = COMPACT_MAX_PAIRS,
    ):
        if mode not in GRAPH_MODES or type(max_entries) is not int or max_entries < 1:
            raise ContractError("invalid graph profile or entry limit")
        if any(type(n) is not int or n < 1 for n in (compact_max_vertices, compact_max_pairs)):
            raise ContractError("invalid compact graph limit")
        self._mode = mode
        self._max_entries = max_entries
        self._compact_limits = (compact_max_vertices, compact_max_pairs)
        self._compact: tuple[tuple, _CompactRows] | None = None
        self._primitives: _BoundedCache[tuple, TransformedShape | Relation] = _BoundedCache(max_entries)
        self._primitive_scope: tuple[str, str, str] | None = None
        self._graph = None

    @property
    def mode(self) -> GraphMode:
        return self._mode

    @property
    def max_entries(self) -> int:
        return self._max_entries

    def _scope_primitives(self, problem_digest: str, policy_digest: str) -> None:
        scope = ("r07-reference-pose-predicates-v1", problem_digest, policy_digest)
        if scope != self._primitive_scope:
            self._primitives.entries.clear()
            self._compact = None
            self._primitive_scope = scope


@dataclass(frozen=True, slots=True)
class _CompactRows:
    conflicts: tuple[int, ...]
    unresolved: tuple[int, ...]
    vertices: int
    conflict_edges: int
    unknown_edges: int

    def record(self, metrics: GraphMetrics) -> None:
        metrics.compact_vertices = self.vertices
        metrics.compact_conflict_edges = self.conflict_edges
        metrics.compact_unknown_edges = self.unknown_edges
        # Count tuple storage and distinct row integer objects only.
        rows = {id(row): row for table in (self.conflicts, self.unresolved) for row in table}
        metrics.compact_mask_bytes = (
            getsizeof(self.conflicts) + getsizeof(self.unresolved)
            + sum(map(getsizeof, rows.values()))
        )

    def component_sizes(self) -> tuple[int, ...]:
        """Count candidate-only interaction components, including UNKNOWN edges."""
        remaining = sum(1 << i for i, (a, b) in enumerate(zip(self.conflicts, self.unresolved)) if a or b)
        sizes = [1] * (self.vertices - remaining.bit_count())
        while remaining:
            pending = remaining & -remaining
            remaining ^= pending
            size = 0
            while pending:
                bit = pending & -pending
                pending ^= bit
                i = bit.bit_length() - 1
                fresh = (self.conflicts[i] | self.unresolved[i]) & remaining
                pending |= fresh
                remaining ^= fresh
                size += 1
            sizes.append(size)
        return tuple(sorted(sizes, reverse=True))


def _pose_key(pose: Pose) -> tuple[int, str, str, str]:
    return (pose.type_index, _pose_bits(pose.anchor_x_mm), _pose_bits(pose.anchor_y_mm), _pose_bits(pose.theta_rad))


class _SpatialIndex:
    """Exact x-interval filter for candidate-to-reference comparisons."""

    def __init__(self, shapes: tuple[TransformedShape, ...], gap: Fraction):
        self.shapes = shapes
        self.gap = gap
        self.left = sorted((shape.bbox[0], i) for i, shape in enumerate(shapes))
        self.right = sorted((shape.bbox[2], i) for i, shape in enumerate(shapes))

    def neighbors(self, shape: TransformedShape, metrics: GraphMetrics | None) -> list[int]:
        start = perf_counter_ns() if metrics is not None else 0
        left, _, right, _ = shape.bbox
        low, high = left - self.gap, right + self.gap
        prefix = bisect_left(self.left, (high, -1))
        suffix = bisect_right(self.right, (low, len(self.shapes)))
        if prefix <= len(self.shapes) - suffix:
            indices = sorted(i for _, i in self.left[:prefix] if self.shapes[i].bbox[2] > low)
        else:
            indices = sorted(i for _, i in self.right[suffix:] if self.shapes[i].bbox[0] < high)
        if metrics is not None:
            pruned = len(self.shapes) - len(indices)
            metrics.spatial_index_prunes += pruned
            metrics.spatial_certificates += pruned
            metrics.compatible_certificates += pruned
            metrics.pair_ns += perf_counter_ns() - start
        return indices


def _nearby_pairs(shapes, members, gap: Fraction, check, metrics: GraphMetrics | None):
    """Yield potential neighbors in original predicate operand order."""
    ordered = sorted(members, key=lambda i: shapes[i].bbox[0])
    left = [shapes[i].bbox[0] for i in ordered]
    for offset, i in enumerate(ordered):
        check()
        _, bottom, right, top = shapes[i].bbox
        stop = bisect_left(left, right + gap, lo=offset + 1)
        skipped = len(ordered) - stop
        top_with_gap = top + gap
        bottom_with_gap = bottom - gap
        for cursor in range(offset + 1, stop):
            check()
            j = ordered[cursor]
            _, other_bottom, _, other_top = shapes[j].bbox
            if other_bottom >= top_with_gap or other_top <= bottom_with_gap:
                skipped += 1
            else:
                yield (i, j) if i < j else (j, i)
        if metrics is not None:
            metrics.spatial_index_prunes += skipped
            metrics.spatial_certificates += skipped
            metrics.compatible_certificates += skipped


class _ProfileGeometry:
    def __init__(self, geometry: SearchGeometry, workspace: GraphWorkspace, gap: Fraction):
        self.geometry = geometry
        self.workspace = workspace
        self.primitive_scope = workspace._primitive_scope
        self.gap = gap

    def _cache(self):
        ws = self.workspace
        # A graph can outlive the workspace's current geometry policy. It can
        # still evaluate fresh predicates, but cannot use a different partition.
        if ws.mode in ("incremental", "compact") and self.primitive_scope == ws._primitive_scope:
            return ws._primitives
        return None

    def transformed(self, pose: Pose, metrics: GraphMetrics | None) -> TransformedShape:
        cache = self._cache()
        if cache is not None:
            key = ("transform", _pose_key(pose))
            value = cache.get(key)
            if value is not None:
                if metrics is not None:
                    metrics.transform_hits += 1
                return value
        if metrics is not None:
            metrics.transform_calls += 1
        shape = self.geometry.transformed(pose)
        if cache is not None:
            cache.put(key, shape)
        return shape

    def wall(self, pose: Pose, shape: TransformedShape, metrics: GraphMetrics | None) -> Relation:
        cache = self._cache()
        if cache is not None:
            key = ("wall", _pose_key(pose))
            value = cache.get(key)
            if value is not None:
                if metrics is not None:
                    metrics.wall_hits += 1
                return value
        if metrics is not None:
            metrics.wall_calls += 1
        verdict = self.geometry.wall(shape)
        if cache is not None:
            cache.put(key, verdict)
        return verdict

    def relation(
        self, first_pose: Pose, second_pose: Pose, first: TransformedShape,
        second: TransformedShape, metrics: GraphMetrics | None,
    ) -> Relation:
        cache = self._cache()
        if cache is not None:
            # Preserve operand order of the underlying predicate. UID and
            # provenance do not participate in the canonical rigid geometry.
            key = ("pair", _pose_key(first_pose), _pose_key(second_pose))
            value = cache.get(key)
            if value is not None:
                if metrics is not None:
                    metrics.primitive_pair_hits += 1
                return value
        if self.workspace.mode in ("spatial", "compact"):
            # Outward rational boxes separated on either axis by the exact
            # gap certify compatibility. Overlap supplies no verdict.
            a, b, gap = first.bbox, second.bbox, self.gap
            if b[0] - a[2] >= gap or a[0] - b[2] >= gap or b[1] - a[3] >= gap or a[1] - b[3] >= gap:
                if metrics is not None:
                    metrics.spatial_certificates += 1
                    metrics.record("COMPATIBLE")
                return "COMPATIBLE"
        if metrics is not None:
            metrics.geometry_pair_calls += 1
        verdict = self.geometry.relation(first, second)
        if metrics is not None:
            metrics.record(verdict)
        if cache is not None:
            cache.put(key, verdict)
        return verdict
