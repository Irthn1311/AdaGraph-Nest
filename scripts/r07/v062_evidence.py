"""Audit completed A1/B1/B2 R0 evidence and write private BKS plus safe grouped results."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import re

from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.problem import CONTRACT_VERSION, MAX_INPUT_BYTES, parse
from adagraph_nest.r07.verifier import MODEL_ID, VERIFIER_VERSION
from adagraph_nest.r07.v06_parallel import _write
from adagraph_nest.r07.v06_registry import _check_provenance, _read_verified, _run_directory
from adagraph_nest.r07.v06_registry_profile import decode, distribution, object_document, records

import v061_headroom
from v06_registry_merge import PHASE_FILES, Phase, _by_id, _checkpoint, _hash_file, _p_class, _planned, _validate_ledgers
from v062_campaign import (
    A1, ANCHORS, CHECKOUT, DATASET, check_sums, choose_cases, exposures, indexed_a1, load_locked,
    official_cases, official_inventory, require,
)
from v061_measure import read, sha

PENALTY = Fraction(9_000_000)
PUBLIC_STATUS = {"valid", "timeout", "cleanup_error", "runner_error", "process_error", "invalid",
                 "recheck_error", "invalid_output", "oversize", "missing_output", "oversized_output", "input_changed",
                 "nonzero_exit", "infrastructure_error"}
PUBLIC_ARMS = {*ANCHORS, "dual-adapter", "dual-parent", "reserve-shape", "angle-adaptive",
               "a1-cardinal-direct", "reserve-static", "reserve-a1", "reuse-only", "study-cardinal",
               "target-linear", "target-near-bound", "target-jump-backfill", "a2-selected", "a2-cache-only",
               "a2-combined", "a2-selected-only", "warm-cold", "warm-full", "warm-selective", "warm-destroy",
               "warm-restart", "warm-persistent"}
STRATA = {f"area-q{quartile}-complexity-{complexity}" for quartile in range(1, 6) for complexity in ("low", "high")}


def audit_context(workspace):
    stage = workspace / A1
    checksum = stage / "SHA256SUMS.txt"
    public = check_sums(stage, checksum)
    # Git can materialize different line endings. Compare the workspace checksum register
    # to the checked-in register as text after hashing the original publication bytes.
    tracked = CHECKOUT / A1 / checksum.name
    require(checksum.read_text(encoding="utf-8") == tracked.read_text(encoding="utf-8"),
            "workspace A1 checksum register differs from the checked-in register")
    private = stage / "private"
    native = check_sums(private, private / "A1.1-SHA256SUMS")
    cases = load_locked(workspace)
    history = list(indexed_a1(stage))
    return stage, cases, history, {"public_files": len(public), "native_probe_files": len(native)}


def read_phase(root, *, efficiency_datasets=()):
    root = root.resolve(strict=True)
    raw = {name: read_bounded_file(root / name, limit) for name, limit in PHASE_FILES.items()}
    hashes = {name: v061_headroom._digest(content) for name, content in raw.items()}
    manifest, provenance, summary = (object_document(raw[name]) for name in
                                    ("manifest.json", "provenance.json", "summary.json"))
    require(object_document(raw["progress.json"]) == summary, f"{root.name}: stale progress receipt")
    # _check_provenance verifies the exact manifest/schedule linkage to the retained header.
    _check_provenance(root, manifest, {"manifest": hashes["manifest.json"]})
    commit = manifest["code_commit"]
    require(manifest["version"] == provenance["version"] == 1 and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit)
            and provenance["manifest_sha256"] == hashes["manifest.json"]
            and provenance["schedule_sha256"] == hashes["schedule.json"]
            and provenance["code_commit"] == provenance["observed_git_head"] == commit
            and provenance["r07_source_dirty"] is False and provenance["dataset"] == manifest["dataset"]
            and provenance["contract"] == CONTRACT_VERSION and provenance["model_id"] == MODEL_ID
            and provenance["verifier_version"] == VERIFIER_VERSION
            and provenance["solver_seconds"] == manifest["solver_seconds"], f"{root.name}: unbound provenance")
    budget = provenance["budget"]
    for field in ("wall_seconds", "cleanup_reserve_seconds", "sample_working_set",
                  "job_memory_limit_bytes", "job_affinity_mask"):
        require(manifest.get(field) == budget.get(field), f"{root.name}: budget differs on {field}")
    require(provenance["external_recheck_budget"] == {
        "seconds": manifest["recheck_seconds"], "memory_bytes": manifest["recheck_memory_limit_bytes"]},
        f"{root.name}: recheck budget differs")
    cases = _by_id(manifest["cases"], root.name, "case")
    require(all(case["split"] == "development" for case in cases.values()), f"{root.name}: non-development split")
    seeds = manifest["seeds"]
    require(seeds and len(set(seeds)) == len(seeds) and all(type(value) is int and value >= 0 for value in seeds),
            f"{root.name}: malformed seeds")
    arms = _by_id(manifest["arms"], root.name, "arm")
    observed = _by_id(provenance["arms"], root.name, "observed arm")
    require(observed.keys() == arms.keys(), f"{root.name}: arm coverage differs from provenance")
    for key, arm in arms.items():
        artifacts = arm.get("artifacts", {})
        if isinstance(artifacts, list):
            files = [(root / item).resolve(strict=True) for item in artifacts]
            artifacts = {str(file): _hash_file(file) for file in files}
        require(all(arm.get(field, default) == observed[key].get(field, default)
                    for field, default in (("argv", None), ("cwd", None), ("mode", "fixed")))
                and artifacts == observed[key].get("artifacts", {}),
                f"{root.name}: arm provenance differs")
    runtime = provenance["runtime_profile"]
    slots = runtime["slots"]
    if runtime["core_class"] == "efficiency":
        require(manifest["dataset"] in ("A2 focused warm", *efficiency_datasets),
                "E-core measurements require an explicitly permitted diagnostic phase")
        require(isinstance(slots, list) and bool(slots) and all(
            isinstance(slot, list) and len(slot) == 2 and type(slot[0]) is int
            and slot[0] > 0 and slot[0].bit_count() == 1 and type(slot[1]) is int and slot[1] == 0
            for slot in slots
        ) and len({mask for mask, _ in slots}) == len(slots), "invalid E-core physical slots")
        efficiency = 0
    else:
        efficiency = _p_class(provenance, root.name)
    plan = _planned(decode(raw["schedule.json"]), cases, seeds, arms, hashes["manifest.json"], slots, root.name)
    require(provenance["planned_runs"] == len(plan), f"{root.name}: stale planned count")
    rows = records(raw["runs.jsonl"])
    attempts = records(raw["attempts.jsonl"])
    require({(row["case_id"], row["seed"], row["arm_id"]) for row in rows} == plan.keys(),
            f"{root.name}: missing matched rows")
    hashes["checkpoint.sqlite3"] = _checkpoint(root, attempts, rows)
    _validate_ledgers(root, summary, plan, rows, attempts, efficiency, slots)
    return Phase(root, raw, hashes, manifest, provenance, rows, arms, cases)


def phase_scores(phase, permitted):
    by_digest = {}
    for case_id, case in phase.cases.items():
        case_bytes = (phase.root / case["input"]).resolve(strict=True)
        source_digest = (case["sha256"] if "sha256" in case
                         else phase.provenance.get("input_sha256_by_case", {}).get(case_id))
        require(source_digest in permitted, f"{phase.root.name}: case digest is outside the permitted development inputs")
        locked = permitted[source_digest]
        require(case_bytes == Path(locked["input"]) and case["family"] == locked["family"],
                f"{phase.root.name}: source case disagrees with the locked cohort")
        problem = parse(read_bounded_file(case_bytes, MAX_INPUT_BYTES))
        require(problem.source_sha256 == source_digest and problem.problem_digest not in by_digest,
                f"{phase.root.name}: stale or duplicate case source")
        by_digest[problem.problem_digest] = (case_id, problem, locked)
    runs = []
    refs = []
    wall = phase.manifest["wall_seconds"]
    for row in phase.rows:
        case_id, problem, locked = by_digest[row["problem_digest"]]
        case = phase.cases[case_id]
        arm = phase.arms[row["arm_id"]]
        mode = arm.get("mode", "fixed")
        target = case.get("target_k") if mode == "fixed" else None
        require(case_id == row["case_id"] and row["input_sha256"] == problem.source_sha256
                and row["mode"] == mode and row["target_k"] == target and row["split"] == "development"
                and row["family"] == locked["family"], f"{phase.root.name}: row/case identity differs")
        status = row["status"]
        path = _run_directory(phase.root, row)
        wa = (PENALTY, PENALTY)
        n = 0
        gain_time = None
        best_time = None
        terminal_no_gain = None
        verified_gains = None
        if status == "valid":
            n, wa, evidence = _read_verified(path, row, problem, wall, VERIFIER_VERSION)
            stdout = Path(row["stdout_path"]).resolve(strict=True)
            require(stdout == path.parent / "stdout.bin" and _hash_file(stdout) == evidence["candidate.json"],
                    f"{phase.root.name}: final stdout differs from independently verified bytes")
            trace_status, gains = v061_headroom.trajectory(path, row, n)
            if trace_status == "reconciled_reported":
                verified_gains = gains
            if trace_status == "reconciled_reported" and gains:
                gain_time = gains[0]["seconds"]
                best_time = gains[-1]["seconds"]
                terminal_no_gain = max(0.0, row["wall_seconds"] - best_time)
            if mode in ("anytime", "external") and target is None:
                refs.append({"alias": locked["id"], "n": n, "wa_interval_mm2": list(map(str, wa)),
                             "budget_seconds": wall, "arm": row["arm_id"], "seed": row["seed"],
                             "attempt": row["attempt"], "run_id": row["run_id"], "run": row["run"],
                             "origin": str(phase.root), "problem_digest": problem.problem_digest,
                             "input_sha256": problem.source_sha256, "code_commit": phase.manifest["code_commit"],
                             "ledger_sha256": phase.hashes["runs.jsonl"], "receipt_sha256": evidence,
                             "candidate_sha256": evidence["candidate.json"], "verifier": VERIFIER_VERSION,
                             "recipe": arm["id"], "candidate_path": str(path.parent / "verify-0001/candidate.json"),
                             "token_path": str(path.parent / "verify-0001/token.json")})
        else:
            require(row.get("verdict") != "VALID" and row["n"] == 0
                    and (Fraction(row["wa_lower_mm2"]), Fraction(row["wa_upper_mm2"])) == wa,
                    f"{phase.root.name}: invalid terminal penalty")
        upper = locked["metadata"].get("judge_model_combined_upper_bound")
        runs.append({"case": locked["id"], "arm": row["arm_id"], "seed": row["seed"],
                     "stratum": locked["metadata"]["stratum"], "role": locked["metadata"]["role"],
                     "status": status, "n": n, "wa": wa, "wall_seconds": row.get("wall_seconds"),
                     "gain_seconds": gain_time, "best_gain_seconds": best_time, "terminal_no_gain": terminal_no_gain,
                     "verified_gains": verified_gains,
                     "gap_certified": upper - n if upper is not None and status == "valid" else None,
                     "utilization_lower": float(1 - wa[1] / PENALTY),
                     "cpu_seconds": row.get("cpu_seconds"), "working_set_bytes": row.get("sampled_peak_tree_working_set_bytes")})
    return runs, refs


def validate_b2(phase, workspace, cases, history):
    manifest = phase.manifest
    metadata = manifest["dataset_metadata"]
    host = metadata["host_capture"]
    stage = workspace / A1
    exposure = exposures(((name, ledger) for name, _, ledger in history), cases)
    cohort = official_cases(choose_cases(cases, exposure))
    require(manifest["dataset"] == DATASET and metadata["phase"] == "B2" and manifest["wall_seconds"] == 120
            and tuple(phase.cases) == tuple(case["id"] for case in cohort)
            and all(phase.cases[case["id"]] == case for case in cohort)
            and set(ANCHORS) < phase.arms.keys()
            and metadata["case_manifest_sha256"] == sha(stage / "private/CASE_MANIFEST.json")
            and metadata["a1_evidence_index_sha256"] == sha(stage / "EXPERIMENT_LEDGER/evidence-index.json"),
            "B2 source manifest does not match the locked cohort and arm roles")
    runtime = phase.provenance["runtime_profile"]
    require(host["core_class"] == runtime["core_class"] == "performance"
            and host["slots"] == runtime["slots"]
            and Path(host["lock_path"]).resolve() == workspace / "experiments/v06-benchmark.lock"
            and all(row.get("workers_requested") == host["workers"] for row in phase.rows),
            "B2 execution does not match the frozen physical mask and worker capture")
    return metadata


def group_scores(runs, names):
    counts = {}
    for arm, name in names.items():
        rows = [row for row in runs if row["arm"] == arm]
        status = Counter(row["status"] if row["status"] in PUBLIC_STATUS else "other_terminal" for row in rows)
        counts[name] = {"runs": len(rows), "statuses": dict(status), "kits": sum(row["n"] for row in rows),
                        "penalties": sum(row["status"] != "valid" for row in rows),
                        "valid_empty": sum(row["status"] == "valid" and row["n"] == 0 for row in rows),
                        "certified_bound_matches": sum(row.get("gap_certified") == 0 for row in rows),
                        "wa_interval_mm2": [str(sum(row["wa"][index] for row in rows)) for index in (0, 1)]}
        for field in ("wall_seconds", "gain_seconds", "best_gain_seconds", "terminal_no_gain", "cpu_seconds",
                      "gap_certified", "gap_to_observed_bks", "utilization_lower", "working_set_bytes"):
            counts[name][field] = distribution([row[field] for row in rows if row.get(field) is not None])
    pairs = []
    by_arm = {arm: {(row["case"], row["seed"]): row for row in runs if row["arm"] == arm} for arm in names}
    for arm, reference in combinations(names, 2):
        left, right = by_arm[arm], by_arm[reference]
        require(left.keys() == right.keys(), "group is not paired")
        # All layouts for a given case have the same occupied area per kit.
        kit_deltas = [left[key]["n"] - right[key]["n"] for key in left]
        lower = sum(left[key]["wa"][0] - right[key]["wa"][0] for key in left)
        upper = sum(left[key]["wa"][1] - right[key]["wa"][1] for key in left)
        pairs.append({"arm": names[arm], "reference": names[reference], "pairs": len(left),
                      "wins": sum(delta > 0 for delta in kit_deltas), "ties": kit_deltas.count(0),
                      "losses": sum(delta < 0 for delta in kit_deltas), "kit_delta": sum(kit_deltas),
                      "wa_lower_endpoint_delta_mm2": str(lower), "wa_upper_endpoint_delta_mm2": str(upper)})
    return {"arms": counts, "paired": pairs}


def gain_curve(scores, names, budget, *, checkpoints=(0, 5, 10, 20, 30, 60, 90, 120)):
    points = [t for t in checkpoints if t < budget] + [budget]
    result = {}
    for arm, name in names.items():
        traces = [row["verified_gains"] for row in scores if row["arm"] == arm and row["verified_gains"] is not None]
        result[name] = {"reconciled_traces": len(traces), "points": [
            {"seconds": t, "reported_kits": sum(
                max((gain["n"] for gain in trace if gain["seconds"] <= t), default=0) for trace in traces
            )} for t in points
        ]}
    return result


def summarize(phase, scores, exposure):
    names = {key: key if key in PUBLIC_ARMS else f"arm-{index:02d}"
             for index, key in enumerate(phase.arms, start=1)}
    buckets = defaultdict(list)
    for row in scores:
        buckets[("stratum", row["stratum"])].append(row)
        buckets[("exposure", exposure[row["case"]])].append(row)
        buckets[("role", row["role"])].append(row)
    groups = {}
    for (by, label), subset in sorted(buckets.items()):
        require(label in STRATA or label in {"new_to_a1", "a1_short_only", "a1_long", "stratified", "diagnostic"},
                "unrecognized public group label")
        groups.setdefault(by, {})[label] = group_scores(subset, names)
    runtime = phase.provenance["runtime_profile"]
    return {"cases": len(phase.cases), "seed_count": len(phase.manifest["seeds"]),
            "outer_seconds": phase.manifest["wall_seconds"], "solver_seconds": phase.manifest["solver_seconds"],
            "core_class": runtime["core_class"], "physical_slots": len(runtime["slots"]), "profile": runtime["profile"],
            "overall": group_scores(scores, names), "groups": groups,
            "reported_gain_curve": gain_curve(scores, names, phase.manifest["wall_seconds"])}, names


def bks_overlay(cases, refs, incumbent=None):
    """Choose observed terminal witnesses within each budget tier; preserve old equal-quality witnesses."""
    tiers = (("short_le_15s", lambda budget: budget <= 15),
             ("terminal_le_120s", lambda budget: budget <= 120),
             ("fresh_120s", lambda budget: budget == 120),
             ("terminal_gt_120s", lambda budget: budget > 120))
    by_case = defaultdict(list)
    for ref in refs:
        by_case[ref["alias"]].append(ref)
    cases_out = {}
    for alias in cases:
        chosen = {}
        for tier, matches in tiers:
            old = (incumbent or {}).get(alias, {}).get(tier)
            candidates = ([old] if old is not None else []) + [ref for ref in by_case[alias] if matches(ref["budget_seconds"])]
            if candidates:
                chosen[tier] = max(candidates, key=lambda entry: entry["n"])
        cases_out[alias] = chosen
    return cases_out


def a1_final_evidence(workspace, history, permitted):
    scores_and_refs = []
    for name, root, _ in history:
        phase = read_phase(root)
        sources = permitted
        if name == "factorial12":
            # Its fixed-target pilot preceded the locked 44-case register. Verify only
            # these ten pinned official inputs and keep them out of the BKS overlay.
            inventory = official_inventory(workspace)
            official = [inventory[key] for key in phase.cases]
            require(len(official) == 10 and all(arm["mode"] == "fixed" for arm in phase.arms.values()),
                    "A1 fixed-target cohort differs")
            sources = {case["sha256"]: dict(case, metadata={**case["metadata"], "role": "factorial"})
                       for case in official}
        scores_and_refs.append(phase_scores(phase, sources))
    return sum((len(scores) for scores, _ in scores_and_refs), 0), [
        ref for _, refs in scores_and_refs for ref in refs]


def reconcile(workspace, *, with_historical):
    stage, cases, history, counts = audit_context(workspace)
    permitted = {case["sha256"]: case for case in cases.values()}
    counts["terminal_a1_runs"], refs = a1_final_evidence(workspace, history, permitted)
    counts["anytime_a1_witnesses"] = len(refs)
    exposure = exposures(((name, ledger) for name, _, ledger in history), cases)
    historical = []
    if with_historical:
        # Read and replay the locked A1 catalog witnesses with their original attempt and token.
        # The v0.5 capsule records retain their original budget tier and byte provenance.
        private = stage / "private"
        bound_cases, _, _ = v061_headroom.read_cases(private / "CASE_MANIFEST.json")
        archive = workspace / "experiments/V05/bks-index-private.json"
        catalog = read(private / "bks-provenance.json")
        public = read(stage / "EXPERIMENT_LEDGER/evidence-index.json")["bks_provenance"]
        require(sha(private / "headroom-final/headroom-private.json") == public["campaign_overlay_sha256"]
                and sha(private / "bks-provenance.json") == public["historical_catalog_sha256"]
                and sha(archive) == catalog["historical_index"]["index_sha256"],
                "A1 historical BKS catalog pin mismatch")
        landscape, _ = v061_headroom.landscape_overlay(private / "bks-provenance.json",
                                                       private / "selection-provenance.json", bound_cases)
        capsules, _ = v061_headroom.historical(archive, bound_cases)
        historical = [dict(ref, alias=alias) for source in (landscape, capsules)
                      for alias, refs_for_case in source.items() for ref in refs_for_case]
        counts["historical_witnesses"] = len(historical)
    return cases, history, permitted, counts, exposure, historical + refs


def aggregate(workspace, output, inputs):
    workspace = workspace.resolve(strict=True)
    output = output.resolve()
    private = (workspace / "experiments/V062/private").resolve()
    controller_private = workspace / "experiments/V062/A2/private"
    require((output.is_relative_to(private) or output.is_relative_to(controller_private)) and not output.exists(),
            "output must be a new directory under campaign private staging")
    phases = {}
    for label, root, manifest_sha in inputs:
        root = root.resolve(strict=True)
        controller_private = workspace / "experiments/V062/A2/private"
        require(root.is_relative_to(private) or root.is_relative_to(controller_private),
                f"{label}: evidence root is outside v0.6.2 private staging")
        phase = read_phase(root)
        if manifest_sha:
            require(phase.hashes["manifest.json"] == manifest_sha, f"{label}: manifest freeze digest differs")
        phases[label] = phase
    require(len({phase.root for phase in phases.values()}) == len(phases), "duplicate phase evidence root")
    cases, history, permitted, counts, exposure, prior = reconcile(workspace, with_historical=True)
    before = bks_overlay(cases, prior)
    fresh = []
    public = {"version": 1, "scope": "development", "phases": {}}
    origins = {}
    verified_groups = {}
    for label, phase in phases.items():
        if label == "B2":
            validate_b2(phase, workspace, cases, history)
        scores, refs = phase_scores(phase, permitted)
        fresh.extend(refs)
        verified_groups[label] = scores
    after = bks_overlay(cases, fresh, incumbent=before)
    for label, phase in phases.items():
        scores = verified_groups[label]
        tier = "terminal_le_120s" if phase.manifest["wall_seconds"] <= 120 else "terminal_gt_120s"
        for row in scores:
            witness = after[row["case"]].get(tier)
            row["gap_to_observed_bks"] = witness["n"] - row["n"] if witness is not None and row["status"] == "valid" else None
        aggregate_phase, names = summarize(phase, scores, exposure)
        public["phases"][label] = aggregate_phase
        origins[label] = {"root": str(phase.root), "hashes": phase.hashes, "public_arm_names": names}
    public["bks_coverage"] = {}
    for tier in ("short_le_15s", "terminal_le_120s", "fresh_120s", "terminal_gt_120s"):
        public["bks_coverage"][tier] = {
            "before": sum(tier in refs for refs in before.values()), "after": sum(tier in refs for refs in after.values()),
            "improved": sum(tier in refs and (tier not in before[alias] or refs[tier]["n"] > before[alias][tier]["n"])
                            for alias, refs in after.items())}
    output.mkdir(parents=True)
    def named(tiers):
        return {Path(case["input"]).name: {
            tier: {field: val for field, val in record.items() if field != "alias"}
            for tier, record in tiers[identity].items()} for identity, case in cases.items()}

    _write(output / "bks-overlay-private.json",
           {"version": 1, "a1_reconciliation": counts, "phases": origins, "before": named(before),
            "after": named(after)})
    _write(output / "grouped-aggregate.json", public)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    audit = commands.add_parser("reconcile-a1")
    audit.add_argument("--workspace", type=Path, required=True)
    audit.add_argument("--historical-bks", action="store_true")
    group = commands.add_parser("aggregate")
    group.add_argument("--workspace", type=Path, required=True)
    group.add_argument("--output", type=Path, required=True)
    for label in ("b1", "b2"):
        group.add_argument(f"--{label}", type=Path)
        group.add_argument(f"--{label}-manifest-sha256")
    group.add_argument("--phase", nargs=2, action="append", metavar=("LABEL", "DIRECTORY"),
                       help="include another completed development phase")
    args = parser.parse_args(argv)
    try:
        if args.command == "reconcile-a1":
            result = reconcile(args.workspace.resolve(strict=True), with_historical=args.historical_bks)
            print(json.dumps(result[3], sort_keys=True))
        else:
            inputs = [(label, path, digest) for label, path, digest in (
                ("B1", args.b1, args.b1_manifest_sha256), ("B2", args.b2, args.b2_manifest_sha256)) if path]
            for label, path in args.phase or ():
                require(re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{0,31}", label)
                        and label not in {item[0] for item in inputs}, "invalid or repeated phase label")
                inputs.append((label, Path(path), None))
            require(bool(inputs), "at least one completed phase is required")
            aggregate(args.workspace, args.output, inputs)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
