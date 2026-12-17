"""Opt-in quota diagnosis for a single frozen R0.7 repair graph.

Certificates apply to the recorded finite branch. Recommendations are search
hints. Existing finite search and independent byte verification still apply.
"""

from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from hashlib import sha256
from itertools import combinations
import json
from typing import Any

from .capacity import CapacityResidual, CapacityScope, quota_capacity
from .finite import RepairGraph, _Deadline, _PairView, _check_time, build_repair_graph
from .problem import CONTRACT_VERSION, ContractError, Pose, Problem
from .state import GeometryPolicy, _digest


VERSION = 1
MAX_CAPACITY_CANDIDATES = 64


@dataclass(frozen=True, slots=True)
class BottleneckScope:
    graph_digest: str
    problem_digest: str
    policy_digest: str
    fixed_digest: str
    reference_digest: str
    pool_digest: str
    target_k: int
    deficits: tuple[int, ...]
    max_removed: int

    @classmethod
    def from_graph(cls, graph: RepairGraph, max_removed: int) -> "BottleneckScope":
        return cls(
            graph.digest, graph.problem_digest, graph.policy_digest, graph.fixed_digest,
            graph.reference_digest, graph.pool_digest, graph.target_k, graph.deficits, max_removed,
        )

    @property
    def digest(self) -> str:
        return _digest([CONTRACT_VERSION, "quota-bottleneck", VERSION, asdict(self)])

    def branch_digest(self, branch: str) -> str:
        return _digest([self.digest, branch])


@dataclass(frozen=True, slots=True)
class BottleneckFinding:
    reason: str
    branch: str
    scope_digest: str
    finite_certificate_digest: str | None
    _evidence_json: str

    @property
    def evidence(self) -> dict[str, Any]:
        return json.loads(self._evidence_json)

    def summary(self) -> dict[str, Any]:
        return {
            "reason": self.reason,
            "branch": self.branch,
            "scope_digest": self.scope_digest,
            "finite_certificate_digest": self.finite_certificate_digest,
        }

    def as_dict(self) -> dict[str, Any]:
        return self.summary() | {"evidence": self.evidence}


@dataclass(frozen=True, slots=True)
class BottleneckRecommendation:
    role: str
    action: str
    type_indices: tuple[int, ...] = ()
    old_uids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BottleneckDiagnosis:
    scope: BottleneckScope
    reason: str
    findings: tuple[BottleneckFinding, ...]
    recommendation: BottleneckRecommendation
    _baseline_json: str
    _generation_json: str
    max_capacity_candidates: int

    @property
    def count_baseline(self) -> dict[str, Any]:
        return json.loads(self._baseline_json)

    @property
    def receipt_digest(self) -> str:
        return _json_digest(self._payload())

    def _payload(self) -> dict[str, Any]:
        return {
            "version": VERSION,
            "scope": asdict(self.scope) | {"digest": self.scope.digest},
            "reason": self.reason,
            "findings": [finding.as_dict() for finding in self.findings],
            "recommendation": asdict(self.recommendation),
            "count_baseline": self.count_baseline,
            "generation": json.loads(self._generation_json),
            "max_capacity_candidates": self.max_capacity_candidates,
        }

    def as_dict(self) -> dict[str, Any]:
        """Full JSON-native worker sidecar. The digest covers all other fields."""
        payload = self._payload()
        return json.loads(_json(payload | {"receipt_digest": _json_digest(payload)}))

    def summary(self) -> dict[str, Any]:
        """Bounded handoff fields for consumers that only need guidance."""
        return json.loads(_json({
            "version": VERSION,
            "reason": self.reason,
            "scope_digest": self.scope.digest,
            "graph_digest": self.scope.graph_digest,
            "reference_digest": self.scope.reference_digest,
            "pool_digest": self.scope.pool_digest,
            "target_k": self.scope.target_k,
            "max_removed": self.scope.max_removed,
            "receipt_digest": self.receipt_digest,
            "recommendation": asdict(self.recommendation),
            "findings": [finding.summary() for finding in self.findings],
        }))


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True, allow_nan=False)


def _json_digest(value: Any) -> str:
    return sha256(_json(value).encode("ascii")).hexdigest()


