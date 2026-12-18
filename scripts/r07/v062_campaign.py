"""Freeze a private, native R0 manifest for the v0.6.2 development comparison."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

from adagraph_nest.r07.benchmark import _read_manifest
from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.v06_host import memory_status, topology
from adagraph_nest.r07.v06_parallel import _exclusive, _pin

import v061_measure as a1

A1 = Path("experiments/V061/A0-A1")
DATASET = "AdaGraph-Nest A2 development"
ANCHORS = ("v06-frozen-bound-cardinal", "cardinal-direct", "v05-quota-ladder")
A1_PHASES = {"factorial12": 12, "ablation30": 30, "anytime-factorial30": 30,
             "horizon120": 120, "horizon120-ladder": 120,
             "horizon300": 300, "horizon300-ladder": 300}
CHECKOUT = Path(__file__).resolve().parents[2]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def clean_at(path, commit):
    require(a1.head(path) == commit, f"solver checkout differs from pin: {path}")
    require(not subprocess.check_output(["git", "-C", str(path), "status", "--porcelain"]),
            f"solver checkout is dirty: {path}")


def check_sums(root, index):
    result = {}
    for line in index.read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts
                and not any("holdout" in part.lower() or "heldout" in part.lower() for part in relative.parts)
                and name not in result and re.fullmatch("[0-9a-f]{64}", digest),
                "invalid or out-of-scope checksum entry")
        path = (root / relative).resolve(strict=True)
        require(path.is_relative_to(root.resolve()) and a1.sha(path) == digest, f"checksum mismatch at {name}")
        result[name] = digest
    require(bool(result), "empty checksum register")
    return result


def indexed_a1(stage):
    """Reconcile the public A1 evidence index with exact private phase bytes."""
    index = a1.read(stage / "EXPERIMENT_LEDGER/evidence-index.json")
    phases = {phase["phase"]: phase for phase in index["phases"]}
    required = {"attempts.jsonl", "checkpoint.sqlite3", "manifest.json", "provenance.json",
                "runs.jsonl", "schedule.json", "summary.json"}
    require(len(index["phases"]) == len(phases) and phases.keys() == A1_PHASES.keys()
            and index["terminal_runs"] == sum(item["runs"] for item in phases.values()), "A1 phase coverage differs")
    for name, metadata in phases.items():
        root = stage / "private" / name
        require(metadata["hashes"].keys() == required and metadata["outer_seconds"] == A1_PHASES[name],
                f"missing A1 provenance pins: {name}")
        for file_name, digest in metadata["hashes"].items():
            require(a1.sha(root / file_name) == digest, f"A1 evidence index mismatch: {name}/{file_name}")
        manifest = a1.read(root / "manifest.json")
        summary = a1.read(root / "summary.json")
        ledger = a1.rows(root / "runs.jsonl")
        require(manifest["code_commit"] == metadata["solver_checkout"] and summary["status"] == "complete"
                and len(ledger) == summary["completed_runs"] == metadata["runs"]
                and all(row["split"] == "development" for row in ledger), f"unexpected A1 phase identity: {name}")
        yield name, root, ledger


def official_inventory(workspace):
    selection_path = workspace / A1 / "private/selection-provenance.json"
    inventory_path = workspace / "experiments/V05/data/official-enriched/official-all-ranked.json"
    require(a1.sha(inventory_path) == a1.read(selection_path)["inventory_sha256"],
            "official development inventory pin changed")
    rows = a1.read(inventory_path)
    inventory = {row["id"]: row for row in rows}
    require(len(rows) == len(inventory) == 1000 and all(row["split"] == "development" for row in rows),
            "unexpected official development inventory")
    return {key: dict(row, input=str((inventory_path.parent / row["input"]).resolve()))
            for key, row in inventory.items()}


def load_locked(workspace):
    stage = workspace / A1
    public = a1.read(stage / "CASE_REGISTRY.json")
    private = a1.read(stage / "private/CASE_MANIFEST.json")
    identity = a1.read(stage / "private/selection-provenance.json")
    inventory = official_inventory(workspace)
    public_cases = {row["id"]: row for row in public["cases"]}
    private_cases = {row["id"]: row for row in private["cases"]}
    long_ids = set(private["long_case_ids"])
    require(public["version"] == private["version"] == 1 and public["split"] == "development"
            and len(public_cases) == len(public["cases"]) == len(private_cases) == len(private["cases"]) == 44
            and len(long_ids) == len(private["long_case_ids"]) == 12
            and long_ids == {key for key, row in public_cases.items() if row["long_horizon"]}
            and public_cases.keys() == private_cases.keys() == identity["identity_by_alias"].keys(),
            "locked 44-case development registry mismatch")
    cases = {}
    seen_digests = set()
    for alias, record in private_cases.items():
        public_row = public_cases[alias]
        canonical = identity["identity_by_alias"][alias]
        original = inventory[canonical["official_id"]]
        path = Path(record["input"]).resolve(strict=True)
        require(path == Path(original["input"])
                and path.is_relative_to((workspace / "datasets/ITHackathon/train").resolve())
                and record["split"] == original["split"] == "development"
                and record["family"] == original["family"]
                and all(record["metadata"][key] == public_row[key] for key in ("stratum", "role", "long_horizon")),
                f"locked selection identity differs: {alias}")
        problem = parse(path.read_bytes())
        require(record["sha256"] == original["sha256"] == problem.source_sha256
                and canonical["problem_digest"] == problem.problem_digest
                and problem.problem_digest not in seen_digests, f"locked case bytes or canonical identity differ: {alias}")
        seen_digests.add(problem.problem_digest)
        # Keep the frozen official geometry descriptors and the A1 selection provenance together.
        cases[alias] = dict(record, input=str(path), metadata={**original["metadata"], **record["metadata"]})
    return cases


def exposures(ledgers, cases):
    exposure_by_sha = defaultdict(set)
    for phase, ledger in ledgers:
        for row in ledger:
            exposure_by_sha[row["input_sha256"]].add(phase)
    return {alias: ("a1_long" if any(A1_PHASES[phase] >= 120 for phase in phases)
                    else "a1_short_only" if phases else "new_to_a1")
            for alias, case in cases.items() for phases in [exposure_by_sha[case["sha256"]]]}


def choose_cases(cases, exposure):
    """Choose 16 fresh and 8 measured cases with all ten strata and both selection roles."""
    selected = []
    strata = Counter()
    roles = Counter()

    def take(label, count):
        for _ in range(count):
            eligible = [key for key in cases if exposure[key] == label and key not in selected]
            require(eligible, f"locked cohort cannot supply the intended {label} exposure")
            key = min(eligible, key=lambda alias: (
                strata[cases[alias]["metadata"]["stratum"]],
                roles[cases[alias]["metadata"]["role"]],
                sha256(f"v062-b2:{a1.SEED}:{alias}".encode()).digest()))
            selected.append(key)
            strata[cases[key]["metadata"]["stratum"]] += 1
            roles[cases[key]["metadata"]["role"]] += 1

    take("new_to_a1", 16)
    short = min(4, sum(label == "a1_short_only" for label in exposure.values()))
    take("a1_short_only", short)
    take("a1_long", 8 - short)
    require(set(strata) == {row["metadata"]["stratum"] for row in cases.values()} and len(roles) == 2,
            "B2 selection lacks frozen stratum or role coverage")
    return [dict(cases[key], metadata={**cases[key]["metadata"], "a1_exposure": exposure[key]}) for key in selected]


def baseline_arms(workspace, stage, backend):
    horizon = a1.read(stage / "private/horizon120/manifest.json")
    ladder = a1.read(stage / "private/horizon120-ladder/manifest.json")
    factorial_checkout = workspace / "worktrees/v061-horizon-runner"
    clean_at(factorial_checkout, horizon["code_commit"])
    clean_at(workspace / "worktrees/v05-integration", a1.V05)
    arms = {arm["id"]: arm for manifest in (horizon, ladder) for arm in manifest["arms"]}
    bound = a1.packing_wrapper(workspace, backend)
    cardinal = a1.factorial_arm(backend, "cardinal", "direct", False)
    require(bound == arms[bound["id"]] and cardinal == arms[cardinal["id"]],
            "A1 baseline manifest disagrees with executable source recipes or reference Python")
    # Evaluate the original module from the exact horizon source tree, regardless of the B2 checkout.
    source = factorial_checkout / "src"
    module = cardinal["argv"][2]
    launcher = ("import os,runpy,sys; src=sys.argv.pop(1); "
                "sys.path.insert(0,src); os.environ['PYTHONPATH']=src; "
                "runpy.run_module(sys.argv.pop(1),run_name='__main__')")
    cardinal["argv"] = [sys.executable, "-c", launcher, str(source), module, *cardinal["argv"][3:]]
    implementation = source / "adagraph_nest/r07/v061_factorial.py"
    cardinal["artifacts"] = {**cardinal["artifacts"], str(implementation): a1.sha(implementation)}
    quota = arms["v05-quota-ladder"]
    require(quota["mode"] == "external" and quota["argv"][0] == sys.executable
            and quota["argv"][3] == a1.V05 and quota["argv"][5:] == a1.common(backend)
            and all(a1.sha(Path(path)) == pin for path, pin in quota["artifacts"].items()),
            "A1 external-ladder pins or source recipe differ")
    return [quota, bound, cardinal]


def challenger_arm(spec, backend):
    name, separator, recipe = spec.partition("=")
    reserve, *options = recipe.split(",")
    require(separator and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9-]{0,47}", name) and name not in ANCHORS
            and reserve in ("static", "a1", "shape") and len(set(options)) == len(options)
            and set(options) <= {"adaptive", "linear", "near-bound", "jump-backfill", "cache"}
            and len({"linear", "near-bound", "jump-backfill"}.intersection(options)) <= 1,
            "challenger must be NAME=static|a1|shape[,adaptive][,linear|near-bound|jump-backfill][,cache]")
    argv = [sys.executable, "-m", "adagraph_nest.r07.v062_packing", "{input}",
            "--backend-path", str(backend), "--work-dir", "{work_dir}", "--seconds", "{seconds}",
            "--seed", "{seed}", "--anytime", "--engine", "packing-v062", "--reserve", reserve]
    if "adaptive" in options:
        argv.extend(("--angle-policy", "adaptive"))
    for target in ("near-bound", "linear", "jump-backfill"):
        if target in options:
            argv.extend(("--target-policy", target))
    if "cache" in options:
        argv.append("--reuse-instance-encoding")
    return {"id": name, "mode": "anytime", "argv": argv, "artifacts": [str(backend)]}


def official_cases(cases):
    """Expose locked inputs under their official names; the harness hashes bytes."""
    result = []
    for case in cases:
        path = Path(case["input"])
        require(re.fullmatch(r"set_[0-9]{6}\.json", path.name), "not an official development filename")
        result.append({key: value for key, value in case.items() if key not in {"id", "sha256"}}
                      | {"id": path.stem})
    require(len(result) == len({case["id"] for case in result}), "duplicate official filename")
    return result


def capture_profile(workspace, slots):
    """Capture exactly the masks the R0 runner selects, while holding its shared lock."""
    lock = workspace / "experiments/v06-benchmark.lock"
    require(lock.is_file(), "shared workspace benchmark lock must already exist")
    with _exclusive(lock):
        cores = topology()
        tier = max(core.efficiency_class for core in cores)
        eligible = [core for core in cores if core.efficiency_class == tier]
        require(1 <= slots <= len(eligible), "requested more slots than physical P cores")
        return {"core_class": "performance", "lock_path": str(lock), "workers": slots,
                "slots": [[core.one_thread, core.efficiency_class] for core in eligible[:slots]],
                "memory": memory_status()}


def private_output(workspace, output):
    output = output.resolve()
    roots = [workspace / "experiments/V062/private", workspace / "experiments/V062/A2/private"]
    require(any(output.is_relative_to(root.resolve()) and root.resolve().is_relative_to(workspace)
                for root in roots), "put private manifests under the campaign private directory")
    return output


def freeze_cohort(workspace):
    stage = workspace / A1
    check_sums(stage, stage / "SHA256SUMS.txt")
    cases = load_locked(workspace)
    history = [(name, ledger) for name, _, ledger in indexed_a1(stage)]
    selected = choose_cases(cases, exposures(history, cases))
    return {"version": 1, "phase": "B2", "cases": official_cases(selected),
            "case_manifest_sha256": a1.sha(stage / "private/CASE_MANIFEST.json"),
            "a1_evidence_index_sha256": a1.sha(stage / "EXPERIMENT_LEDGER/evidence-index.json")}


def pin_json(output, value):
    raw = (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode("ascii")
    output.parent.mkdir(parents=True, exist_ok=True)
    _pin(output, raw)


def freeze_b2(workspace, output, slots, challengers, commit, seeds, cohort_path=None):
    workspace = workspace.resolve(strict=True)
    stage = workspace / A1
    output = private_output(workspace, output)
    cohort = freeze_cohort(workspace)
    if cohort_path is not None:
        require(a1.read(private_output(workspace, cohort_path)) == cohort,
                "frozen private B2 cohort differs from the reconciled selection")
    backend, = (workspace / "backends/packingsolver" / a1.BACKEND / "distribution").rglob("packingsolver_irregular.exe")
    require(a1.sha(backend) == a1.BACKEND_SHA, "unexpected native binary")
    arms = baseline_arms(workspace, stage, backend) + [challenger_arm(spec, backend) for spec in challengers]
    require(len({arm["id"] for arm in arms}) == len(arms), "duplicate arm ID")
    require(re.fullmatch(r"[0-9a-f]{40}", commit), "expected exact integrated Git SHA")
    require(seeds and all(type(seed) is int and seed >= 0 for seed in seeds) and len(seeds) == len(set(seeds)),
            "expected one or more distinct nonnegative seeds")
    profile = capture_profile(workspace, slots)
    common = a1.read(stage / "private/horizon120/manifest.json")
    manifest = {**common, "dataset": DATASET, "code_commit": commit, "seeds": seeds,
                "cases": cohort["cases"], "arms": arms,
                "dataset_metadata": {"phase": "B2", "role": "development only", "host_capture": profile,
                    "case_manifest_sha256": cohort["case_manifest_sha256"],
                    "a1_evidence_index_sha256": cohort["a1_evidence_index_sha256"]}}
    if output.exists():
        # Preserve the original observation when checking an already frozen manifest.
        profile["memory"] = a1.read(output)["dataset_metadata"]["host_capture"]["memory"]
    raw = json.dumps(manifest, ensure_ascii=True, sort_keys=True, indent=2).encode("ascii")
    _read_manifest(raw, output.parent)
    pin_json(output, manifest)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True, dest="command")
    plan = sub.add_parser("freeze-cohort", help="pin the offline selection without acquiring the benchmark lock")
    plan.add_argument("--workspace", required=True, type=Path)
    plan.add_argument("--output", required=True, type=Path)
    freeze = sub.add_parser("freeze-b2")
    freeze.add_argument("--workspace", required=True, type=Path)
    freeze.add_argument("--output", required=True, type=Path)
    freeze.add_argument("--slots", type=int, default=3)
    freeze.add_argument("--cohort", type=Path, help="verify this previously frozen private cohort")
    freeze.add_argument("--challenger", action="append", required=True)
    freeze.add_argument("--code-commit", default=None, help="full integrated runner Git SHA (default current checkout)")
    freeze.add_argument("--seed", action="append", type=int, help="repeat for a separately frozen seed tranche")
    args = parser.parse_args(argv)
    try:
        if args.command == "freeze-cohort":
            workspace = args.workspace.resolve(strict=True)
            cohort = freeze_cohort(workspace)
            pin_json(private_output(workspace, args.output), cohort)
            print(f"Frozen B2 cohort: {len(cohort['cases'])} development cases.")
            return
        manifest = freeze_b2(args.workspace, args.output, args.slots, args.challenger,
                             args.code_commit or a1.head(CHECKOUT), args.seed or [a1.SEED], args.cohort)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    print(f"Frozen B2: {len(manifest['cases'])} development cases, {len(manifest['arms'])} arms, "
          f"{len(manifest['seeds'])} seed(s).")


if __name__ == "__main__":
    main()
