"""Freeze fresh ADA-DO-03 development experiments for the resumable Windows runner."""

import argparse
import json
from pathlib import Path
import re
import sys

from adagraph_nest.r07.benchmark import _read_manifest
from adagraph_nest.r07.v063_hybrid import OPERATORS, WARM_OPERATORS
from v061_measure import BACKEND, BACKEND_SHA, common, head, read, sha
from v062_campaign import CHECKOUT, clean_at, pin_json

STAGE = Path("experiments/V063/A3-A4")
BUDGETS = {"C0": 12, "C1": 24, "C2": 30, "C2-long": 120, "C3": 120, "C4": 120, "C5": 300}
SEEDS = {
    "C0": (306301,), "C1": (306311, 306313), "C2": (306321,), "C2-long": (306331,),
    "C3": (306331, 306333), "C4": (306331,), "C5": (306351,),
}
FROZEN = "cardinal-direct"
TEAM_NATIVE = "team-native"
TEAM_NATIVE_HYBRID = "team-native-hybrid-fit"
A1_RUNNER_COMMIT = "bcebaf890346da3db95e6f49ab3f48cdb4e5f588"
STATIC = {
    "adapter-reference": ("adapter", "reference", "static"),
    "adapter-hybrid": ("adapter", "hybrid", "static"),
    "parent-reference": ("parent", "reference", "static"),
    "parent-hybrid": ("parent", "hybrid", "static"),
    "parent-hybrid-fit": ("parent", "hybrid-fit", "static"),
    "warm-continuation": ("parent", "reference", "warm"),
    "warm-early": ("parent", "reference", "stagnation-warm"),
    "warm-stagnation": ("parent", "reference", "stagnation-warm"),
    "warm-blockers": ("parent", "reference", "stagnation-warm"),
    "warm-hybrid": ("parent", "hybrid-fit", "stagnation-warm"),
    "repair-stagnation": ("parent", "reference", "repair"),
    "hybrid-composition": ("parent", "hybrid-fit", "hybrid"),
    "hybrid-warm-angle": ("parent", "hybrid-fit", "hybrid"),
}
PANELS = {
    "C0": (FROZEN, "adapter-reference", "parent-reference"),
    "C1": tuple(name for name in OPERATORS if not name.endswith("-frontier")),
    "C2": (FROZEN, *(name for name in STATIC if name != "hybrid-warm-angle")),
    "C2-long": (FROZEN, "parent-hybrid-fit", "warm-stagnation", "hybrid-composition"),
    "C3": (FROZEN, "parent-hybrid-fit", "warm-hybrid", "hybrid-composition"),
    "C4": (FROZEN, "parent-hybrid-fit", "hybrid-composition"),
    "C5": (FROZEN, "hybrid-composition"),
}


def _official_id(name):
    if not isinstance(name, str) or not re.fullmatch(r"set_[0-9]{6}(\.json)?", name):
        raise ValueError(f"expected the official case name, got {name!r}")
    return name.removesuffix(".json")


def _case_ids(registry, phase):
    cohort = registry["cohorts"][phase if phase != "C2-long" else "C2"]
    if isinstance(cohort, dict):
        cohort = cohort["cases"]
    return [_official_id(entry["input"] if isinstance(entry, dict) else entry) for entry in cohort]


def _cases(names, input_root, workspace):
    locked = read(CHECKOUT / "experiments/V062/A2/CASE_REGISTRY.json")
    by_id = {row["id"]: row for row in locked["cases"]}
    if not names or len(set(names)) != len(names) or not set(names) <= by_id.keys():
        raise ValueError("select distinct official development inputs from the locked A0–A2 registry")
    census = read(workspace / "experiments/V05/data/official-enriched/official-all-ranked.json")
    metadata = {row["id"]: row for row in census if row["split"] == "development"}
    result = []
    for name in names:
        record = by_id[name]
        source = metadata[name]
        path = (input_root / record["input"]).resolve(strict=True)
        if path.parent != input_root or path.name != record["input"] or sha(path) != source["sha256"]:
            raise ValueError(f"official source bytes or location changed: {record['input']}")
        result.append({"id": name, "input": str(path), "split": "development", "family": source["family"],
                       "metadata": {**source["metadata"], "stratum": record["stratum"],
                                    "a2_b2_exposed": record["b2_selected"],
                                    "a1_long_exposed": record["long_horizon"]}})
    return result