def _finding(
    scope: BottleneckScope, reason: str, branch: str, evidence: dict[str, Any], *, proved: bool = False,
) -> BottleneckFinding:
    branch_digest = scope.branch_digest(branch)
    payload = _json(evidence)
    certificate = _json_digest([branch_digest, reason, evidence]) if proved else None
    return BottleneckFinding(reason, branch, branch_digest, certificate, payload)


def recommend_action(
    diagnosis: BottleneckDiagnosis, graph: RepairGraph, *, max_removed: int | None = None,
) -> BottleneckRecommendation:
    """Read guidance only under the original graph and old-position budget."""
    budget = diagnosis.scope.max_removed if max_removed is None else max_removed
    if type(budget) is not int or diagnosis.scope != BottleneckScope.from_graph(graph, budget):
        raise ContractError("quota diagnosis scope mismatch")
    return diagnosis.recommendation


def diagnose_fixed_source(
    problem: Problem, policy: GeometryPolicy, *, source: tuple[Pose, ...],
    candidates: tuple[Pose, ...], target_k: int, max_removed: int, deadline: float,
    fixed: tuple[Pose, ...] = (), revision: int = 0,
    generation: Mapping[str, Any] | None = None, max_capacity_candidates: int = MAX_CAPACITY_CANDIDATES,
) -> BottleneckDiagnosis | None:
    """Build and diagnose an explicit frozen pool. None means graph build timed out.

    Source poses are optional old positions. Pass the same graph directly to
    diagnose_fixed_pool when a repair worker has already built it.
    """
    graph = build_repair_graph(
        problem, policy, old=source, fixed=fixed, candidates=candidates,
        target_k=target_k, deadline=deadline, revision=revision,
    )
    if graph is None:
        return None
    return diagnose_fixed_pool(
        graph, max_removed=max_removed, deadline=deadline, generation=generation,
        max_capacity_candidates=max_capacity_candidates,
    )


@dataclass(slots=True)
class _CountView:
    old_surplus: tuple[int, ...]
    keep_needs: tuple[int, ...]
    core_options: list[list[int]]
    budget_options: list[list[int]]
    keep_options: list[list[int]]
    release_options: list[list[int]]
    release_cost: dict[int, int]
    unknown_count: int
    wall_conflicts: tuple[int, ...]
    core_conflicts: tuple[int, ...]

    def baseline(self, graph: RepairGraph) -> dict[str, Any]:
        core = tuple(map(len, self.core_options))
        keep = tuple(map(len, self.keep_options))
        # Count-only MRV ranking on the same keep-all branch.
        order = sorted(
            (i for i, need in enumerate(self.keep_needs) if need > 0),
            key=lambda i: (keep[i], i),
        )
        return {
            "status": "counted",
            "candidate_count": len(graph.candidates),
            "fixed_count": len(graph.fixed),
            "old_count": len(graph.old),
            "core_deficits": graph.deficits,
            "keep_all_deficits": self.keep_needs,
            "nonconflicting_core_counts": core,
            "nonconflicting_keep_all_counts": keep,
            "wall_conflicts": self.wall_conflicts,
            "core_conflicts": self.core_conflicts,
            "keep_all_mrv_order": order,
        }


def _count_options(graph: RepairGraph, scope: BottleneckScope, deadline: float) -> _CountView:
    old_types = {pose.uid: pose.type_index for pose in graph.old}
    old_counts = Counter(old_types.values())
    keep_needs = tuple(need - old_counts[i] for i, need in enumerate(graph.deficits))
    surplus = tuple(max(-need, 0) for need in keep_needs)
    ntypes = len(keep_needs)
    quota_release = sum(surplus)
    core, budget, keep, release = ([[] for _ in keep_needs] for _ in range(4))
    wall_conflicts, core_conflicts = [0] * ntypes, [0] * ntypes
    costs = {}
    unknown_count = 0
    for index, candidate in enumerate(graph.candidates):
        _check_time(deadline)
        kind = candidate.pose.type_index
        wall_conflicts[kind] += candidate.wall == "CONFLICT"
        core_conflicts[kind] += candidate.core == "CONFLICT"
        if "CONFLICT" in (candidate.wall, candidate.core):
            continue
        unknown = "UNKNOWN" in (candidate.wall, candidate.core) or bool(candidate.unresolved)
        unknown_count += unknown
        core[kind].append(index)
        blockers_by_type = Counter(old_types[uid] for uid in candidate.blockers)
        cost = quota_release + sum(max(count - surplus[i], 0) for i, count in blockers_by_type.items())
        costs[index] = cost
        if index >= len(graph.old) and not candidate.blockers:
            keep[kind].append(index)
        if cost > scope.max_removed:
            continue
        budget[kind].append(index)
        if candidate.blockers and not unknown:
            release[kind].append(index)
    return _CountView(
        surplus, keep_needs, core, budget, keep, release, costs, unknown_count,
        tuple(wall_conflicts), tuple(core_conflicts),
    )


