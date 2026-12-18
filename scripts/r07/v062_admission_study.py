"""Freeze and score A2.1 and A2.4 matched mechanism studies."""

import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
from statistics import median
import sys

from adagraph_nest.r07.v06_parallel import _pin
from v061_measure import BACKEND, BACKEND_SHA, common, head, read, rows, sha, summarize


A1 = "a43d901feaa2644ccdb67d7897aa9290bb06266a"


def legacy_cardinal(workspace, backend):
    src = workspace / "worktrees/v061-a0-a1/src"
    if head(src.parent) != A1:
        raise ValueError("A0-A1 checkout differs from its pin")
    launcher = ("import runpy,sys; sys.path.insert(0,sys.argv.pop(1));"
                " runpy.run_module('adagraph_nest.r07.v061_factorial',run_name='__main__')")
    artifacts = {str(backend): BACKEND_SHA}
    for name in ("v061_factorial.py", "v06_packing.py", "packing_direct.py", "problem.py", "verifier.py"):
        path = src / "adagraph_nest/r07" / name
        artifacts[str(path)] = sha(path)
    return {"id": "a1-cardinal-direct", "mode": "anytime", "artifacts": artifacts,
            "argv": [sys.executable, "-c", launcher, str(src), *common(backend), "--rotation", "cardinal",
                     "--native-engine", "direct", "--anytime", "--engine", "packing-v061-factorial"]}


def arm(backend, ident, module, *flags):
    return {"id": ident, "mode": "anytime", "artifacts": {str(backend): BACKEND_SHA},
            "argv": [sys.executable, "-m", f"adagraph_nest.r07.{module}", *common(backend), "--anytime", *flags]}


def reserve_arm(backend, ident, *flags):
    return arm(backend, ident, "v062_packing", "--engine", "packing-v062", *flags)


def freeze(workspace, output, *, phase, seconds):
    prior = workspace / "experiments/V061/A0-A1/private"
    register = read(prior / "CASE_MANIFEST.json")
    selected = set(register["long_case_ids"])
    cases = [case for case in register["cases"] if case["id"] in selected]
    if len(cases) != 12 or any(case["split"] != "development" or sha(Path(case["input"])) != case["sha256"]
                               for case in cases):
        raise ValueError("the A1 diagnostic case group has drifted")
    cases = [{**{key: value for key, value in case.items() if key != "sha256"},
              "id": Path(case["input"]).stem} for case in cases]
    backend, = (workspace / "backends/packingsolver" / BACKEND / "distribution").rglob("packingsolver_irregular.exe")
    if sha(backend) != BACKEND_SHA:
        raise ValueError("native release does not match its pin")
    if phase == "admission":
        arms = [arm(backend, f"dual-{mode}", "v06_dual", "--engine", "Packing", "--packing-backend", "v06",
                    "--packing-recipe", "cardinal-direct", "--packing-admission", mode, "--action-seconds", "7.5")
                for mode in ("adapter", "parent")]
    elif phase == "reserve":
        arms = [legacy_cardinal(workspace, backend), *(
            reserve_arm(backend, f"reserve-{reserve}", "--reserve", reserve)
            for reserve in ("static", "a1", "shape")
        ), reserve_arm(backend, "reuse-only", "--reuse-instance-encoding")]
    else:
        arms = [legacy_cardinal(workspace, backend),
                reserve_arm(backend, "study-cardinal"),
                reserve_arm(backend, "angle-adaptive", "--angle-policy", "adaptive"),
                reserve_arm(backend, "target-linear", "--target-policy", "linear"),
                reserve_arm(backend, "target-near-bound", "--target-policy", "near-bound"),
                reserve_arm(backend, "target-jump-backfill", "--target-policy", "jump-backfill")]
    manifest = {
        "version": 1, "dataset": "ADA-DO-02 A1-exposed diagnostic development", "arms": arms, "cases": cases,
        "code_commit": head(Path(__file__).resolve().parents[2]), "seeds": [206201], "wall_seconds": seconds,
        "solver_seconds": seconds - 1.25, "cleanup_reserve_seconds": 0.35, "job_memory_limit_bytes": 768 << 20,
        "recheck_seconds": 24, "recheck_memory_limit_bytes": 384 << 20, "sample_working_set": True,
        "order": {"strategy": "counterbalance", "seed": 206201},
        "setup": {"host_conditions": "Same physical P-core slot for all arms in a case/seed block",
                  "cache_policy": "Windows shared warm filesystem", "split_notes": "development only"},
        "dataset_metadata": {"split": "development", "previously_exposed": True, "phase": phase,
                             "case_register_sha256": sha(prior / "CASE_MANIFEST.json")},
    }
    output.parent.mkdir(exist_ok=True, parents=True)
    _pin(output, (json.dumps(manifest, separators=(",", ":")) + "\n").encode("ascii"))


