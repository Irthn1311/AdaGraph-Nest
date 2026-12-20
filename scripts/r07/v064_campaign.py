"""Freeze A5 matched campaigns with official names, backend pins, and unchanged anchors."""

import argparse
import json
from pathlib import Path
import sys
from types import SimpleNamespace

from adagraph_nest.r07.benchmark import _read_manifest
from v061_measure import BACKEND, BACKEND_SHA, common, head, read, sha
from v062_campaign import CHECKOUT, clean_at, pin_json
from v063_campaign import _arm as previous_arm, _cases, _frozen_arm, _official_id, _team_arm
from v064_design import STAGE

BUDGETS = {"D0": 12, "D1": 24, "D2": 30, "D3": 120, "D4": 120}
SEEDS = {"D0": (406401,), "D1": (406411, 406413), "D2": (406421,),
         "D3": (406431, 406433), "D4": (406431,)}
PARENT = "parent-hybrid-fit"
ANGLE = "hybrid-warm-angle"
FROZEN_TEAM = "team-native-hybrid-fit"
FROZEN_DIRECT = "cardinal-direct"
V063_SEARCH = "56f5003aed9a6f686a9e673b62e2e3ef56b28a8c"
V063_TEAM = "4a989e4ca9ce5f612fd3f580f51af9cfaa3cc759"
POLICIES = {
    "direct-reliable": "P0", "team-improved": "P1", "portfolio-fixed": "P2",
    "portfolio-stagnation": "P3", "portfolio-geometry": "P4", "portfolio-adaptive": "P5",
    "portfolio-learned-fallback": "P6",
}
PROBES = {
    "d1-direct": "direct", "d1-widen": "widen", "d1-team-cold": "team-cold", "d1-team-warm": "team-warm",
    "d1-native-cold": "warm-cold", "d1-full": "warm-full", "d1-selective": "warm-selective",
    "d1-destroy": "warm-destroy", "d1-persistent": "warm-persistent",
    "d1-d4": "repair", "d1-geometry": "geometry",
}
PANELS = {
    "D0": (PARENT, "direct-reliable", "team-improved", "nestcore", "portfolio-stagnation"),
    "D1": ("d1-direct", "d1-widen", "d1-team-cold", "d1-team-warm", "d1-native-cold",
           "d1-full", "d1-selective", "d1-destroy", "d1-persistent", "d1-d4", "d1-geometry"),
    "D2": (PARENT, ANGLE, FROZEN_TEAM, "direct-reliable", "team-improved", "nestcore", "portfolio-fixed",
           "portfolio-stagnation", "portfolio-geometry", "portfolio-adaptive"),
    "D3": (PARENT, ANGLE, "team-improved", "portfolio-stagnation"),
    "D4": (FROZEN_DIRECT, PARENT, "direct-reliable", "portfolio-stagnation"),
}


def _bind_checkout(arm, checkout, commit):
    checkout = checkout.resolve(strict=True)
    clean_at(checkout, commit)
    source = checkout / "src"
    launcher = ("import os,runpy,sys; root=sys.argv.pop(1); sys.path.insert(0,root); "
                "os.environ['PYTHONPATH']=root; runpy.run_module(sys.argv.pop(1),run_name='__main__')")
    executable, marker, module, *arguments = arm["argv"]
    if marker != "-m":
        raise ValueError("unexpected frozen Python entry point")
    module_path = source.joinpath(*module.split(".")).with_suffix(".py")
    return {**arm, "argv": [executable, "-c", launcher, str(source), module, *arguments],
            "artifacts": [*arm["artifacts"], str(module_path)]}


def _required(file, name):
    if file is None:
        raise ValueError(f"{name} is required for the selected arm")
    path = file.resolve(strict=True)
    if not path.is_file():
        raise ValueError(f"{name} must identify a local file")
    return path


def _attach(argv, artifacts, option, value, description):
    path = _required(value, description)
    argv.extend((option, str(path)))
    artifacts.append(str(path))


def _legacy(args, ws, release, name, cases):
    if name == FROZEN_DIRECT:
        a1 = args.a1_checkout or ws / "worktrees/v061-horizon-runner"
        return _frozen_arm(a1, release)
    if name == FROZEN_TEAM:
        checkout = args.team_checkout or ws / "worktrees/v063-team-admission"
        opts = SimpleNamespace(team_native_binary=args.old_team_binary, verifier_library=args.verifier_library)
        return _bind_checkout(_team_arm(opts, FROZEN_TEAM), checkout, V063_TEAM)
    checkout = args.search_checkout or ws / "worktrees/v063-c3-runner"
    opts = SimpleNamespace(phase="C3", verifier_library=args.verifier_library,
                           warm_binary=args.warm_binary, profile_admission=args.profile_admission)
    return _bind_checkout(previous_arm(opts, release, name, cases), checkout, V063_SEARCH)


