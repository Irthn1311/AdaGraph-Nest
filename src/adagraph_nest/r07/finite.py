"""Fixed-pool graph and finite simultaneous keep-or-replace search."""

from dataclasses import dataclass, field, replace
from functools import partial
from itertools import combinations, islice
from time import monotonic, perf_counter_ns
from typing import Any, Iterator, Literal, Protocol

from .capacity import CapacityResult, CapacityScope, quota_capacity
from .graph_profiles import (
    COMPACT_MAX_PAIRS, COMPACT_MAX_VERTICES, GraphMetrics, GraphWorkspace,
    _BoundedCache, _CompactRows, _ProfileGeometry, _SpatialIndex, _nearby_pairs, _pose_key, phase,
)
from .problem import CONTRACT_VERSION, ContractError, Pose, Problem
from .state import GeometryPolicy, _digest, snapshot

__all__ = (
    "BlockerCandidate", "RepairGraph", "RepairScope", "RepairResult",
    "D5_SEARCH_STRATEGIES", "D5SearchStrategy", "build_repair_graph", "solve_d5_fixed_pool", "run_d5",
)

_Relation = Literal["COMPATIBLE", "CONFLICT", "UNKNOWN"]
_SearchStatus = Literal["SAT", "UNSAT", "UNKNOWN"]
D5SearchStrategy = Literal["ordered", "quorum", "compact"]
D5_SEARCH_STRATEGIES = ("ordered", "quorum", "compact")


class _Geometry(Protocol):
    def transformed(self, pose: Pose) -> Any: ...
    def wall(self, shape: Any) -> _Relation: ...
    def relation(self, first: Any, second: Any) -> _Relation: ...


@dataclass(frozen=True, slots=True)
class BlockerCandidate:
    pose: Pose
    aliases: tuple[Pose, ...]
    wall: _Relation
    core: _Relation
    blockers: frozenset[str]
    unresolved: frozenset[str]

    @property
    def direct(self) -> bool:
        return (
            self.wall == self.core == "COMPATIBLE"
            and not self.blockers and not self.unresolved
        )


@dataclass(frozen=True, slots=True)
class RepairGraph:
    problem_digest: str
    policy_digest: str
    fixed_digest: str
    reference_digest: str
    pool_digest: str
    digest: str
    target_k: int
    deficits: tuple[int, ...]
    fixed: tuple[Pose, ...]
    old: tuple[Pose, ...]
    candidates: tuple[BlockerCandidate, ...]
    reference: _Relation
    _geometry: _Geometry = field(repr=False, compare=False)
    _shapes: tuple[Any, ...] = field(repr=False, compare=False)
    _profile: _ProfileGeometry | None = field(default=None, repr=False, compare=False)
    _edges: _BoundedCache[tuple[int, int], _Relation] | None = field(default=None, repr=False, compare=False)

    def relation(self, first: int, second: int, *, deadline: float) -> _Relation:
        """Look up two distinct indices in candidates under this graph's policy."""
        if (
            type(first) is not int or type(second) is not int or first == second
            or not 0 <= first < len(self.candidates) or not 0 <= second < len(self.candidates)
        ):
            raise ContractError("invalid graph pair indices")
        try:
            _check_time(deadline)
            relation = _PairView(self, deadline).pair(first, second)
            _check_time(deadline)
            return relation
        except _Deadline:
            return "UNKNOWN"


@dataclass(frozen=True, slots=True)
class RepairScope:
    graph_digest: str
    problem_digest: str
    policy_digest: str
    fixed_digest: str
    reference_digest: str
    pool_digest: str
    target_k: int
    deficits: tuple[int, ...]
    method: Literal["D4", "D5"]
    max_removed: int
    use_capacity: bool

    @property
    def digest(self) -> str:
        return _digest([
            CONTRACT_VERSION, self.graph_digest, self.problem_digest, self.policy_digest,
            self.fixed_digest, self.reference_digest, self.pool_digest, self.target_k, self.deficits,
            self.method, self.max_removed, self.use_capacity,
        ])


@dataclass(frozen=True, slots=True)
class RepairResult:
    scope: RepairScope
    status: Literal["SAT", "UNSAT", "UNKNOWN"]
    reason: str
    poses: tuple[Pose, ...] = ()
    removed_old: tuple[str, ...] = ()
    capacity: CapacityResult | None = None


class _Deadline(Exception):
    pass


def _check_time(deadline: float) -> None:
    if not monotonic() < deadline:
        raise _Deadline