def score(root):
    result = summarize(root)
    measures = {}
    for row in rows(root / "runs.jsonl"):
        arm = measures.setdefault(row["arm_id"], {"counts": Counter(), "verify_wall_s": [],
                                                  "verify_observed_runs": 0, "native_wall_s": []})
        timeline = Path(row["timeline_path"]) if row.get("timeline_path") else None
        if timeline is None or sha(timeline) != row["timeline_sha256"]:
            continue
        trial = Path(row["input_path"]).parent
        count_before = len(arm["verify_wall_s"])
        for path in sorted(trial.glob("**/*invocation.json")):
            if path.name != "verify-invocation.json" and path.parent.name not in {"verify-final", "verify-snapshot"}:
                continue
            receipt = read(path)
            if receipt.get("started_at") is None or receipt.get("finished_at") is None:
                continue
            role = "coordinator" if path.name == "verify-invocation.json" else "worker_or_standalone"
            arm["counts"][f"{role}:{receipt['status']}"] += 1
            arm["verify_wall_s"].append(receipt["finished_at"] - receipt["started_at"])
        arm["verify_observed_runs"] += len(arm["verify_wall_s"]) > count_before
        for path in sorted(trial.glob("**/receipt.json")):
            receipt = read(path)
            if "certificate_checks" not in receipt and "native_invocation" not in receipt:
                continue
            arm["counts"][f"action:{receipt['outcome']}"] += 1
            native = receipt.get("native_invocation")
            if native is not None and native.get("started_at") is not None and native.get("finished_at") is not None:
                arm["native_wall_s"].append(native["finished_at"] - native["started_at"])
    result["admission_profile"] = {}
    for arm, metrics in measures.items():
        result["admission_profile"][arm] = {
            "counts": metrics["counts"], "runs_with_verifier_receipt": metrics["verify_observed_runs"],
            **{key: {"samples": len(metrics[key]), "median": median(metrics[key]) if metrics[key] else None,
                     "total": sum(metrics[key])} for key in ("verify_wall_s", "native_wall_s")},
        }
    return result


def select_challenger(root):
    """Rank positive within-phase WA contrasts on the shared B1 cohort."""
    recipes = {
        "reserve": {"reserve-shape": "shape", "reserve-a1": "a1", "reuse-only": "static,cache"},
        "orientation": {"angle-adaptive": "static,adaptive", "target-linear": "static,linear",
                        "target-near-bound": "static,near-bound", "target-jump-backfill": "static,jump-backfill"},
    }
    controls = {"reserve": "reserve-static", "orientation": "study-cardinal"}
    candidates, evidence = [], {}
    for phase, options in recipes.items():
        directory = root / f"b1-team-{phase}"
        result = read(root / f"b1-team-{phase}-aggregate.json")
        require = (result["ledger_sha256"] == sha(directory / "runs.jsonl") and result["seconds"] == 30
                   and result["cases"] == 12)
        if not require:
            raise ValueError(f"unbound B1 score for {phase}")
        evidence[phase] = result["ledger_sha256"]
        control = result["arms"][controls[phase]]
        base = Fraction(control["wa_upper_mm2"])
        for arm, recipe in options.items():
            row = result["arms"][arm]
            delta = Fraction(row["wa_upper_mm2"]) - base
            candidates.append((row["status_counts"] == {"valid": 12} and control["status_counts"] == {"valid": 12},
                               delta, arm, recipe))
    qualified = sorted((delta, name, recipe) for valid, delta, name, recipe in candidates if valid and delta < 0)
    if qualified:
        _, name, recipe = qualified[0]
        reason = "All-valid arm with the largest within-phase reduction in exact total WA"
    else:
        name, recipe = "reuse-only", "static,cache"
        reason = "No all-valid factor improved total WA on B1; carry the byte-identical encoding control"
    return {
        "version": 1, "chosen_arm": name, "recipe": recipe, "reason": reason, "b1_ledger_pins": evidence,
        "contrasts": [{"arm": arm, "delta_wa_mm2": str(delta), "all_valid": valid}
                      for valid, delta, arm, _ in candidates],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("freeze")
    make.add_argument("--workspace", type=Path, required=True)
    make.add_argument("--phase", choices=("admission", "reserve", "orientation"), required=True)
    make.add_argument("--seconds", type=float, default=30)
    report = commands.add_parser("score")
    report.add_argument("--phase", type=Path, required=True)
    select = commands.add_parser("select")
    select.add_argument("--stage", type=Path, required=True)
    for command in (make, report, select):
        command.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "freeze":
        freeze(args.workspace.resolve(), args.output, phase=args.phase, seconds=args.seconds)
    elif args.command == "score":
        _pin(args.output, (json.dumps(score(args.phase), separators=(",", ":")) + "\n").encode("ascii"))
    else:
        _pin(args.output, (json.dumps(select_challenger(args.stage), indent=2) + "\n").encode("ascii"))


if __name__ == "__main__":
    main()
