"""Freeze A2 focused warm, orientation witness and controlled replays."""

import argparse
import json
from pathlib import Path
import sys

from adagraph_nest.r07.v06_parallel import _pin
from v061_measure import BACKEND, common, factorial_arm, head, read, sha
from v062_admission_study import legacy_cardinal, reserve_arm
from v062_campaign import load_locked, official_cases


def freeze(workspace, output, phase, study_binary=None, choice=None, fixture=None):
    private = workspace / "experiments/V062/A2/private"
    release, = (workspace / "backends/packingsolver" / BACKEND / "distribution").rglob("packingsolver_irregular.exe")
    if phase == "witness":
        cases = [{"id": "noncardinal-required", "input": str(fixture.resolve(strict=True)), "split": "development",
                  "family": "synthetic-orientation", "target_k": 1, "metadata": {"stratum": "synthetic"}}]
        arms = [factorial_arm(release, angle, "direct", True) for angle in ("cardinal", "geometry-discrete")]
        seconds = 12
    elif phase == "warm":
        source = read(workspace / "experiments/V062/a2-warm-conditioned/design-private.json")
        locked = load_locked(workspace)
        selected = []
        for label in ("a1_long", "new_to_a1"):
            exposure = {case["id"]: case["metadata"]["a1_exposure"]
                        for case in read(private / "b2-cohort-team.json")["cases"]}
            members = [case for case in locked.values() if exposure.get(Path(case["input"]).stem) == label]
            for complexity in ("complexity-low", "complexity-high"):
                group = [case for case in members if case["metadata"]["stratum"].endswith(complexity)]
                selected.append(min(group, key=lambda case: (case["metadata"]["kit_pieces"], case["input"])))
        cases = official_cases(selected)
        if len(cases) != 4 or study_binary is None or sha(study_binary) != source["backend_sha256"]:
            raise ValueError("warm conditioned source or binary changed")
        arms = [legacy_cardinal(workspace, release)]
        settings = [(f"warm-{variant}", variant, []) for variant in ("cold", "full", "selective", "destroy")]
        settings.extend([("warm-restart", "full", ["--slices", "3"]),
                         ("warm-persistent", "full", ["--slices", "3", "--persistent"])])
        for name, variant, flags in settings:
            arms.append({"id": name, "mode": "anytime", "artifacts": [str(study_binary)],
                         "argv": [sys.executable, "-m", "adagraph_nest.r07.v062_warm", *common(study_binary),
                                  "--anytime", "--engine", "packing-warm-v062", "--variant", variant, *flags]})
        seconds = 120
    else:
        cohort = read(private / "b2-cohort-team.json")["cases"]
        selected = []
        for complexity in ("complexity-low", "complexity-high"):
            selected.append(next(case for case in cohort if case["metadata"]["a1_exposure"] == "new_to_a1"
                                 and case["metadata"]["stratum"].endswith(complexity)))
        cases = selected
        policy, *choices = read(choice)["recipe"].split(",")
        options = ["--reserve", policy]
        for value in choices:
            if value == "adaptive":
                options.extend(("--angle-policy", value))
            elif value == "cache":
                options.append("--reuse-instance-encoding")
            else:
                options.extend(("--target-policy", value))
        arms = [legacy_cardinal(workspace, release), reserve_arm(release, "a2-selected", *options)]
        seconds = 120
    manifest = {
        "version": 1, "dataset": f"A2 focused {phase}", "cases": cases, "arms": arms, "seeds": [206217],
        "code_commit": head(Path(__file__).resolve().parents[2]), "wall_seconds": seconds,
        "solver_seconds": seconds - 1.25, "cleanup_reserve_seconds": 0.35, "job_memory_limit_bytes": 768 << 20,
        "recheck_seconds": 24, "recheck_memory_limit_bytes": 384 << 20, "sample_working_set": True,
        "order": {"strategy": "counterbalance", "seed": 206217},
        "setup": {"host_conditions": "matched physical slots", "cache_policy": "shared warm filesystem",
                  "split_notes": "controlled subset, synthetic witness or conditioned-study development cases"},
    }
    _pin(output, (json.dumps(manifest, separators=(",", ":")) + "\n").encode("ascii"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--phase", choices=("warm", "witness", "controlled"), required=True)
    parser.add_argument("--study-binary", type=Path)
    parser.add_argument("--choice", type=Path)
    parser.add_argument("--fixture", type=Path)
    args = parser.parse_args()
    required = {"warm": args.study_binary, "witness": args.fixture, "controlled": args.choice}
    if required[args.phase] is None:
        parser.error(f"missing phase input for {args.phase}")
    binary = args.study_binary.resolve(strict=True) if args.study_binary is not None else None
    freeze(args.workspace.resolve(), args.output, args.phase, binary, args.choice, args.fixture)


if __name__ == "__main__":
    main()