def _arm(args, release, name, cases):
    argv = [sys.executable, "-m", "adagraph_nest.r07.v063_hybrid", *common(release),
            "--anytime", "--engine", "packing-v063"]
    artifacts = [str(release)]
    warm = False
    if args.phase == "C1":
        source_root = args.sources.resolve(strict=True)
        source_files = [(source_root / Path(case["input"]).name).resolve(strict=True) for case in cases]
        if any(path.parent != source_root for path in source_files):
            raise ValueError("conditioned source file is outside the private source directory")
        artifacts.extend(map(str, source_files))
        argv.extend(("--operator", name, "--conditioned-sources", str(source_root), "--conditioned-case", "{input_name}"))
        if args.source_tokens is not None:
            tokens = args.source_tokens.resolve(strict=True)
            files = [(tokens / Path(case["input"]).name).resolve(strict=True) for case in cases]
            if any(path.parent != tokens for path in files):
                raise ValueError("archived verifier token leaves its private directory")
            artifacts.extend(map(str, files))
            argv.extend(("--conditioned-tokens", str(tokens)))
        warm = name in WARM_OPERATORS
    else:
        admission, verifier, policy = STATIC[name]
        argv.extend(("--admission", admission, "--verifier", verifier, "--policy", policy))
        if verifier != "reference":
            if args.verifier_library is None:
                raise ValueError(f"{name} requires --verifier-library")
            path = str(args.verifier_library.resolve(strict=True))
            artifacts.append(path)
            argv.extend(("--native-library", path))
        warm = policy in ("warm", "stagnation-warm", "hybrid")
        if name == "warm-early":
            argv.extend(("--miss-trigger", "1", "--time-trigger", "8"))
        if name == "warm-blockers":
            argv.extend(("--warm-operator", "blockers"))
        if name == "hybrid-warm-angle":
            argv.extend(("--repair-operator", "none"))
        if args.profile_admission:
            argv.append("--profile-admission")
    if warm:
        if args.warm_binary is None:
            raise ValueError(f"{name} requires --warm-binary")
        path = str(args.warm_binary.resolve(strict=True))
        artifacts.append(path)
        argv.extend(("--warm-backend", path))
    return {"id": name, "mode": "anytime", "argv": argv, "artifacts": artifacts}


def _team_arm(args, name):
    if args.team_native_binary is None:
        raise ValueError("team-native requires --team-native-binary")
    binary = args.team_native_binary.resolve(strict=True)
    argv = [sys.executable, "-m", "adagraph_nest.r07.sota_native", *common(binary),
            "--anytime", "--engine", TEAM_NATIVE, "--threads", "1"]
    artifacts = [str(binary)]
    if name == TEAM_NATIVE_HYBRID:
        if args.verifier_library is None:
            raise ValueError(f"{name} requires --verifier-library")
        library = str(args.verifier_library.resolve(strict=True))
        artifacts.append(library)
        argv.extend(("--native-library", library))
    return {"id": name, "mode": "anytime", "argv": argv, "artifacts": artifacts}


def _frozen_arm(checkout, release):
    checkout = checkout.resolve(strict=True)
    clean_at(checkout, A1_RUNNER_COMMIT)
    source = checkout / "src"
    launcher = ("import os,runpy,sys; src=sys.argv.pop(1); "
                "sys.path.insert(0,src); os.environ['PYTHONPATH']=src; "
                "runpy.run_module(sys.argv.pop(1),run_name='__main__')")
    module = "adagraph_nest.r07.v061_factorial"
    return {"id": FROZEN, "mode": "anytime",
            "argv": [sys.executable, "-c", launcher, str(source), module, *common(release), "--rotation", "cardinal",
                     "--native-engine", "direct", "--anytime", "--engine", "packing-v061-factorial"],
            "artifacts": [str(release), str(source / "adagraph_nest/r07/v061_factorial.py")]}