def _relation(*relations: _Relation) -> _Relation:
    if any(r not in ("COMPATIBLE", "CONFLICT", "UNKNOWN") for r in relations):
        raise ContractError("unexpected search geometry verdict")
    if "CONFLICT" in relations:
        return "CONFLICT"
    if "UNKNOWN" in relations:
        return "UNKNOWN"
    return "COMPATIBLE"


def _position(pose: Pose) -> tuple[int, float, float, float]:
    return pose.type_index, pose.anchor_x_mm, pose.anchor_y_mm, pose.theta_rad


def build_repair_graph(
    problem: Problem,
    policy: GeometryPolicy,
    *,
    target_k: int,
    deadline: float,
    fixed: tuple[Pose, ...] = (),
    old: tuple[Pose, ...] = (),
    candidates: tuple[Pose, ...] = (),
    geometry: _Geometry | None = None,
    revision: int = 0,
    workspace: GraphWorkspace | None = None,
    metrics: GraphMetrics | None = None,
) -> RepairGraph | None:
    """Prepare one matched domain. A timeout returns no graph.

    Geometry injection is for alternate implementations of the named policy.
    Exact positions are keyed by type and canonical pose coordinates. Input
    aliases preserve provenance, and old UIDs take precedence in the output.
    Blockers are against optional old positions. Wall and core are separate.
    Experimental workspaces use only the built-in exact-rational predicates.
    """
    with phase(metrics):
        return _build_graph(
            problem, policy, target_k, deadline, fixed, old, candidates,
            geometry, revision, workspace, metrics,
        )


