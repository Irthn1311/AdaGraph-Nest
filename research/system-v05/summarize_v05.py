"""Audit paired v0.5 measurements, archive BKS, and export aggregates."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import file_digest
import json
from math import ceil
from pathlib import Path
from statistics import median

from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.v05_bks import add_from_ledger, verify_entry
from adagraph_nest.r07.v05_bounds import certified_bounds


CONTROL = "v04-ils-warm"
PAIR_CONTROLS = {
    "fixed-feasibility": "packing-fixed-integrated",
    "policies": "E0-context",
    "action-collection": "collect-own",
    "orp-bound-replay": "d6-ils-current",
    "supported-policy-replay": "E0-supported-pair",
}


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def records(path):
    return [json.loads(line) for line in path.read_bytes().splitlines() if line]


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def admissible(row):
    return (row["status"] == "valid" and row["verdict"] == "VALID" and row["deadline_met"]
            and row["cleanup_confirmed"] and row["external_recheck_cleanup_confirmed"]
            and row["runner_status"] == "exited" and row["returncode"] == 0 and not row["errors"])


def score(row):
    return Fraction(row["wa_upper_mm2"])


def m2(value):
    return float(value / 1_000_000)


def midpoint(rows, key):
    values = [row[key] for row in rows if row.get(key) is not None]
    return median(values) if values else None


def group(row):
    metadata = row.get("case_metadata", {})
    return (row.get("family") or "unknown", metadata.get("source_job") or row.get("family") or "unknown")


def cohort(row):
    if row.get("split") == "heldout":
        return "new_holdout"
    return "official_training" if row.get("family") == "contest-training" else "external_development"


def ledger_name(ledger):
    return f"{ledger.parent.parent.name}/{ledger.parent.name}"


def matched(rows, control):
    base = {(row["case_id"], row["seed"]): row for row in control}
    by_group = defaultdict(list)
    for row in rows:
        other = base.get((row["case_id"], row["seed"]))
        if other is not None and admissible(row) and admissible(other):
            by_group[group(row)].append(score(row) - score(other))
    deltas = [value for values in by_group.values() for value in values]
    group_means = [sum(values) / len(values) for values in by_group.values()]
    leave_one_out = [(sum(group_means) - value) / (len(group_means) - 1) for value in group_means] if len(group_means) > 1 else []
    return {
        "matched_valid_pairs": len(deltas),
        "wins_ties_losses": [sum(value < 0 for value in deltas), deltas.count(0), sum(value > 0 for value in deltas)],
        "mean_wa_delta_m2": m2(sum(deltas) / len(deltas)) if deltas else None,
        "groups_with_pairs": len(group_means),
        "group_mean_wa_delta_m2": sorted(map(m2, group_means)),
        "equal_group_mean_wa_delta_m2": m2(sum(group_means) / len(group_means)) if group_means else None,
        "leave_one_group_out_mean_wa_delta_m2_range": [m2(min(leave_one_out)), m2(max(leave_one_out))] if leave_one_out else None,
    }


def advantage_over_time(rows, wall):
    checkpoints = sorted({wall, *[t for t in (2, 5, 10, 20, 30, 60, 90) if t < wall]})
    reconciled = [row for row in rows if row["trace_gain_chain"] == "consistent"]
    return {
        "reconciled_runs": len(reconciled),
        "total_verified_kits": {str(seconds): sum(max((gain["n_after"] for gain in row["gain_trajectory_reported"]
                                                       if gain["outer_elapsed_seconds"] is not None
                                                       and gain["outer_elapsed_seconds"] <= seconds), default=0)
                                                 for row in reconciled) for seconds in checkpoints},
    }


def native_stats(rows):
    outcomes = Counter()
    native_totals, adapter_totals, native_verify = [], [], []
    recovered = 0
    proposed_kits = Counter()
    for row in rows:
        private_root = Path(row["input_path"]).parent / "work"
        native_wall = adapter = 0.0
        native_observed = adapter_observed = False
        per_run_projection = None
        receipts = sorted((*private_root.rglob("receipt.json"), *private_root.rglob("native-receipt.json")))
        for path in receipts:
            receipt = read(path)
            section = receipt.get("native", {})
            invocation = section.get("invocation", section if section else receipt.get("invocation", receipt))
            if "finished_at" in invocation and "started_at" in invocation:
                native_wall += invocation["finished_at"] - invocation["started_at"]
                native_observed = True
                outcomes[invocation["status"]] += 1
            if receipt.get("adapter_seconds") is not None:
                adapter += receipt["adapter_seconds"]
                adapter_observed = True
            elif "adapter_prepare_seconds" in receipt:
                adapter += receipt["adapter_prepare_seconds"] + receipt.get("projection", {}).get("seconds", 0.0)
                adapter_observed = True
            projection = receipt.get("projection", {})
            proposed = projection.get("proposed_kits")
            if proposed is not None:
                per_run_projection = max(proposed, per_run_projection or 0)
            if projection.get("verification_seconds") is not None:
                native_verify.append(projection["verification_seconds"])
            recovered += bool(section.get("recovered_pre_timeout_snapshot"))
        if native_observed:
            native_totals.append(native_wall)
        if adapter_observed:
            adapter_totals.append(adapter)
        if per_run_projection is not None:
            proposed_kits["reported_runs"] += 1
            proposed_kits["sum_of_per_run_maxima"] += per_run_projection
            proposed_kits["runs_with_proposal_above_committed"] += per_run_projection > (row.get("n") or 0)
    if not native_totals:
        return None
    return {
        "runs_with_native_receipts": len(native_totals), "native_process_outcomes": outcomes,
        "recovered_pre_timeout_snapshots": recovered, "native_median_wall_s": median(native_totals),
        "adapter_median_wall_s_reported": median(adapter_totals) if adapter_totals else None,
        "internal_verify_median_wall_s_reported": median(native_verify) if native_verify else None,
        "proposed_kits": proposed_kits,
    }


def action_stats(rows):
    reasons, engines, modes, variants, observations = Counter(), Counter(), Counter(), Counter(), Counter()
    menus, elapsed, first_gain, inference, propensity, gaps = [], [], [], [], [], []
    for row in rows:
        path = Path(row["timeline_path"])
        if not path.is_file() or digest(path) != row["timeline_sha256"]:
            continue
        for envelope in records(path):
            event = envelope["reported"]
            if event["event"] == "dispatch":
                engines[event.get("engine") or "undeclared"] += 1
                reasons[event.get("policy_reason") or event.get("decision_reason") or "undeclared"] += 1
                modes[event.get("policy_features", {}).get("source_mode") or "undeclared"] += 1
                features = event.get("policy_features", {})
                variants[features.get("variant") or event.get("executed_variant") or "undeclared"] += 1
                if event.get("offered_actions") is not None:
                    menus.append(len(event["offered_actions"]))
                if isinstance(event.get("policy_seconds"), (int, float)):
                    inference.append(event["policy_seconds"])
                if isinstance(event.get("propensity"), (int, float)):
                    propensity.append(event["propensity"])
                if type(features.get("target_gap")) is int:
                    gaps.append(features["target_gap"])
                if event.get("guided_option_count", 0) > 0:
                    observations["scope_bound_guide_available"] += 1
                if event.get("policy_profile") in {"E3", "E4"}:
                    observations["learned_score_used" if event.get("model_estimate") is not None else "learned_fallback"] += 1
                if event.get("guide") is not None:
                    observations["scope_bound_guide_selected"] += 1
            elif event["event"] == "action_outcome":
                observations["gain" if event.get("gain", 0) > 0 else "right_censored" if event.get("censored") else "observed_zero"] += 1
                if isinstance(event.get("seconds"), (int, float)):
                    elapsed.append(event["seconds"])
                if isinstance(event.get("time_to_gain"), (int, float)):
                    first_gain.append(event["time_to_gain"])
    return {"reason": reasons, "engine": engines, "source_mode": modes, "variant": variants, "outcome": observations,
            "target_gap_histogram": Counter(gaps),
            "offered_menu_median": median(menus) if menus else None,
            "action_duration_median_s": median(elapsed) if elapsed else None,
            "action_gain_median_s": median(first_gain) if first_gain else None,
            "propensity_min": min(propensity) if propensity else None,
            "propensity_median": median(propensity) if propensity else None,
            "inference_median_s": median(inference) if inference else None}


def summarize_arm(rows, control, wall):
    valid = [row for row in rows if admissible(row)]
    waste = sum(map(score, valid), Fraction())
    return {
        "runs": len(rows), "admissible": len(valid), "positive_kits": sum(row["n"] > 0 for row in valid),
        "kits": sum(row["n"] for row in valid), "wa_m2": m2(waste), "exact_wa_upper_mm2": str(waste),
        "status": Counter(row["status"] for row in rows),
        "engine_outcome": Counter(row["engine_outcome_reported"] or "undeclared" for row in rows),
        "deadline_misses": sum(not row["deadline_met"] for row in rows),
        "cleanup_unconfirmed": sum(not row["cleanup_confirmed"] for row in rows),
        "wall_median_s": midpoint(rows, "wall_seconds"), "cpu_median_s": midpoint(rows, "cpu_seconds"),
        "first_gain_median_s": midpoint(valid, "time_to_first_gain_outer_seconds_reported"),
        "last_gain_median_s": midpoint(valid, "time_to_last_gain_outer_seconds_reported"),
        "recheck_median_s": midpoint(valid, "external_recheck_seconds"),
        "peak_tree_working_set_bytes": max((row.get("sampled_peak_tree_working_set_bytes") or 0 for row in rows), default=0) or None,
        "peak_job_memory_bytes": max((row.get("reported_peak_job_memory_bytes") or 0 for row in rows), default=0) or None,
        "matched_control": matched(rows, control), "quality_over_time": advantage_over_time(valid, wall),
        "native": native_stats(rows),
    }


def profiling(rows):
    times = defaultdict(list)
    counts = Counter()
    profiled = 0
    for row in rows:
        work = Path(row["input_path"]).parent / "work"
        paths = sorted(work.rglob("*-phases.json"))
        if paths:
            profiled += 1
        for path in paths:
            document = read(path)
            for name, metric in document.get("phases", document).items():
                if isinstance(metric, dict) and "wall_ns" in metric:
                    times[path.stem, name].append(metric["wall_ns"] / 1e9)
            counts.update(document.get("counts", {}))
    return {"profiled_runs": profiled, "d6_counters": counts,
            "median_wall_s_per_receipt": {f"{path}/{name}": median(values) for (path, name), values in times.items()}}


def runtime_tail(rows, wall):
    drains = []
    for row in rows:
        path = Path(row["timeline_path"])
        if not path.is_file() or digest(path) != row["timeline_sha256"]:
            continue
        for envelope in records(path):
            event = envelope["reported"]
            value = event.get("verification_drain_seconds")
            if event["event"] == "action_outcome" and isinstance(value, (int, float)) and value >= 0:
                drains.append(value)
    drains.sort()
    return {"verification_drain_samples": len(drains),
            "verification_drain_p95_seconds": drains[ceil(0.95 * len(drains)) - 1] if drains else None,
            "verification_drain_max_seconds": max(drains) if drains else None,
            "min_outer_finish_slack_seconds": min(wall - row["wall_seconds"] for row in rows)}


def phase_summary(directory):
    name = directory.name.removesuffix("-results")
    ledger = directory / "runs.jsonl"
    rows = records(ledger)
    manifest = read(directory / "manifest.json")
    status = read(directory / "summary.json")
    planned = len(manifest["cases"]) * len(manifest["arms"]) * len(manifest["seeds"])
    if status["status"] != "complete" or len(rows) != planned:
        raise ValueError(f"incomplete phase: {name}")
    by_arm = defaultdict(list)
    for row in rows:
        by_arm[row["arm_id"]].append(row)
    comparator = PAIR_CONTROLS.get(name, CONTROL)
    arms = {arm: summarize_arm(arm_rows, by_arm.get(comparator, []), manifest["wall_seconds"])
            for arm, arm_rows in by_arm.items()}
    if name in {"policies", "action-collection", "supported-policy-replay", "sparse-action-collection"}:
        for arm, arm_rows in by_arm.items():
            arms[arm]["actions"] = action_stats(arm_rows)
            if name == "policies" and arm.endswith("-pair"):
                arms[arm]["within_pair_menu_control"] = matched(arm_rows, by_arm["E0-pair"])
    if name == "official-geometry-profile":
        for arm, arm_rows in by_arm.items():
            arms[arm]["profile"] = profiling(arm_rows)
    if manifest["wall_seconds"] >= 30:
        for arm, arm_rows in by_arm.items():
            arms[arm]["runtime_tail"] = runtime_tail(arm_rows, manifest["wall_seconds"])
    return rows, {
        "campaign_commit": manifest["code_commit"], "outer_budget_seconds": manifest["wall_seconds"],
        "ledger_sha256": digest(ledger), "runs": len(rows), "admissible": sum(map(admissible, rows)),
        "independent_job_groups": len({group(row) for row in rows}), "cases": len(manifest["cases"]),
        "cases_by_cohort": dict(Counter(cohort(row) for row in {r["case_id"]: r for r in rows}.values())),
        "seeds": len(manifest["seeds"]), "paired_control": comparator if comparator in by_arm else None, "arms": arms,
    }


def bks(stage, ledgers):
    candidates = {}
    bounds = {}
    for ledger, rows, wall in ledgers:
        for row in rows:
            if not admissible(row):
                continue
            problem_id = row["problem_digest"]
            if problem_id not in bounds:
                problem = parse(Path(row["input_path"]).read_bytes())
                bound = certified_bounds(problem)
                if bound.problem_digest != problem_id:
                    raise ValueError("ledger input identity changed")
                bounds[problem_id] = {"upper": bound.upper, "scope": bound.policy_id,
                                      "methods": {c.method: c.upper for c in bound.certificates},
                                      "kit_area_mm2_interval": list(map(str, problem.a_kit_interval))}
            tiers = ["120s" if wall == 120 else "long" if wall > 120 else "historic"]
            upper = bounds[problem_id]["upper"]
            if row["n"] > upper:
                raise ValueError("certified local upper bound contradicts a verified solution")
            if row["n"] == upper:
                tiers.append("proven_optimal")
            for tier in tiers:
                key = (problem_id, tier)
                previous = candidates.get(key)
                if previous is None or (score(row), row["wall_seconds"]) < (score(previous[1]), previous[1]["wall_seconds"]):
                    candidates[key] = ledger, row
    output = defaultdict(dict)
    errors = []
    for (problem, tier), (ledger, row) in sorted(candidates.items()):
        try:
            path = add_from_ledger(stage / "bks", ledger, run_id=row["run"], tier=tier,
                                   expected_ledger_sha256=digest(ledger))
            record = verify_entry(path)
        except (OSError, ValueError, KeyError) as exc:
            errors.append({"ledger": ledger_name(ledger), "run": row["run"], "tier": tier, "error": str(exc)})
            continue
        output[problem][tier] = {"capsule": path.relative_to(stage).as_posix(), "capsule_sha256": digest(path),
                                 "input_sha256": row["input_sha256"], "solution_sha256": row["output_sha256"],
                                 "n": record["n"], "wa_upper_mm2": row["wa_upper_mm2"], "seed": row["seed"],
                                 "phase": ledger_name(ledger), "proof": record["optimality"],
                                 "arm": row["arm_id"], "wall_budget_s": record["source"]["wall_budget_seconds"],
                                 "gap_to_bound": bounds[problem]["upper"] - record["n"]}
    return {"problems": {problem: bound | {"entries": output[problem]} for problem, bound in bounds.items()},
            "rechecks": sum(map(len, output.values())), "proven_optimal": sum("proven_optimal" in item for item in output.values()),
            "errors": errors}


def model_summary(stage):
    model = stage / "decision-model.json"
    if not model.is_file():
        return {"state": "no_frozen_model"}
    record = read(model)
    evidence = record["evidence"]
    return {"state": "frozen", "artifact_sha256": digest(model), "format": record["format"],
            "evidence_digest": record["evidence_digest"], "model_digest": record["model_digest"],
            "metrics": {key: evidence[key] for key in ("calibration_metrics", "coverage", "development", "training_support")},
            "common_horizon_observations": common_horizon_metrics(stage)}


def common_horizon_metrics(stage):
    """Describe observable labels at a common time in the calibration families.

    Keep the original allocated slice covariate. This is a descriptive audit
    inside the scale-calibration cohort, with no correction for censoring.
    """
    from math import expm1
    from adagraph_nest.r07.learning import _Risk, _encode, _exposures, _read_development, load_model

    frozen = load_model(stage / "decision-model.json")
    observed, _ = _read_development([stage / "action-collection-results"], stage / "policy-families.json",
                                   action_variants=True)
    strata = {arm: index for index, arm in enumerate(frozen.arms)}
    result = {}
    for horizon in (1.0, 2.0, 3.0, 4.0):
        outcomes = []
        excluded = Counter()
        for action in observed["calibration"]:
            if action.requested < horizon:
                excluded["requested_shorter"] += 1
                continue
            index = strata.get(action.arm)
            support = frozen.decision_support.get((*action.arm, action.target_gap))
            event_count, known = support.counts(horizon) if support is not None else (0, 0)
            if (index is None or horizon > frozen.support[index] or event_count < frozen.min_support_gains
                    or known < frozen.min_support_actions):
                excluded["training_support_missing"] += 1
                continue
            hit = action.gain > 0 and action.seconds <= horizon
            if not hit and action.seconds < horizon:
                excluded["censored_before_horizon"] += 1
                continue
            risk = _Risk(index, _encode(action.features, frozen.scales), tuple(_exposures(horizon, frozen.width, frozen.bins)), None)
            probability = -expm1(-frozen.calibration * frozen._integral(risk))
            outcomes.append((probability, int(hit)))
        size = len(outcomes)
        result[str(horizon)] = {"observed_and_supported": size, "observed_gains": sum(y for _, y in outcomes),
                                "mean_predicted_probability": sum(p for p, _ in outcomes) / size if size else None,
                                "brier_observable_only": sum((p - y)**2 for p, y in outcomes) / size if size else None,
                                "excluded": excluded}
    return result


def gaps(ledgers, registry):
    result = defaultdict(list)
    for ledger, rows, _ in ledgers:
        for row in rows:
            if not admissible(row):
                continue
            bounds = registry["problems"][row["problem_digest"]]
            entries = bounds["entries"]
            reference = entries.get("120s")
            long = entries.get("long")
            result[ledger_name(ledger)].append({
                "arm": row["arm_id"], "run": row["run"], "geometry_stratum": row["case_metadata"].get("geometry_stratum"),
                "n": row["n"], "gap_to_upper": bounds["upper"] - row["n"],
                "gap_to_BKS_120s": None if reference is None else reference["n"] - row["n"],
                "gap_to_BKS_long": None if long is None else long["n"] - row["n"],
                "gap_to_all_known_verified": max((entry["n"] for entry in entries.values()), default=row["n"]) - row["n"],
            })
    return result


def grouped_gaps(gap_rows):
    summaries = defaultdict(dict)
    for name, rows in gap_rows.items():
        if not name.startswith("V05/"):
            continue
        by_arm = defaultdict(list)
        for row in rows:
            by_arm[row["arm"]].append(row)
        phase = name.removeprefix("V05/").removesuffix("-results")
        for arm, selected in by_arm.items():
            admissible_gaps = [row["gap_to_upper"] for row in selected]
            metrics = {"valid_runs": len(selected), "runs_at_certified_upper": admissible_gaps.count(0),
                       "sum_gap_to_certified_upper": sum(admissible_gaps)}
            for key in ("gap_to_BKS_120s", "gap_to_BKS_long", "gap_to_all_known_verified"):
                values = [row[key] for row in selected if row[key] is not None]
                metrics[key] = {"observed_runs": len(values), "sum_gap_kits": sum(values) if values else None}
            summaries[phase][arm] = metrics
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    args = parser.parse_args()
    stage = args.stage.resolve()
    from replay_small_pool import replay

    replay(stage)
    phases, ledgers = {}, []
    for directory in sorted(stage.glob("*-results")):
        if (directory / "summary.json").is_file():
            rows, summary = phase_summary(directory)
            phases[directory.name.removesuffix("-results")] = summary
            ledgers.append((directory / "runs.jsonl", rows, summary["outer_budget_seconds"]))
    unique = {row["problem_digest"]: row for _, rows, _ in ledgers for row in rows}
    measured = Counter(cohort(row) for row in unique.values())
    earlier = ("V04/development-120-results", "V04/holdout-120-results", "V04/long-phase-profile-results",
               "I6-I7-R07/selected-120-development-results", "I6-I7-R07/family-holdout-results")
    for name in earlier:
        directory = stage.parent / name
        ledger = directory / "runs.jsonl"
        if ledger.is_file():
            manifest = read(directory / "manifest.json")
            ledgers.append((ledger, records(ledger), manifest["wall_seconds"]))
    registry = bks(stage, ledgers)
    write(stage / "bks-index-private.json", registry)
    gap_rows = gaps(ledgers, registry)
    write(stage / "gap-analysis-private.json", gap_rows)
    write(stage / "campaign-aggregate.json", {"phases": phases, "model": model_summary(stage), "unique_cases_measured": measured,
                                             "scoped_gaps": grouped_gaps(gap_rows),
                                             "bks": {"problems": len(registry["problems"]), "capsules": registry["rechecks"],
                                                     "proven_optimal": registry["proven_optimal"], "archive_errors": len(registry["errors"])}})


if __name__ == "__main__":
    main()
