"""Per-fixture instrumentation for matched fixed-pool graph ablations."""

from dataclasses import asdict
from time import perf_counter_ns
from typing import Literal
import tracemalloc

from .finite import D5SearchStrategy, _Deadline, _check_time, build_repair_graph, solve_d5_fixed_pool
from .graph_profiles import GraphMetrics, GraphWorkspace
from .problem import ContractError, Pose, Problem, serialize
from .repair import _generated_pool, solve_d4_fixed_pool
from .search_geometry import SearchGeometry
from .state import GeometryPolicy
from .verifier import VerificationProfile, verify_bytes


def profile_graph_fixture(
    problem: Problem,
    policy: GeometryPolicy,
    *,
    target_k: int,
    max_removed: int,
    deadline: float,
    fixed: tuple[Pose, ...] = (),
    old: tuple[Pose, ...] = (),
    candidates: tuple[Pose, ...] | None = None,
    workspace: GraphWorkspace | None = None,
    search_strategy: D5SearchStrategy = "ordered",
    method: Literal["D4", "D5"] = "D5",
    seed: int = 0,
    revision: int = 0,
    use_capacity: bool = False,
    track_allocations: bool = False,
) -> dict:
    """Run one fixture and return a JSON-serializable record.

    Pass an ordered pool explicitly for matched runs. With candidates=None
    use the production pool generator with the supplied reference and seed.
    The deadline covers generation, build and search. SAT assignments get
    serialized and checked by the byte verifier in the same process, timed
    separately. Allocation tracing adds overhead, covers Python allocations
    only, and measures allocations made after tracing starts.
    """
    if method not in ("D4", "D5") or (method == "D4" and use_capacity):
        raise ContractError("invalid graph diagnostic method or capacity option")
    if track_allocations and tracemalloc.is_tracing():
        raise ContractError("graph diagnostic requires ownership of allocation tracing")
    if track_allocations:
        tracemalloc.start()
    try:
        report = _profile(
            problem, policy, target_k, max_removed, deadline, fixed, old, candidates,
            workspace, search_strategy, method, seed, revision, use_capacity,
        )
        if track_allocations:
            current, peak = tracemalloc.get_traced_memory()
            report["python_allocations"] = {"current_bytes": current, "peak_bytes": peak}
        return report
    finally:
        if track_allocations:
            tracemalloc.stop()


def _profile(
    problem, policy, target_k, max_removed, deadline, fixed, old, candidates,
    workspace, search_strategy, method, seed, revision, use_capacity,
):
    build, search = GraphMetrics(), GraphMetrics()
    report = {
        "problem_digest": problem.problem_digest, "policy_digest": policy.digest,
        "target_k": target_k, "max_removed": max_removed, "revision": revision,
        "method": method, "search_strategy": search_strategy if method == "D5" else None,
        "graph_mode": workspace.mode if workspace is not None else "reference",
        "use_capacity": use_capacity, "fixed_count": len(fixed), "old_count": len(old),
        "generation": {"seed": seed if candidates is None else None, "wall_ns": 0},
        "verification": None, "serialize_ns": None, "component_sizes": None,
        "python_allocations": None, "status": "UNKNOWN",
    }
    if candidates is None:
        started = perf_counter_ns()
        try:
            _check_time(deadline)
            candidates = _generated_pool(
                problem, policy, SearchGeometry(problem, policy), (*fixed, *old),
                target_k, deadline, seed,
            )
        except _Deadline:
            report["reason"] = "generation_deadline"
        finally:
            report["generation"]["wall_ns"] = perf_counter_ns() - started
    if candidates is not None:
        report["input_count"] = len(candidates)
        graph = build_repair_graph(
            problem, policy, target_k=target_k, deadline=deadline, fixed=fixed, old=old,
            candidates=candidates, workspace=workspace, metrics=build, revision=revision,
        )
        if graph is None:
            report["reason"] = "build_deadline"
        else:
            spec = dict(max_removed=max_removed, deadline=deadline, metrics=search)
            if method == "D4":
                result = solve_d4_fixed_pool(graph, **spec)
            else:
                result = solve_d5_fixed_pool(graph, search_strategy=search_strategy, use_capacity=use_capacity, **spec)
            report.update(
                graph_digest=graph.digest, pool_digest=graph.pool_digest, scope_digest=result.scope.digest,
                candidate_count=len(graph.candidates), status=result.status, reason=result.reason,
                removed_old=list(result.removed_old),
            )
            if result.status == "SAT":
                started = perf_counter_ns()
                raw = serialize(problem, result.poses)
                report["serialize_ns"] = perf_counter_ns() - started
                verification = VerificationProfile()
                started = perf_counter_ns()
                verified = verify_bytes(problem, raw, profile=verification)
                report["verification"] = asdict(verified) | {
                    "wall_ns": perf_counter_ns() - started, "profile": asdict(verification),
                }
                if verified.wa_interval is not None:
                    report["verification"]["wa_interval"] = [str(value) for value in verified.wa_interval]
    report["build"] = asdict(build) | {"non_pair_ns": build.non_pair_ns}
    report["search"] = asdict(search) | {"non_pair_ns": search.non_pair_ns}
    if workspace is not None:
        report["cache"] = {"primitive_entries": len(workspace._primitives.entries)}
        if workspace._compact is not None and search.compact_mask_bytes:
            report["component_sizes"] = list(workspace._compact[1].component_sizes())
    else:
        report["cache"] = None
    return report
