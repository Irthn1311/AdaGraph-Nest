"""Reduce the explicit pool on build-timeout cases and retain its narrower scope."""

from collections import defaultdict
import json
from pathlib import Path
import sys
from time import monotonic, perf_counter

from adagraph_nest.r07.finite import _Deadline, build_repair_graph, solve_d5_fixed_pool
from adagraph_nest.r07.graph_profiles import GraphMetrics, GraphWorkspace
from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.repair import _generated_pool, solve_d4_fixed_pool
from adagraph_nest.r07.search_geometry import SearchGeometry
from adagraph_nest.r07.state import GeometryPolicy
from adagraph_nest.r07.v05_bottleneck import diagnose_fixed_pool
from adagraph_nest.r07.verifier import verify_bytes


def thin_pool(pool, cap):
    groups = defaultdict(list)
    for pose in pool:
        groups[pose.type_index].append(pose)
    if not groups:
        return ()
    base, extra = divmod(cap, len(groups))
    selected = []
    for ordinal, (_, group) in enumerate(sorted(groups.items())):
        count = min(len(group), base + int(ordinal < extra))
        selected.extend(group[index * len(group) // count] for index in range(count))
    return tuple(selected)


def small_study(row, source, destination):
    problem = parse(Path(row["input_path"]).read_bytes())
    snapshot = json.loads(source.read_bytes())
    poses = tuple(Pose(**pose) for pose in snapshot["poses"])
    checked = verify_bytes(problem, serialize(problem, poses))
    if checked.verdict != "VALID" or checked.byte_sha256 != row["output_sha256"] or checked.n != row["n"]:
        raise ValueError("bounded replay source bytes do not reconcile")
    target = row["n"] + 1
    policy = GeometryPolicy("sheet", (0, 0, problem.L, problem.W))
    begin = perf_counter()
    try:
        full = _generated_pool(problem, policy, SearchGeometry(problem, policy), poses, target, monotonic() + 7, 131)
    except _Deadline:
        return {"status": "sample_generation_timeout"}
    pool = thin_pool(full, 80)
    result = {"status": "sample_build_timeout", "n": row["n"], "target": target, "pool_size": len(pool),
              "full_pool_size": len(full), "generation_seconds": perf_counter() - begin}

    def build(metrics):
        return build_repair_graph(problem, policy, target_k=target, deadline=monotonic() + 16,
                                  old=poses, candidates=pool, workspace=GraphWorkspace("spatial"), metrics=metrics)

    metrics = GraphMetrics()
    graph = build(metrics)
    result["build_seconds"] = metrics.wall_ns / 1e9
    if graph is None:
        return result
    begin = perf_counter()
    assessment = diagnose_fixed_pool(graph, max_removed=2, deadline=monotonic() + 4,
                                    generation={"limits_hit": ["stratified_thin_pool_80", "right_angle_grid"]})
    result.update(status="finite_sample_study", diagnosis=assessment.as_dict(), diagnosis_seconds=perf_counter() - begin)
    outcomes = {}
    for name, solver, options in (("D4", solve_d4_fixed_pool, {}), ("D5-quorum", solve_d5_fixed_pool, {"search_strategy": "quorum"})):
        metrics = GraphMetrics()
        clean = build(metrics)
        if clean is None:
            outcomes[name] = {"status": "build_timeout", "rebuild_seconds": metrics.wall_ns / 1e9}
            continue
        if clean.digest != graph.digest:
            raise ValueError("bounded comparison changed domain between engines")
        search_started = perf_counter()
        repair = solver(clean, max_removed=2, deadline=monotonic() + 4, **options)
        search_seconds = perf_counter() - search_started
        token = None
        verify_started = perf_counter()
        if repair.status == "SAT":
            raw = serialize(problem, repair.poses)
            token = verify_bytes(problem, raw)
            if token.verdict == "VALID":
                destination.with_suffix(f".{name}.candidate.json").write_bytes(raw)
        outcomes[name] = {"status": repair.status, "reason": repair.reason, "scope_digest": repair.scope.digest,
                          "rebuild_seconds": metrics.wall_ns / 1e9, "search_seconds": search_seconds,
                          "verify_seconds": perf_counter() - verify_started, "verdict": None if token is None else token.verdict,
                          "verified_n": None if token is None or token.verdict != "VALID" else token.n}
    result["outcomes"] = outcomes
    return result


def replay(stage):
    root = stage.parent.parent
    sys.path.insert(0, str(root / "worktrees/v05-integration/scripts/r07"))
    from v05_diagnosis_replay import read_lines, source

    directory = stage / "diagnosis"
    baseline = read_lines(root / "experiments/V04/holdout-120-results/runs.jsonl")
    active = read_lines(stage / "competitive-120-results/runs.jsonl")
    by_key = {(row["case_id"], row["seed"]): row for row in baseline + active
              if row["status"] == "valid" and row["arm_id"] in {"D6-ils-warm", "v04-ils-warm"}}
    for path in sorted(directory.glob("study-[0-9][0-9].json")):
        original = json.loads(path.read_bytes())
        if original["status"] != "build_timeout":
            continue
        destination = directory / f"{path.stem}-sample80.json"
        if destination.exists():
            continue
        row = by_key[original["case"], original["seed"]]
        comparison = small_study(row, source(row), destination)
        comparison.update(upper=original["upper"], paired_original_artifact=path.name)
        destination.write_text(json.dumps(comparison, indent=2) + "\n", encoding="utf-8")
        print(destination.name, comparison["status"], flush=True)