def _build_graph(
    problem: Problem, policy: GeometryPolicy, target_k: int, deadline: float,
    fixed: tuple[Pose, ...], old: tuple[Pose, ...], candidates: tuple[Pose, ...],
    geometry: _Geometry | None, revision: int, workspace: GraphWorkspace | None,
    metrics: GraphMetrics | None,
) -> RepairGraph | None:
    try:
        _check_time(deadline)
        if workspace is not None and geometry is not None:
            raise ContractError("graph profiles require the built-in search geometry")
        fixed, old, candidates = tuple(fixed), tuple(old), tuple(candidates)
        ref = snapshot(problem, policy, fixed + old, target_k=target_k, revision=revision, action_id="repair-reference")
        core = snapshot(problem, policy, fixed, target_k=target_k, revision=revision, action_id="repair-core")
        # Encode ordered input records with unique digest UIDs, even for aliases.
        records = []
        for index, pose in enumerate(candidates):
            _check_time(deadline)
            if type(pose.uid) is not str or not pose.uid:
                raise ContractError("invalid candidate UID")
            records.append(replace(pose, uid=f"{index}:{pose.uid}"))
        pool = snapshot(problem, policy, tuple(records), target_k=target_k, revision=revision, action_id="repair-pool")
        deficits = tuple(target_k * piece.quantity - count for piece, count in zip(problem.pieces, core.counts))
        identity = _digest([
            CONTRACT_VERSION, "repair-graph-v1", core.snapshot_digest, ref.snapshot_digest,
            pool.snapshot_digest, deficits,
        ])
        _check_time(deadline)
        if workspace is not None and workspace.mode == "reuse":
            cached = workspace._graph
            if cached is not None and cached.digest == identity:
                if metrics is not None:
                    metrics.graph_hits += 1
                return cached
            workspace._graph = None

        profile = None
        if geometry is None:
            from .search_geometry import SearchGeometry

            geometry = SearchGeometry(problem, policy)
            if workspace is not None:
                workspace._scope_primitives(problem.problem_digest, policy.digest)
                profile = _ProfileGeometry(geometry, workspace, policy.gap_mm)

        def transformed(pose):
            if profile is not None:
                return profile.transformed(pose, metrics)
            if metrics is not None:
                metrics.transform_calls += 1
            return geometry.transformed(pose)

        def wall_at(pose, shape):
            if profile is not None:
                return _relation(profile.wall(pose, shape, metrics))
            if metrics is not None:
                metrics.wall_calls += 1
            return _relation(geometry.wall(shape))

        def pair(first_pose, second_pose, first, second):
            if metrics is None:
                if profile is not None:
                    return profile.relation(first_pose, second_pose, first, second, None)
                return _relation(geometry.relation(first, second))
            return metrics.pair(lambda: _evaluate_pair(
                geometry, profile, metrics, first_pose, second_pose, first, second,
            ))

        reference: _Relation = "COMPATIBLE"
        reference_shapes = []
        seen_positions = set()
        reference_poses = fixed + old
        compact_build = workspace is not None and workspace.mode == "compact"
        for pose in reference_poses:
            _check_time(deadline)
            position = _position(pose)
            if position in seen_positions:
                reference = "CONFLICT"
                break
            seen_positions.add(position)
            shape = transformed(pose)
            reference = _relation(reference, wall_at(pose, shape))
            if not compact_build:
                for prior, other in zip(reference_poses, reference_shapes):
                    _check_time(deadline)
                    reference = _relation(reference, pair(prior, pose, other, shape))
            reference_shapes.append(shape)
            if reference == "CONFLICT":
                break
        if compact_build and reference != "CONFLICT":
            check = partial(_check_time, deadline)
            for i, j in _nearby_pairs(reference_shapes, range(len(reference_shapes)), policy.gap_mm, check, metrics):
                reference = _relation(reference, pair(
                    reference_poses[i], reference_poses[j], reference_shapes[i], reference_shapes[j],
                ))
                if reference == "CONFLICT":
                    break

        nodes = []
        shapes = []
        if reference == "COMPATIBLE":
            fixed_shapes = reference_shapes[:len(fixed)]
            old_shapes = reference_shapes[len(fixed):]
            fixed_index = old_index = None
            if workspace is not None and workspace.mode in ("spatial", "compact"):
                if fixed_shapes:
                    fixed_index = _SpatialIndex(tuple(fixed_shapes), policy.gap_mm)
                if old_shapes:
                    old_index = _SpatialIndex(tuple(old_shapes), policy.gap_mm)
            positions = {_position(pose): [pose] for pose in old}
            fixed_positions = {_position(pose) for pose in fixed}
            for pose in candidates:
                _check_time(deadline)
                key = _position(pose)
                if key not in fixed_positions:
                    positions.setdefault(key, []).append(pose)
            used_uids = {p.uid for p in fixed + old}
            for index, aliases in enumerate(positions.values()):
                _check_time(deadline)
                pose = aliases[0]
                if index < len(old):
                    shape = old_shapes[index]
                    wall = core_relation = "COMPATIBLE"
                    blockers = unresolved = frozenset()
                else:
                    if pose.uid in used_uids:
                        uid = f"repair:{index}:{pose.uid}"
                        while uid in used_uids:
                            _check_time(deadline)
                            uid += ":"
                        pose = replace(pose, uid=uid)
                    used_uids.add(pose.uid)
                    shape = transformed(pose)
                    wall = wall_at(pose, shape)
                    core_relation = "COMPATIBLE"
                    fixed_neighbors = fixed_index.neighbors(shape, metrics) if fixed_index else range(len(fixed))
                    for j in fixed_neighbors:
                        _check_time(deadline)
                        core_relation = _relation(core_relation, pair(fixed[j], pose, fixed_shapes[j], shape))
                    conflicts, unknowns = set(), set()
                    old_neighbors = old_index.neighbors(shape, metrics) if old_index else range(len(old))
                    for j in old_neighbors:
                        _check_time(deadline)
                        verdict = pair(old[j], pose, old_shapes[j], shape)
                        if verdict == "CONFLICT":
                            conflicts.add(old[j].uid)
                        elif verdict == "UNKNOWN":
                            unknowns.add(old[j].uid)
                    blockers, unresolved = frozenset(conflicts), frozenset(unknowns)
                shapes.append(shape)
                nodes.append(BlockerCandidate(pose, tuple(aliases), wall, core_relation, blockers, unresolved))

        edges = None
        if workspace is not None and workspace.mode in ("eager", "reuse"):
            edges = _BoundedCache(workspace.max_entries)
        graph = RepairGraph(
            problem.problem_digest, policy.digest, core.snapshot_digest, ref.snapshot_digest,
            pool.snapshot_digest, identity, target_k, deficits, fixed, old, tuple(nodes),
            reference, geometry, tuple(shapes), profile, edges,
        )
        if workspace is not None and workspace.mode == "eager":
            members = (
                i for i, info in enumerate(graph.candidates)
                if i >= len(old) and "CONFLICT" not in (info.wall, info.core)
            )
            view = _PairView(graph, deadline, metrics)
            for first, second in islice(combinations(members, 2), workspace.max_entries):
                _check_time(deadline)
                view.pair(first, second)
                if metrics is not None:
                    metrics.eager_pairs += 1
        _check_time(deadline)
        if workspace is not None and workspace.mode == "reuse":
            workspace._graph = graph
        return graph
    except _Deadline:
        return None


def _pool_options(graph: RepairGraph) -> tuple[tuple[int, ...], ...]:
    pools = [[] for _ in graph.deficits]
    for i, candidate in enumerate(graph.candidates):
        if "CONFLICT" not in (candidate.wall, candidate.core):
            pools[candidate.pose.type_index].append(i)
    return tuple(tuple(pool) for pool in pools)


