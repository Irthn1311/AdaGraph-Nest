"""Small serial diagnostics through the reference solver entry points on Windows."""

import argparse
import ctypes as C
from ctypes import wintypes as W
from dataclasses import asdict
from functools import partial, wraps
import os
from pathlib import Path
import sys
from time import monotonic
from unittest.mock import patch

from v062_profile import (
    DEFAULT_MASK, MEMORY, check_affinity, complete_job, digest, invoke, job_metrics, provenance,
    read_json, shape_metrics, summarize, verify_replay, write_json,
)

from adagraph_nest.r07 import repair, runner, v06_dual, v06_dual_packing, v06_packing
from adagraph_nest.r07.continuous import run_d6
from adagraph_nest.r07.d6_ils import D6Profile
from adagraph_nest.r07.finite import run_d5, solve_d5_fixed_pool
from adagraph_nest.r07.graph_profiles import GraphMetrics
from adagraph_nest.r07.isolated_verify import _read_token
from adagraph_nest.r07.phase_profile import PhaseProfile
from adagraph_nest.r07.problem import Pose, empty_output, parse, serialize
from adagraph_nest.r07.v061_factorial import FactorialSolver
from adagraph_nest.r07.v06_host import memory_status
from adagraph_nest.r07.v06_parallel import _exclusive
from adagraph_nest.r07.verifier import VerificationProfile, verify_bytes


SCRIPT = str(Path(__file__).resolve())
THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "RAYON_NUM_THREADS")
SHAPES = {
    "disk": [{"id": "disk", "quantity": 1, "radius": 110}],
    "mixed": [
        {"id": "disk", "quantity": 1, "radius": 110},
        {"id": "piece", "quantity": 1,
         "vertices": [[0, 0], [260, 0], [260, 115], [170, 115], [170, 215], [0, 215]]},
    ],
}


def timed(profile, label, fn):
    @wraps(fn)
    def wrapped(*args, **kw):
        with profile.measure(label):
            return fn(*args, **kw)
    return wrapped


def phase_metrics(phases, prefix=""):
    values = {}
    for name, entry in phases.items():
        values[f"{prefix}{name}_wall_s"] = entry["wall_ns"] / 1e9
        if "process_cpu_ns" in entry:
            values[f"{prefix}{name}_cpu_s"] = entry["process_cpu_ns"] / 1e9
    return values


def process_affinity():
    api = C.WinDLL("kernel32", use_last_error=True)
    api.GetCurrentProcess.argtypes = ()
    api.GetCurrentProcess.restype = W.HANDLE
    api.GetProcessAffinityMask.argtypes = (W.HANDLE, C.POINTER(C.c_size_t), C.POINTER(C.c_size_t))
    api.GetProcessAffinityMask.restype = W.BOOL
    process, system = C.c_size_t(), C.c_size_t()
    if not api.GetProcessAffinityMask(api.GetCurrentProcess(), C.byref(process), C.byref(system)):
        raise C.WinError(C.get_last_error())
    return process.value


def python_action(argv):
    engine, path, target, seed = argv
    target, seed = int(target), int(seed)
    profile = PhaseProfile(True)
    with profile.measure("input"):
        problem = parse(Path(path).read_bytes())
    source = tuple(Pose(f"seed-{i}", i, x, y, 0.0, "synthetic")
                   for i, (x, y) in enumerate(((125, 125), (350, 20))) if i < len(problem.pieces))
    if verify_bytes(problem, serialize(problem, source)).n != 1:
        raise ValueError("synthetic source fails the exact reference check")

    graph, search, d6 = GraphMetrics(), GraphMetrics(), D6Profile()
    arguments = {"target_k": target, "seed": seed, "source": source}
    with profile.measure("engine"):
        deadline = monotonic() + 2
        if engine == "D6":
            poses = run_d6(problem, deadline=deadline, variant="ils", profile=d6, **arguments)
        else:
            build = timed(profile, "build_graph", repair.build_repair_graph)
            pool = timed(profile, "generate_pool", repair._generated_pool)
            d4_search = timed(profile, "pool_search", partial(repair.solve_d4_fixed_pool, metrics=search))
            d5_search = timed(profile, "pool_search", solve_d5_fixed_pool)
            with patch.object(repair, "build_repair_graph", build), patch.object(repair, "_generated_pool", pool):
                if engine == "D4":
                    poses = repair._run(problem, target, deadline, seed, source, d4_search,
                                        build_metrics=graph)
                else:
                    from adagraph_nest.r07 import finite
                    with patch.object(finite, "solve_d5_fixed_pool", d5_search):
                        poses = run_d5(problem, deadline=deadline, metrics=search, build_metrics=graph, **arguments)
    with profile.measure("serialize"):
        raw = serialize(problem, poses) if poses else empty_output()
    verify_geometry = VerificationProfile()
    with profile.measure("verify"):
        token = verify_bytes(problem, raw, profile=verify_geometry)
    if token.verdict != "VALID" or (poses and token.n != target):
        raise ValueError("engine returned a proposal without the exact target verdict")
    report = {"n": token.n, "process_affinity_mask": process_affinity(),
              **shape_metrics(problem, token.n, raw), **phase_metrics(profile.metrics)}
    for prefix, metrics in (("graph_", graph), ("search_", search)):
        for name, value in asdict(metrics).items():
            if type(value) is int and (value or name in ("wall_ns", "pair_ns", "pair_requests")):
                report[prefix + name.replace("_ns", "_s")] = value / 1e9 if name.endswith("_ns") else value
    report.update(phase_metrics(d6.as_dict()["phases"], "d6_"))
    report.update({f"d6_{name}": value for name, value in d6.as_dict()["counts"].items()})
    for name, value in asdict(verify_geometry).items():
        report[f"verify_{name.replace('_ns', '_s')}"] = value / 1e9 if name.endswith("_ns") else value
    write_json(Path("python-action.json"), report)
    return 0