def _shortage(deficits: tuple[int, ...], options: list[list[int]]) -> tuple[int, ...]:
    return tuple(i for i, need in enumerate(deficits) if len(options[i]) < need)


def _count_evidence(deficits: tuple[int, ...], options: list[list[int]], kinds: tuple[int, ...]) -> dict:
    return {
        "type_indices": kinds,
        "rows": [
            {"type_index": i, "demand": deficits[i], "candidate_indices": options[i],
             "shortage": deficits[i] - len(options[i])}
            for i in kinds
        ],
    }


def _blocker_evidence(graph: RepairGraph, counts: _CountView, index: int) -> dict:
    candidate = graph.candidates[index]
    return {
        "candidate_index": index,
        "type_index": candidate.pose.type_index,
        "candidate_uid": candidate.pose.uid,
        "old_uids": sorted(candidate.blockers),
        "unresolved_old_uids": sorted(candidate.unresolved),
        "min_total_releases": counts.release_cost[index],
    }


def _capacity_findings(
    graph: RepairGraph, scope: BottleneckScope, branch: str, deficits: tuple[int, ...],
    options: list[list[int]], max_candidates: int, deadline: float,
) -> tuple[BottleneckFinding, ...]:
    demand = sum(deficits)
    if not demand:
        return ()
    count = sum(len(pool) for need, pool in zip(deficits, options) if need)
    if count > max_candidates:
        return (_finding(scope, "capacity_candidate_limit", branch, {
            "candidate_count": count, "limit": max_candidates,
        }),)
    members = tuple(sorted(i for need, pool in zip(deficits, options) if need for i in pool))
    view = _PairView(graph, deadline)
    cliques: list[list[int]] = []
    unknown_pairs = 0
    for member in members:
        _check_time(deadline)
        for clique in cliques:
            for other in clique:
                verdict = view.pair(other, member)
                unknown_pairs += verdict == "UNKNOWN"
                if verdict != "CONFLICT":
                    break
            else:
                clique.append(member)
                break
        else:
            cliques.append([member])
    # Include wall/core UNKNOWN as possible members. Only certified conflict
    # edges justify merging, so a cut still bounds this optimistic relaxation.
    local = {member: index for index, member in enumerate(members)}
    partition = tuple(tuple(local[member] for member in clique) for clique in cliques)
    conflicts = frozenset(pair for clique in partition for pair in combinations(clique, 2))
    capacity_scope = CapacityScope(
        graph.problem_digest, graph.policy_digest, graph.reference_digest,
        _digest([graph.pool_digest, members]), scope.branch_digest(branch), graph.target_k, deficits,
    )
    pose_types = tuple(graph.candidates[member].pose.type_index for member in members)
    residual: list[CapacityResidual] = []
    result = quota_capacity(capacity_scope, pose_types, partition, conflicts, capture_residual=residual.append)
    _check_time(deadline)
    evidence = {
        "capacity_scope_digest": result.scope_digest,
        "deficits": deficits,
        "demand": result.demand,
        "flow": result.flow,
        "cliques": cliques,
        "unknown_pairs_seen": unknown_pairs,
    }
    if result.status == "CUT_UNSAT":
        return (_finding(scope, "clique_capacity_shortage", branch, evidence | {
            "cut_capacity": result.cut_capacity,
            "shortage": result.demand - result.flow,
            "type_indices": result.cut_types,
            "cut_cliques": result.cut_cliques,
        }, proved=True),)

    incidences = {
        (pose_types[i], j) for j, clique in enumerate(partition) for i in clique if deficits[pose_types[i]]
    }
    unsupported = sorted(incidences - result.supported)
    if not unsupported and not residual[0].return_paths and not unknown_pairs:
        return ()
    # These paths use the capacity network's node IDs. Unused supported
    # incidences use the return path plus their unused forward arc.
    return (_finding(scope, "residual_support", branch, evidence | {
        "assigned": residual[0].assigned,
        "unsupported": unsupported,
        "return_paths": residual[0].return_paths,
        "node_layout": {"source": 0, "first_type": 1, "first_clique": 1 + len(deficits),
                        "sink": 1 + len(deficits) + len(cliques)},
    }, proved=True),)