def _portfolio(args, release, name, cases):
    profile = POLICIES.get(name, "P0")
    argv = [sys.executable, "-m", "adagraph_nest.r07.v064_portfolio", *common(release),
            "--anytime", "--engine", "portfolio-v064", "--profile", profile]
    artifacts = [str(release)]
    _attach(argv, artifacts, "--native-library", args.verifier_library, "--verifier-library")
    probe = PROBES.get(name)
    shared_menu = name == "direct-reliable" and args.phase in ("D2", "D3", "D4")
    team = shared_menu or profile in ("P1", "P2", "P3", "P4", "P5") or probe in ("team-cold", "team-warm")
    warm = shared_menu or profile in ("P2", "P3", "P4", "P5") or (probe is not None and probe.startswith("warm-"))
    if team:
        _attach(argv, artifacts, "--team-backend", args.team_binary, "--team-binary")
    if warm:
        _attach(argv, artifacts, "--warm-backend", args.warm_binary, "--warm-binary")
    if (shared_menu or profile in ("P2", "P3", "P4", "P5")) and args.nestcore_binary is not None:
        _attach(argv, artifacts, "--nestcore-backend", args.nestcore_binary, "--nestcore-binary")
    if shared_menu:
        argv.append("--shared-menu")
    if (shared_menu or profile in ("P3", "P4", "P5")) and args.phase == "D2":
        argv.extend(("--stagnation-seconds", "9", "--late-guard-seconds", "6"))
    if args.profile_admission:
        argv.append("--profile-admission")
    if probe is not None:
        sources = args.sources.resolve(strict=True)
        tokens = (sources / "tokens").resolve(strict=True)
        argv.extend(("--operator", probe, "--conditioned-sources", str(sources),
                     "--conditioned-tokens", str(tokens), "--conditioned-case", "{input_name}",
                     "--conditioned-allowance", "18"))
        for folder in (sources, tokens):
            for case in cases:
                path = (folder / Path(case["input"]).name).resolve(strict=True)
                if path.parent != folder:
                    raise ValueError("conditioned witness leaves its case directory")
                artifacts.append(str(path))
    return {"id": name, "mode": "anytime", "argv": argv, "artifacts": artifacts}


def _nestcore(args):
    binary = _required(args.nestcore_binary, "--nestcore-binary")
    argv = [sys.executable, "-m", "adagraph_nest.r07.v064_nestcore", *common(binary),
            "--anytime", "--engine", "nestcore-v064", "--memory-limit-bytes", str(768 << 20)]
    artifacts = [str(binary)]
    _attach(argv, artifacts, "--native-library", args.verifier_library, "--verifier-library")
    return {"id": "nestcore", "mode": "anytime", "argv": argv, "artifacts": artifacts}


def freeze(args):
    ws = args.workspace.resolve(strict=True)
    out = args.output.resolve()
    if not out.is_relative_to((ws / STAGE / "private").resolve()):
        raise ValueError("write A5 runtime manifests under its private workspace")
    commit = head(CHECKOUT)
    clean_at(CHECKOUT, commit)
    registry = read(args.registry or CHECKOUT / STAGE / "CASE_REGISTRY.json")
    names = args.case or registry["cohorts"][args.phase]
    names = [_official_id(n) for n in names]
    cases = _cases(names, (args.input_root or ws / "datasets/ITHackathon/train").resolve(strict=True), ws)
    release, = (ws / "backends/packingsolver" / BACKEND / "distribution").rglob("packingsolver_irregular.exe")
    if sha(release) != BACKEND_SHA:
        raise ValueError("the frozen PackingSolver executable does not match its published pin")
    arms = args.arm or PANELS[args.phase]
    legacy = (PARENT, ANGLE, FROZEN_TEAM, FROZEN_DIRECT)
    allowed = PROBES if args.phase == "D1" else (*legacy, *POLICIES, "nestcore")
    if len(set(arms)) != len(arms) or not set(arms) <= set(allowed):
        raise ValueError("choose distinct recipes from this phase's menu")
    if args.phase == "D1" and (args.sources is None or "d1-direct" not in arms):
        raise ValueError("matched D1 requires its witnessed sources and the direct action control")
    if args.phase in ("D2", "D3") and not {PARENT, ANGLE} <= set(arms):
        raise ValueError("the 30/120-second comparison must keep both frozen A3 anchors")
    recipes = []
    for name in arms:
        if name in legacy:
            recipes.append(_legacy(args, ws, release, name, cases))
        elif name == "nestcore":
            recipes.append(_nestcore(args))
        else:
            recipes.append(_portfolio(args, release, name, cases))
    seeds = args.seed or SEEDS[args.phase]
    budget = BUDGETS[args.phase]
    manifest = {
        "version": 1, "dataset": f"AdaGraph-Nest ADA-DO-04 {args.phase}", "code_commit": commit,
        "cases": cases, "seeds": seeds, "wall_seconds": budget, "solver_seconds": budget - 1.25,
        "job_memory_limit_bytes": 768 << 20, "cleanup_reserve_seconds": 0.35,
        "sample_working_set": True, "recheck_seconds": 24, "recheck_memory_limit_bytes": 384 << 20,
        "order": {"strategy": "counterbalance", "seed": 406400 + budget},
        "setup": {"host_conditions": "matched physical core slots, one logical CPU per Job",
                  "cache_policy": "shared Windows filesystem cache", "split_notes": "official development"},
        "dataset_metadata": {"phase": args.phase, "conditioned": args.phase == "D1",
                             "fresh_budget": True, "reference": "d1-direct" if args.phase == "D1" else PARENT},
        "arms": recipes,
    }
    _read_manifest(json.dumps(manifest).encode("ascii"), out.parent)
    pin_json(out, manifest)
    return len(cases), len(arms), len(seeds)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workspace", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--phase", required=True, choices=BUDGETS)
    p.add_argument("--case", action="append")
    p.add_argument("--arm", action="append")
    p.add_argument("--seed", action="append", type=int)
    for name in ("registry", "input-root", "sources", "a1-checkout", "search-checkout", "team-checkout",
                 "verifier-library", "warm-binary", "old-team-binary", "team-binary", "nestcore-binary"):
        p.add_argument("--" + name, type=Path)
    p.add_argument("--profile-admission", action="store_true")
    try:
        inputs, arms, seeds = freeze(p.parse_args())
    except (OSError, KeyError, ValueError) as exc:
        p.exit(2, f"{exc}\n")
    print(f"Frozen {inputs} official inputs, {arms} arms and {seeds} seeds ({inputs * arms * seeds} runs).")


if __name__ == "__main__":
    main()
