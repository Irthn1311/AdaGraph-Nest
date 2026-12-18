"""Build a private, offline R0.7 score and profiling registry for one phase.

Supply a native benchmark manifest and its final runs.jsonl. Optional v0.5
case inventory, BKS index and S14 bounds ledger add full-population context.
One expected score per case/seed/arm is required, including failed invocations.
This module neither starts solvers nor runs the official checker.
"""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile

from .framing import read_bounded_file
from .problem import CONTRACT_VERSION, MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, Problem, parse, waste_area_interval
from .v05_bks import TIERS, verify_entry
from .v05_bounds import certified_bounds
from .verifier import MODEL_ID, VERIFIER_VERSION
from .v06_registry_profile import (
    JSON_LIMIT, LEDGER_LIMIT, decode, distribution, object_document, observe, records, seconds, summarize,
)


SHA = re.compile(r"[0-9a-f]{64}")
VERIFY_FILES = {
    "candidate.json": MAX_OUTPUT_BYTES, "token.json": 4096,
    "invocation.json": JSON_LIMIT, "verifier.stderr": JSON_LIMIT,
}
RESOURCE_FIELDS = (
    "wall_seconds", "cpu_seconds", "external_recheck_seconds", "external_recheck_cpu_seconds",
    "sampled_peak_tree_working_set_bytes", "reported_peak_job_memory_bytes",
    "external_recheck_reported_peak_job_memory_bytes",
)
CHECKPOINTS = (2, 5, 10, 20, 30, 60, 90)
EVIDENCE_ERRORS = (ArithmeticError, KeyError, OSError, TypeError, ValueError)
CLI_ERRORS = EVIDENCE_ERRORS + (AttributeError, BadZipFile)


@dataclass(frozen=True)
class Case:
    problem: Problem
    split: str
    family: str
    metadata: dict
    target_k: int | None


def _digest(raw):
    return sha256(raw).hexdigest()


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _string(value):
    return type(value) is str and bool(value.strip())


def _pin(value):
    return type(value) is str and SHA.fullmatch(value) is not None


def _integer(value):
    return type(value) is int and value >= 0


def _fraction(value):
    _require(type(value) in (str, int), "WA must use an exact number")
    return Fraction(value)


def _inventory(items, root, known=None):
    _require(type(items) is list and items, "expected a nonempty case list")
    result = {}
    parsed = {}
    for row in items:
        case_id = row["id"]
        _require(_string(case_id) and case_id not in result, f"invalid or duplicate case ID {case_id!r}")
        if "sha256" in row:
            _require(_pin(row["sha256"]), f"{case_id}: invalid input SHA-256")
        split, family = row["split"], row["family"]
        metadata, target = row.get("metadata", {}), row.get("target_k")
        _require(_string(split) and _string(family) and type(metadata) is dict,
                 f"{case_id}: invalid split, family or metadata")
        _require(target is None or (_integer(target) and target > 0), f"{case_id}: invalid fixed target")
        path = (root / row["input"]).resolve()
        if not path.is_file() and known is not None and case_id in known:
            # The original manifest may have been moved with the archived evidence.
            case = known[case_id]
            problem = case.problem
        else:
            if path not in parsed:
                parsed[path] = parse(read_bounded_file(path, MAX_INPUT_BYTES))
            problem = parsed[path]
        _require("sha256" not in row or problem.source_sha256 == row["sha256"], f"{case_id}: input SHA-256 mismatch")
        _require(metadata.get("problem_digest", problem.problem_digest) == problem.problem_digest,
                 f"{case_id}: inventory problem digest mismatch")
        result[case_id] = Case(problem, split, family, metadata, target)
    return result


def _validate_manifest(manifest, cases):
    _require(type(manifest["version"]) is int and manifest["version"] == 1, "unsupported manifest version")
    wall, solver = map(seconds, (manifest["wall_seconds"], manifest["solver_seconds"]))
    _require(wall is not None and solver is not None and 0 < solver < wall, "invalid manifest budget")
    _require(_string(manifest["dataset"]), "missing manifest dataset")
    seeds = manifest["seeds"]
    _require(type(seeds) is list and seeds and all(_integer(seed) for seed in seeds)
             and len(set(seeds)) == len(seeds), "invalid or duplicate manifest seeds")
    arms = {}
    for arm in manifest["arms"]:
        arm_id, mode = arm["id"], arm.get("mode", "fixed")
        _require(_string(arm_id) and arm_id not in arms and mode in ("fixed", "anytime", "external"),
                 f"invalid or duplicate manifest arm {arm_id!r}")
        arms[arm_id] = mode
    _require(arms, "empty manifest arm list")
    if "fixed" in arms.values():
        _require(all(case.target_k is not None for case in cases.values()), "fixed arm requires case target")
    return wall, seeds, arms


