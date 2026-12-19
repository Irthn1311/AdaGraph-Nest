"""Close completed ADA-DO-03 phases into local BKS and shareable summaries."""

import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import json
from pathlib import Path
import re

from adagraph_nest.r07.benchmark import TEAM_RESULT_FIELDS, readable_result
from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.v06_registry import _run_directory
from adagraph_nest.r07.v06_registry_profile import distribution, records
from v061_measure import read, rows, sha
from v062_campaign import load_locked, require
from v062_evidence import bks_overlay, gain_curve, group_scores, phase_scores, read_phase
from v063_campaign import BUDGETS, STAGE


def _stats(values):
    return distribution([value for value in values if value is not None])


def _events(phase, row):
    if not row.get("timeline_path"):
        return []
    root = _run_directory(phase.root, row).parent
    timeline = Path(row["timeline_path"]).resolve(strict=True)
    require(timeline.parent == root and sha(timeline) == row.get("timeline_sha256"), "unbound A3/A4 timeline")
    return [line["reported"] for line in rows(timeline)]


def _native_measurements(phase, row):
    work = _run_directory(phase.root, row).parent / "work"
    if not work.is_dir():
        return []
    measurements = []
    for path in work.rglob("invocation.json"):
        name = path.parent.name
        if name not in ("verify-final", "verify-snapshot", "coordinator-admission", "conditioned-source") and not re.fullmatch(r"verify-[0-9]+", name):
            continue
        invocation = read(path)
        metadata = path.with_name("verifier-native.json")
        geometry = path.with_name("verifier-geometry.json")
        measurements.append({
            "status": invocation["status"], "deadline_met": invocation["deadline_met"],
            "seconds": invocation["finished_at"] - invocation["started_at"], "cpu_seconds": invocation["cpu_seconds"],
            "source": name == "conditioned-source",
            "native": read(metadata) if metadata.is_file() else None,
            "geometry": read(geometry) if geometry.is_file() else None,
        })
    return measurements


def _operator_receipts(phase, row):
    work = _run_directory(phase.root, row).parent / "work"
    warm = []
    for path in work.rglob("receipt.json"):
        receipt = read(path)
        if receipt.get("engine") == "packing-warm-v063":
            warm.append(receipt)
    repair = []
    for path in work.rglob("repair.json"):
        try:
            report = json.loads(read_bounded_file(path, 128 << 10))
        except (OSError, ValueError, RecursionError):
            continue
        if isinstance(report, dict):
            repair.append(report)
    return warm, repair


