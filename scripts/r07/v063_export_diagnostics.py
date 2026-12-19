"""Export aggregate A3 diagnostics without publishing sources, tokens or native binaries."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from adagraph_nest.r07.v06_registry_profile import distribution

VARIANTS = ("reference", "hybrid", "hybrid-fit")


def _load(path):
    return json.loads(path.read_bytes())


def _verifier(path):
    files = sorted(path.glob("*/replay.json"))
    triplets = []
    random = Counter()
    evidence = {}
    for file in files:
        replay = _load(file)
        evidence[file.parent.name] = sha256(file.read_bytes()).hexdigest()
        for row in replay["rows"]:
            measured = row["measurements"]
            first = measured["reference"]["result"]
            if any(measured[variant]["result"] != first for variant in VARIANTS):
                raise ValueError("replay receipt contains a verifier mismatch")
            triplets.append({
                "cohort": replay["cohort"], "sample": replay["index"], "repeat": row["trial"],
                "placements": replay["placements"], "candidate_bytes": replay["candidate_bytes"],
                "affinity": replay["affinity"]["mask"],
                "wall": {variant: measured[variant]["invocation"]["wall_seconds"] for variant in VARIANTS},
                "cpu": {variant: measured[variant]["invocation"]["cpu_seconds"] for variant in VARIANTS},
                "fit_wall": {variant: measured[variant]["geometry"]["fit_and_wall_ns"] / 1e9 for variant in VARIANTS},
                "pair": {variant: measured[variant]["geometry"]["sweep_and_gap_ns"] / 1e9 for variant in VARIANTS},
                "max_rss": {variant: measured[variant]["invocation"]["reported_peak_job_memory_bytes"]
                            for variant in VARIANTS},
            })
        random.update(test["result"]["verdict"] for test in replay.get("randomized", []))
    if not triplets:
        raise ValueError("missing matched replay triplets")
    stats = {name: {metric: distribution([row[metric][name] for row in triplets if row[metric][name] is not None])
                    for metric in ("wall", "cpu", "fit_wall", "pair", "max_rss")} for name in VARIANTS}
    speedups = {trial: {control: median(row["wall"][control] / row["wall"][trial] for row in triplets)
                        for control in VARIANTS[:VARIANTS.index(trial)]} for trial in VARIANTS[1:]}
    fit_share = {name: median(row["fit_wall"][name] / (row["fit_wall"][name] + row["pair"][name]) for row in triplets)
                 for name in VARIANTS}
    return {"triplets": triplets, "measurements": stats, "wall_speedups": speedups,
            "fit_wall_share_of_geometry": fit_share, "randomized_full_parity": random,
            "archive_replay_sha256": evidence}


def _geometry(path):
    raw = path.read_bytes()
    observations = []
    for row in json.loads(raw):
        item = {key: row[key] for key in ("input", "source_run", "incumbent_n", "target_k", "seed", "outer_seconds",
                                         "affinity", "historical_affinity", "engine", "operator", "outcome",
                                         "verified_n", "elapsed_seconds")}
        # Technical diagnostics without the private source digest, pose or graph payloads.
        diagnostic = row["geometry"]
        item.update({key: diagnostic[key] for key in ("source_poses", "source_issues", "wall_nudge_issues",
                    "wire_pose_wall_issues", "after_nudge_issues", "residual_issues", "strict_seed_clean",
                    "trimmed_reference_poses", "pool_poses", "reason", "phases_seconds", "roundtrip_state",
                    "fit_to_pose_upper_mm", "wire_to_fit_l1_upper_mm") if key in diagnostic})
        observations.append(item)
    return {"rows": observations, "counts": Counter(row["outcome"] for row in observations),
            "archive_replay_sha256": sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verifier", type=Path, required=True, help="local verifier replay directory")
    parser.add_argument("--geometry", type=Path, required=True, help="local geometry replay results.json")
    parser.add_argument("--output", type=Path, required=True, help="new aggregate JSON file")
    args = parser.parse_args()
    value = {"verifier": _verifier(args.verifier), "geometry": _geometry(args.geometry)}
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