def _check_provenance(root, manifest, hashes):
    path = root / "provenance.json"
    if not path.is_file():
        return {"status": "unavailable"}
    raw = read_bounded_file(path, JSON_LIMIT)
    data = object_document(raw)
    hashes["provenance"] = _digest(raw)
    if "manifest_sha256" in data:
        _require(data["manifest_sha256"] == hashes["manifest"], "provenance manifest SHA-256 mismatch")
    if "schedule_sha256" in data:
        raw = read_bounded_file(root / "schedule.json", JSON_LIMIT)
        hashes["schedule"] = _digest(raw)
        _require(data["schedule_sha256"] == hashes["schedule"], "provenance schedule SHA-256 mismatch")
    for key, expected in (("contract", CONTRACT_VERSION), ("model_id", MODEL_ID),
                          ("dataset", manifest["dataset"]), ("solver_seconds", manifest["solver_seconds"])):
        _require(data.get(key, expected) == expected, f"provenance {key} mismatch")
    _require(data.get("budget", {}).get("wall_seconds", manifest["wall_seconds"]) == manifest["wall_seconds"],
             "provenance outer budget mismatch")
    declared = manifest.get("code_commit")
    observed = data.get("code_commit")
    _require(declared is None or observed is None or declared.lower() == observed.lower(),
             "provenance code commit mismatch")
    return {
        "status": "manifest_linked" if "manifest_sha256" in data else "unbound",
        "code_commit": observed, "observed_git_head": data.get("observed_git_head"),
        "r07_source_dirty": data.get("r07_source_dirty"), "verifier_version": data.get("verifier_version"),
    }


def _index_rows(rows, cases, seeds, arms):
    expected = set(product(cases, seeds, arms))
    actual, identities = {}, set()
    for row in rows:
        case_id, seed, arm_id = key = (row["case_id"], row["seed"], row["arm_id"])
        _require(_integer(seed) and key in expected, f"unexpected final run {key!r}")
        _require(key not in actual, f"duplicate final run {key!r}")
        run_id = row.get("run_id", row.get("run"))
        _require(_pin(run_id) if "run_id" in row else _integer(run_id) and run_id > 0,
                 f"{key!r}: invalid run identity")
        _require(run_id not in identities, f"{key!r}: repeated run identity {run_id!r}")
        identities.add(run_id)
        case = cases[case_id]
        mode = arms[arm_id]
        expected_target = case.target_k if mode == "fixed" else None
        _require((row.get("family"), row.get("split"), row.get("mode"), row.get("target_k"))
                 == (case.family, case.split, mode, expected_target), f"{key!r}: run metadata mismatch")
        _require(row.get("problem_digest") == case.problem.problem_digest
                 and row.get("input_sha256") == case.problem.source_sha256, f"{key!r}: run input identity mismatch")
        _require(_string(row.get("status")), f"{key!r}: missing run status")
        actual[key] = row
    missing = expected - actual.keys()
    _require(not missing, f"missing {len(missing)} final runs: {sorted(missing)[:10]!r}")
    return actual


def _run_directory(root, row):
    # v0.6 reruns can reside in retry directories. The final row selects the attempt.
    supplied = row.get("input_path")
    if supplied is None:
        run, attempt = row.get("run"), row.get("attempt")
        _require(row["status"] != "valid" and _integer(run) and run > 0 and _integer(attempt) and attempt > 0,
                 "run without a staged input path lacks retry identity or claims validity")
        directory = Path("runs", f"{run:06d}") if attempt == 1 else Path("retries", f"{run:06d}-{attempt}")
        supplied = directory / "input.json"
    path = (root / supplied).resolve()
    _require(path.parent != root and path.is_relative_to(root), "run input_path leaves phase directory")
    return path


