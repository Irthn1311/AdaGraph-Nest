"""Read closed A0.2 R0 phases and write a separate headroom and BKS report."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import re
from zipfile import BadZipFile

from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.problem import CONTRACT_VERSION, MAX_INPUT_BYTES, parse, waste_area_interval
from adagraph_nest.r07.v05_bks import TIERS, verify_entry
from adagraph_nest.r07.v06_bounds import certified_bounds
from adagraph_nest.r07.v06_registry import (
    EVIDENCE_ERRORS, _check_provenance, _digest, _encode, _file_sha256, _gain_trajectory,
    _pin, _read_verified, _require, _run_directory,
)
from adagraph_nest.r07.v06_registry_profile import JSON_LIMIT, LEDGER_LIMIT, decode, distribution, object_document, records
from adagraph_nest.r07.verifier import MODEL_ID, VERIFIER_VERSION

if __package__:
    from .v06_registry_merge import PHASE_FILES, _by_id, _checkpoint, _p_class, _planned, _validate_ledgers
else:
    from v06_registry_merge import PHASE_FILES, _by_id, _checkpoint, _p_class, _planned, _validate_ledgers


PHASES = {30: "ablation30", 120: "horizon120", 300: "horizon300"}
TREATMENTS = {30: "fresh_30", 120: "fresh_120", 300: "fresh_300"}
CONTROL = "v06-frozen-bound-cardinal"
LIMIT = 120
CHECKPOINT = "at120_of_300_reported"
TRACE_POINTS = (5, 10, 20, 30, 60, 90, 120, 180, 240, 300)
DATASET = "AdaGraph-Nest A0-A1 development"
ALIAS = re.compile(r"agn-[0-9a-f]{16}")


@dataclass(frozen=True)
class Phase:
    root: Path
    budget: int
    manifest: dict
    provenance: dict
    hashes: dict
    arms: dict
    rows: list


def document(path):
    return object_document(read_bounded_file(path, JSON_LIMIT))


def read_cases(path):
    raw = read_bounded_file(path, JSON_LIMIT)
    manifest = object_document(raw)
    _require(type(manifest.get("version")) is int and manifest["version"] == 1, "unsupported case manifest version")
    entries = _by_id(manifest["cases"], "case manifest", "case")
    long_ids = manifest["long_case_ids"]
    _require(type(long_ids) is list and long_ids and len(set(long_ids)) == len(long_ids)
             and set(long_ids) <= entries.keys(), "invalid long-horizon selection")
    cases, seen = {}, set()
    for alias, record in entries.items():
        _require(ALIAS.fullmatch(alias) and record["split"] == "development", "expected development aliases")
        source = (path.parent / record["input"]).resolve(strict=True)
        problem = parse(read_bounded_file(source, MAX_INPUT_BYTES))
        _require(problem.source_sha256 == record["sha256"] and problem.problem_digest not in seen,
                 f"{alias}: input SHA mismatch or duplicate canonical problem")
        seen.add(problem.problem_digest)
        bound = certified_bounds(problem)
        cases[alias] = (record, problem, {"upper": bound.upper, "baseline_upper": bound.baseline_upper,
                                        "model": bound.policy_id, "certificate_version": bound.certificate_version,
                                        "tight_methods": sorted({c.method for c in bound.certificates if c.upper == bound.upper})})
    return cases, set(long_ids), _digest(raw)


def read_phase(root, cases, long_ids):
    root = root.resolve(strict=True)
    summary_path = root / "summary.json"
    _require(summary_path.is_file() and document(summary_path).get("status") == "complete",
             f"{root.name}: phase is not closed (no complete summary)")
    raw = {name: read_bounded_file(root / name, limit) for name, limit in PHASE_FILES.items()}
    hashes = {name: _digest(data) for name, data in raw.items()}
    summary, manifest, provenance = (object_document(raw[name])
                                     for name in ("summary.json", "manifest.json", "provenance.json"))
    _require(object_document(raw["progress.json"]) == summary, f"{root.name}: progress and summary disagree")
    budget = manifest["wall_seconds"]
    _require(type(budget) is int and budget in PHASES, f"{root.name}: expected a 30, 120 or 300-second phase")
    commit = manifest["code_commit"]
    _require(manifest["version"] == provenance["version"] == 1 and manifest["dataset"] == DATASET
             and provenance["dataset"] == DATASET and provenance["model_id"] == MODEL_ID
             and provenance["contract"] == CONTRACT_VERSION and provenance["verifier_version"] == VERIFIER_VERSION
             and provenance["r07_source_dirty"] is False and provenance["observed_git_head"] == commit
             and provenance["code_commit"] == commit and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit)
             and provenance["manifest_sha256"] == hashes["manifest.json"]
             and provenance["schedule_sha256"] == hashes["schedule.json"], f"{root.name}: inconsistent provenance")
    _check_provenance(root, manifest, {"manifest": hashes["manifest.json"]})
    for field in ("cleanup_reserve_seconds", "job_memory_limit_bytes", "sample_working_set"):
        _require(provenance["budget"][field] == manifest[field], f"{root.name}: budget field mismatch {field}")
    _require(provenance["external_recheck_budget"] == {
        "seconds": manifest["recheck_seconds"], "memory_bytes": manifest["recheck_memory_limit_bytes"]
    }, f"{root.name}: recheck budget mismatch")
    members = _by_id(manifest["cases"], root.name, "case")
    _require(set(members) == long_ids, f"{root.name}: phase does not match frozen horizon cohort")
    for alias, member in members.items():
        selected = cases[alias][0]
        _require(all(member[key] == selected[key] for key in ("family", "split", "sha256")),
                 f"{alias}: case disagrees with frozen selection")
    seeds = manifest["seeds"]
    _require(type(seeds) is list and seeds and all(type(seed) is int and seed >= 0 for seed in seeds)
             and len(set(seeds)) == len(seeds), f"{root.name}: invalid seed list")
    arms = _by_id(manifest["arms"], root.name, "arm")
    _require(CONTROL in arms and len(arms) > 1 and all(arm.get("mode") == "anytime" for arm in arms.values()),
             f"{root.name}: expected an anytime control and challenger")
    observed = _by_id(provenance["arms"], root.name, "observed arm")
    _require(arms.keys() == observed.keys() and all(
        (arm["mode"], arm["argv"], arm.get("artifacts", {})) ==
        (observed[name]["mode"], observed[name]["argv"], observed[name].get("artifacts", {}))
        for name, arm in arms.items()
    ), f"{root.name}: arm provenance mismatch")
    efficiency = _p_class(provenance, root.name)
    slots = provenance["runtime_profile"]["slots"]
    plan = _planned(decode(raw["schedule.json"]), members, seeds, arms, hashes["manifest.json"], slots, root.name)
    _require(provenance["planned_runs"] == len(plan), f"{root.name}: provenance run count mismatch")
    rows, attempts = records(raw["runs.jsonl"]), records(raw["attempts.jsonl"])
    hashes["checkpoint.sqlite3"] = _checkpoint(root, attempts, rows)
    _validate_ledgers(root, summary, plan, rows, attempts, efficiency, slots)
    for row in rows:
        alias = row["case_id"]
        record, problem, _ = cases[alias]
        _require(row["input_sha256"] == problem.source_sha256 and row["problem_digest"] == problem.problem_digest
                 and row["split"] == record["split"] and row["family"] == record["family"]
                 and row["mode"] == "anytime" and row["target_k"] is None,
                 f"{root.name}: row does not match frozen input or mode")
    return Phase(root, budget, manifest, provenance, hashes, arms, rows)


def trajectory(input_path, row, n):
    timeline = input_path.parent / "timeline.jsonl"
    if not timeline.is_file():
        return "unavailable", []
    try:
        _require(timeline.resolve().is_relative_to(input_path.parent), "timeline leaves final attempt")
        raw = read_bounded_file(timeline, LEDGER_LIMIT)
        _require(_digest(raw) == row.get("timeline_sha256"), "timeline hash mismatch")
        if row.get("trace_truncated") or row.get("trace_gain_chain") != "consistent":
            return "unreconciled", []
        envelopes = records(raw)
        finals = [e["reported"] for e in envelopes if e["reported"]["event"] == "final"]
        _require(len(finals) == 1 and finals[0] == envelopes[-1]["reported"]
                 and finals[0].get("byte_sha256") == row["output_sha256"] and finals[0].get("n") == n,
                 "trace final does not bind independently verified output")
        commits = [e for e in envelopes if e["reported"]["event"] == "verification"
                   and e["reported"].get("outcome") == "committed"]
        reported = []
        for envelope in commits:
            event = envelope["reported"]
            elapsed = envelope["outer_elapsed_seconds"]
            _require(elapsed is None or elapsed == event["at"] - row["started_at"], "trace outer clock mismatch")
            reported.append({"action_id": envelope["action_id"], "n_before": event["b_before"],
                             "n_after": event["b_after"], "solver_elapsed_seconds": envelope["solver_elapsed_seconds"],
                             "outer_elapsed_seconds": elapsed, "action_elapsed_seconds": envelope["action_elapsed_seconds"]})
        _require(reported == row["gain_trajectory_reported"], "trace and ledger gain rows disagree")
        if commits:
            _require(commits[-1]["reported"]["header"]["byte_sha256"] == row["output_sha256"],
                     "last reported gain differs from final verified bytes")
        return _gain_trajectory(row, {"trace_status": "checked"}, n, row["wall_seconds"])
    except EVIDENCE_ERRORS:
        return "unusable", []


def metrics(problem, n):
    waste = waste_area_interval(problem, n)
    sheet = problem.L * problem.W
    return {"n": n, "wa_interval_mm2": list(map(str, waste)),
            "kit_area_interval_mm2": list(map(str, problem.a_kit_interval)),
            "utilization_interval": [str(1 - waste[1] / sheet), str(1 - waste[0] / sheet)]}


def trace_metrics(gains, end):
    times = [entry["seconds"] for entry in gains]
    boundaries = [0, *times, end]
    return {"trajectory": gains, "first_gain_seconds": times[0] if times else None,
            "best_gain_seconds": times[-1] if times else None, "terminal_no_gain_seconds": end - boundaries[-2],
            "longest_observed_no_gain_seconds": max(b - a for a, b in zip(boundaries, boundaries[1:])),
            "reported_gain_count": len(times)}


def observe(phase, row, case):
    record, problem, bound = case
    result = {"phase": PHASES[phase.budget], "treatment": TREATMENTS[phase.budget], "budget_seconds": phase.budget,
              "case_alias": record["id"], "arm": row["arm_id"], "seed": row["seed"], "run_id": row["run_id"],
              "status": row["status"], "upper": bound["upper"], "wall_seconds": row.get("wall_seconds")}
    if row["status"] != "valid":
        return dict(result, credit="full_sheet_penalty", verified_n=None, **metrics(problem, 0)), None
    input_path = _run_directory(phase.root, row)
    n, _, hashes = _read_verified(input_path, row, problem, phase.budget, phase.provenance["verifier_version"])
    _require(n <= bound["upper"], f'{record["id"]}: independently verified n contradicts local bound')
    trace_status, gains = trajectory(input_path, row, n)
    end = row["wall_seconds"]
    result.update(credit="independently_verified_final", verified_n=n, **metrics(problem, n), trace_status=trace_status)
    if trace_status == "reconciled_reported":
        result.update(trace_metrics(gains, end))
    link = {"source": "r0_phase", "phase": PHASES[phase.budget], "clock": "outer_wall_run_elapsed",
            "wall_seconds": end, "time_best_reported_seconds": result.get("best_gain_seconds"), "n": n,
            "budget_seconds": phase.budget, "solver_budget_seconds": phase.manifest["solver_seconds"],
            "seed": row["seed"], "arm": row["arm_id"], "run_id": row["run_id"], "attempt": row["attempt"],
            "model": MODEL_ID, "verifier": phase.provenance["verifier_version"], "upper": bound["upper"],
            "problem_digest": problem.problem_digest, "input_sha256": problem.source_sha256,
            "ledger_sha256": phase.hashes["runs.jsonl"], "artifact_sha256": hashes["candidate.json"],
            "run_directory": str(input_path.parent), "candidate_path": str(input_path.parent / "verify-0001/candidate.json"),
            "receipt_sha256": hashes}
    return result, link


def historical(path, cases):
    raw = read_bounded_file(path, JSON_LIMIT)
    index = object_document(raw)
    by_digest = {problem.problem_digest: (alias, bound["upper"]) for alias, (_, problem, bound) in cases.items()}
    links = defaultdict(list)
    for canonical, item in index["problems"].items():
        if canonical not in by_digest:
            continue
        alias, upper = by_digest[canonical]
        for tier, entry in sorted(item["entries"].items()):
            capsule = (path.parent / entry["capsule"]).resolve(strict=True)
            _require(tier in TIERS and capsule.is_relative_to(path.parent), "invalid historical BKS entry")
            with capsule.open("rb") as stream:
                capsule_sha = _file_sha256(stream)
            _require(capsule_sha == entry["capsule_sha256"], "historical capsule hash mismatch")
            proof = verify_entry(capsule)
            source = proof["source"]
            files = proof["files_sha256"]
            _require(proof["tier"] == tier and proof["problem_digest"] == canonical and proof["n"] == entry["n"] <= upper
                     and proof["recheck"]["model_id"] == MODEL_ID and entry["seed"] == source["seed"]
                     and files["input.json"] == entry["input_sha256"] and files["candidate.json"] == entry["solution_sha256"]
                     and source["wall_budget_seconds"] == entry["wall_budget_s"], "historical BKS score or identity mismatch")
            links[alias].append({"source": "v05_historical_capsule", "historical_tier": tier,
                                 "clock": "outer_wall_run_elapsed", "wall_seconds": source["wall_seconds"],
                                 "budget_seconds": source["wall_budget_seconds"],
                                 "solver_budget_seconds": source["solver_budget_seconds"],
                                 "n": proof["n"], "seed": source["seed"], "arm": source["arm_id"], "run": source["run"],
                                 "model": MODEL_ID, "verifier": source["original_verifier_version"],
                                 "offline_replay_verifier": proof["recheck"]["verifier_version"], "upper": upper,
                                 "problem_digest": canonical, "input_sha256": files["input.json"],
                                 "ledger_sha256": files["runs.jsonl"], "artifact_sha256": files["candidate.json"],
                                 "capsule_sha256": capsule_sha, "capsule_path": str(capsule),
                                 "token_sha256": files["token.json"]})
    _require(_digest(read_bounded_file(path, JSON_LIMIT)) == _digest(raw), "historical index changed while reading")
    return links, _digest(raw)


def tier_summary(refs, upper, references):
    best = max((link["n"] for link in refs), default=None)
    ties = set()
    for link in refs:
        if link["n"] == best:
            address = _digest(_encode(link))
            references[address] = link
            ties.add(address)
    return {"bks": best, "upper_minus_bks": upper - best if best is not None else None,
            "proven_optimal_in_r07": best is not None and best == upper, "ties": sorted(ties)}


def at120(run, problem):
    """Checkpoint of a 300-second trace. It is never a fresh-run score or a BKS link."""
    if run.get("trace_status") != "reconciled_reported":
        return None
    prefix = [gain for gain in run["trajectory"] if gain["seconds"] <= LIMIT]
    end = min(LIMIT, run["wall_seconds"])
    return {"phase": "horizon300", "treatment": CHECKPOINT, "case_alias": run["case_alias"],
            "arm": run["arm"], "seed": run["seed"], "run_id": run["run_id"], "upper": run["upper"],
            "credit": "reported_trace_reconciled_to_independent_final", "wall_seconds": end,
            "budget_seconds": LIMIT, "source_budget_seconds": run["budget_seconds"],
            **trace_metrics(prefix, end), **metrics(problem, prefix[-1]["n"] if prefix else 0)}


def sum_interval(rows, field):
    return [str(sum(Fraction(row[field][i]) for row in rows)) for i in range(2)]


def describe(rows):
    verified = [row for row in rows if row.get("verified_n") is not None]
    reported = [row for row in rows if row["credit"] == "reported_trace_reconciled_to_independent_final"]
    # Trajectories carry their last incumbent forward after a clean early finish.
    traced = [row for row in rows if "trajectory" in row]
    over_time = {}
    for point in TRACE_POINTS:
        eligible = [row for row in traced if point <= row["budget_seconds"]]
        if eligible:
            over_time[str(point)] = {
                "observations": len(eligible),
                "reported_kits": sum(max((gain["n"] for gain in row["trajectory"] if gain["seconds"] <= point), default=0)
                                     for row in eligible),
            }
    return {"observations": len(rows), "independent_finals": len(verified), "reported_checkpoints": len(reported),
            "full_sheet_penalties": sum(row["credit"] == "full_sheet_penalty" for row in rows),
            "credited_kits": sum(row["n"] for row in rows), "wa_interval_mm2": sum_interval(rows, "wa_interval_mm2"),
            "mean_credited_utilization_interval": [
                str(Fraction(total) / len(rows)) if rows else None
                for total in sum_interval(rows, "utilization_interval")
            ],
            "trace_coverage": dict(Counter(row.get("trace_status", row["credit"]) for row in rows)),
            "seconds": {field: distribution([row[field] for row in rows if row.get(field) is not None])
                        for field in ("first_gain_seconds", "best_gain_seconds", "terminal_no_gain_seconds",
                                      "longest_observed_no_gain_seconds", "wall_seconds")},
            "reported_gain_counts": distribution([row["reported_gain_count"] for row in traced]),
            "reported_trajectory_by_outer_second": over_time,
            "upper_minus_verified_n": distribution([row["upper"] - row["verified_n"] for row in verified])}


def pair_comparison(first, second, expected):
    common = sorted(first.keys() & second.keys())

    def aggregate(keys):
        a, b = ([side[key] for key in keys] for side in (first, second))
        delta = [right["n"] - left["n"] for left, right in zip(a, b)]
        intervals = []
        for left, change in zip(a, delta):
            values = sorted(-change * Fraction(area) for area in left["kit_area_interval_mm2"])
            intervals.append({"delta": values})
        wa_delta = sum_interval(intervals, "delta") if keys else [None, None]
        return {"pairs": len(keys), "higher_on_right": sum(n > 0 for n in delta), "equal": delta.count(0),
                "lower_on_right": sum(n < 0 for n in delta), "kit_delta_right_minus_left": sum(delta),
                "wa_interval_delta_right_minus_left_mm2": wa_delta, "left": describe(a), "right": describe(b)}

    independent = [key for key in common if all(
        side[key].get("verified_n") is not None for side in (first, second)
    )]
    return {"expected_pairs": expected, "left_unavailable": expected - len(first),
            "right_unavailable": expected - len(second), "matched_available": aggregate(common),
            "both_independent_finals": aggregate(independent)}


def comparisons(phases, runs, arm_alias):
    groups = defaultdict(dict)
    for row in runs:
        groups[row["treatment"], row["arm"]][row["case_alias"], row["seed"]] = row
    output = []

    def compare(left, right, expected, scope):
        output.append({"left": {"treatment": left[0], "arm_alias": arm_alias[left[1]]},
                       "right": {"treatment": right[0], "arm_alias": arm_alias[right[1]]},
                       "scope": scope, **pair_comparison(groups[left], groups[right], expected)})

    for budget, phase in sorted(phases.items()):
        expected = len(phase.manifest["cases"]) * len(phase.manifest["seeds"])
        for arm in sorted(phase.arms.keys() - {CONTROL}):
            compare((TREATMENTS[budget], CONTROL), (TREATMENTS[budget], arm), expected, "within_phase")

    for a, b in ((30, 120), (120, 300), (30, 300)):
        if a not in phases or b not in phases:
            continue
        left, right = phases[a], phases[b]
        same_conditions = all(left.manifest[field] == right.manifest[field] for field in (
            "setup", "job_memory_limit_bytes", "sample_working_set", "cleanup_reserve_seconds",
            "recheck_seconds", "recheck_memory_limit_bytes", "order",
        ))
        same_conditions &= all(left.provenance[field] == right.provenance[field] for field in (
            "python_executable_sha256", "runtime_profile",
        ))
        expected_keys = set(product((case["id"] for case in left.manifest["cases"]), left.manifest["seeds"]))
        right_keys = set(product((case["id"] for case in right.manifest["cases"]), right.manifest["seeds"]))
        _require(same_conditions and expected_keys == right_keys, f"{a}/{b}: cross-phase scope or runtime differs")
        for name in sorted(left.arms.keys() & right.arms.keys()):
            _require(left.arms[name] == right.arms[name], f"{a}/{b}: same arm ID has a different recipe")
            compare((TREATMENTS[a], name), (TREATMENTS[b], name), len(expected_keys), "same_recipe_fresh_horizons")
            if (a, b) == (120, 300):
                compare((TREATMENTS[a], name), (CHECKPOINT, name), len(expected_keys), "fresh_120_vs_reported_checkpoint")

    if 300 in phases:
        phase = phases[300]
        expected = len(phase.manifest["cases"]) * len(phase.manifest["seeds"])
        for name in sorted(phase.arms):
            compare((CHECKPOINT, name), ("fresh_300", name), expected, "within_300_reported_prefix_vs_independent_final")
    return output


def build(phase_paths, case_manifest, historical_path):
    cases, cohort, cases_sha = read_cases(case_manifest)
    phases = {}
    for root in phase_paths:
        phase = read_phase(root, cases, cohort)
        _require(phase.budget not in phases, f"duplicate phase for {phase.budget}s")
        phases[phase.budget] = phase
    arms = sorted({arm for phase in phases.values() for arm in phase.arms})
    arm_alias = {arm: f"arm-{i:02d}" for i, arm in enumerate(arms, 1)}
    links_by_case, historical_sha = historical(historical_path, cases) if historical_path else (defaultdict(list), None)
    runs = []
    phase_inputs = {}
    for budget, phase in sorted(phases.items()):
        phase_inputs[PHASES[budget]] = {"path": str(phase.root), "hashes": phase.hashes,
                                      "commit": phase.manifest["code_commit"]}
        for row in sorted(phase.rows, key=lambda item: item["run"]):
            case = cases[row["case_id"]]
            run, link = observe(phase, row, case)
            runs.append(run)
            if link is not None:
                links_by_case[row["case_id"]].append(link)
            if budget == 300:
                checkpoint = at120(run, case[1])
                if checkpoint:
                    runs.append(checkpoint)

    references = {}
    case_results = {}
    for alias, (_, problem, bound) in sorted(cases.items()):
        links = links_by_case[alias]
        tiers = {"le120": [link for link in links if link["budget_seconds"] <= LIMIT],
                 "long": [link for link in links if link["budget_seconds"] > LIMIT]}
        observed = [link["n"] for link in links if link["source"] == "r0_phase"]
        lower = max(observed, default=None)
        tier_reports = {}
        for tier, values in tiers.items():
            combined = tier_summary(values, bound["upper"], references)
            new_links = [link for link in values if link["source"] == "r0_phase"]
            historical_links = [link for link in values if link["source"] == "v05_historical_capsule"]
            tier_reports[tier] = {**combined, "phase_best": tier_summary(new_links, bound["upper"], references),
                                  "historical_best": tier_summary(historical_links, bound["upper"], references)}
        case_results[alias] = {"problem_digest": problem.problem_digest, "input_sha256": problem.source_sha256,
                               "in_measured_cohort": alias in cohort, "local_bound": bound, "L": lower,
                               "U_minus_L": bound["upper"] - lower if lower is not None else None,
                               "tiers": tier_reports}
    for run in runs:
        case = case_results[run["case_alias"]]
        tier = "long" if run["treatment"] == "fresh_300" else "le120"
        lower = run.get("verified_n")
        bks = case["tiers"][tier]["bks"]
        run.update(L=lower, BKS=bks, U=run["upper"], reference_tier=tier,
                   U_minus_L=run["upper"] - lower if lower is not None else None,
                   BKS_minus_L=bks - lower if bks is not None and lower is not None else None,
                   U_minus_BKS=run["upper"] - bks if bks is not None else None)

    public_groups = [{"treatment": treatment, "arm_alias": arm_alias[arm],
                      **describe([r for r in runs if r["treatment"] == treatment and r["arm"] == arm])}
                     for treatment, arm in sorted({(r["treatment"], r["arm"]) for r in runs})]
    measured = [case for case in case_results.values() if case["in_measured_cohort"]]
    public = {"version": 1, "scope": "selected development cohort",
              "manifest_cases": len(cases), "selected_cases": len(cohort),
              "closed_phases": [PHASES[budget] for budget in sorted(phases)],
              "arm_roles": {alias: "control" if arm == CONTROL else "challenger" for arm, alias in arm_alias.items()},
              "observations": public_groups, "paired": comparisons(phases, runs, arm_alias),
              "bks_in_selected_cohort": {
                  tier: {"covered": len(known), "proven_optimal_in_r07": sum(x["proven_optimal_in_r07"] for x in known),
                         "upper_minus_bks": distribution([x["upper_minus_bks"] for x in known])}
                  for tier in ("le120", "long")
                  for known in ([case["tiers"][tier] for case in measured if case["tiers"][tier]["bks"] is not None],)
              },
              "clock": "outer startup-inclusive seconds. at120 of 300 is a reconciled solver trace checkpoint.",
              "stagnation": "observed final wall minus last reported gain; since start for a verified zero trajectory.",
              "bks_rule": "independent final evidence only; tiers use source outer budget, ties kept."}
    for phase in phases.values():
        for name, limit in PHASE_FILES.items():
            _require(_digest(read_bounded_file(phase.root / name, limit)) == phase.hashes[name],
                     f"{phase.root.name}: closed evidence changed during analysis")
    private = {"version": 1, "case_manifest_sha256": cases_sha, "historical_index_sha256": historical_sha,
               "historical_index_path": str(historical_path) if historical_path else None, "phase_inputs": phase_inputs,
               "arm_aliases": arm_alias, "runs": runs, "cases": case_results, "references_by_sha256": references}
    return private, public


def write(output, phase_paths, case_manifest, historical_path):
    output = output.resolve()
    _require(not output.exists() and all(not output.is_relative_to(root.resolve()) for root in phase_paths),
             "output must be a new directory outside all phase roots")
    private, public = build(phase_paths, case_manifest, historical_path)
    output.mkdir(parents=True)
    (output / "headroom-private.json").write_bytes(_encode(private))
    (output / "headroom-summary.json").write_bytes(_encode(public))
    return private, public


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", action="append", type=Path, required=True,
                        help="closed R0 directory; repeat for ablation30, horizon120, and horizon300")
    parser.add_argument("--case-manifest", type=Path, required=True)
    parser.add_argument("--historical-bks", type=Path,
                        help="V05 BKS index; defaults to the sibling V05 index if present")
    parser.add_argument("--output", type=Path, required=True, help="new directory for private and shareable JSON")
    args = parser.parse_args()
    manifest = args.case_manifest.resolve()
    historical_path = args.historical_bks
    if historical_path is None:
        historical_path = next((parent / "V05/bks-index-private.json" for parent in manifest.parents
                                if (parent / "V05/bks-index-private.json").is_file()), None)
    try:
        write(args.output, args.phase, manifest, historical_path.resolve() if historical_path else None)
    except EVIDENCE_ERRORS + (BadZipFile,) as exc:
        parser.exit(2, f"headroom audit refused evidence: {exc}\n")


if __name__ == "__main__":
    main()