def _action_summary(phase, grouped):
    by_arm = defaultdict(list)
    for row, score, events in grouped:
        sources = [event for event in events if event["event"] == "conditioned_source"]
        source_n = next((event.get("n") for event in sources if event.get("outcome") == "verified"), None)
        actions = [event for event in events if event["event"] == "action_outcome"]
        dispatches = [event for event in events if event["event"] == "dispatch"]
        verification = _native_measurements(phase, row)
        warm, repair = _operator_receipts(phase, row)
        by_arm[row["arm_id"]].append((row, score, source_n, dispatches, actions, verification, warm, repair,
                                    sum(event["event"] == "conditioned_cutoff" for event in events)))
    result = {}
    for arm, arm_rows in by_arm.items():
        gains = Counter()
        outcomes = Counter()
        dispatched = Counter()
        verify = []
        warm, repair = [], []
        source_failures = next_kit = setup_cutoffs = 0
        successful_cases = set()
        for row, score, n, dispatches, actions, verification, warm_records, repair_records, cutoffs in arm_rows:
            if phase.manifest["dataset_metadata"]["conditioned"]:
                source_failures += n is None
                setup_cutoffs += cutoffs
                if n is not None and score["status"] == "valid" and score["n"] == n + 1:
                    next_kit += 1
                    successful_cases.add(row["case_id"])
            if score["status"] == "valid":
                gains.update(event.get("operator", "direct") for event in actions if event.get("gain", 0) > 0)
            outcomes.update(event.get("outcome", "unreported") for event in actions)
            dispatched.update(event.get("operator", "direct") for event in dispatches)
            verify.extend(item for item in verification if not item["source"])
            warm.extend(warm_records)
            repair.extend(repair_records)
        completed = [row for row in verify if row["status"] == "exited" and row["deadline_met"]]
        geometry = [row["geometry"] for row in completed if row["geometry"]]
        native_receipts = [row["native"] for row in completed if row["native"]]
        slices = [receipt.get("native_profile", {}).get("slices", []) for receipt in warm]
        result[arm] = {
            "dispatches_by_operator": dispatched, "verified_gain_actions_by_operator": gains,
            "action_outcomes": outcomes, "conditioned_source_failures": source_failures,
            "conditioned_next_kit": next_kit, "conditioned_setup_cutoffs": setup_cutoffs,
            "conditioned_cases_with_next_kit": len(successful_cases),
            "admission_invocations": len(verify), "admission_statuses": Counter(row["status"] for row in verify),
            "admission_wall_seconds": _stats(row["seconds"] for row in verify),
            "admission_cpu_seconds": _stats(row["cpu_seconds"] for row in verify),
            "completed_admission_wall_seconds": _stats(row["seconds"] for row in completed),
            "effective_verifier_variants": Counter(str(receipt["effective_variant"]) for receipt in native_receipts),
            "fit_wall_seconds": _stats(report["fit_and_wall_ns"] / 1e9 for report in geometry),
            "pair_seconds": _stats(report["sweep_and_gap_ns"] / 1e9 for report in geometry),
            "warm_outcomes": Counter(row["outcome"] for row in warm),
            "warm_conversion_cache_hits": sum(row.get("source_conversion_cache_hit") is True for row in warm),
            "warm_template_cache_hits": sum(row.get("template_cache_hit") is True for row in warm),
            "warm_multiple_slices": sum(len(batch) > 1 for batch in slices),
            "warm_source_conversion_seconds": _stats(row.get("source_conversion_seconds") for row in warm),
            "warm_original_poses_retained_initial": _stats(row.get("original_poses_retained_initial") for row in warm),
            "warm_original_poses_retained_final": _stats(row.get("original_poses_retained_final") for row in warm),
            "repair_reasons": Counter(f"{row.get('status', '')}/{row.get('reason', '')}" for row in repair),
            "repair_strict_seed_clean": sum(row.get("strict_seed_clean") is True for row in repair),
        }
    return result


def _budget_tier(budget):
    return "terminal_gt_120s" if budget > 120 else "fresh_120s" if budget == 120 else "terminal_le_120s"


def _with_gaps(score, prior, phase):
    old = prior.get(score["case"] + ".json", {}).get(_budget_tier(phase.manifest["wall_seconds"]))
    if old is not None and score["status"] == "valid":
        score["gap_to_observed_bks"] = old["n"] - score["n"]


def _execution_summary(phase):
    attempts = records(phase.raw["attempts.jsonl"])
    concurrency = defaultdict(Counter)
    for row in phase.rows:
        concurrency[row["arm_id"]][str(row["concurrent_invocations_at_admission"])] += 1
    return {
        "attempt_statuses": Counter(row["status"] for row in attempts),
        "terminal_solver_deadline_misses": sum(row["deadline_met"] is False for row in phase.rows),
        "terminal_outer_cleanup_unconfirmed": sum(row["cleanup_confirmed"] is False for row in phase.rows),
        "terminal_recheck_cleanup_unconfirmed": sum(row["external_recheck_cleanup_confirmed"] is False for row in phase.rows),
        "terminal_invocations_at_admission_by_arm": dict(concurrency),
    }