def _diagnosis(
    graph: RepairGraph, scope: BottleneckScope, deadline: float, max_candidates: int,
    found: list[BottleneckFinding], baseline: dict[str, Any],
) -> tuple[str, BottleneckRecommendation]:
    _check_time(deadline)
    if graph.reference != "COMPATIBLE":
        found.append(_finding(scope, "reference_not_clean", "replacement", {"reference": graph.reference}))
        return "reference_not_clean", BottleneckRecommendation("source", "refresh_source")

    counts = _count_options(graph, scope, deadline)
    baseline.update(counts.baseline(graph))
    fixed_surplus = tuple(i for i, need in enumerate(graph.deficits) if need < 0)
    old_surplus = tuple(i for i, surplus in enumerate(counts.old_surplus) if surplus)
    if fixed_surplus:
        found.append(_finding(scope, "fixed_quota_surplus", "replacement", {
            "type_indices": fixed_surplus, "deficits": graph.deficits,
        }, proved=True))
        return "fixed_quota_surplus", BottleneckRecommendation("source", "change_fixed_core", fixed_surplus)
    if sum(counts.old_surplus) > scope.max_removed:
        found.append(_finding(scope, "old_quota_surplus", "replacement", {
            "type_indices": old_surplus, "surplus": counts.old_surplus,
            "min_total_releases": sum(counts.old_surplus),
        }, proved=True))
        return "old_quota_surplus", BottleneckRecommendation("repair", "review_release_budget", old_surplus)

    kinds = _shortage(graph.deficits, counts.core_options)
    if kinds:
        found.append(_finding(scope, "candidate_pool_shortage", "replacement",
                              _count_evidence(graph.deficits, counts.core_options, kinds), proved=True))
        return "candidate_pool_shortage", BottleneckRecommendation("generation", "expand_pool", kinds)

    kinds = _shortage(graph.deficits, counts.budget_options)
    if kinds:
        core = _count_evidence(graph.deficits, counts.budget_options, kinds)
        core["quota_surplus"] = counts.old_surplus
        core["excluded_by_budget"] = [
            _blocker_evidence(graph, counts, index) for kind in kinds for index in counts.core_options[kind]
            if counts.release_cost[index] > scope.max_removed
        ]
        found.append(_finding(scope, "old_release_budget_shortage", "replacement", core, proved=True))
        return "old_release_budget_shortage", BottleneckRecommendation("repair", "review_release_budget", kinds)

    keep_kinds = _shortage(counts.keep_needs, counts.keep_options)
    if old_surplus:
        found.append(_finding(scope, "keep_all_quota_surplus", "keep_all", {
            "type_indices": old_surplus, "surplus": counts.old_surplus,
        }, proved=True))
    elif keep_kinds:
        found.append(_finding(scope, "keep_all_candidate_shortage", "keep_all",
                              _count_evidence(counts.keep_needs, counts.keep_options, keep_kinds), proved=True))
    elif not any(counts.keep_needs):
        return "reference_at_target", BottleneckRecommendation("search", "check_reference")
    else:
        found.extend(_capacity_findings(
            graph, scope, "keep_all", counts.keep_needs, counts.keep_options, max_candidates, deadline,
        ))
        cut = next((item for item in found if item.reason == "clique_capacity_shortage"), None)
        if cut is not None:
            keep_kinds = tuple(cut.evidence["type_indices"])

    # The replacement branch relaxes pair selection and the joint net old loss.
    # It is the same branch as keep-all when there are no old positions.
    if graph.old and scope.max_removed:
        new = _capacity_findings(
            graph, scope, "replacement", graph.deficits, counts.budget_options, max_candidates, deadline,
        )
        found.extend(new)
        if new and new[0].reason == "clique_capacity_shortage":
            return new[0].reason, BottleneckRecommendation("generation", "diversify_pool",
                                                          tuple(new[0].evidence["type_indices"]))

    for kind in keep_kinds:
        if counts.release_options[kind]:
            index = min(counts.release_options[kind], key=lambda i: (counts.release_cost[i], i))
            evidence = _blocker_evidence(graph, counts, index)
            found.append(_finding(scope, "exact_old_blockers", "replacement", evidence, proved=True))
            return "exact_old_blockers", BottleneckRecommendation(
                "repair", "try_local_release", (kind,), tuple(evidence["old_uids"]),
            )
    if keep_kinds:
        reason = "clique_capacity_shortage" if any(f.reason == "clique_capacity_shortage" for f in found) else (
            "keep_all_candidate_shortage"
        )
        return reason, BottleneckRecommendation("generation", "diversify_pool", keep_kinds)
    if old_surplus:
        return "keep_all_quota_surplus", BottleneckRecommendation("repair", "try_keep_or_replace", old_surplus)
    if counts.unknown_count:
        found.append(_finding(scope, "unresolved_geometry", "replacement", {
            "candidate_count": counts.unknown_count,
        }))
        return "unresolved_geometry", BottleneckRecommendation("search", "continue_finite")
    for item in found:
        if item.reason == "residual_support" and item.evidence["unsupported"]:
            kinds = tuple(sorted({i for i, _ in item.evidence["unsupported"]}))
            return "residual_support", BottleneckRecommendation("search", "prioritize_supported", kinds)
    return "no_proven_bottleneck", BottleneckRecommendation("search", "continue_finite")