def _read_verified(run_input, row, problem, wall, verifier_version):
    """Bind the preserved independent token to the exact candidate and score."""
    n = row.get("n")
    time = seconds(row.get("wall_seconds"))
    _require(row.get("verdict") == "VALID" and _integer(n) and _integer(row.get("verified_n"))
             and row["verified_n"] == n, "independent valid verdict/kit count missing")
    _require(time is not None and time <= wall and row.get("deadline_met") is True
             and row.get("cleanup_confirmed") is True and row.get("runner_status") == "exited"
             and type(row.get("returncode")) is int and row["returncode"] == 0
             and row.get("errors") == [], "final run did not finish cleanly within budget")
    raw = read_bounded_file(run_input, MAX_INPUT_BYTES)
    _require(_digest(raw) == row.get("input_sha256_after") == problem.source_sha256,
             "staged input SHA-256 mismatch")
    evidence = row.get("external_recheck_evidence")
    _require(row.get("external_recheck_cleanup_confirmed") is True
             and type(evidence) is dict and set(evidence) == set(VERIFY_FILES), "incomplete recheck evidence")
    files = {}
    for name, limit in VERIFY_FILES.items():
        path = (run_input.parent / "verify-0001" / name).resolve()
        _require(path.is_relative_to(run_input.parent), "recheck path leaves run directory")
        raw = read_bounded_file(path, limit)
        _require(_digest(raw) == evidence[name], f"recheck {name} SHA-256 mismatch")
        files[name] = raw
    candidate_hash = _digest(files["candidate.json"])
    _require(row.get("output_sha256") == candidate_hash and type(row.get("output_bytes")) is int
             and row["output_bytes"] == len(files["candidate.json"]), "candidate byte identity mismatch")
    token = object_document(files["token.json"])
    inv = object_document(files["invocation.json"])
    _require(token.get("verdict") == "VALID" and _integer(token.get("n")) and token["n"] == n
             and token.get("problem_digest") == problem.problem_digest and token.get("model_id") == MODEL_ID
             and token.get("verifier_version") == verifier_version
             and token.get("byte_sha256") == candidate_hash, "token does not bind the credited outcome")
    _require(inv.get("status") == "exited" and type(inv.get("returncode")) is int and inv["returncode"] == 0
             and inv.get("errors") == [] and inv.get("deadline_met") is True
             and inv.get("cleanup_confirmed") is True, "reference verifier did not finish cleanly")
    interval = waste_area_interval(problem, n)
    _require(tuple(map(_fraction, token["wa_interval"])) == interval
             and tuple(map(_fraction, (row["wa_lower_mm2"], row["wa_upper_mm2"]))) == interval,
             "WA disagrees with exact problem area and the verified kit count")
    return n, interval, evidence


def _reference_bounds(cases, bounds_raw):
    per_digest = {}
    for case in cases.values():
        problem = case.problem
        if problem.problem_digest not in per_digest:
            bound = certified_bounds(problem)
            methods = {}
            for certificate in bound.certificates:
                method = certificate.method
                methods[method] = min(methods.get(method, certificate.upper), certificate.upper)
            per_digest[problem.problem_digest] = {
                "upper": bound.upper, "baseline_upper": bound.upper, "scope": bound.policy_id,
                "certificate_version": bound.certificate_version,
                "baseline_certificate_version": bound.certificate_version,
                "baseline_tight_methods": sorted(method for method, upper in methods.items() if upper == bound.upper),
                "bounds_by_method": methods, "source": "v05_recomputed",
            }
    if bounds_raw is None:
        return per_digest
    seen = set()
    for row in records(bounds_raw):
        case_id = row["id"]
        _require(case_id not in seen, f"duplicate bounds case {case_id!r}")
        seen.add(case_id)
        # A bounds census may cover a larger population than this phase.
        if case_id not in cases:
            continue
        problem = cases[case_id].problem
        baseline = per_digest[problem.problem_digest]
        _require(row["source_sha256"] == problem.source_sha256 and row["problem_digest"] == problem.problem_digest
                 and row["model_id"] == MODEL_ID and type(row.get("baseline_upper")) is int
                 and row["baseline_upper"] == baseline["baseline_upper"]
                 and _integer(row.get("upper")) and row["upper"] <= row["baseline_upper"]
                 and _string(row.get("certificate_version")), f"{case_id}: incompatible bounds ledger entry")
        _require(type(row.get("bounds_by_method")) is dict and row["bounds_by_method"]
                 and all(_integer(n) for n in row["bounds_by_method"].values())
                 and row["upper"] == min(row["bounds_by_method"].values()),
                 f"{case_id}: invalid bound method entries")
        next_bound = dict(
            baseline, upper=row["upper"], certificate_version=row["certificate_version"],
            bounds_by_method=row["bounds_by_method"], source="v06_reported_census",
        )
        if baseline["source"] == "v06_reported_census":
            _require(next_bound == baseline, f"{case_id}: conflicting certified bound for one problem")
        per_digest[problem.problem_digest] = next_bound
    return per_digest


def _bks(index, location, bounds):
    if index is None:
        return {}
    result = {}
    for digest, item in index["problems"].items():
        if digest not in bounds:
            continue
        tiers = {}
        for tier, entry in item["entries"].items():
            _require(tier in TIERS, f"unsupported BKS tier {tier!r}")
            path = (location / entry["capsule"]).resolve()
            _require(path.is_relative_to(location), "BKS capsule path leaves the index directory")
            # verify_entry hashes the full archive contents and independently replays the candidate.
            # Stream the ZIP bytes without requiring the whole archive in memory.
            with path.open("rb") as stream:
                capsule_hash = _file_sha256(stream)
            _require(capsule_hash == entry["capsule_sha256"], "BKS capsule SHA-256 mismatch")
            proof = verify_entry(path)
            n = proof["n"]
            _require(proof["problem_digest"] == digest and proof["tier"] == tier and n == entry["n"]
                     and proof["files_sha256"]["candidate.json"] == entry["solution_sha256"]
                     and proof["source"]["wall_budget_seconds"] == entry["wall_budget_s"]
                     and proof["recheck"]["model_id"] == MODEL_ID and n <= bounds[digest]["upper"],
                     f"BKS capsule does not match index or bound for {digest}/{tier}")
            tiers[tier] = {"n": n, "seconds": entry["wall_budget_s"], "capsule_sha256": capsule_hash,
                           "solution_sha256": entry["solution_sha256"], "capsule_path": str(path),
                           "source": "v05_historical_capsule"}
        if tiers:
            result[digest] = tiers
    return result