def duplicate_packing_worker(argv):
    # Profiling-only bridge. v06 worker/admission is unchanged; select the A1 cardinal-direct recipe.
    factory = partial(FactorialSolver, rotation="cardinal", native_engine="direct")
    profile = PhaseProfile(True)
    write_json(Path("worker-affinity.json"), {"process_affinity_mask": process_affinity()})
    def launch(command, **kw):
        command = [*command, "--phase-profile"] if kw["stdout_path"].name == "token.json" else command
        return runner.run_invocation(command, **kw, sample_working_set=True)
    recipe = timed(profile, "instance_recipe", FactorialSolver._native_recipe)
    adapt = timed(profile, "certificate_decode_adapt", v06_packing.complete_candidate)
    serialize_profiled = timed(profile, "candidate_serialize", v06_packing.serialize)
    verify = timed(profile, "worker_verifier_inclusive", FactorialSolver._verify)
    with (patch.object(sys, "argv", [SCRIPT, *argv]),
          patch.object(v06_packing, "PackingSolver", factory),
          patch.object(v06_packing, "run_invocation", launch),
          patch.object(v06_packing, "complete_candidate", adapt),
          patch.object(v06_packing, "serialize", serialize_profiled),
          patch.object(FactorialSolver, "_native_recipe", recipe),
          patch.object(FactorialSolver, "_verify", verify)):
        status = v06_dual_packing.main()
    profile.write(Path("packing-worker-phases.json"))
    return status


def coordinator(argv):
    def launch(command, **kw):
        if command[1:3] == ["-m", "adagraph_nest.r07.v06_dual_packing"]:
            command = [command[0], SCRIPT, "_worker", *command[3:]]
        return runner.run_invocation(command, **kw, sample_working_set=True)
    write_json(Path("coordinator-affinity.json"), {"process_affinity_mask": process_affinity()})
    with patch.object(sys, "argv", [SCRIPT, *argv]), patch.object(v06_dual, "run_invocation", launch):
        return v06_dual.main()


def exact_pipeline_receipt(folder, problem, final_token, mask):
    def one(name):
        result = list(folder.rglob(name))
        if len(result) != 1:
            raise ValueError(f"expected one nested {name} receipt, observed {len(result)}")
        return result[0]

    action = one("packing-result.json").parent
    if any(read_json(one(name))["process_affinity_mask"] != mask
           for name in ("coordinator-affinity.json", "worker-affinity.json")):
        raise ValueError("the nested Windows process affinity does not match the requested mask")
    receipt_path = one("receipt.json")
    native = read_json(receipt_path)["native_invocation"]
    native_instance = read_json(receipt_path.parent / "instance.json")
    if ("--use-local-search-direct-trigonometry" not in native["argv"]
            or "--use-tree-search" in native["argv"]):
        raise ValueError("packing diagnostic used the wrong engine")
    cardinal = {0, 90, 180, 270}
    for piece, item in zip(problem.pieces, native_instance["item_types"], strict=True):
        if piece.vertices is None:
            continue
        rotations = item["allowed_rotations"]
        if ({r["start"] for r in rotations} != cardinal
                or any(r["start"] != r["end"] or r["mirror"] for r in rotations)):
            raise ValueError("packing diagnostic used the wrong polygon angle domain")
    worker_verify = receipt_path.parent / "verify-final"
    worker_job = read_json(worker_verify / "invocation.json")
    parent_job = read_json(action / "verify-invocation.json")
    adapter_job = read_json(action / "worker-invocation.json")
    tokens = [_read_token(root / "token.json") for root in (worker_verify, action)]
    exact_candidates = [digest((root / "candidate.json").read_bytes()) for root in (worker_verify, action)]
    if (tokens != [final_token, final_token] or exact_candidates != [final_token.byte_sha256] * 2
            or final_token.problem_digest != problem.problem_digest
            or not all(complete_job(job) for job in (native, worker_job, parent_job, adapter_job))):
        raise ValueError("nested verifier receipts failed byte, token, or job reconciliation")
    metrics = {"paired_verify_wall_s": job_metrics(worker_job)["job_wall_s"] + job_metrics(parent_job)["job_wall_s"],
               "worker_stage_and_conversion_s": worker_job["started_at"] - native["finished_at"]}
    for prefix, job in (("packing_worker", adapter_job), ("native", native),
                        ("worker_verify", worker_job), ("parent_verify", parent_job)):
        metrics.update({f"{prefix}_{key}": value for key, value in job_metrics(job).items()})
    for prefix, path in (("coordinator_", one("coordinator-phases.json")),
                         ("adapter_", action / "packing-worker-phases.json"),
                         ("worker_verify_", worker_verify / "verifier-phases.json"),
                         ("parent_verify_", action / "verifier-phases.json")):
        metrics.update(phase_metrics(read_json(path), prefix))
    return metrics