def _evaluate_pair(geometry, profile, metrics, first_pose, second_pose, first, second) -> _Relation:
    if profile is not None:
        return _relation(profile.relation(first_pose, second_pose, first, second, metrics))
    if metrics is not None:
        metrics.geometry_pair_calls += 1
    verdict = _relation(geometry.relation(first, second))
    if metrics is not None:
        metrics.record(verdict)
    return verdict


class _PairView:
    def __init__(self, graph: RepairGraph, deadline: float, metrics: GraphMetrics | None = None):
        self.graph = graph
        self.deadline = deadline
        self.metrics = metrics
        self.rows: _CompactRows | None = None
        self.relations: dict[tuple[int, int], _Relation] = {}
        self.edges = graph._edges
        if self.edges is None and graph._profile is not None:
            self.edges = _BoundedCache(graph._profile.workspace.max_entries)

    def pair(self, a: int, b: int) -> _Relation:
        if self.metrics is not None:
            return self.metrics.pair(lambda: self._pair(a, b))
        return self._pair(a, b)

    def _pair(self, a: int, b: int) -> _Relation:
        a, b = min(a, b), max(a, b)
        graph = self.graph
        metrics = self.metrics
        if a < len(graph.old):
            if metrics is not None:
                metrics.graph_relation_hits += 1
            if b < len(graph.old):
                return "COMPATIBLE"
            uid = graph.old[a].uid
            if uid in graph.candidates[b].blockers:
                return "CONFLICT"
            if uid in graph.candidates[b].unresolved:
                return "UNKNOWN"
            return "COMPATIBLE"
        if self.rows is not None and all(
            "CONFLICT" not in (graph.candidates[i].wall, graph.candidates[i].core) for i in (a, b)
        ):
            if metrics is not None:
                metrics.graph_relation_hits += 1
            bit = 1 << b
            if self.rows.conflicts[a] & bit:
                return "CONFLICT"
            if self.rows.unresolved[a] & bit:
                return "UNKNOWN"
            return "COMPATIBLE"
        key = (a, b)
        result = self.edges.get(key) if self.edges is not None else self.relations.get(key)
        if result is not None:
            if metrics is not None:
                metrics.edge_cache_hits += 1
            return result
        _check_time(self.deadline)
        result = _evaluate_pair(
            graph._geometry, graph._profile, metrics, graph.candidates[a].pose,
            graph.candidates[b].pose, graph._shapes[a], graph._shapes[b],
        )
        if self.edges is not None:
            self.edges.put(key, result)
        else:
            self.relations[key] = result
        return result


def _compact_rows(view: _PairView, options: tuple[tuple[int, ...], ...]) -> _CompactRows | None:
    """Materialize only relations among eligible new positions, or fall back."""
    started = perf_counter_ns()
    graph, metrics = view.graph, view.metrics
    profile = graph._profile
    workspace = None
    if profile is not None and profile.workspace.mode == "compact":
        if profile.primitive_scope == profile.workspace._primitive_scope:
            workspace = profile.workspace
    vertex_limit, pair_limit = workspace._compact_limits if workspace else (COMPACT_MAX_VERTICES, COMPACT_MAX_PAIRS)
    # Reserve most of the current search budget for branch-and-bound.
    now = monotonic()
    deadline = now + (view.deadline - now) / 4
    check = partial(_check_time, deadline)
    rows = None
    try:
        if len(graph.candidates) > vertex_limit:
            if metrics is not None:
                metrics.compact_fallback_reason = "vertex_limit"
            return None
        check()
        members = sorted(i for pool in options for i in pool if i >= len(graph.old))
        key = (
            graph.problem_digest, graph.policy_digest, len(graph.candidates),
            tuple((i, _pose_key(graph.candidates[i].pose)) for i in members),
        ) if workspace is not None else None
        check()
        if workspace is not None and workspace._compact is not None and workspace._compact[0] == key:
            rows = workspace._compact[1]
            if metrics is not None:
                metrics.compact_cache_hits += 1
            return rows

        from .search_geometry import SearchGeometry

        conflicts = [0] * len(graph.candidates)
        unresolved = [0] * len(graph.candidates)
        conflict_edges = unknown_edges = checked = 0
        pruned_before = metrics.spatial_index_prunes if metrics is not None else 0
        pairs = combinations(members, 2)
        if type(graph._geometry) is SearchGeometry:
            pairs = _nearby_pairs(graph._shapes, members, graph._geometry._gap, check, metrics)
        try:
            for a, b in pairs:
                check()
                if checked == pair_limit:
                    if metrics is not None:
                        metrics.compact_fallback_reason = "pair_limit"
                    return None
                checked += 1
                evaluate = partial(
                    _evaluate_pair, graph._geometry, profile, metrics, graph.candidates[a].pose,
                    graph.candidates[b].pose, graph._shapes[a], graph._shapes[b],
                )
                verdict = metrics.pair(evaluate) if metrics is not None else evaluate()
                if verdict == "CONFLICT":
                    conflict_edges += 1
                    conflicts[a] |= 1 << b
                    conflicts[b] |= 1 << a
                elif verdict == "UNKNOWN":
                    unknown_edges += 1
                    unresolved[a] |= 1 << b
                    unresolved[b] |= 1 << a
            check()
        finally:
            if metrics is not None:
                metrics.compact_pair_checks += checked
                metrics.compact_box_prunes += metrics.spatial_index_prunes - pruned_before
        rows = _CompactRows(tuple(conflicts), tuple(unresolved), len(members), conflict_edges, unknown_edges)
        if workspace is not None:
            workspace._compact = key, rows
        return rows
    except _Deadline:
        if metrics is not None:
            metrics.compact_fallback_reason = "preprocessing_deadline"
        return None
    finally:
        if metrics is not None:
            metrics.compact_build_ns += perf_counter_ns() - started
            if rows is None:
                metrics.compact_fallbacks += 1
            else:
                rows.record(metrics)