def _file_sha256(stream):
    digest = sha256()
    for block in iter(lambda: stream.read(1 << 20), b""):
        digest.update(block)
    return digest.hexdigest()


def _gain_trajectory(row, profile, n, elapsed):
    chain = row.get("trace_gain_chain", "unavailable")
    if chain != "consistent" or profile["trace_status"] != "checked":
        return "unavailable", []
    gains = row.get("gain_trajectory_reported")
    if type(gains) is not list:
        return "inconsistent", []
    previous_n, previous_time = 0, 0
    outer = []
    for event in gains:
        if type(event) is not dict:
            return "inconsistent", []
        time = seconds(event.get("outer_elapsed_seconds"))
        before, after = event.get("n_before"), event.get("n_after")
        if not _integer(before) or before != previous_n or not _integer(after) or after <= before:
            return "inconsistent", []
        if time is not None:
            if not previous_time <= time <= elapsed:
                return "inconsistent", []
            previous_time = time
        outer.append({"seconds": time, "n": after})
        previous_n = after
    if previous_n != n:
        return "inconsistent", []
    if any(event["seconds"] is None for event in outer):
        return "no_outer_clock", []
    return "reconciled_reported", outer


def _credit(root, row, case, bound, wall, verifier_version, checkpoints):
    path = _run_directory(root, row)
    profile = observe(path.parent, row)
    status = row["status"]
    n, interval = 0, waste_area_interval(case.problem, 0)
    evidence = None
    error = None
    if status == "valid":
        try:
            n, interval, evidence = _read_verified(path, row, case.problem, wall, verifier_version)
        except EVIDENCE_ERRORS as exc:
            status, error = "evidence_error", str(exc)
            n, interval, evidence = 0, waste_area_interval(case.problem, 0), None
        else:
            _require(n <= bound["upper"],
                     f"{row['case_id']}: verified kit count contradicts the local-model upper bound")
    elapsed = seconds(row.get("wall_seconds"))
    time_status, gains = _gain_trajectory(row, profile, n, elapsed) if status == "valid" else ("phase_failure", [])
    # Failed runs have a final score, but no observed intermediate score.
    timed = {}
    for point in checkpoints:
        if point == wall:
            timed[str(point)] = n
        elif time_status == "reconciled_reported":
            timed[str(point)] = max((event["n"] for event in gains if event["seconds"] <= point), default=0)
        else:
            timed[str(point)] = None
    return {
        "case_id": row["case_id"], "arm_id": row["arm_id"], "seed": row["seed"],
        "run_id": row.get("run_id", row.get("run")), "run_dir": path.parent.relative_to(root).as_posix(),
        "input_path": row.get("input_path"),
        "execution": {key: row[key] for key in (
            "run", "attempt_index", "attempt", "block_index", "block", "cpu_slot", "efficiency_class",
            "workers_requested", "concurrent_invocations_at_admission", "completion", "completion_status", "completed_utc",
        ) if key in row},
        "status": "valid_empty" if status == "valid" and n == 0 else status,
        "score_treatment": "verified" if evidence is not None else "full_sheet_penalty",
        "reported_status": row["status"], "reported_n": row.get("n"), "reported_verdict": row.get("verdict"),
        "diagnostic": error or row.get("diagnostic"), "verified": evidence is not None,
        "deadline_met": row.get("deadline_met"), "cleanup_confirmed": row.get("cleanup_confirmed"),
        "recheck_cleanup_confirmed": row.get("external_recheck_cleanup_confirmed"),
        "runner_status": row.get("runner_status"), "returncode": row.get("returncode"),
        "engine_outcome_reported": row.get("engine_outcome_reported"),
        "fallback_status": profile["fallback_status"],
        "n": n, "wa_interval_mm2": [str(value) for value in interval], "bound_gap": bound["upper"] - n,
        "output_sha256": row.get("output_sha256"), "recheck_evidence_sha256": evidence,
        "resources": {field: seconds(row.get(field)) for field in RESOURCE_FIELDS},
        "deadline_slack_s": wall - elapsed if elapsed is not None else None,
        "gain_time_status": time_status, "gain_trajectory_reported": gains, "n_by_checkpoint": timed,
        "profile": profile,
    }