def freeze(args):
    workspace = args.workspace.resolve(strict=True)
    private = (workspace / STAGE / "private").resolve()
    output = args.output.resolve()
    if not private.is_relative_to(workspace) or not output.is_relative_to(private):
        raise ValueError("write native manifests in the campaign's local private directory")
    commit = head(CHECKOUT)
    clean_at(CHECKOUT, commit)
    if args.case:
        names = [_official_id(name) for name in args.case]
    else:
        names = _case_ids(read(args.registry or CHECKOUT / STAGE / "CASE_REGISTRY.json"), args.phase)
    input_root = (args.input_root or workspace / "datasets/ITHackathon/train").resolve(strict=True)
    cases = _cases(names, input_root, workspace)
    release, = (workspace / "backends/packingsolver" / BACKEND / "distribution").rglob("packingsolver_irregular.exe")
    if sha(release) != BACKEND_SHA:
        raise ValueError("PackingSolver release binary differs from its pin")
    arms = args.arm or PANELS[args.phase]
    allowed = OPERATORS if args.phase == "C1" else (FROZEN, TEAM_NATIVE, TEAM_NATIVE_HYBRID, *STATIC)
    if len(set(arms)) != len(arms) or not set(arms) <= set(allowed):
        raise ValueError("arm not available in this experiment type or selected twice")
    if args.phase == "C1" and (args.sources is None or "direct" not in arms):
        raise ValueError("conditioned runs require a source directory and Cardinal-Direct continuation")
    if args.phase != "C1" and args.source_tokens is not None:
        raise ValueError("archived tokens are available only in the conditioned diagnostic")
    if args.phase in ("C3", "C4", "C5") and FROZEN not in arms:
        raise ValueError("keep frozen Cardinal-Direct in matched comparisons")
    a1_checkout = args.a1_checkout or workspace / "worktrees/v061-horizon-runner"
    recipes = []
    for name in arms:
        if name == FROZEN:
            recipe = _frozen_arm(a1_checkout, release)
        elif name in (TEAM_NATIVE, TEAM_NATIVE_HYBRID):
            recipe = _team_arm(args, name)
        else:
            recipe = _arm(args, release, name, cases)
        recipes.append(recipe)
    seeds = args.seed or SEEDS[args.phase]
    budget = BUDGETS[args.phase]
    manifest = {
        "version": 1, "dataset": f"AdaGraph-Nest ADA-DO-03 {args.phase}", "code_commit": commit,
        "cases": cases, "seeds": seeds, "wall_seconds": budget, "solver_seconds": budget - 1.25,
        "job_memory_limit_bytes": 768 << 20, "cleanup_reserve_seconds": 0.35, "sample_working_set": True,
        "recheck_seconds": 24, "recheck_memory_limit_bytes": 384 << 20,
        "order": {"strategy": "counterbalance", "seed": 306300 + budget},
        "setup": {"host_conditions": "matched physical core slots, one logical CPU per job",
                  "cache_policy": "shared Windows filesystem cache", "split_notes": "official development"},
        "dataset_metadata": {"phase": args.phase, "reference": FROZEN if FROZEN in arms else "direct",
                             "conditioned": args.phase == "C1", "fresh_budget": True,
                             "charge_source_recheck": args.phase == "C1" and args.source_tokens is None},
        "arms": recipes,
    }
    _read_manifest(json.dumps(manifest).encode("ascii"), output.parent)
    pin_json(output, manifest)
    return len(cases), len(arms), len(seeds)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--phase", required=True, choices=BUDGETS)
    parser.add_argument("--case", action="append", help="choose an official development input by its original name")
    parser.add_argument("--registry", type=Path, help="public campaign cohort registry")
    parser.add_argument("--input-root", type=Path, help="directory with the original official input files")
    parser.add_argument("--a1-checkout", type=Path, help="clean detached checkout of the frozen A1 runner")
    parser.add_argument("--sources", type=Path, help="private verified C1 source layouts, by original input filename")
    parser.add_argument("--source-tokens", type=Path, help="use previously verified tokens in a separate C1 diagnostic")
    parser.add_argument("--arm", action="append", help="freeze a planned subset of the phase's comparator recipes")
    parser.add_argument("--seed", action="append", type=int)
    parser.add_argument("--verifier-library", type=Path)
    parser.add_argument("--warm-binary", type=Path)
    parser.add_argument("--team-native-binary", type=Path)
    parser.add_argument("--profile-admission", action="store_true")
    try:
        cases, arms, seeds = freeze(parser.parse_args())
    except (OSError, KeyError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    print(f"Frozen {cases} cases, {arms} arms and {seeds} seeds ({cases * arms * seeds} runs).")


if __name__ == "__main__":
    main()
