"""Freeze and score matched hardware-capacity probes for the Windows campaign."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from adagraph_nest.r07.v06_parallel import _write
from adagraph_nest.r07.v06_registry_profile import distribution


SEED = 10601
SAMPLE_SEED = 10683
LIMIT = 20
PHASES = ("full120-baselines", "full120-v06-challengers")
HARNESS = {"src/adagraph_nest/r07/v06_parallel.py", "src/adagraph_nest/r07/v06_host.py"}


def read(path):
    return json.loads(path.read_bytes())


def digest(raw):
    return sha256(raw).hexdigest()


def read_rows(path):
    raw = path.read_bytes()
    return [json.loads(line) for line in raw.splitlines()], digest(raw)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def freeze(workspace, runner, output):
    if output.exists():
        raise ValueError("capacity probe output already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".capacity-probe-") as temporary:
        build = Path(temporary) / "plan"
        prototypes(workspace, runner, build)
        build.rename(output)


def prototypes(workspace, runner, output):
    stage = workspace / "experiments/V06"
    pinned = read(stage / "official-finalists-freeze.json")["code_commit"]
    changes = set(git(runner, "diff", "--name-only", pinned, "HEAD", "--", "src").splitlines())
    if not changes <= HARNESS or git(runner, "status", "--porcelain"):
        raise ValueError("capacity probe must use the frozen solver sources in a clean runner checkout")
    phases = [stage / name for name in PHASES]
    manifests = [read(path / "manifest.json") for path in phases]
    arms = [arm for manifest in manifests for arm in manifest["arms"]]
    arm_ids = {arm["id"] for arm in arms}
    if len(arms) != len(arm_ids) or len(arms) != 4:
        raise ValueError("expected the four frozen official configurations")
    raw_plan = (stage / "official-finalists-freeze.json").read_bytes()
    report = {"scope": "Hardware-capacity development only. Official campaign and scores remain untouched.",
              "runner_commit": git(runner, "rev-parse", "HEAD"), "solver_commit": pinned,
              "official_freeze_sha256": digest(raw_plan), "profiles": {}, "baseline_120s": {}}
    source_cases = {case["id"]: case for case in manifests[0]["cases"]}
    if len(source_cases) != 1000 or {case["id"]: case["sha256"] for case in manifests[1]["cases"]} != {
            case_id: case["sha256"] for case_id, case in source_cases.items()}:
        raise ValueError("the official case populations differ")
    ranked = sorted(source_cases, key=lambda case_id: digest(f"{SAMPLE_SEED}:{case_id}".encode("ascii")))
    selected = []
    quotas = Counter()
    for case_id in ranked:
        group = source_cases[case_id]["metadata"]["stratum"]
        if quotas[group] < 2:
            quotas[group] += 1
            selected.append(case_id)
    if len(selected) != LIMIT or any(count != 2 for count in quotas.values()):
        raise ValueError("short capacity probe requires 20 cases across the ten official strata")

    past = defaultdict(dict)
    first_rates = []
    for phase in phases:
        rows, sha = read_rows(phase / "runs.jsonl")
        report["baseline_120s"][phase.name] = {"sha256": sha, "terminal_rows": len(rows)}
        closed = read(phase / "summary.json")
        if closed["active_runs"] or closed["completed_runs"] != len(rows):
            raise ValueError("120-second score reference must be a drained checkpoint")
        first_rates.append(closed["throughput_runs_hour_since_resume"])
        for row in rows:
            key = row["case_id"], row["arm_id"]
            if row["seed"] != SEED or key[1] in past[key[0]] or row["input_sha256"] != source_cases[key[0]]["sha256"]:
                raise ValueError("archived comparison does not match the official recipe")
            past[key[0]][key[1]] = row
    paired = [case_id for case_id in ranked if past[case_id].keys() == arm_ids][:LIMIT]
    if len(paired) != LIMIT:
        raise ValueError("need 20 existing P6 complete four-arm blocks before the 120-second replay")
    reference = [past[case_id][arm][field] for case_id in paired for arm in sorted(arm_ids)
                 for field in ("run_id", "input_sha256", "status", "n", "wa_upper_mm2")]
    report["baseline_120s"]["selected_result_digest"] = digest(json.dumps(reference).encode("ascii"))
    report["baseline_120s"]["tranche_runs_hour_estimate"] = len(first_rates) / sum(1 / rate for rate in first_rates)
    output.mkdir(parents=True, exist_ok=False)
    for name, cases, wall in (("short", selected, 18), ("full", paired, 120)):
        manifest = {key: manifests[0][key] for key in (
            "version", "job_memory_limit_bytes", "recheck_seconds", "recheck_memory_limit_bytes",
            "cleanup_reserve_seconds", "sample_working_set",
        )}
        manifest.update(dataset="V06 hardware-capacity development", code_commit=report["runner_commit"],
                        wall_seconds=wall, solver_seconds=wall - (2.0 if wall == 120 else 0.75),
                        seeds=[SEED], arms=arms, cases=[source_cases[case_id] for case_id in cases],
                        order={"strategy": "counterbalance", "seed": SAMPLE_SEED},
                        setup={"cache_policy": "shared warm Windows file cache",
                               "host_conditions": "one logical CPU per invocation, same slot in each block",
                               "split_notes": "short stratified development or prior matched P6 replay"})
        _write(output / f"{name}.json", manifest)
        report["profiles"][name] = {"cases": len(cases), "outer_seconds": wall,
                                    "manifest_sha256": digest((output / f"{name}.json").read_bytes())}
    fields = ("case_id", "arm_id", "run_id", "seed", "status", "n", "wa_upper_mm2", "wall_seconds", "cleanup_confirmed",
              "deadline_met", "sampled_peak_tree_working_set_bytes", "reported_peak_job_memory_bytes", "efficiency_class")
    _write(output / "p6-full-reference-private.json", [{field: row.get(field) for field in fields}
            for case_id in paired for arm in sorted(arm_ids) for row in [past[case_id][arm]]])
    _write(output / "probe-design.json", report)


def score(result):
    phase = read(result / "summary.json")
    manifest = read(result / "manifest.json")
    provenance = read(result / "provenance.json")
    rows, sha = read_rows(result / "runs.jsonl")
    expected = {(case["id"], seed, arm["id"]) for case in manifest["cases"] for seed in manifest["seeds"]
                for arm in manifest["arms"]}
    if phase["status"] != "complete" or len(rows) != len(expected) or {
            (row["case_id"], row["seed"], row["arm_id"]) for row in rows} != expected:
        raise ValueError(f"incomplete capacity probe: {result.name}")
    groups = defaultdict(set)
    for row in rows:
        groups[(row["case_id"], row["seed"])].add((row["cpu_slot"], row["efficiency_class"]))
    if any(len(slots) != 1 for slots in groups.values()):
        raise ValueError(f"capacity probe has a mixed logical slot within a comparison block: {result.name}")
    profiles = {}
    for label in sorted({row["efficiency_class"] for row in rows}):
        chosen = [row for row in rows if row["efficiency_class"] == label]
        profiles[str(label)] = {"runs": len(chosen), "status": Counter(row["status"] for row in chosen),
                                "kits": sum(row["n"] for row in chosen),
                                "wa_upper_mm2": str(sum(Fraction(row["wa_upper_mm2"]) for row in chosen))}
    return {"matching_blocks": len(groups), "runs": len(rows), "ledger_sha256": sha,
            "requested_profile": provenance["runtime_profile"], "runs_per_hour": phase["throughput_runs_hour_since_resume"],
            "status": phase["status_counts"], "cleanup_unconfirmed": sum(not row["cleanup_confirmed"] for row in rows),
            "deadline_misses": sum(not row.get("deadline_met", False) for row in rows),
            "kits": sum(row["n"] for row in rows), "wa_upper_mm2": str(sum(Fraction(row["wa_upper_mm2"]) for row in rows)),
            "throughput_admitted_concurrency": Counter(str(row["concurrent_invocations_at_admission"]) for row in rows),
            "peak_tree_rss_bytes": distribution([row["sampled_peak_tree_working_set_bytes"] for row in rows
                                                  if row.get("sampled_peak_tree_working_set_bytes") is not None]),
            "peak_job_commit_bytes": distribution([row["reported_peak_job_memory_bytes"] for row in rows
                                                    if row.get("reported_peak_job_memory_bytes") is not None]),
            "classes": profiles}


def comparison(reference, candidate):
    if reference["runs"] != candidate["runs"]:
        raise ValueError("capacity comparison must use equal run counts")
    ref_wa, new_wa = (Fraction(row["wa_upper_mm2"]) for row in (reference, candidate))
    health = (candidate["status"].get("valid", 0) >= reference["status"].get("valid", 0)
              and not candidate["cleanup_unconfirmed"] and not candidate["deadline_misses"])
    quality = new_wa <= Fraction(103, 100) * ref_wa and candidate["kits"] * 100 >= reference["kits"] * 95
    rate_gain = candidate["runs_per_hour"] / reference["runs_per_hour"] - 1.0
    return {"health_gate": health, "quality_gate": quality, "throughput_gain": rate_gain,
            "eligible_for_further_measurement": health and quality and rate_gain >= 0.10,
            "wa_delta_mm2": str(new_wa - ref_wa), "kit_delta": candidate["kits"] - reference["kits"]}


def select_short(profiles):
    baseline = profiles["p6"]
    evidence = {name: comparison(baseline, stats) for name, stats in profiles.items() if name != "p6"}
    options = [name for name, item in evidence.items() if item["eligible_for_further_measurement"]]
    winner = max(options, key=lambda name: profiles[name]["runs_per_hour"]) if options else None
    return {"profiles": profiles, "relative_to_p6": evidence, "candidate_for_120s": winner,
            "selection_scope": "Hardware calibration. Preserve matched compute class per case; 120-second quality remains separate."}


def compare_full(plan, result):
    reference = read(plan / "p6-full-reference-private.json")
    probe = read(plan / "probe-design.json")
    measured = score(result)
    baseline = {"runs": len(reference), "status": Counter(row["status"] for row in reference),
                "kits": sum(row["n"] for row in reference),
                "wa_upper_mm2": str(sum(Fraction(row["wa_upper_mm2"]) for row in reference)),
                "runs_per_hour": probe["baseline_120s"]["tranche_runs_hour_estimate"]}
    rows, _ = read_rows(result / "runs.jsonl")
    old = {(r["case_id"], r["seed"], r["arm_id"]): r for r in reference}
    new = {(r["case_id"], r["seed"], r["arm_id"]): r for r in rows}
    if old.keys() != new.keys():
        raise ValueError("120-second replay does not match the archived P6 blocks")
    paired = defaultdict(Counter)
    for key, item in new.items():
        source = old[key]
        group = paired[str(item["efficiency_class"]) + "/" + item["arm_id"]]
        group["same_score"] += item["n"] == source["n"]
        group["more_kits"] += item["n"] > source["n"]
        group["fewer_kits"] += item["n"] < source["n"]
    return {"reference_p6": baseline, "trial": measured, "support": comparison(baseline, measured),
            "paired_by_trial_cpu_class_and_arm": dict(paired),
            "scope": "Matched score replay. Reference throughput comes from the original two P6 tranches."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("freeze")
    prepare.add_argument("--workspace", type=Path, required=True)
    prepare.add_argument("--runner", type=Path, required=True)
    prepare.add_argument("--output", type=Path, required=True)
    aggregate = commands.add_parser("score")
    aggregate.add_argument("--phase", type=Path, action="append", required=True)
    aggregate.add_argument("--output", type=Path, required=True)
    replay = commands.add_parser("compare-full")
    replay.add_argument("--plan", type=Path, required=True)
    replay.add_argument("--phase", type=Path, required=True)
    replay.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "freeze":
        freeze(args.workspace.resolve(), args.runner.resolve(), args.output.resolve())
    elif args.command == "score":
        _write(args.output, select_short({root.name: score(root) for root in args.phase}))
    else:
        _write(args.output, compare_full(args.plan, args.phase))


if __name__ == "__main__":
    main()