@dataclass(frozen=True, slots=True)
class _Node:
    selected: tuple[int, ...]
    deficits: tuple[int, ...]
    options: tuple[tuple[int, ...], ...]
    kept_old: int
    relation: _Relation


def _children(view: _PairView, node: _Node, index: int) -> Iterator[_Node]:
    metrics = view.metrics
    for offset, candidate in enumerate(node.options[index]):
        _check_time(view.deadline)
        if metrics is not None:
            metrics.search_branches += 1
        info = view.graph.candidates[candidate]
        relation = _relation(node.relation, info.wall, info.core)
        for selected in node.selected:
            _check_time(view.deadline)
            relation = _relation(relation, view.pair(selected, candidate))
            if relation == "CONFLICT":
                break
        if relation != "CONFLICT":
            deficits = list(node.deficits)
            deficits[index] -= 1
            options = list(node.options)
            options[index] = options[index][offset + 1:] if deficits[index] else ()
            yield _Node(
                (*node.selected, candidate), tuple(deficits), tuple(options),
                node.kept_old + (candidate < len(view.graph.old)), relation,
            )
        elif metrics is not None:
            metrics.search_conflict_prunes += 1


def _search(
    view: _PairView, start: _Node, *, min_kept: int,
) -> tuple[_SearchStatus, tuple[int, ...]]:
    """Quota combinations in MRV order. Unknown constraints relax the proof."""
    unknown = False
    metrics = view.metrics
    stack = [iter((start,))]
    while stack:
        _check_time(view.deadline)
        node = next(stack[-1], None)
        if node is None:
            stack.pop()
            continue
        if metrics is not None:
            metrics.search_nodes += 1
            metrics.search_max_depth = max(metrics.search_max_depth, len(stack) - 1)
        if any(len(pool) < need for pool, need in zip(node.options, node.deficits)):
            if metrics is not None:
                metrics.search_quota_prunes += 1
            continue
        old_upper = node.kept_old + sum(
            min(need, sum(i < len(view.graph.old) for i in pool))
            for need, pool in zip(node.deficits, node.options) if need
        )
        if old_upper < min_kept:
            if metrics is not None:
                metrics.search_keep_prunes += 1
            continue
        types = (i for i, need in enumerate(node.deficits) if need)
        index = min(types, key=lambda i: len(node.options[i]) - node.deficits[i], default=None)
        if index is None:
            if node.relation == "COMPATIBLE":
                _check_time(view.deadline)
                return "SAT", node.selected
            unknown = True
            if metrics is not None:
                metrics.search_unresolved_completions += 1
        else:
            stack.append(_children(view, node, index))
    _check_time(view.deadline)
    return ("UNKNOWN" if unknown else "UNSAT"), ()


@dataclass(frozen=True, slots=True)
class _QuorumNode:
    selected: tuple[int, ...]
    deficits: tuple[int, ...]
    options: tuple[int, ...]
    possible_old: int
    certified_old: int
    certain: bool
    unresolved_new: int = 0