def _public_phase(phase, cases, prior, label):
    scores, witnesses = phase_scores(phase, cases)
    manifest = phase.manifest
    category = manifest["dataset_metadata"]["phase"]
    require(category in BUDGETS and manifest["wall_seconds"] == BUDGETS[category]
            and manifest["dataset"] == f"AdaGraph-Nest ADA-DO-03 {category}", "wrong campaign phase or budget")
    names = {name: name for name in phase.arms}
    results = []
    by_stratum = defaultdict(list)
    by_exposure = defaultdict(list)
    by_seed = defaultdict(list)
    grouped = []
    for row, score in zip(phase.rows, scores, strict=True):
        require(score["case"] == row["case_id"] and re.fullmatch(r"set_[0-9]{6}", row["case_id"]), "unofficial case name")
        _with_gaps(score, prior, phase)
        by_stratum[score["stratum"]].append(score)
        by_seed[row["seed"]].append(score)
        case = phase.cases[row["case_id"]]["metadata"]
        exposure = ("A1" if case["a1_long_exposed"] else "no-A1", "B2" if case["a2_b2_exposed"] else "no-B2")
        by_exposure[" / ".join(exposure)].append(score)
        events = _events(phase, row)
        grouped.append((row, score, events))
        trajectory = row.get("gain_trajectory_reported", [])
        source_event = next((event for event in events if event["event"] == "conditioned_source"), {})
        results.append({"phase": label, **readable_result(row, f"{row['case_id']}.json", manifest["wall_seconds"]),
                        "stratum": score["stratum"], "cpu_seconds": score["cpu_seconds"],
                        "working_set_bytes": score["working_set_bytes"], "first_gain_seconds": score["gain_seconds"],
                        "best_gain_seconds": score["best_gain_seconds"], "terminal_stagnation_seconds": score["terminal_no_gain"],
                        "gap_certified_kits": score["gap_certified"], "gap_prior_bks_kits": score.get("gap_to_observed_bks"),
                        "conditioned_source_kits": source_event.get("n"),
                        "conditioned_source_kind": source_event.get("source_kind"),
                        "dispatches": sum(event["event"] == "dispatch" for event in events),
                        "admitted_gains": len(trajectory) if row.get("trace_gain_chain") == "consistent" else None})
    phase_type = phase.provenance["runtime_profile"]
    public = {
        "stage": category, "commit": manifest["code_commit"], "outer_seconds": manifest["wall_seconds"],
        "solver_seconds": manifest["solver_seconds"], "inputs": len(phase.cases), "seeds": manifest["seeds"],
        "memory_cap_bytes": manifest["job_memory_limit_bytes"], "core_class": phase_type["core_class"],
        "physical_slots": len(phase_type["slots"]), "profile": phase_type["profile"],
        "phase_hashes": phase.hashes, "match": group_scores(scores, names),
        "execution": _execution_summary(phase),
        "paired_bks_gap_scope": "signed difference against the frozen A2 BKS overlay",
        "strata": {key: group_scores(value, names) for key, value in by_stratum.items()},
        "indexed_exposure": {key: group_scores(value, names) for key, value in by_exposure.items()},
        "by_seed": {str(key): group_scores(value, names) for key, value in by_seed.items()},
        "actions": _action_summary(phase, grouped), "incumbent_checkpoints": gain_curve(
            scores, names, manifest["wall_seconds"], checkpoints=(0, 5, 10, 20, 30, 60, 90, 120, 150, 180, 240, 270),
        ),
    }
    if category == "C5":
        public["gains_after_120_seconds"] = {
            arm: sum(any(gain["seconds"] > 120 for gain in row["verified_gains"] or ())
                     for row in scores if row["arm"] == arm) for arm in names
        }
    if category in ("C0", "C1"):
        witnesses = []
    else:
        for ref in witnesses:
            ref["alias"] += ".json"
    return public, results, witnesses


def _public_recipe(phase):
    safe_options = ("--engine", "--operator", "--rotation", "--native-engine", "--verifier", "--admission",
                    "--policy", "--warm-operator", "--repair-operator", "--miss-trigger", "--time-trigger", "--threads")
    arms = []
    for arm in phase.provenance["arms"]:
        argv = arm["argv"]
        settings = {name.removeprefix("--"): argv[argv.index(name) + 1] for name in safe_options if name in argv}
        require(all(re.fullmatch(r"[a-zA-Z0-9.-]+", value) for value in settings.values()), "unsafe public recipe setting")
        build_pins = {Path(path).name: checksum for path, checksum in arm["artifacts"].items()
                      if Path(path).suffix.lower() in (".exe", ".dll")}
        require(all(re.fullmatch(r"[a-zA-Z0-9_.-]+", name) for name in build_pins), "unsafe public artifact name")
        arms.append({"id": arm["id"], "options": settings, "profile_admission": "--profile-admission" in argv,
                     "archived_source_tokens": "--conditioned-tokens" in argv, "binary_sha256": build_pins})
    manifest = phase.manifest
    runtime = phase.provenance["runtime_profile"]
    cases = [Path(case["input"]).name for case in phase.cases.values()]
    require(all(re.fullmatch(r"set_[0-9]{6}\.json", name) for name in cases), "unsafe public input name")
    return {"source_commit": manifest["code_commit"], "outer_seconds": manifest["wall_seconds"],
            "solver_seconds": manifest["solver_seconds"], "recheck_seconds": manifest["recheck_seconds"],
            "memory_bytes": manifest["job_memory_limit_bytes"], "cases": cases,
            "seeds": manifest["seeds"], "order": manifest["order"], "profile": runtime["profile"],
            "cpu_class": runtime["core_class"], "affinity_masks": [mask for mask, _ in runtime["slots"]], "arms": arms}