def diagnose_fixed_pool(
    graph: RepairGraph, *, max_removed: int, deadline: float,
    generation: Mapping[str, Any] | None = None,
    max_capacity_candidates: int = MAX_CAPACITY_CANDIDATES,
) -> BottleneckDiagnosis:
    """Inspect the same ordered graph as the finite comparator.

    Pass optional generation provenance as a JSON object. The optional
    `limits_hit` list names observed caps or omitted generation modes. These
    annotations carry no finite certificate. For runtime comparisons give
    each arm matched graph-cache state and charge diagnostic work to its arm.
    """
    if type(max_removed) is not int or max_removed < 0:
        raise ContractError("invalid old-position budget")
    if type(max_capacity_candidates) is not int or not 0 <= max_capacity_candidates <= MAX_CAPACITY_CANDIDATES:
        raise ContractError("invalid diagnosis capacity limit")
    try:
        if generation is not None and not isinstance(generation, Mapping):
            raise TypeError("expected a JSON object")
        generation_json = _json(dict(generation) if generation is not None else {"status": "unreported"})
        limits = json.loads(generation_json).get("limits_hit", [])
        if not isinstance(limits, list) or not all(isinstance(label, str) and label for label in limits):
            raise TypeError("expected generation limit labels")
    except (TypeError, ValueError) as exc:
        raise ContractError("invalid generation provenance") from exc

    scope = BottleneckScope.from_graph(graph, max_removed)
    found: list[BottleneckFinding] = []
    baseline = {"status": "not_counted"}
    try:
        reason, advice = _diagnosis(graph, scope, deadline, max_capacity_candidates, found, baseline)
        _check_time(deadline)
    except _Deadline:
        reason = "diagnosis_deadline"
        advice = BottleneckRecommendation("search", "continue_finite")
        found.append(_finding(scope, reason, "replacement", {}))
    if limits:
        found.append(_finding(scope, "candidate_generation_limited", "replacement", {"limits_hit": limits}))
        if reason == "no_proven_bottleneck":
            reason = "candidate_generation_limited"
    return BottleneckDiagnosis(scope, reason, tuple(found), advice, _json(baseline),
                               generation_json, max_capacity_candidates)