def _score_totals(rows):
    sums = [sum((Fraction(row["wa_interval_mm2"][i]) for row in rows), Fraction()) for i in range(2)]
    return {"runs": len(rows), "kits": sum(row["n"] for row in rows),
            "wa_interval_mm2": [str(value) for value in sums],
            "wa_upper_m2": float(sums[1] / 1_000_000)}


def _arm_summary(rows, checkpoints, bks_by_case):
    verified = [row for row in rows if row["verified"]]
    loss = [row for row in rows if not row["verified"]]
    known_gaps = [
        (bks_by_case[row["case_id"]]["120s"]["n"], row["n"])
        for row in rows if "120s" in bks_by_case.get(row["case_id"], {})
    ]
    return {
        "all_runs": _score_totals(rows), "verified_only": _score_totals(verified),
        "failed_runs": len(loss), "failure_penalty": _score_totals(loss),
        "status": Counter(row["status"] for row in rows),
        "fallback_status": Counter(row["fallback_status"] for row in rows),
        "runner_status": Counter(row["runner_status"] or "unavailable" for row in rows),
        "deadline_missed": sum(row["deadline_met"] is False for row in rows),
        "cleanup_unconfirmed": sum(row["cleanup_confirmed"] is not True for row in rows),
        "engine_outcomes_reported": Counter(row["engine_outcome_reported"] or "unavailable" for row in rows),
        "bound_gap_sum_all_runs": sum(row["bound_gap"] for row in rows),
        "verified_at_local_bound": sum(row["bound_gap"] == 0 for row in verified),
        "bks_120s": {"runs_with_reference": len(known_gaps),
                     "kit_shortfall_sum": sum(max(reference - n, 0) for reference, n in known_gaps),
                     "runs_above_bks": sum(n > reference for reference, n in known_gaps)},
        "resources": {field: distribution([row["resources"][field] for row in rows
                                           if row["resources"][field] is not None]) for field in RESOURCE_FIELDS},
        "deadline_slack_s": distribution([row["deadline_slack_s"] for row in rows if row["deadline_slack_s"] is not None]),
        "first_gain_outer_s_reported": distribution([row["gain_trajectory_reported"][0]["seconds"] for row in verified
                                                      if row["gain_trajectory_reported"]]),
        "last_gain_outer_s_reported": distribution([row["gain_trajectory_reported"][-1]["seconds"] for row in verified
                                                     if row["gain_trajectory_reported"]]),
        "quality_over_time": {
            str(point): {"observations": len(values), "kits": sum(values) if values else None}
            for point in checkpoints
            for values in [[row["n_by_checkpoint"][str(point)] for row in rows
                            if row["n_by_checkpoint"][str(point)] is not None]]
        },
        "profiling": summarize([row["profile"] for row in rows]),
    }


def _case_summary(case_id, case, bound, tiers, rows):
    verified = [row for row in rows if row["verified"]]
    best = max((row["n"] for row in verified), default=None)
    flags = []
    if not rows:
        flags.append("not_scheduled")
    elif not verified:
        flags.append("no_verified_result")
    if any(not row["verified"] for row in rows):
        flags.append("inspect_failed_runs")
    if any(row["profile"]["fallback_signals"] for row in rows):
        flags.append("inspect_reported_fallbacks")
    if best is not None and best < bound["upper"]:
        flags.append("open_local_bound_gap")
    if best is not None and "120s" in tiers and best < tiers["120s"]["n"]:
        flags.append("below_bks_120s")
    if best is not None and best == bound["upper"]:
        flags.append("verified_at_local_bound")
    return {
        "case_id": case_id, "family": case.family, "split": case.split,
        "metadata": case.metadata, "input_sha256": case.problem.source_sha256,
        "problem_digest": case.problem.problem_digest, "bound": bound, "bks": tiers,
        "runs": len(rows), "verified_runs": len(verified), "best_verified_n": best,
        "best_arms": sorted({row["arm_id"] for row in verified if row["n"] == best}),
        "best_verified_runs": [
            {"run_id": row["run_id"], "arm_id": row["arm_id"], "seed": row["seed"],
             "output_sha256": row["output_sha256"], "wa_interval_mm2": row["wa_interval_mm2"]}
            for row in verified if row["n"] == best
        ],
        "gap_from_best_verified_to_bound": bound["upper"] - best if best is not None else None,
        "landscape_flags": flags,
    }


