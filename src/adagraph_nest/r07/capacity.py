"""Clique quota relaxation for a fixed finite pool of individually admissible poses."""

from collections import deque
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
import json
from typing import Callable, Literal

from .problem import CONTRACT_VERSION, ContractError


@dataclass(frozen=True, slots=True)
class CapacityScope:
    problem_digest: str
    policy_digest: str
    fixed_snapshot_digest: str
    pool_digest: str
    branch_digest: str
    target_k: int
    deficits: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class CapacityResult:
    scope_digest: str
    status: Literal["SATURATED", "CUT_UNSAT", "UNKNOWN"]
    demand: int
    flow: int
    cut_capacity: int | None = None
    cut_types: tuple[int, ...] = ()
    cut_cliques: tuple[int, ...] = ()
    supported: frozenset[tuple[int, int]] = frozenset()


@dataclass(frozen=True, slots=True)
class CapacityResidual:
    """Saturating flow witness, with nodes ordered source, types, cliques, sink."""

    assigned: tuple[tuple[int, int], ...]
    return_paths: tuple[tuple[int, int, tuple[int, ...]], ...]


def _path_tree(residual: list[dict[int, int]], source: int, sink: int) -> dict[int, int]:
    parents = {source: source}
    queue = deque([source])
    while queue:
        node = queue.popleft()
        for next_node, room in residual[node].items():
            if room > 0 and next_node not in parents:
                parents[next_node] = node
                if next_node == sink:
                    return parents
                queue.append(next_node)
    return parents


def _components(residual: list[dict[int, int]]) -> list[int]:
    graph = [[v for v, cap in edges.items() if cap > 0] for edges in residual]
    reverse: list[list[int]] = [[] for _ in graph]
    for node, edges in enumerate(graph):
        for neighbor in edges:
            reverse[neighbor].append(node)

    visited: set[int] = set()
    finish = []
    for start in range(len(graph)):
        if start in visited:
            continue
        visited.add(start)
        active = [(start, iter(graph[start]))]
        while active:
            node, edges = active[-1]
            neighbor = next(edges, None)
            if neighbor is None:
                active.pop()
                finish.append(node)
            elif neighbor not in visited:
                visited.add(neighbor)
                active.append((neighbor, iter(graph[neighbor])))

    component = [-1] * len(graph)
    for start in reversed(finish):
        if component[start] >= 0:
            continue
        component[start] = start
        todo = [start]
        while todo:
            for neighbor in reverse[todo.pop()]:
                if component[neighbor] < 0:
                    component[neighbor] = start
                    todo.append(neighbor)
    return component


def quota_capacity(
    scope: CapacityScope,
    pose_types: tuple[int, ...],
    cliques: tuple[tuple[int, ...], ...],
    certified_conflicts: frozenset[tuple[int, int]],
    *,
    augmentation_limit: int | None = None,
    capture_residual: Callable[[CapacityResidual], None] | None = None,
) -> CapacityResult:
    """Compute a cut or support in this relaxation.

    The caller supplies geometry-certified candidate membership and conflicts.
    Pair keys use increasing pool indices, which are bound by pool_digest.
    A saturated flow may still assign conflicting poses from different cliques.
    An optional callback receives the assigned arcs and paths witnessing support
    for unused arcs. The callback is called only on saturation.
    """
    deficits = scope.deficits
    if type(scope.target_k) is not int or scope.target_k < 0:
        raise ContractError("invalid target")
    if any(type(n) is not int or n < 0 for n in deficits):
        raise ContractError("invalid deficits")
    if augmentation_limit is not None and (type(augmentation_limit) is not int or augmentation_limit < 0):
        raise ContractError("invalid flow budget")
    if any(type(i) is not int or not 0 <= i < len(deficits) for i in pose_types):
        raise ContractError("invalid pool type")
    members = [pose for clique in cliques for pose in clique]
    if (
        any(not clique for clique in cliques) or any(type(pose) is not int for pose in members)
        or sorted(members) != list(range(len(pose_types)))
    ):
        raise ContractError("cliques must partition the pool")
    for clique in cliques:
        if any(edge not in certified_conflicts for edge in combinations(sorted(clique), 2)):
            raise ContractError("clique lacks a certified pairwise conflict")
    identity = json.dumps([
        CONTRACT_VERSION, scope.problem_digest, scope.policy_digest, scope.fixed_snapshot_digest,
        scope.pool_digest, scope.branch_digest, scope.target_k, deficits, pose_types, cliques,
    ], ensure_ascii=True, separators=(",", ":")).encode("ascii")
    scope_digest = sha256(identity).hexdigest()

    source = 0
    first_type = 1
    first_clique = first_type + len(deficits)
    sink = first_clique + len(cliques)
    capacity: dict[tuple[int, int], int] = {}
    residual: list[dict[int, int]] = [{} for _ in range(sink + 1)]

    def arc(u: int, v: int, cap: int) -> None:
        capacity[u, v] = cap
        residual[u][v] = cap
        residual[v][u] = 0

    for i, demand in enumerate(deficits):
        arc(source, first_type + i, demand)
    incidences = []
    for j, clique in enumerate(cliques):
        for i in sorted({pose_types[p] for p in clique}):
            arc(first_type + i, first_clique + j, 1)
            incidences.append((i, j))
        arc(first_clique + j, sink, 1)

    required = sum(deficits)
    flow = 0
    while flow < required:
        if augmentation_limit is not None and flow >= augmentation_limit:
            return CapacityResult(scope_digest, "UNKNOWN", required, flow)
        parents = _path_tree(residual, source, sink)
        if sink not in parents:
            cut = sum(cap for (u, v), cap in capacity.items() if u in parents and v not in parents)
            return CapacityResult(
                scope_digest, "CUT_UNSAT", required, flow, cut,
                tuple(i for i in range(len(deficits)) if first_type + i in parents),
                tuple(j for j in range(len(cliques)) if first_clique + j in parents),
            )
        # Every path crosses a unit clique arc.
        node = sink
        while node != source:
            parent = parents[node]
            residual[parent][node] -= 1
            residual[node][parent] += 1
            node = parent
        flow += 1

    components = _components(residual)
    supported = frozenset(
        (i, j) for i, j in incidences
        if not residual[first_type + i][first_clique + j]
        or components[first_type + i] == components[first_clique + j]
    )
    if capture_residual is not None:
        assigned = []
        paths = []
        for i, j in sorted(supported):
            type_node, clique_node = first_type + i, first_clique + j
            if not residual[type_node][clique_node]:
                assigned.append((i, j))
                continue
            parents = _path_tree(residual, clique_node, type_node)
            path = [type_node]
            while path[-1] != clique_node:
                path.append(parents[path[-1]])
            paths.append((i, j, tuple(reversed(path))))
        capture_residual(CapacityResidual(tuple(assigned), tuple(paths)))
    return CapacityResult(scope_digest, "SATURATED", required, flow, supported=supported)
