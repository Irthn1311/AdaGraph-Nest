"""Close completed ADA-DO-03 phases into local BKS and shareable summaries."""

import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import json
from pathlib import Path
import re

from adagraph_nest.r07.benchmark import TEAM_RESULT_FIELDS, readable_result
from adagraph_nest.r07.v06_registry import _run_directory
from adagraph_nest.r07.v06_registry_profile import distribution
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
        if path.parent.name not in ("verify-final", "verify-snapshot", "coordinator-admission", "conditioned-source"):
            continue
        invocation = read(path)
        measurements.append({
            "status": invocation["status"], "deadline_met": invocation["deadline_met"],
            "seconds": invocation["finished_at"] - invocation["started_at"], "cpu_seconds": invocation["cpu_seconds"],
            "source": path.parent.name == "conditioned-source",
        })
    return measurements


def _action_summary(phase, grouped):
    by_arm = defaultdict(list)
    for row, score, events in grouped:
        sources = [event for event in events if event["event"] == "conditioned_source"]
        source_n = next((event.get("n") for event in sources if event.get("outcome") == "verified"), None)
        actions = [event for event in events if event["event"] == "action_outcome"]
        dispatches = [event for event in events if event["event"] == "dispatch"]
        verification = _native_measurements(phase, row)
        by_arm[row["arm_id"]].append((row, score, source_n, dispatches, actions, verification))
    result = {}
    for arm, arm_rows in by_arm.items():
        gains = Counter()
        outcomes = Counter()
        dispatched = Counter()
        verify = []
        source_failures = next_kit = 0
        successful_cases = set()
        for row, score, n, dispatches, actions, verification in arm_rows:
            if phase.manifest["dataset_metadata"]["conditioned"]:
                source_failures += n is None
                if n is not None and score["status"] == "valid" and score["n"] == n + 1:
                    next_kit += 1
                    successful_cases.add(row["case_id"])
            if score["status"] == "valid":
                gains.update(event.get("operator", "direct") for event in actions if event.get("gain", 0) > 0)
            outcomes.update(event.get("outcome", "unreported") for event in actions)
            dispatched.update(event.get("operator", "direct") for event in dispatches)
            verify.extend(item for item in verification if not item["source"])
        result[arm] = {
            "dispatches_by_operator": dispatched, "verified_gain_actions_by_operator": gains,
            "action_outcomes": outcomes, "conditioned_source_failures": source_failures,
            "conditioned_next_kit": next_kit, "conditioned_cases_with_next_kit": len(successful_cases),
            "admission_invocations": len(verify), "admission_statuses": Counter(row["status"] for row in verify),
            "admission_wall_seconds": _stats(row["seconds"] for row in verify),
            "admission_cpu_seconds": _stats(row["cpu_seconds"] for row in verify),
        }
    return result


def _with_gaps(score, prior, phase):
    fresh = phase.manifest["wall_seconds"] == 120
    old = prior.get(score["case"] + ".json", {}).get("fresh_120s" if fresh else "terminal_le_120s")
    if old is not None and score["status"] == "valid":
        score["gap_to_observed_bks"] = old["n"] - score["n"]


def _public_phase(phase, cases, prior, label):
    scores, witnesses = phase_scores(phase, cases)
    manifest = phase.manifest
    category = manifest["dataset_metadata"]["phase"]
    require(category in BUDGETS and manifest["wall_seconds"] == BUDGETS[category]
            and manifest["dataset"] == f"AdaGraph-Nest ADA-DO-03 {category}", "wrong campaign phase or budget")
    names = {name: name for name in phase.arms}
    results = []
    by_stratum = defaultdict(list)
    grouped = []
    for row, score in zip(phase.rows, scores, strict=True):
        require(score["case"] == row["case_id"] and re.fullmatch(r"set_[0-9]{6}", row["case_id"]), "unofficial case name")
        _with_gaps(score, prior, phase)
        by_stratum[score["stratum"]].append(score)
        events = _events(phase, row)
        grouped.append((row, score, events))
        results.append({"phase": label, **readable_result(row, f"{row['case_id']}.json", manifest["wall_seconds"]),
                        "stratum": score["stratum"], "cpu_seconds": score["cpu_seconds"],
                        "working_set_bytes": score["working_set_bytes"], "first_gain_seconds": score["gain_seconds"],
                        "best_gain_seconds": score["best_gain_seconds"], "terminal_stagnation_seconds": score["terminal_no_gain"],
                        "gap_certified_kits": score["gap_certified"], "gap_prior_bks_kits": score.get("gap_to_observed_bks"),
                        "conditioned_source_kits": next((event.get("n") for event in events
                                                        if event["event"] == "conditioned_source"), None)})
    phase_type = phase.provenance["runtime_profile"]
    public = {
        "stage": category, "commit": manifest["code_commit"], "outer_seconds": manifest["wall_seconds"],
        "solver_seconds": manifest["solver_seconds"], "inputs": len(phase.cases), "seeds": manifest["seeds"],
        "memory_cap_bytes": manifest["job_memory_limit_bytes"], "core_class": phase_type["core_class"],
        "physical_slots": len(phase_type["slots"]), "profile": phase_type["profile"],
        "phase_hashes": phase.hashes, "match": group_scores(scores, names),
        "strata": {key: group_scores(value, names) for key, value in by_stratum.items()},
        "actions": _action_summary(phase, grouped), "incumbent_checkpoints": gain_curve(scores, names, manifest["wall_seconds"]),
    }
    if category in ("C0", "C1"):
        witnesses = []
    else:
        for ref in witnesses:
            ref["alias"] += ".json"
    return public, results, witnesses


def _write(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def close(workspace, output, phases):
    private = (workspace / STAGE / "private").resolve()
    require(not output.exists() and output.is_relative_to(private), "choose a new output under the campaign private directory")
    permitted = {row["sha256"]: {**row, "id": Path(row["input"]).stem} for row in load_locked(workspace).values()}
    old = read(workspace / "experiments/V062/A2/private/evidence-final/bks-overlay-private.json")["after"]
    summaries, results, refs, observed = {}, [], [], set()
    for field in phases:
        label, separator, root = field.partition("=")
        require(separator and re.fullmatch(r"[a-zA-Z0-9-]+", label) and label not in summaries, "expected a distinct LABEL=PATH")
        path = Path(root).resolve(strict=True)
        require(path not in observed and path.is_relative_to(private), "duplicate or out-of-scope phase directory")
        observed.add(path)
        public, table, witnesses = _public_phase(read_phase(path), permitted, old, label)
        summaries[label] = public
        results.extend(table)
        refs.extend(witnesses)
    output.mkdir(parents=True)
    _write(output / "bks-overlay-private.json", {"version": 1, "before": old, "after": bks_overlay(old, refs, old)})
    _write(output / "summary-public.json", {"version": 1, "phases": summaries})
    with (output / "results.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["phase", *TEAM_RESULT_FIELDS,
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