def _pairs(index, cases, seeds, arms, baseline):
    result = {}
    for arm in arms:
        if arm == baseline:
            continue
        all_counts, valid_counts = Counter(), Counter()
        delta = [Fraction(), Fraction()]
        valid_delta = [Fraction(), Fraction()]
        for case_id, seed in product(cases, seeds):
            trial, control = index[(case_id, seed, arm)], index[(case_id, seed, baseline)]
            kits = trial["n"] - control["n"]
            outcome = "win" if kits > 0 else "loss" if kits < 0 else "tie"
            all_counts[outcome] += 1
            lo, hi = sorted(-kits * area for area in cases[case_id].problem.a_kit_interval)
            delta[0] += lo
            delta[1] += hi
            if trial["verified"] and control["verified"]:
                valid_counts[outcome] += 1
                valid_delta[0] += lo
                valid_delta[1] += hi
        result[arm] = {
            "all_pairs": [all_counts[label] for label in ("win", "tie", "loss")],
            "both_verified_pairs": [valid_counts[label] for label in ("win", "tie", "loss")],
            "wa_delta_from_baseline_mm2": list(map(str, delta)),
            "both_verified_wa_delta_from_baseline_mm2": list(map(str, valid_delta)) if valid_counts else None,
        }
    return result


def _local_optimality(problem, bound, n):
    if n != bound["upper"]:
        return {"status": "open_gap"}
    if n == bound["baseline_upper"]:
        return {
            "status": "proven_optimal", "scope": MODEL_ID, "upper": n,
            "certificate_version": bound["baseline_certificate_version"],
            "tight_methods": bound["baseline_tight_methods"], "evidence": "v05_recomputed",
        }
    try:
        from .v06_bounds import certified_bounds as tightened_bounds
    except ModuleNotFoundError as exc:
        if exc.name != f"{__package__}.v06_bounds":
            raise
        return {"status": "reported_bound_match_pending_replay", "scope": MODEL_ID, "upper": n}
    proof = tightened_bounds(problem)
    _require((proof.problem_digest, proof.policy_id, proof.certificate_version, proof.upper)
             == (problem.problem_digest, MODEL_ID, bound["certificate_version"], n),
             f"{problem.problem_digest}: S14 bound disagrees with replay")
    return {
        "status": "proven_optimal", "scope": MODEL_ID, "upper": n,
        "certificate_version": proof.certificate_version,
        "tight_methods": sorted({cert.method for cert in proof.certificates if cert.upper == n}),
        "evidence": "v06_recomputed",
    }


def _full120_bks(landscape, population, rows_by_case, source_roots, design):
    """Nominate one content-addressed reference per official input, with explicit dispositions."""
    references, scores, penalties = {}, [], []
    counts, proofs = Counter(), Counter()
    for case in landscape:
        case_id = case["case_id"]
        problem = population[case_id].problem
        valid = [row for row in rows_by_case[case_id] if row["verified"]]
        if not valid:
            score = {"n": 0, "wa_interval_mm2": list(map(str, waste_area_interval(problem, 0)))}
            case["new_bks_120s"] = {
                "status": "no_credible_output", "verified_n": None, "reference_sha256": None,
                "score_treatment": "full_sheet_penalty", **score, "local_optimality": {"status": "no_incumbent"},
            }
            penalties.append(score)
        else:
            best = min(valid, key=lambda row: (-row["n"], row["arm_id"], row["seed"], str(row["run_id"])))
            phase = best["source_phase"]
            source = design["sources"][phase]["sha256"]
            attempt = source_roots[best["arm_id"]] / best["run_dir"]
            recheck = attempt / "verify-0001"
            evidence = best["recheck_evidence_sha256"]
            score = {"n": best["n"], "wa_interval_mm2": best["wa_interval_mm2"]}
            reference = {
                "case_id": case_id, "problem_digest": problem.problem_digest, "input_sha256": problem.source_sha256,
                "phase": phase, "manifest_sha256": source["manifest.json"], "ledger_sha256": source["runs.jsonl"],
                "run_id": best["run_id"], "attempt": best["execution"].get("attempt", best["execution"].get("attempt_index")),
                "arm_id": best["arm_id"], "seed": best["seed"], "wall_budget_seconds": 120,
                "input_path": best["input_path"], "result_path": str(attempt / "result.json"),
                "output_sha256": best["output_sha256"],
                "candidate_path": str(recheck / "candidate.json"), "candidate_sha256": evidence["candidate.json"],
                "token_path": str(recheck / "token.json"), "token_sha256": evidence["token.json"],
                "recheck_evidence_sha256": evidence, **score,
            }
            identity = _digest(_encode(reference))
            references[identity] = reference
            case["new_bks_120s"] = {
                "status": "verified_positive" if best["n"] else "verified_empty",
                "verified_n": best["n"], "reference_sha256": identity, "score_treatment": "verified", **score,
                "local_optimality": _local_optimality(problem, case["bound"], best["n"]),
            }
        entry = case["new_bks_120s"]
        scores.append(score)
        counts[entry["status"]] += 1
        proofs[entry["local_optimality"]["status"]] += 1
    totals = _score_totals(scores)
    penalty_totals = _score_totals(penalties)
    for totals_by_kind in (totals, penalty_totals):
        totals_by_kind["inputs"] = totals_by_kind.pop("runs")
    return {
        "scope": "Best archived independent R0.7 reference verdict on each official input across the declared "
                 "full120 phases and frozen seed. Historical BKS tiers are supplemental.",
        "wall_budget_seconds": 120, "model_id": MODEL_ID, "official_checker_status": "UNVERIFIED",
        "ranking": "Most independently verified kits, then arm ID, seed and run ID as deterministic reference tie-breaks.",
        "penalty_policy": "An input without an independently verified final output contributes zero kits and full sheet WA "
                          "once to the population total. A verified empty layout is a credited BKS result.",
        "status_counts": counts, "local_optimality_counts": proofs,
        "population_score": totals, "failure_penalty": penalty_totals, "references_by_sha256": references,
        "historical_tier_counts": Counter(tier for case in landscape for tier in case["bks"]),
    }