class _QuorumSearch:
    """Branch on new poses, retaining old poses by per-type quota.

    The reference has already certified every old-old pair. After fixing a
    set of new poses, old poses within each type are interchangeable for
    filling its remaining quota, subject only to their edges to the new set.
    Bitsets keep the possible and certified old pools separate.
    """

    def __init__(self, view: _PairView, options: tuple[tuple[int, ...], ...]):
        self.view = view
        self.metrics = view.metrics
        self.rows = view.rows
        self.unary_unknown = 0
        graph = view.graph
        old_count = len(graph.old)
        old_indices = {pose.uid: i for i, pose in enumerate(graph.old)}
        self.old_by_type = [0] * len(options)
        self.new_edges: dict[int, tuple[int, int, bool]] = {}
        new_by_type = [0] * len(options)
        for kind, pool in enumerate(options):
            for i in pool:
                _check_time(view.deadline)
                if i < old_count:
                    self.old_by_type[kind] |= 1 << i
                elif graph.deficits[kind]:
                    info = graph.candidates[i]
                    blocked = sum(1 << old_indices[uid] for uid in info.blockers)
                    unresolved = sum(1 << old_indices[uid] for uid in info.unresolved)
                    self.new_edges[i] = blocked, unresolved, info.wall == info.core == "COMPATIBLE"
                    if self.rows is not None and not self.new_edges[i][2]:
                        self.unary_unknown |= 1 << i
                    new_by_type[kind] |= 1 << i
        old_mask = (1 << old_count) - 1
        self.start = _QuorumNode((), graph.deficits, tuple(new_by_type), old_mask, old_mask, True)
        self.target_size = sum(graph.deficits)
        # Retain only bounded rows of pair conflicts observed within this solve.
        self.conflicts: _BoundedCache[int, int] = _BoundedCache(256)

    def _required_type(
        self, node: _QuorumNode, old_mask: int, min_kept: int, allowed_new: int = -1,
    ) -> int | Literal["pruned"] | None:
        old_upper = 0
        tightest = None
        for kind, need in enumerate(node.deficits):
            if not need:
                continue
            old = (old_mask & self.old_by_type[kind]).bit_count()
            old_upper += min(old, need)
            if old >= need:
                continue
            new = (node.options[kind] & allowed_new).bit_count()
            slack = new + old - need
            if slack < 0:
                if self.metrics is not None:
                    self.metrics.search_quota_prunes += 1
                return "pruned"
            rank = (slack, new, kind)
            if tightest is None or rank < tightest:
                tightest = rank
        if old_upper < min_kept:
            if self.metrics is not None:
                self.metrics.search_keep_prunes += 1
            return "pruned"
        return None if tightest is None else tightest[2]

    def _children(self, node: _QuorumNode, kind: int, min_kept: int, allowed_new: int) -> Iterator[_QuorumNode]:
        metrics = self.metrics
        if self.target_size - len(node.selected) <= min_kept:
            if metrics is not None:
                metrics.search_keep_prunes += 1
            return
        remaining = node.options[kind] & allowed_new
        deficits = list(node.deficits)
        deficits[kind] -= 1
        next_deficits = tuple(deficits)
        next_need = next_deficits[kind]
        old_in_type = self.old_by_type[kind]
        old_type_upper = (node.possible_old & old_in_type).bit_count() if self.rows is not None else 0
        while remaining:
            _check_time(self.view.deadline)
            bit = remaining & -remaining
            remaining ^= bit
            if self.rows is not None and old_type_upper + remaining.bit_count() < next_need:
                if metrics is not None:
                    metrics.search_quota_prunes += 1
                break
            candidate = bit.bit_length() - 1
            if metrics is not None:
                metrics.search_branches += 1
            blocked, unresolved, unary_ok = self.new_edges[candidate]
            possible = node.possible_old & ~blocked
            if possible.bit_count() < min_kept:
                if metrics is not None:
                    metrics.search_keep_prunes += 1
                continue
            if next_need and (possible & old_in_type).bit_count() + remaining.bit_count() < next_need:
                if metrics is not None:
                    metrics.search_quota_prunes += 1
                continue
            certain = node.certain and unary_ok
            unresolved_new = node.unresolved_new
            if self.rows is not None:
                # Every previously selected row already filtered its known
                # conflicts from these options. UNKNOWN remains available for
                # a relaxed completion and may only invalidate certification.
                known_conflicts = self.rows.conflicts[candidate]
                certain &= not (unresolved_new & bit)
                unresolved_new |= self.rows.unresolved[candidate]
                if metrics is not None:
                    metrics.compact_search_extensions += 1
            else:
                compatible, certain, known_conflicts = self._lazy_check(node, candidate, bit, certain)
                if not compatible:
                    if metrics is not None:
                        metrics.search_conflict_prunes += 1
                    continue
            # The suffix owns combinations whose first remaining member of
            # this type is this candidate, even when MRV switches types next.
            options = list(node.options)
            options[kind] = remaining
            for i, need in enumerate(next_deficits):
                keep = options[i] & ~known_conflicts if need else 0
                if need and metrics is not None:
                    metrics.search_forward_prunes += (options[i] ^ keep).bit_count()
                options[i] = keep
            yield _QuorumNode(
                (*node.selected, candidate), next_deficits, tuple(options), possible,
                node.certified_old & ~(blocked | unresolved), certain, unresolved_new,
            )

    def _lazy_check(self, node: _QuorumNode, candidate: int, bit: int, certain: bool) -> tuple[bool, bool, int]:
        known_conflicts = self.conflicts.get(candidate) or 0
        for selected in node.selected:
            _check_time(self.view.deadline)
            selected_bit = 1 << selected
            if known_conflicts & selected_bit:
                return False, certain, known_conflicts
            relation = self.view.pair(selected, candidate)
            if relation == "CONFLICT":
                self.conflicts.put(candidate, known_conflicts | selected_bit)
                self.conflicts.put(selected, (self.conflicts.get(selected) or 0) | bit)
                return False, certain, known_conflicts
            certain &= relation == "COMPATIBLE"
        return True, certain, known_conflicts

    def search(self, *, min_kept: int) -> tuple[_SearchStatus, tuple[int, ...]]:
        unknown = False
        metrics = self.metrics
        stack = [iter((self.start,))]
        while stack:
            _check_time(self.view.deadline)
            node = next(stack[-1], None)
            if node is None:
                stack.pop()
                continue
            if metrics is not None:
                metrics.search_nodes += 1
                metrics.search_max_depth = max(metrics.search_max_depth, len(stack) - 1)
            if unknown and not node.certain:
                continue
            old_mask = node.certified_old if unknown else node.possible_old
            certified_new = ~(node.unresolved_new | self.unary_unknown)
            allowed_new = certified_new if unknown else -1
            kind = self._required_type(node, old_mask, min_kept, allowed_new)
            if kind is None:
                # The possible old pools provide a relaxed completion. Check
                # whether the certified pools can fill it, or require more new
                # poses to reach a certified completion.
                if node.certain:
                    kind = self._required_type(node, node.certified_old, min_kept, certified_new)
                    if kind is None:
                        kept = []
                        for need, positions in zip(node.deficits, self.old_by_type):
                            available = positions & node.certified_old
                            for _ in range(need):
                                _check_time(self.view.deadline)
                                bit = available & -available
                                kept.append(bit.bit_length() - 1)
                                available ^= bit
                        return "SAT", (*sorted(kept), *node.selected)
                unknown = True
                allowed_new = certified_new
                if metrics is not None:
                    metrics.search_unresolved_completions += 1
                if not node.certain:
                    continue
            if kind != "pruned":
                stack.append(self._children(node, kind, min_kept, allowed_new))
        _check_time(self.view.deadline)
        return ("UNKNOWN" if unknown else "UNSAT"), ()


