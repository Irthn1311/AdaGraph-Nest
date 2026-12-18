"""Reconcile historical development ledgers and build a private performance registry."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import BadZipFile

from adagraph_nest.r07.benchmark import _solver_trace
from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.v05_bks import verify_entry
from adagraph_nest.r07.v06_registry import (
    EVIDENCE_ERRORS, RESOURCE_FIELDS, _read_verified, _require, _run_directory,
)
from adagraph_nest.r07.v06_registry_profile import observe
from adagraph_nest.r07.verifier import MODEL_ID

from v06_registry_merge import _checkpoint, _p_class, _planned, _same_official_setup
from v061_select_cases import INVENTORY, SCREEN_PHASES, STAGE, load, records, sha256, write


VERSIONS = {"I6-I7-R07": "v0.3", "V04": "v0.4", "V05": "v0.5", "V06": "v0.6"}
FULL_PHASES = ("full120-baselines", "full120-v06-challengers")
SHEET = "9000000"
TIMES = (2, 5, 10, 15, 30, 60, 90, 120, 180, 300)
SKIP_NAMES = ("holdout", "heldout", "release-dry-run")


def key(row):
    return row["case_id"], row["seed"], row["arm_id"]


def reference_file(path, expected):
    _require(path.is_file() and sha256(path) == expected, f"missing or changed {path.name}")


def audit_phase(root, official, cache, replay_path):
    ledger = root / "runs.jsonl"
    manifest = load(root / "manifest.json")
    cases = {case["id"]: case for case in manifest["cases"]}
    if any(case["split"] != "development" for case in cases.values()):
        return None, []
    arms = {arm["id"]: arm for arm in manifest["arms"]}
    provenance = load(root / "provenance.json")
    schedule = load(root / "schedule.json")
    _require(type(schedule) is list, f"{root.name}: unsupported schedule format")
    files = {name: sha256(root / name) for name in ("runs.jsonl", "manifest.json", "schedule.json", "provenance.json")}
    for name in ("manifest", "schedule"):
        _require(provenance[f"{name}_sha256"] == files[f"{name}.json"], f"{root.name}: {name} pin mismatch")
    wall = manifest["wall_seconds"]
    _require(provenance["budget"]["wall_seconds"] == wall, f"{root.name}: outer budget mismatch")
    allowed = {(case, seed, arm) for case in cases for seed in manifest["seeds"] for arm in arms}
    flat = [(block["case_id"], block["seed"], arm) for block in schedule for arm in block["arm_ids"]]
    _require(len(flat) == len(allowed) and set(flat) == allowed, f"{root.name}: schedule coverage mismatch")
    rows = records(ledger)
    _require(files["runs.jsonl"] == sha256(ledger), f"{root.name}: final ledger changed during read")
    _require(len({key(row) for row in rows}) == len(rows), f"{root.name}: duplicate final row")
    checkpoint = root / "checkpoint.sqlite3"
    attempts = None
    if checkpoint.is_file():
        attempts = records(root / "attempts.jsonl")
        files["attempts.jsonl"] = sha256(root / "attempts.jsonl")
        files[checkpoint.name] = _checkpoint(root, attempts, rows)
        slots = provenance["runtime_profile"]["slots"]
        # Some completed diagnostic calibrations intentionally used a non-P profile.
        plan = _planned(schedule, cases, manifest["seeds"], arms, files["manifest.json"], slots, root.name)
        for row in attempts:
            actual = row["run"], row["block"], row["cpu_slot"], row["run_id"]
            _require(plan.get(key(row)) == actual, f"{root.name}: checkpoint schedule identity mismatch")
            mask, efficiency = slots[row["cpu_slot"]]
            _require(row.get("efficiency_class") == efficiency and all(
                row.get(name) in (None, mask) for name in ("requested_job_affinity_mask", "runner_job_affinity_mask")
            ), f"{root.name}: checkpoint resource identity mismatch")
    phase = f"{root.parent.name}/{root.name}"
    summaries = {}
    for name in ("summary.json", "progress.json"):
        if (root / name).is_file():
            files[name] = sha256(root / name)
            summaries[name] = load(root / name)
    summary = summaries.get("summary.json", {})
    if checkpoint.is_file():
        _require(summary == summaries.get("progress.json") and summary["completed_runs"] == len(rows)
                 and summary["planned_runs"] == len(allowed)
                 and summary["status_counts"] == Counter(row["status"] for row in rows),
                 f"{root.name}: completion summary mismatch")
    evidence = []
    for row in rows:
        case_id = row["case_id"]
        _require(key(row) in allowed and row["split"] == "development", f"{root.name}: foreign ledger row")
        case = cases[case_id]
        target = case.get("target_k") if row["mode"] == "fixed" else None
        _require(row["mode"] == arms[row["arm_id"]].get("mode", "fixed")
                 and (row["family"], row["input_sha256"], row["target_k"]) == (case["family"], case["sha256"], target),
                 f"{root.name}: manifest identity mismatch")
        reference = official.get(case_id)
        if reference is not None:
            _require((row["input_sha256"], row["problem_digest"], row["family"]) ==
                     (reference["sha256"], reference["metadata"]["problem_digest"], reference["family"]),
                     f"{root.name}: official case identity mismatch")
        item = {
            "phase": phase, "case_id": case_id, "family": case["family"], "case_metadata": row["case_metadata"],
            "seed": row["seed"], "arm": row["arm_id"], "mode": row["mode"], "target_k": target,
            "run": row["run"], "attempt": row.get("attempt"), "run_id": row.get("run_id"),
            "wall_budget_seconds": wall, "solver_budget_seconds": manifest["solver_seconds"],
            "input_sha256": row["input_sha256"], "problem_digest": row["problem_digest"],
            "status": row["status"], "diagnostic": row.get("diagnostic"), "resources": {
                name: row.get(name) for name in (*RESOURCE_FIELDS, "runner_job_affinity_mask", "efficiency_class",
                                                 "deadline_met", "cleanup_confirmed", "external_recheck_cleanup_confirmed",
                                                 "returncode", "job_memory_limit_bytes", "concurrent_invocations_at_admission")
            },
        }
        try:
            audit_raw(root, item, row, provenance, cache, replay_path)
        except EVIDENCE_ERRORS as exc:
            item.update({"audit": "unreconciled", "audit_error": str(exc), "verified_n": None,
                         "wa_interval_mm2": None, "penalty": None})
        evidence.append(item)
    rollup = {
        "version": VERSIONS[root.parent.name], "phase": phase, "planned": len(allowed), "terminal": len(rows),
        "attempts": len(attempts) if attempts is not None else None,
        "state": summary.get("status", "complete" if len(rows) == len(allowed) else "partial"),
        "budget_seconds": wall, "solver_seconds": manifest["solver_seconds"], "files_sha256": files,
        "verified": sum(row["audit"] == "verified" for row in evidence),
        "penalties": sum(row["audit"] == "terminal_penalty" for row in evidence),
        "unreconciled": sum(row["audit"] == "unreconciled" for row in evidence),
        "code_commit": provenance.get("observed_git_head") or provenance.get("code_commit"),
    }
    return rollup, evidence


def audit_raw(root, item, row, provenance, cache, replay_path):
    staged = _run_directory(root, row)
    run_dir = staged.parent
    item["run_dir"] = run_dir.as_posix()
    if item["attempt"] is not None:
        _require(load(run_dir / "result.json") == row, "final attempt receipt differs from ledger")
    # A terminal failure remains a penalty; hash every artifact the ledger asserts is present.
    for name, field in (("stdout.bin", "output_sha256"), ("stderr.bin", "stderr_sha256"),
                        ("timeline.jsonl", "timeline_sha256")):
        if row.get(field) is not None:
            reference_file(run_dir / name, row[field])
    if row.get("input_sha256_after") is not None:
        reference_file(staged, row["input_sha256_after"])
    item["raw_sha256"] = {
        name: row[field] for name, field in (("stdout.bin", "output_sha256"), ("stderr.bin", "stderr_sha256"),
                                             ("timeline.jsonl", "timeline_sha256"), ("input.json", "input_sha256_after"))
        if row.get(field) is not None
    }
    profile = observe(run_dir, row)
    item["profile"] = profile
    item["n_by_outer_checkpoint"] = {}
    if row["status"] != "valid":
        _require(row["status"] not in {"interrupted", "infrastructure_retry"} and row["n"] == 0
                 and Fraction(row["wa_lower_mm2"]) == Fraction(row["wa_upper_mm2"]) == Fraction(SHEET),
                 "failure row lacks exact full-sheet penalty")
        item.update({"audit": "terminal_penalty", "verified_n": None, "wa_interval_mm2": [SHEET, SHEET],
                     "penalty": True, "gain_time_status": "failure"})
        return
    digest = row["input_sha256"]
    if digest not in cache:
        cache[digest] = parse(staged.read_bytes())
    problem = cache[digest]
    _require(problem.problem_digest == row["problem_digest"], "parsed problem digest differs from ledger")
    n, wa, evidence = _read_verified(staged, row, problem, item["wall_budget_seconds"], provenance["verifier_version"])
    item.update({"audit": "verified", "verified_n": n, "penalty": False,
                 "wa_interval_mm2": [str(value) for value in wa], "recheck_sha256": evidence,
                 "gain_time_status": "unavailable"})
    if profile["trace_status"] != "checked":
        return
    execution = SimpleNamespace(started_at=row["started_at"], finished_at=row["finished_at"],
                                elapsed_seconds=row["wall_seconds"])
    trace = _solver_trace(run_dir / "stderr.bin", replay_path, execution, row["output_sha256"], n)
    fields = ("trace_gain_chain", "gain_trajectory_reported", "trace_event_counts")
    if trace["timeline_sha256"] != row["timeline_sha256"] or any(trace[field] != row[field] for field in fields):
        item["gain_time_status"] = "trace_replay_mismatch"
        return
    gains = trace["gain_trajectory_reported"]
    if trace["trace_gain_chain"] != "consistent" or any(gain["outer_elapsed_seconds"] is None for gain in gains):
        item["gain_time_status"] = "unavailable_outer_clock"
        return
    item["gain_time_status"] = "reconciled_reported"
    item["gain_trajectory"] = gains
    gain_seconds = [event["outer_elapsed_seconds"] for event in gains]
    item["first_gain_outer_seconds"] = gain_seconds[0] if gains else None
    item["last_gain_outer_seconds"] = gain_seconds[-1] if gains else None
    item["n_by_outer_checkpoint"] = {
        str(point): max((event["n_after"] for event in gains if event["outer_elapsed_seconds"] <= point), default=0)
        for point in TIMES if point <= item["wall_budget_seconds"]
    }


def runtime_match(stage, names):
    left, right = [load(stage / phase / "provenance.json") for phase in names]
    fields = ("budget", "external_recheck_budget", "solver_seconds", "verifier_version",
              "platform", "python_executable_sha256", "runtime_profile")
    _require(all(left[field] == right[field] for field in fields)
             and all(left["source_sha256"][file] == right["source_sha256"][file]
                     for file in ("problem.py", "verifier.py"))
             and _same_official_setup(left["setup"], right["setup"]), "official phase designs differ")
    _p_class(left, names[0])
    slot_maps = [
        {(row["case_id"], row["seed"]): row["cpu_slot"] for row in load(stage / name / "schedule.json")}
        for name in names
    ]
    _require(slot_maps[0] == slot_maps[1], "official phases schedule different CPU slots by block")


def matched(rows, arms):
    by_arm = defaultdict(dict)
    for row in rows:
        by_arm[row["arm"]][row["case_id"], row["seed"]] = row
    eligible = [set(key for key, row in by_arm[arm].items() if row["audit"] != "unreconciled") for arm in arms]
    shared = set.intersection(*eligible)
    comparisons = []
    for left, right in combinations(arms, 2):
        pairs = [(by_arm[left][key], by_arm[right][key]) for key in sorted(shared)]
        changes = [Fraction(b["wa_interval_mm2"][1]) - Fraction(a["wa_interval_mm2"][1]) for a, b in pairs]
        comparisons.append({
            "left": left, "right": right, "left_wins": sum(change > 0 for change in changes),
            "right_wins": sum(change < 0 for change in changes), "ties": changes.count(0),
            "right_minus_left_wa_upper_mm2": str(sum(changes)),
        })
    return {
        "common_blocks": len(shared), "comparisons": comparisons,
        "arms": {
            arm: {
                "verified_kits": sum(by_arm[arm][key]["verified_n"] or 0 for key in shared),
                "full_sheet_failures": sum(by_arm[arm][key]["penalty"] for key in shared),
                "wa_interval_mm2": [str(sum(Fraction(by_arm[arm][key]["wa_interval_mm2"][index])
                                            for key in shared)) for index in range(2)],
            } for arm in arms
        },
    }


def tier(seconds):
    if seconds < 120:
        return "short_le_15s" if seconds <= 15 else "medium_lt_120s"
    return "120s" if seconds == 120 else "long_gt_120s"


def bks_catalog(workspace, official, bounds, rows, phases):
    result = {case["metadata"]["problem_digest"]: {"tiers": {}} for case in official.values()}
    for row in rows:
        digest = row["problem_digest"]
        if row["audit"] != "verified" or digest not in result or row["mode"] == "fixed":
            continue
        n = row["verified_n"]
        upper = bounds[digest]["upper"]
        _require(n <= upper, "credited candidate exceeds local mathematical bound")
        label = tier(row["wall_budget_seconds"])
        phase = phases[row["phase"]]
        provenance = {
            "source": "historical_ledger_and_preserved_recheck", "phase": row["phase"],
            "run": row["run"], "attempt": row["attempt"], "seed": row["seed"], "arm": row["arm"],
            "n": n, "wall_budget_seconds": row["wall_budget_seconds"], "gap_to_bound": upper - n,
            "input_sha256": row["input_sha256"], "candidate_sha256": row["raw_sha256"]["stdout.bin"],
            "token_sha256": row["recheck_sha256"]["token.json"], "run_dir": row["run_dir"],
            "code_commit": phase["code_commit"], "runs_sha256": phase["files_sha256"]["runs.jsonl"],
            "wa_interval_mm2": row["wa_interval_mm2"],
        }
        options = result[digest]["tiers"]
        previous = options.get(label)
        if previous is None or (n, -row["wall_budget_seconds"], provenance["candidate_sha256"]) > (
            previous["n"], -previous["wall_budget_seconds"], previous["candidate_sha256"]
        ):
            options[label] = provenance
    index_path = workspace / "experiments/V05/bks-index-private.json"
    index = load(index_path)
    archive = {}
    for digest, problem in index["problems"].items():
        if digest not in result:
            continue
        entries = archive[digest] = {}
        for label, item in problem["entries"].items():
            path = (index_path.parent / item["capsule"]).resolve()
            _require(path.is_relative_to(index_path.parent), "BKS capsule escapes local archive")
            try:
                reference_file(path, item["capsule_sha256"])
                proof = verify_entry(path)
                _require((proof["problem_digest"], proof["n"], proof["tier"], proof["recheck"]["model_id"],
                          proof["files_sha256"]["candidate.json"], proof["source"]["wall_budget_seconds"]) ==
                         (digest, item["n"], label, MODEL_ID, item["solution_sha256"], item["wall_budget_s"]),
                         "BKS capsule content disagrees with index")
                status = "verified_replay"
            except EVIDENCE_ERRORS + (BadZipFile,) as exc:
                status = f"unreconciled: {exc}"
            entries[label] = {**item, "audit": status}
    return result, {"index_sha256": sha256(index_path), "official_problems": archive}


def analyze(workspace):
    stage = workspace / STAGE
    private = stage / "private"
    selection = load(private / "CASE_MANIFEST.json")
    selection_provenance = load(private / "selection-provenance.json")
    official_path = workspace / INVENTORY
    reference_file(official_path, selection_provenance["inventory_sha256"])
    official = {case["id"]: case for case in load(official_path)}
    bounds_path = workspace / "experiments/V06/s14-bounds-census/bounds-cases-private.jsonl"
    bounds = {}
    for row in records(bounds_path):
        case = official[row["id"]]
        _require((row["problem_digest"], row["source_sha256"], row["model_id"]) ==
                 (case["metadata"]["problem_digest"], case["sha256"], MODEL_ID), "S14 census identity mismatch")
        _require(row["upper"] == min(row["bounds_by_method"].values()), "S14 census methods disagree")
        bounds[row["problem_digest"]] = row
    _require(len(bounds) == len(official), "incomplete S14 census")
    phases, data, errors = {}, [], {}
    with TemporaryDirectory(dir=private) as temporary:
        replay_path = Path(temporary) / "timeline.jsonl"
        cache = {}
        for source in VERSIONS:
            for root in sorted((workspace / "experiments" / source).iterdir()):
                if any(part in root.name.lower() for part in SKIP_NAMES) or not (root / "runs.jsonl").is_file():
                    continue
                phase = f"{source}/{root.name}"
                try:
                    rollup, rows = audit_phase(root, official, cache, replay_path)
                    if rollup is not None:
                        phases[phase] = rollup
                        data.extend(rows)
                except EVIDENCE_ERRORS as exc:
                    errors[phase] = str(exc)
    aliases = {identity["official_id"]: alias for alias, identity in selection_provenance["identity_by_alias"].items()}
    selected = {case["id"]: case for case in selection["cases"]}
    by_case = defaultdict(list)
    for row in data:
        by_case[row["case_id"]].append(row)
    bks, historic_capsules = bks_catalog(workspace, official, bounds, data, phases)
    output_cases = {}
    for case_id in sorted(set(official) | set(by_case)):
        case = official.get(case_id)
        rows = by_case.get(case_id, [])
        alias = aliases.get(case_id)
        bound = bounds[case["metadata"]["problem_digest"]] if case is not None else None
        entry = {
            "official_training": case is not None, "selection": selected.get(alias, {}).get("metadata"),
            "geometry": case["metadata"] if case is not None else rows[0]["case_metadata"],
            "upper": bound["upper"] if bound is not None else None,
            "bounds_by_method": bound["bounds_by_method"] if bound is not None else None,
            "certificate_version": bound["certificate_version"] if bound is not None else None,
            "runs": rows,
        }
        if bound is not None:
            tiers = bks[bound["problem_digest"]]["tiers"]
            entry["bks_tiers"] = tiers
            entry["best_observed_gap"] = min((item["gap_to_bound"] for item in tiers.values()), default=None)
        output_cases[alias or case_id] = entry
    comparisons = {}
    for names, label in ((SCREEN_PHASES, "official_15s"), (FULL_PHASES, "official_120s")):
        phases_keys = [f"V06/{name}" for name in names]
        if not all(phase in phases for phase in phases_keys):
            continue
        stage_v06 = workspace / "experiments/V06"
        runtime_match(stage_v06, names)
        arms = [arm["id"] for name in names for arm in load(stage_v06 / name / "manifest.json")["arms"]]
        cohort = [row for row in data if row["phase"] in phases_keys]
        comparisons[label] = matched(cohort, arms)
        comparisons[label]["by_stratum"] = {
            stratum: matched([row for row in cohort if official[row["case_id"]]["metadata"]["stratum"] == stratum], arms)
            for stratum in sorted({case["metadata"]["stratum"] for case in official.values()})
        }
    for phase in ("V06/mechanisms-30", "V06/finalist-development-120", "V06/controlled-finalists-120",
                  "V04/screen-short-results", "V05/packing-quota-ladder-120-results"):
        cohort = [row for row in data if row["phase"] == phase]
        if cohort:
            comparisons[phase] = matched(cohort, sorted({row["arm"] for row in cohort}))
    aggregate = {
        "phases": phases, "phase_errors": errors, "matched": comparisons,
        "gain_time_status": Counter(row.get("gain_time_status", "unreconciled") for row in data),
        "official_bounds_census_sha256": sha256(bounds_path),
        "bks_coverage": Counter(label for case in bks.values() for label in case["tiers"]),
        "official_observed_bks_cases": sum(bool(case["tiers"]) for case in bks.values()),
        "official_observed_at_bound": sum(any(t["gap_to_bound"] == 0 for t in case["tiers"].values()) for case in bks.values()),
        "selection_evidence": {
            label: sum(any(row["audit"] == "verified" and ((row["wall_budget_seconds"] == 120) == (label == "120s"))
                           and (label == "120s" or row["wall_budget_seconds"] <= 15)
                           for row in by_case[identity["official_id"]])
                       for identity in selection_provenance["identity_by_alias"].values())
            for label in ("short_le_15s", "120s")
        },
    }
    write(private / "historical-reconciliation.json", aggregate)
    write(private / "bks-provenance.json", {"version": 1, "cases": bks, "historical_index": historic_capsules})
    write(private / "case-metrics.json", {"version": 1, "cases": output_cases})
    return aggregate


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    aggregate = analyze(args.workspace.resolve())
    print(f"Reconciled {len(aggregate['phases'])} phases; {len(aggregate['phase_errors'])} phase errors.")
