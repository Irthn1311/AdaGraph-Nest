"""Freeze small A0–A1 experiments and aggregate independent verified scores."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import itertools
import json
from pathlib import Path
import subprocess
import sys

from adagraph_nest.r07.v06_parallel import _pin, _write
from adagraph_nest.r07.v06_registry_profile import distribution


FROZEN = "b1db02b1bd9aec4ab5a30c0f70f702e611fc4248"
V05 = "ba630ae97360f7f06408279556d50966df4f6d84"
BACKEND = "43062ab1acda30b605fb406e0318a6a2eee1dbb0"
BACKEND_SHA = "1d587164dc6c10d5e673da7c1c261eb24b26952d4e96c7f705a933efa0409014"
SEED = 106101
ADAPTIVE_FACTORS = ("adaptive-verifier-reserve", "adaptive-orthogonal-duration", "near-bound", "stagnation",
                    "cardinal-escalation", "geometry-informed")


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def head(path):
    return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()


def packing_wrapper(workspace, backend):
    frozen = workspace / "worktrees/v06-campaign-runner"
    if head(frozen) != FROZEN or subprocess.check_output(["git", "-C", str(frozen), "status", "--porcelain"]):
        raise ValueError("frozen solver checkout changed")
    # Running the module from its own src gives that checkout priority without a Git probe per invocation.
    source = frozen / "src"
    launcher = "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('adagraph_nest.r07.v06_packing',run_name='__main__')"
    return {"id": "v06-frozen-bound-cardinal", "mode": "anytime",
            "argv": [sys.executable, "-c", launcher, str(source), *common(backend), "--anytime",
                     "--engine", "packing-v06", "--growth", "bound", "--first-kernel", "orthogonal"],
            "artifacts": {str(backend): BACKEND_SHA, str(source / "adagraph_nest/r07/v06_packing.py"):
                          sha(source / "adagraph_nest/r07/v06_packing.py")}}


def common(backend):
    return ["{input}", "--seconds", "{seconds}", "--seed", "{seed}", "--work-dir", "{work_dir}",
            "--backend-path", str(backend)]


def factorial_arm(backend, angle, engine, fixed):
    argv = [sys.executable, "-m", "adagraph_nest.r07.v061_factorial", *common(backend),
            "--rotation", angle, "--native-engine", engine]
    argv.extend(["--target-k", "{target_k}"] if fixed else ["--anytime", "--engine", "packing-v061-factorial"])
    return {"id": f"{angle}-{engine}", "mode": "fixed" if fixed else "anytime", "argv": argv,
            "artifacts": {str(backend): BACKEND_SHA}}


def adaptive_arm(backend, factor):
    return {"id": factor, "mode": "anytime", "artifacts": {str(backend): BACKEND_SHA},
            "argv": [sys.executable, "-m", "adagraph_nest.r07.v061_adaptive", *common(backend), "--anytime",
                     "--engine", "packing-v061", "--" + factor]}


def archive_incumbents(stage):
    best = defaultdict(int)
    for name in ("full120-baselines", "full120-v06-challengers"):
        for row in rows(stage / name / "runs.jsonl"):
            if row["status"] == "valid" and row.get("verified_n") == row["n"]:
                best[row["input_sha256"]] = max(best[row["input_sha256"]], row["n"])
    return best


def sample(workspace, case_file):
    register = workspace / "experiments/V05/data/official-enriched/official-all-ranked.json"
    source = read(register)
    assert len(source) == 1000
    if case_file:
        selection = read(case_file)
        if isinstance(selection, dict) and "long_case_ids" in selection:
            official_by_sha = {row["sha256"]: row for row in source}
            selected_ids = set(selection["long_case_ids"])
            selected = [row for row in selection["cases"] if row["id"] in selected_ids]
            if len(selected) != len(selected_ids) or len({row["sha256"] for row in selected}) != len(selected):
                raise ValueError("duplicate or missing long-horizon selection")
            cases = []
            for row in selected:
                canonical = official_by_sha[row["sha256"]]
                if row["split"] != "development" or canonical["split"] != "development":
                    raise ValueError("a research measurement cannot use a held-out case")
                cases.append(dict(canonical, id=row["id"]))
            return [dict(case, input=str((register.parent / case["input"]).resolve(strict=True))) for case in cases]
        chosen = set(selection if isinstance(selection, list) else selection["case_ids"])
        cases = [row for row in source if row["id"] in chosen]
        if len(cases) != len(chosen):
            raise ValueError("stage selection does not match the official development register")
    else:
        # Pick cases deterministically before running the factorial, one per census stratum.
        by_stratum = defaultdict(list)
        for row in source:
            if row["metadata"]["judge_model_combined_upper_bound"] >= 2:
                by_stratum[row["metadata"]["stratum"]].append(row)
        cases = [min(group, key=lambda row: sha256(f"{SEED}:{row['id']}".encode()).digest())
                 for _, group in sorted(by_stratum.items())]
    return [dict(case, input=str((register.parent / case["input"]).resolve(strict=True))) for case in cases]


def freeze(args):
    workspace = args.workspace.resolve()
    out = args.output.resolve()
    backend, = (workspace / "backends/packingsolver" / BACKEND / "distribution").rglob("packingsolver_irregular.exe")
    if sha(backend) != BACKEND_SHA:
        raise ValueError("unexpected native binary")
    cases = sample(workspace, args.cases)
    fixed = args.phase == "factorial"
    if fixed:
        best = archive_incumbents(workspace / "experiments/V06")
        for case in cases:
            upper = case["metadata"]["judge_model_combined_upper_bound"]
            if upper < 1:
                raise ValueError("fixed-target cases require a positive certified upper bound")
            target = best[case["sha256"]] + 1 if case["sha256"] in best else (upper + 1) // 2
            case["target_k"] = min(upper, target)
        arms = [factorial_arm(backend, angle, engine, True) for angle, engine in
                itertools.product(("cardinal", "continuous"), args.engines)]
    else:
        if not args.cases:
            raise ValueError("anytime phases require a frozen case ID list")
        arms = [packing_wrapper(workspace, backend)]
        arms.extend(factorial_arm(backend, angle, engine, False) for angle, engine in args.recipes)
        arms.extend(adaptive_arm(backend, factor) for factor in args.adaptive)
        if args.extra_arms:
            arms.extend(read(args.extra_arms))
    out.parent.mkdir(parents=True, exist_ok=True)
    commit = head(Path(__file__).resolve().parents[2])
    manifest = {"version": 1, "dataset": "AdaGraph-Nest A0-A1 development", "code_commit": commit,
                "wall_seconds": args.seconds, "solver_seconds": args.seconds - 1.25, "cleanup_reserve_seconds": .35,
                "job_memory_limit_bytes": 768 << 20, "sample_working_set": True, "recheck_seconds": 24,
                "recheck_memory_limit_bytes": 384 << 20, "seeds": [args.seed],
                "dataset_metadata": {"phase": args.phase, "role": "development only", "frozen_solver": FROZEN},
                "setup": {"host_conditions": "Matched physical P-core slots, one logical CPU per Job Object",
                          "cache_policy": "shared warm Windows filesystem", "split_notes": "official development only"},
                "order": {"strategy": "counterbalance", "seed": SEED}, "cases": cases, "arms": arms}
    _pin(out, (json.dumps(manifest, ensure_ascii=True, separators=(",", ":")) + "\n").encode("ascii"))


def summarize(root):
    summary = read(root / "summary.json")
    raw = rows(root / "runs.jsonl")
    manifest = read(root / "manifest.json")
    keys = {(case["id"], seed, arm["id"]) for case, seed, arm in
            itertools.product(manifest["cases"], manifest["seeds"], manifest["arms"])}
    if summary["status"] != "complete" or len(raw) != len(keys) or keys != {
            (row["case_id"], row["seed"], row["arm_id"]) for row in raw}:
        raise ValueError(f"{root.name} is not a complete matched phase")
    result = {"scope": "development; longer budgets explore headroom", "seconds": manifest["wall_seconds"],
              "cases": len(manifest["cases"]), "runs": len(raw), "arms": {}, "by_stratum": {},
              "manifest_sha256": sha(root / "manifest.json"), "ledger_sha256": sha(root / "runs.jsonl"),
              "checkpoint_sha256": sha(root / "checkpoint.sqlite3"), "status": summary["status_counts"]}
    for arm in manifest["arms"]:
        name = arm["id"]
        selected = [row for row in raw if row["arm_id"] == name]
        verdicts = Counter(row["status"] for row in selected)
        outcomes = Counter()
        dispatch_reasons = Counter()
        reserve_changed = 0
        policy_receipts = 0
        for row in selected:
            if not row.get("timeline_path"):
                continue
            timeline = Path(row["timeline_path"])
            if sha(timeline) != row["timeline_sha256"]:
                raise ValueError("solver timeline digest changed")
            events = [record["reported"] for record in rows(timeline)]
            if row["mode"] == "fixed":
                outcomes.update(event["outcome"] for event in events if event.get("event") == "fixed_target_result")
            for event in events:
                if event.get("event") == "dispatch":
                    dispatch_reasons.update(event[key] for key in ("kernel_reason", "target_reason") if key in event)
                if name == "adaptive-verifier-reserve" and event.get("event") == "action_outcome":
                    path = Path(event["receipt_path"]).resolve()
                    if not path.is_relative_to(timeline.resolve().parent):
                        raise ValueError("verification reserve receipt leaves its invocation")
                    data = read(path)
                    if "base_verification_reserve_seconds" in data:
                        policy_receipts += 1
                        reserve_changed += data["verification_reserve_seconds"] != data["base_verification_reserve_seconds"]
        result["arms"][name] = {"status_counts": verdicts, "kits": sum(row["n"] for row in selected),
            "positive": sum(row["n"] > 0 for row in selected),
            "target_reached": sum(row["n"] > 0 and row["n"] == row["target_k"] for row in selected),
            "wa_upper_mm2": str(sum(Fraction(row["wa_upper_mm2"]) for row in selected)),
            "fixed_target_outcomes": outcomes, "dispatch_reasons": dispatch_reasons,
            "adaptive_reserve_actions_with_receipt": policy_receipts, "adaptive_reserve_actions_changed": reserve_changed,
            "first_gain_s": distribution([row["time_to_first_gain_outer_seconds_reported"] for row in selected
                if row["status"] == "valid" and row.get("time_to_first_gain_outer_seconds_reported") is not None]),
            "best_gain_s": distribution([row["time_to_last_gain_outer_seconds_reported"] for row in selected
                if row["status"] == "valid" and row.get("time_to_last_gain_outer_seconds_reported") is not None]),
            "wall_s": distribution([row["wall_seconds"] for row in selected]),
            "peak_sampled_rss_bytes": distribution([row["sampled_peak_tree_working_set_bytes"] for row in selected
                if row.get("sampled_peak_tree_working_set_bytes") is not None])}
        for row in selected:
            stratum = row["case_metadata"]["stratum"]
            bucket = result["by_stratum"].setdefault(stratum, {}).setdefault(name, {"runs": 0, "kits": 0, "positive": 0})
            bucket["runs"] += 1
            bucket["kits"] += row["n"]
            bucket["positive"] += row["n"] > 0
    per_arm = {arm["id"]: {(row["case_id"], row["seed"]): Fraction(row["wa_upper_mm2"])
                            for row in raw if row["arm_id"] == arm["id"]} for arm in manifest["arms"]}
    result["paired_wa"] = []
    for (first, a), (second, b) in itertools.combinations(per_arm.items(), 2):
        delta = [a[key] - b[key] for key in a]
        result["paired_wa"].append({"arm": first, "reference": second, "wins": sum(x < 0 for x in delta),
                                    "ties": sum(x == 0 for x in delta), "losses": sum(x > 0 for x in delta),
                                    "exact_delta_mm2": str(sum(delta))})
    return result


def select(phase, output):
    summary = summarize(phase)
    if summary["seconds"] != 30:
        raise ValueError("the horizon selection requires complete 30-second development ablation")
    assessments = summary["arms"]
    choices = [name for name in assessments if name != "v06-frozen-bound-cardinal"]
    best = min(choices, key=lambda name: (-assessments[name]["status_counts"].get("valid", 0),
                                         Fraction(assessments[name]["wa_upper_mm2"]),
                                         -assessments[name]["kits"], name))
    freeze = {"challenger": best, "control": "v06-frozen-bound-cardinal",
              "selection_criterion": "max valid results, min exact upper WA, max kits, deterministic name tie-break",
              "source_ledger_sha256": summary["ledger_sha256"], "target_budgets_seconds": [120, 300],
              "scope": "development confirmation on same diagnostic cases, no holdout inference"}
    _pin(output, (json.dumps(freeze, separators=(",", ":")) + "\n").encode("ascii"))


def ladder_replay(workspace, phase, output):
    reference = summarize(phase)
    manifest = read(phase / "manifest.json")
    frozen = workspace / "worktrees/v05-integration"
    script = workspace / "experiments/V05/v05_packing_ladder.py"
    project = Path(__file__).resolve().parents[2]
    wrapper = project / "scripts/r07/v06_pinned_ladder.py"
    backend, = (workspace / "backends/packingsolver" / BACKEND / "distribution").rglob("packingsolver_irregular.exe")
    script_sha = "79bc0d62ad01653a92b1d95cce069514070918da80c8a8e48cff2cbe80ba2819"
    if head(frozen) != V05 or sha(script) != script_sha or sha(backend) != BACKEND_SHA:
        raise ValueError("v0.5 quota ladder provenance changed")
    manifest.update(code_commit=head(project),
        dataset_metadata={**manifest["dataset_metadata"], "role": "v0.5 reference replay in separate tranche",
                          "paired_reference_ledger_sha256": reference["ledger_sha256"]},
        arms=[{"id": "v05-quota-ladder", "mode": "external",
               "argv": [sys.executable, str(wrapper), str(frozen), V05, str(script), *common(backend)],
               "artifacts": {str(wrapper): sha(wrapper), str(script): script_sha, str(backend): BACKEND_SHA}}])
    _pin(output, (json.dumps(manifest, ensure_ascii=True, separators=(",", ":")) + "\n").encode("ascii"))


def factorial_replay(workspace, phase, output, *, discrete=False):
    reference = summarize(phase)
    manifest = read(phase / "manifest.json")
    if reference["seconds"] != 30 or "cardinal-direct" not in reference["arms"]:
        raise ValueError("anytime factorial requires a closed cardinal-direct 30-second anchor")
    backend, = (workspace / "backends/packingsolver" / BACKEND / "distribution").rglob("packingsolver_irregular.exe")
    if sha(backend) != BACKEND_SHA:
        raise ValueError("unexpected native binary")
    recipes = [("cardinal", "auto"), ("continuous", "auto"), ("continuous", "direct")]
    if discrete:
        recipes.append(("geometry-discrete", "direct"))
    manifest.update(code_commit=head(Path(__file__).resolve().parents[2]),
        dataset_metadata={**manifest["dataset_metadata"], "role": "anytime angle × engine development replay",
                          "paired_reference_ledger_sha256": reference["ledger_sha256"]},
        arms=[factorial_arm(backend, angle, engine, False) for angle, engine in recipes])
    _pin(output, (json.dumps(manifest, ensure_ascii=True, separators=(",", ":")) + "\n").encode("ascii"))


def compare_tranches(first, second, anchor=None):
    def load(root):
        summary = summarize(root)
        provenance = read(root / "provenance.json")
        return summary, provenance, rows(root / "runs.jsonl")

    a, pa, left = load(first)
    b, pb, right = load(second)
    for key in ("budget", "solver_seconds", "external_recheck_budget", "runtime_profile", "verifier_version",
                "python_executable_sha256"):
        if pa[key] != pb[key]:
            raise ValueError(f"tranches differ on {key}")
    if anchor:
        left = [row for row in left if row["arm_id"] == anchor]
    if not left or not right:
        raise ValueError("both tranches need completed rows")
    pairs = {}
    for source in (left, right):
        for row in source:
            key = row["case_id"], row["seed"], row["input_sha256"]
            pairs.setdefault(row["arm_id"], {})[key] = row
    contrasts = []
    for x, y in itertools.combinations(pairs, 2):
        best, other = pairs[x], pairs[y]
        if best.keys() != other.keys():
            raise ValueError("tranches do not have the same case and seed keys")
        for key in best:
            if best[key]["requested_job_affinity_mask"] != other[key]["requested_job_affinity_mask"]:
                raise ValueError("different affinity mask within a paired input")
        delta = [Fraction(best[k]["wa_upper_mm2"]) - Fraction(other[k]["wa_upper_mm2"]) for k in best]
        contrasts.append({"arm": x, "reference": y, "wins": sum(d < 0 for d in delta), "ties": sum(d == 0 for d in delta),
                          "losses": sum(d > 0 for d in delta), "exact_delta_mm2": str(sum(delta))})
    return {"scope": "Development quality comparison across serial matched tranches; a runtime speed claim requires controlled replay.",
            "ledger_sha256": [a["ledger_sha256"], b["ledger_sha256"]], "outer_seconds": a["seconds"],
            "arms": {k: (a["arms"] | b["arms"])[k] for k in pairs}, "paired_wa": contrasts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("freeze")
    prepare.add_argument("--workspace", type=Path, required=True)
    prepare.add_argument("--output", type=Path, required=True)
    prepare.add_argument("--phase", choices=("factorial", "anytime"), required=True)
    prepare.add_argument("--seconds", type=int, required=True)
    prepare.add_argument("--seed", type=int, default=SEED)
    prepare.add_argument("--cases", type=Path)
    prepare.add_argument("--engines", nargs="+", choices=("auto", "tree", "direct", "tree-plus-maximal"),
                         default=("auto", "tree", "direct"))
    prepare.add_argument("--recipes", type=lambda s: s.split(":"), nargs="+", default=[])
    prepare.add_argument("--adaptive", nargs="+", choices=ADAPTIVE_FACTORS, default=[])
    prepare.add_argument("--extra-arms", type=Path)
    score = commands.add_parser("score")
    score.add_argument("--phase", type=Path, required=True)
    score.add_argument("--output", type=Path, required=True)
    choose = commands.add_parser("select")
    choose.add_argument("--phase", type=Path, required=True)
    choose.add_argument("--output", type=Path, required=True)
    replay = commands.add_parser("replay-ladder")
    replay.add_argument("--workspace", type=Path, required=True)
    replay.add_argument("--phase", type=Path, required=True)
    replay.add_argument("--output", type=Path, required=True)
    factors = commands.add_parser("replay-factorial")
    factors.add_argument("--workspace", type=Path, required=True)
    factors.add_argument("--phase", type=Path, required=True)
    factors.add_argument("--output", type=Path, required=True)
    factors.add_argument("--discrete", action="store_true")
    comparison = commands.add_parser("compare-tranches")
    comparison.add_argument("--first", type=Path, required=True)
    comparison.add_argument("--second", type=Path, required=True)
    comparison.add_argument("--anchor")
    comparison.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "freeze":
        freeze(args)
    elif args.command == "score":
        _write(args.output, summarize(args.phase))
    elif args.command == "select":
        select(args.phase, args.output)
    elif args.command == "replay-ladder":
        ladder_replay(args.workspace.resolve(), args.phase.resolve(), args.output.resolve())
    elif args.command == "replay-factorial":
        factorial_replay(args.workspace.resolve(), args.phase.resolve(), args.output.resolve(), discrete=args.discrete)
    else:
        _write(args.output, compare_tranches(args.first, args.second, args.anchor))


if __name__ == "__main__":
    main()