def _scope(graph: RepairGraph, method: Literal["D4", "D5"], max_removed: int, use_capacity: bool) -> RepairScope:
    if type(max_removed) is not int or max_removed < 0:
        raise ContractError("invalid old-position budget")
    return RepairScope(
        graph.digest, graph.problem_digest, graph.policy_digest, graph.fixed_digest,
        graph.reference_digest, graph.pool_digest, graph.target_k, graph.deficits,
        method, max_removed, use_capacity,
    )


def _selection(
    graph: RepairGraph, scope: RepairScope, selected: tuple[int, ...], deadline: float,
) -> RepairResult:
    kept = set(selected)
    removed = tuple(p.uid for i, p in enumerate(graph.old) if i not in kept)
    poses = graph.fixed + tuple(graph.candidates[i].pose for i in selected)
    _check_time(deadline)
    return RepairResult(scope, "SAT", "checked_assignment", poses, removed)


def _old_surplus(graph: RepairGraph) -> int:
    counts = [0] * len(graph.deficits)
    for pose in graph.old:
        counts[pose.type_index] += 1
    return sum(max(count - need, 0) for count, need in zip(counts, graph.deficits))


def _capacity(
    graph: RepairGraph, scope: RepairScope, view: _PairView, options: tuple[tuple[int, ...], ...],
) -> CapacityResult | None:
    members = tuple(i for pool, need in zip(options, graph.deficits) if need for i in pool)
    # Keep the optional, deadline-cooperative preprocessing small. The flow
    # ignores the old-position budget and edges between different cliques.
    if (
        len(members) > 64 or not 1 < sum(n > 0 for n in graph.deficits)
        or any(graph.candidates[i].wall != "COMPATIBLE" or graph.candidates[i].core != "COMPATIBLE"
               for i in members)
    ):
        return None
    cliques: list[list[int]] = []
    for local, member in enumerate(members):
        _check_time(view.deadline)
        for clique in cliques:
            if all(view.pair(members[other], member) == "CONFLICT" for other in clique):
                clique.append(local)
                break
        else:
            cliques.append([local])
    if all(len(clique) == 1 for clique in cliques):
        return None
    edges = frozenset(pair for clique in cliques for pair in combinations(clique, 2))
    capacity_scope = CapacityScope(
        graph.problem_digest, graph.policy_digest, graph.fixed_digest,
        _digest([graph.digest, members]), scope.digest, graph.target_k, graph.deficits,
    )
    _check_time(view.deadline)
    result = quota_capacity(
        capacity_scope, tuple(graph.candidates[i].pose.type_index for i in members),
        tuple(tuple(clique) for clique in cliques), edges,
    )
    _check_time(view.deadline)
    return result