def run_live(output, backend, mask, repeats):
    groups = {}
    before = memory_status()
    for shape, pieces in SHAPES.items():
        path = output / f"{shape}.json"
        write_json(path, {"L": 6000, "W": 1500, "pieces": pieces})
        for engine in ("D4", "D5", "D6"):
            records = groups[f"{shape}/{engine}"] = []
            for repeat in range(repeats):
                folder = output / f"{shape}-{engine}-{repeat}"
                folder.mkdir()
                job = invoke([sys.executable, SCRIPT, "_python", engine, str(path), "2", str(repeat)],
                             folder, 5, mask)
                if not complete_job(job):
                    raise ValueError(f"small {shape}/{engine} call did not complete")
                action = read_json(folder / "python-action.json")
                if action.pop("process_affinity_mask") != mask:
                    raise ValueError("small Python call did not inherit the requested affinity")
                records.append({**job_metrics(job), **action})
    groups["mixed/nested-cardinal-direct"] = records = []
    path = output / "mixed.json"
    problem = parse(path.read_bytes())
    for repeat in range(repeats):
        folder = output / f"nested-{repeat}"
        folder.mkdir()
        job = invoke([sys.executable, SCRIPT, "_coordinator", str(path), "--engine", "Packing",
                      "--packing-backend", "v06", "--backend-path", str(backend), "--phase-profile",
                      "--max-target-k", "1", "--seed", str(repeat), "--action-seconds", "6",
                      "--seconds", "7", "--work-dir", str(folder)], folder, 9, mask)
        if not complete_job(job):
            raise ValueError("nested coordinator failed its bounded job")
        raw = (folder / "stdout.bin").read_bytes()
        token, recheck, _ = verify_replay(path, folder / "stdout.bin", folder / "external-recheck",
                                         mask, 3, profile=True)
        if token is None or token.verdict != "VALID" or token.n != 1 or token.byte_sha256 != digest(raw):
            raise ValueError("independent final verifier did not confirm the exact output")
        records.append({**job_metrics(job), **shape_metrics(problem, token.n, raw),
                        **exact_pipeline_receipt(folder, problem, token, mask),
                        **{f"external_recheck_{key}": value for key, value in recheck.items()}})

    groups["empty/python-job"] = records = []
    for repeat in range(repeats):
        folder = output / f"empty-{repeat}"
        folder.mkdir()
        job = invoke([sys.executable, "-c", "pass"], folder, 2, mask)
        if not complete_job(job):
            raise ValueError("empty Python control failed")
        records.append(job_metrics(job))
    return {"scope": "live synthetic serial diagnostics", "affinity_mask": mask,
            "memory_limit_bytes": MEMORY, "memory_before": before, "memory_after": memory_status(),
            "metrics": {key: summarize(rows) for key, rows in groups.items()}, "rows": groups}


def main():
    if len(sys.argv) > 1:
        helpers = {"_python": python_action, "_worker": duplicate_packing_worker, "_coordinator": coordinator}
        if sys.argv[1] in helpers:
            return helpers[sys.argv[1]](sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--host-lock", type=Path, required=True)
    parser.add_argument("--affinity-mask", type=lambda value: int(value, 0), default=DEFAULT_MASK)
    parser.add_argument("--repeats", type=int, choices=(1, 2, 3), default=3)
    args = parser.parse_args()
    check_affinity(args.affinity_mask)
    context = provenance()
    with _exclusive(args.host_lock):
        args.output.mkdir()
        threads = dict.fromkeys(THREAD_ENV, "1")
        with patch.dict(os.environ, threads):
            result = run_live(args.output.resolve(), args.backend_path.resolve(), args.affinity_mask, args.repeats)
        write_json(args.output / "live-private.json", {**result, "provenance": context, "thread_env": threads})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
