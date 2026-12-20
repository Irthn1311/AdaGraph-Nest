"""Compare Team-native mode fits and legacy on exact warm sources on one E-core."""

import argparse
import os
from pathlib import Path

from adagraph_nest.r07.benchmark import run_benchmark
from adagraph_nest.r07.v06_host import topology
from adagraph_nest.r07.v06_parallel import _exclusive
from v061_measure import read
from v062_campaign import pin_json
from v064_campaign import freeze
from v064_design import STAGE
from v064_run import _options


def experiment(workspace):
    workspace = workspace.resolve(strict=True)
    private = workspace / STAGE / "private"
    root = private / "team-move-diagnostic"
    if (root / "results").exists():
        raise ValueError("a diagnostic ledger already exists")
    cores = topology()
    efficiency = min(item.efficiency_class for item in cores)
    if efficiency == max(item.efficiency_class for item in cores):
        raise ValueError("the diagnostic requires a distinct E-core")
    p_core = [item.one_thread for item in cores if item.efficiency_class != efficiency]
    affinity = [item.one_thread for item in cores if item.efficiency_class == efficiency][-1]
    options = _options(workspace, private, "D1", "team-move-diagnostic/base",
                       cases=["set_000130.json", "set_000326.json", "set_000495.json"],
                       arms=["d1-direct", "d1-team-warm"], seeds=[406411, 406413])
    options.output = root / "base.json"
    freeze(options)
    intended = read(options.output)
    team = next(arm for arm in intended["arms"] if arm["id"] == "d1-team-warm")
    intended.update(
        dataset="AdaGraph-Nest A5 Team-native move diagnostic", job_affinity_mask=affinity,
        dataset_metadata={"conditioned": True, "phase": "team-move-diagnostic", "performance_masks": p_core},
        arms=[{**team, "id": f"team-warm-{mode}", "argv": [*team["argv"], "--team-move-mode", mode]}
              for mode in ("legacy", "fits")],
        setup={"host_conditions": "one serial E-core Job, separate from matched P-core panels",
               "cache_policy": "shared Windows filesystem cache", "split_notes": "official development"},
    )
    manifest = root / "manifest.json"
    pin_json(manifest, intended)
    os.environ.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", RAYON_NUM_THREADS="1")
    with _exclusive(private / "team-move-diagnostic.lock"):
        result = run_benchmark(manifest, root / "results")
    if result["status"] != "complete":
        raise ValueError("Team-native move diagnostic ended before closure")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    args = parser.parse_args()
    try:
        experiment(args.workspace)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