def solve_d5_fixed_pool(
    graph: RepairGraph, *, max_removed: int, deadline: float, use_capacity: bool = False,
    metrics: GraphMetrics | None = None, search_strategy: D5SearchStrategy = "ordered",
) -> RepairResult:
    """Select at exact quotas, seeking minimum old loss within this pool.

    The strategies certify the same domain. They may choose different
    equivalent assignments and can exhaust a deadline at different points.
    """
    if search_strategy not in D5_SEARCH_STRATEGIES:
        raise ContractError("invalid D5 search strategy")
    with phase(metrics):
        return _solve_d5_fixed_pool(graph, max_removed, deadline, use_capacity, metrics, search_strategy)


def _solve_d5_fixed_pool(graph, max_removed, deadline, use_capacity, metrics, search_strategy) -> RepairResult:
    scope = _scope(graph, "D5", max_removed, use_capacity)
    try:
        _check_time(deadline)
        if graph.reference != "COMPATIBLE":
            return RepairResult(scope, "UNKNOWN", "reference_not_clean")
        lower = _old_surplus(graph)
        if any(n < 0 for n in graph.deficits) or lower > max_removed:
            return RepairResult(scope, "UNSAT", "quota_or_old_budget")
        options = _pool_options(graph)
        view = _PairView(graph, deadline, metrics)
        if search_strategy == "compact":
            view.rows = _compact_rows(view, options)
        if use_capacity:
            capacity = _capacity(graph, scope, view, options)
            if capacity is not None and capacity.status == "CUT_UNSAT":
                return RepairResult(scope, "UNSAT", "capacity_cut", capacity=capacity)

        if search_strategy in ("quorum", "compact"):
            search = _QuorumSearch(view, options).search
        else:
            start = _Node((), graph.deficits, options, 0, "COMPATIBLE")
            search = partial(_search, view, start)
        status = "UNSAT"
        for loss in range(lower, min(max_removed, len(graph.old)) + 1):
            if metrics is not None:
                metrics.search_keep_rounds += 1
            status, selected = search(min_kept=len(graph.old) - loss)
            if status == "SAT":
                return _selection(graph, scope, selected, deadline)
        # The last iteration includes the entire domain of earlier ones.
        return RepairResult(
            scope, status, "unresolved_geometry" if status == "UNKNOWN" else "exhausted_pool",
        )
    except _Deadline:
        return RepairResult(scope, "UNKNOWN", "deadline")


def run_d5(
    problem: Problem, *, target_k: int, deadline: float, seed: int, source: tuple[Pose, ...] = (),
    search_strategy: D5SearchStrategy = "ordered", metrics: GraphMetrics | None = None,
    workspace: GraphWorkspace | None = None, build_metrics: GraphMetrics | None = None,
) -> tuple[Pose, ...]:
    """Return an exact-target candidate, or empty; metrics cover fixed-pool search."""
    from .repair import _run

    if search_strategy not in D5_SEARCH_STRATEGIES:
        raise ContractError("invalid D5 search strategy")
    solve = partial(solve_d5_fixed_pool, search_strategy=search_strategy, metrics=metrics)
    return _run(problem, target_k, deadline, seed, source, solve, workspace=workspace, build_metrics=build_metrics)