def _write(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def close(workspace, output, phases):
    private = (workspace / STAGE / "private").resolve()
    require(not output.exists() and output.is_relative_to(private), "choose a new output under the campaign private directory")
    permitted = {row["sha256"]: {**row, "id": Path(row["input"]).stem} for row in load_locked(workspace).values()}
    old = read(workspace / "experiments/V062/A2/private/evidence-final/bks-overlay-private.json")["after"]
    summaries, recipes, results, refs, observed = {}, {}, [], [], set()
    for field in phases:
        label, separator, root = field.partition("=")
        require(separator and re.fullmatch(r"[a-zA-Z0-9-]+", label) and label not in summaries, "expected a distinct LABEL=PATH")
        path = Path(root).resolve(strict=True)
        require(path not in observed and path.is_relative_to(private), "duplicate or out-of-scope phase directory")
        observed.add(path)
        phase = read_phase(path, efficiency_datasets=("AdaGraph-Nest ADA-DO-03 C1",))
        public, table, witnesses = _public_phase(phase, permitted, old, label)
        summaries[label] = public
        recipes[label] = _public_recipe(phase)
        results.extend(table)
        refs.extend(witnesses)
    updated = bks_overlay(old, refs, old)
    by_arm = defaultdict(list)
    for row in results:
        budget_tier = _budget_tier(row["budget_seconds"])
        witness = updated[row["input"]].get(budget_tier)
        comparable = summaries[row["phase"]]["stage"] not in ("C0", "C1") and row["status"] == "valid"
        gap = witness["n"] - row["kits"] if comparable and witness is not None else None
        require(gap is None or gap >= 0, "the closed phase result is missing from the BKS catalog")
        row["gap_updated_bks_kits"] = gap
        by_arm[row["phase"], row["arm"]].append(gap)
    for (label, arm), gaps in by_arm.items():
        summaries[label].setdefault("updated_bks_gap_kits", {})[arm] = _stats(gaps)
    bks_counts = {}
    for tier in ("short_le_15s", "terminal_le_120s", "fresh_120s", "terminal_gt_120s"):
        bks_counts[tier] = {"witnesses": sum(tier in value for value in updated.values()),
                            "new_or_improved": sum(tier in value and (tier not in old[name]
                                                   or value[tier]["n"] > old[name][tier]["n"])
                                                   for name, value in updated.items())}
    output.mkdir(parents=True)
    _write(output / "bks-overlay-private.json", {"version": 1, "before": old, "after": updated})
    _write(output / "summary-public.json", {"version": 1, "phases": summaries, "observed_bks_tiers": bks_counts})
    _write(output / "benchmark-recipes.json", {"version": 1, "phases": recipes})
    with (output / "results.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, lineterminator="\n", fieldnames=["phase", *TEAM_RESULT_FIELDS,
                                *(key for key in results[0] if key not in {"phase", *TEAM_RESULT_FIELDS})])
        writer.writeheader()
        writer.writerows(results)
    return len(results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--phase", action="append", required=True, help="LABEL=completed private R0 run")
    args = parser.parse_args()
    try:
        count = close(args.workspace.resolve(strict=True), args.output.resolve(), args.phase)
    except (OSError, KeyError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    print(f"Reconciled {count} terminal rows with independent reference checks and immutable phase ledgers.")


if __name__ == "__main__":
    main()
