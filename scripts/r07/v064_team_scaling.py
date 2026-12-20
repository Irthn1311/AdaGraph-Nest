"""Compare Team-native threads with equal allowed P-cores in serial Jobs."""

import argparse
import os
from pathlib import Path

from adagraph_nest.r07.benchmark import run_benchmark
from adagraph_nest.r07.v06_host import topology
from adagraph_nest.r07.v06_parallel import _exclusive
from v061_measure import BACKEND, BACKEND_SHA, head, read, sha
from v062_campaign import CHECKOUT, clean_at, pin_json
from v063_campaign import _cases
from v064_campaign import _portfolio
from v064_design import STAGE
from v064_run import _options

CASES = ("set_000130", "set_000326", "set_000755")
THREADS = (1, 2, 4)


def study(workspace, *, prepare_only):
    workspace = workspace.resolve(strict=True)
    private = workspace / STAGE / "private"
    commit = head(CHECKOUT)
    clean_at(CHECKOUT, commit)
    cores = topology()
    performance = max(core.efficiency_class for core in cores)
    masks = [core.one_thread for core in cores if core.efficiency_class == performance][:max(THREADS)]
    if len(masks) < max(THREADS):
        raise ValueError("four distinct P-cores are required for this controlled diagnostic")
    allowed = sum(masks)
    cases = _cases(CASES, (workspace / "datasets/ITHackathon/train").resolve(strict=True), workspace)
    binary, = (workspace / "backends/packingsolver" / BACKEND / "distribution").rglob("packingsolver_irregular.exe")
    if sha(binary) != BACKEND_SHA:
        raise ValueError("unexpected PackingSolver executable")
    opts = _options(workspace, private, "D2", "team-scaling")
    template = _portfolio(opts, binary, "team-improved", cases)
    arms = [{**template, "id": f"team-t{threads}",
             "argv": [*template["argv"], "--team-threads", str(threads)]} for threads in THREADS]
    study_root = private / "team-scaling"
    for index, case in enumerate(cases):
        case_name = case["id"]
        manifest = study_root / f"{case_name}.json"
        pin_json(manifest, {
            "version": 1, "dataset": "AdaGraph-Nest A5 controlled thread scaling", "code_commit": commit,
            "cases": [case], "seeds": [406451], "wall_seconds": 30, "solver_seconds": 28.75,
            "job_memory_limit_bytes": 768 << 20, "job_affinity_mask": allowed, "cleanup_reserve_seconds": 0.35,
            "sample_working_set": True, "recheck_seconds": 24, "recheck_memory_limit_bytes": 384 << 20,
            "setup": {"host_conditions": "serial Jobs and the same four physical P-cores across thread counts",
                      "cache_policy": "shared Windows filesystem cache", "split_notes": "official development"},
            "dataset_metadata": {"p_core_masks": masks, "sample": "diagnostic"},
            "arms": arms[index:] + arms[:index],
        })
    if prepare_only:
        return
    os.environ.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", RAYON_NUM_THREADS="1")
    with _exclusive(workspace / "experiments/v06-benchmark.lock"):
        for case in cases:
            name = case["id"]
            manifest, output = study_root / f"{name}.json", study_root / name
            if (output / "summary.json").exists():
                summary = read(output / "summary.json")
                if summary["status"] == "complete" and manifest.read_bytes() == (output / "manifest.json").read_bytes():
                    continue
                raise ValueError(f"preserve and audit the incomplete diagnostic for {name} before retrying")
            summary = run_benchmark(manifest, output)
            if summary["status"] != "complete":
                raise ValueError(f"incomplete diagnostic for {name}")
            print(f"{name}: {summary['completed_runs']} completed serial Jobs", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    try:
        study(args.workspace, prepare_only=args.prepare_only)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