def build_registry(manifest_path: Path, ledger_path: Path, *, inventory_path: Path | None = None,
                   bks_index_path: Path | None = None, bounds_path: Path | None = None,
                   baseline: str | None = None, require_full_inventory: bool = False,
                   ledger_sha256: str | None = None, cross_phase_design: dict | None = None,
                   source_roots: dict[str, Path] | None = None):
    """Aggregate an immutable ledger snapshot. A missing final row rejects coverage."""
    manifest_raw = read_bounded_file(manifest_path, JSON_LIMIT)
    ledger_raw = read_bounded_file(ledger_path, LEDGER_LIMIT)
    hashes = {"manifest": _digest(manifest_raw), "ledger": _digest(ledger_raw)}
    if ledger_sha256 is not None:
        _require(hashes["ledger"] == ledger_sha256, "pinned ledger SHA-256 mismatch")
    manifest = object_document(manifest_raw)
    root = ledger_path.resolve().parent
    archived = root / "manifest.json"
    if archived.is_file():
        _require(_digest(read_bounded_file(archived, JSON_LIMIT)) == hashes["manifest"],
                 "archived manifest SHA-256 mismatch")
    provenance = _check_provenance(root, manifest, hashes)
    if inventory_path is None:
        _require(not require_full_inventory, "--require-full-inventory needs --inventory")
        cases = _inventory(manifest["cases"], manifest_path.resolve().parent)
        population = cases
    else:
        raw = read_bounded_file(inventory_path, JSON_LIMIT)
        hashes["inventory"] = _digest(raw)
        population = _inventory(decode(raw), inventory_path.resolve().parent)
        cases = _inventory(manifest["cases"], manifest_path.resolve().parent, population)
        for case_id, case in cases.items():
            full = population.get(case_id)
            _require(full is not None and (full.problem, full.split, full.family) == (case.problem, case.split, case.family),
                     f"{case_id}: phase case differs from inventory")
            population[case_id] = Case(case.problem, case.split, case.family,
                                       {**full.metadata, **case.metadata}, case.target_k)
        if require_full_inventory:
            _require(len(cases) == len(population), "phase does not schedule the entire inventory")
    wall, seeds, arms = _validate_manifest(manifest, cases)
    raw = None
    if bounds_path is not None:
        raw = read_bounded_file(bounds_path, LEDGER_LIMIT)
        hashes["bounds"] = _digest(raw)
    bounds = _reference_bounds(population, raw)
    evidence_tiers = {}
    if bks_index_path is not None:
        raw = read_bounded_file(bks_index_path, JSON_LIMIT)
        hashes["bks_index"] = _digest(raw)
        evidence_tiers = _bks(object_document(raw), bks_index_path.resolve().parent, bounds)
    _require(baseline is None or baseline in arms, "unknown baseline arm")
    indexed = _index_rows(records(ledger_raw), cases, seeds, arms)
    if source_roots is not None:
        _require(cross_phase_design is not None and set(source_roots) == set(arms),
                 "a merged registry needs a declared source phase for every arm")
    checkpoints = sorted({wall, *(point for point in CHECKPOINTS if point < wall)})
    version = provenance.get("verifier_version") or VERIFIER_VERSION
    final = {}
    rows_by_case, rows_by_arm = defaultdict(list), defaultdict(list)
    run_dirs = set()
    for key, row in sorted(indexed.items()):
        case_id, _, arm = key
        case = cases[case_id]
        source_root = source_roots[arm].resolve() if source_roots is not None else root
        result = _credit(source_root, row, case, bounds[case.problem.problem_digest], wall, version, checkpoints)
        resolved_run = source_root / result["run_dir"]
        _require(resolved_run not in run_dirs, f"{key!r}: run directory shared with another invocation")
        run_dirs.add(resolved_run)
        if source_roots is not None:
            result["source_phase"] = cross_phase_design["arm_source_phase"][arm]
        final[key] = result
        rows_by_case[case_id].append(result)
        rows_by_arm[arm].append(result)
    bks_by_case = {case_id: evidence_tiers.get(case.problem.problem_digest, {}) for case_id, case in population.items()}
    landscape = [
        _case_summary(case_id, case, bounds[case.problem.problem_digest], bks_by_case[case_id], rows_by_case[case_id])
        for case_id, case in sorted(population.items())
    ]
    groups = defaultdict(list)
    for entry in landscape:
        stratum = entry["metadata"].get("geometry_stratum") or entry["metadata"].get("stratum")
        for dimension, value in (("family", entry["family"]), ("stratum", stratum or "unclassified")):
            groups[(entry["split"], dimension, value)].append(entry)
    result = {
        "format": "agn.v06.registry.v1", "private_workspace_data": True, "dataset": manifest["dataset"],
        "contract": CONTRACT_VERSION, "model_id": MODEL_ID, "official_checker_status": "UNVERIFIED",
        "phase_provenance": provenance, "wall_budget_seconds": wall,
        "score_policy": "Clean final output bound to the archived independent reference token. Failed final runs "
                        "receive zero kits and full sheet WA. Unscheduled cases have no score. Lower WA is better.",
        "trace_policy": "Intermediate gain timings are solver reports reconciled to final score; "
                        "only the phase final is backed by the independent output token.",
        "profiling_policy": "Missing samples are omitted from distributions and accompanied by coverage counts. "
                            "Nested phase totals overlap. Fallback counts represent observed signals.",
        "digests_sha256": hashes, "baseline_arm": baseline,
        "coverage": {
            "inventory_cases": len(population), "planned_cases": len(cases),
            "unscheduled_cases": len(population) - len(cases), "planned_runs": len(indexed), "final_runs": len(final),
            "seeds": seeds, "arm_ids": list(arms),
            "bks_problem_count": len(evidence_tiers),
            "cases_with_v06_bounds": sum(entry["bound"]["source"] == "v06_reported_census" for entry in landscape),
        },
        "by_arm": {arm: _arm_summary(rows, checkpoints, bks_by_case) for arm, rows in rows_by_arm.items()},
        "matched_baseline": _pairs(final, cases, seeds, arms, baseline) if baseline is not None else None,
        "landscape_groups": [
            {"split": split, "dimension": dimension, "value": value, "inventory_cases": len(entries),
             "scheduled_cases": sum(entry["runs"] > 0 for entry in entries),
             "flags": Counter(flag for entry in entries for flag in entry["landscape_flags"]),
             "by_arm": {arm: _score_totals([row for row in rows if row["case_id"] in case_ids])
                        for arm, rows in rows_by_arm.items()},
             }
            for (split, dimension, value), entries in sorted(groups.items())
            for case_ids in [{entry["case_id"] for entry in entries}]
        ],
        "cases": landscape, "runs": list(final.values()),
    }
    if cross_phase_design is not None:
        result["design"] = cross_phase_design
    if source_roots is not None and cross_phase_design.get("tag") == "official-full120-cross-phase":
        _require(wall == 120 and len(cases) == len(population), "new full120 BKS requires the complete 120-second cohort")
        result["new_bks_120s"] = _full120_bks(landscape, population, rows_by_case, source_roots, cross_phase_design)
    result["registry_payload_sha256"] = _digest(_encode(result))
    return result


def _encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True, help="Final runs.jsonl for this phase")
    parser.add_argument("--output", type=Path, required=True, help="Private output JSON file")
    parser.add_argument("--inventory", type=Path, help="Full case register, such as v0.5 official-all-ranked.json")
    parser.add_argument("--require-full-inventory", action="store_true", help="Require the phase to schedule every inventory case")
    parser.add_argument("--bounds-ledger", type=Path, help="S14 per-input bounds census JSONL")
    parser.add_argument("--bks-index", type=Path, help="Private v0.5 BKS index with accessible capsules")
    parser.add_argument("--baseline")
    parser.add_argument("--ledger-sha256")
    args = parser.parse_args(argv)
    try:
        result = build_registry(
            args.manifest, args.ledger, inventory_path=args.inventory, bks_index_path=args.bks_index,
            bounds_path=args.bounds_ledger, baseline=args.baseline, require_full_inventory=args.require_full_inventory,
            ledger_sha256=args.ledger_sha256,
        )
        # Use an atomic create so an offline report cannot overwrite its own inputs.
        args.output.parent.mkdir(parents=True, exist_ok=True)
        pending = None
        try:
            with NamedTemporaryFile(dir=args.output.parent, suffix=".tmp", delete=False) as stream:
                pending = Path(stream.name)
                stream.write(_encode(result))
            os.link(pending, args.output)
        finally:
            if pending is not None:
                pending.unlink()
    except CLI_ERRORS as exc:
        print(f"Registry rejected: {exc}", file=sys.stderr)
        return 2
    print(f"Registered {result['coverage']['final_runs']} final runs in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
