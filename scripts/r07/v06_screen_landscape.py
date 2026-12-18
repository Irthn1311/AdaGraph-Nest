"""Build the offline official short-screen Performance Landscape.

Outputs screen-landscape-private.json and screen-landscape-aggregate.json in
a new directory. Only the aggregate is constructed from release-safe fields.
"""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import TemporaryDirectory

from adagraph_nest.r07.problem import CONTRACT_VERSION
from adagraph_nest.r07.v06_registry import _digest, _encode, _integer, _pin, _require, build_registry
from adagraph_nest.r07.v06_registry_profile import JSON_LIMIT, LEDGER_LIMIT, decode, distribution, object_document, records
from adagraph_nest.r07.verifier import MODEL_ID

if __package__:
    from . import v06_registry_merge as merger
else:
    import v06_registry_merge as merger


PHASES = ("screen-baselines", "screen-v06-full")
DESIGN = "official-short-screen-cross-phase"
PRIVATE_NAME = "screen-landscape-private.json"
AGGREGATE_NAME = "screen-landscape-aggregate.json"
FULL_SHEET = Fraction(9_000_000)
STRATUM = re.compile(r"area-q[1-5]-complexity-(?:low|high)")
SAFE_ARM = re.compile(
    r"v05-certified-d6|v05-quota-ladder|d6-graph-portfolio|dual-full-exploration|"
    r"packing-(?:adaptive|linear|exponential|bound)-(?:auto|orthogonal)|"
    r"dual-(?:alternate|d6-first|packing-first|switch(?:-static|-bandit|-learned|-learned-online)?)"
)
FAILURES = {
    "cleanup_error", "evidence_error", "infrastructure_error", "input_changed", "invalid", "nonzero_exit",
    "recheck_error", "recheck_timeout", "runner_error", "timeout", "unknown",
}
FULL_REGISTRY_LIMIT = 256 << 20


def _load_phase(root):
    name = root.name
    summary = object_document(merger._read(root / "summary.json", JSON_LIMIT))
    _require(summary["status"] == "complete" and summary["active_runs"] == 0, f"{name}: phase is incomplete")
    raw = {filename: merger._read(root / filename, limit) for filename, limit in merger.PHASE_FILES.items()}
    hashes = {filename: _digest(data) for filename, data in raw.items()}
    _require(object_document(raw["summary.json"]) == summary == object_document(raw["progress.json"]),
             f"{name}: stale completion summary or progress")
    manifest, prov = (object_document(raw[filename]) for filename in ("manifest.json", "provenance.json"))
    _require(prov["manifest_sha256"] == hashes["manifest.json"] and prov["schedule_sha256"] == hashes["schedule.json"],
             f"{name}: manifest or schedule provenance mismatch")
    wall, solver = manifest["wall_seconds"], manifest["solver_seconds"]
    _require(type(wall) in (int, float) and type(solver) in (int, float) and 0 < solver < wall < 120
             and prov["budget"]["wall_seconds"] == wall and prov["solver_seconds"] == solver,
             f"{name}: expected a short, provenance-bound budget")
    _require(manifest["version"] == prov["version"] == 1 and manifest["dataset"] == prov["dataset"] == merger.DATASET
             and prov["contract"] == CONTRACT_VERSION and prov["model_id"] == MODEL_ID,
             f"{name}: unexpected official dataset or verifier model")
    commit = manifest["code_commit"]
    _require(type(commit) is str and re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", commit)
             and commit == prov["code_commit"] == prov["observed_git_head"] and prov["r07_source_dirty"] is False,
             f"{name}: unbound or dirty checkout")
    for field in ("cleanup_reserve_seconds", "job_memory_limit_bytes", "sample_working_set", "job_affinity_mask"):
        _require(manifest.get(field) == prov["budget"].get(field), f"{name}: budget mismatch on {field}")
    for field, declared in (("seconds", "recheck_seconds"), ("memory_bytes", "recheck_memory_limit_bytes")):
        _require(prov["external_recheck_budget"][field] == manifest.get(declared), f"{name}: recheck budget mismatch")
    seeds = manifest["seeds"]
    _require(type(seeds) is list and len(seeds) == 1 and _integer(seeds[0]), f"{name}: expected one matched seed")
    cases = merger._by_id(manifest["cases"], name, "case")
    arms = merger._by_id(manifest["arms"], name, "arm")
    observed = merger._by_id(prov["arms"], name, "observed arm")
    _require(arms and set(arms) == set(observed), f"{name}: arm provenance coverage differs")
    for arm_id, arm in arms.items():
        for field, default in (("argv", None), ("mode", "fixed"), ("artifacts", {})):
            _require(arm.get(field, default) == observed[arm_id].get(field, default),
                     f"{name}: observed arm recipe differs on {field}")
    efficiency = merger._p_class(prov, name)
    slots = prov["runtime_profile"]["slots"]
    schedule = merger._planned(decode(raw["schedule.json"]), cases, seeds, arms, hashes["manifest.json"], slots, name)
    _require(prov["planned_runs"] == len(schedule), f"{name}: stale provenance count")
    rows, attempts = (records(raw[filename]) for filename in ("runs.jsonl", "attempts.jsonl"))
    hashes["checkpoint.sqlite3"] = merger._checkpoint(root, attempts, rows)
    merger._validate_ledgers(root, summary, schedule, rows, attempts, efficiency, slots)
    return merger.Phase(root, raw, hashes, manifest, prov, rows, arms, cases)


def _matched_design(phases, inventory):
    expected = merger._by_id(inventory, "inventory", "case")
    _require(set(expected) == {f"set_{i:06d}" for i in range(merger.OFFICIAL_COUNT)},
             "expected the exact full official input register")
    identity = {case_id: merger._case_identity(case) for case_id, case in expected.items()}
    strata = {}
    for case_id, case in expected.items():
        sha, family, split, target = identity[case_id]
        _require(_pin(sha) and (family, split, target) == ("contest-training", "development", None),
                 f"{case_id}: unexpected official input identity")
        stratum = case.get("metadata", {}).get("stratum")
        _require(type(stratum) is str and STRATUM.fullmatch(stratum), f"{case_id}: missing official geometry stratum")
        strata[case_id] = stratum
    baseline, challenger = phases
    for phase in phases:
        _require({case_id: merger._case_identity(case) for case_id, case in phase.cases.items()} == identity,
                 f"{phase.root.name}: population differs from the official inventory")
    _require(set(baseline.arms) == merger.BASELINES and not set(baseline.arms) & set(challenger.arms),
             "screen phases must have distinct arm IDs and the declared v0.5 baselines")
    _require(baseline.manifest["seeds"] == challenger.manifest["seeds"], "screen phases have different seeds")
    a, b = baseline.provenance, challenger.provenance
    for key in ("budget", "external_recheck_budget", "solver_seconds", "verifier_version", "platform",
                "python_executable_sha256"):
        _require(a[key] == b[key], f"screen phases differ on {key}")
    _require(merger._same_official_setup(a["setup"], b["setup"]), "screen phases differ on setup")
    _require(merger._p_class(a, PHASES[0]) == merger._p_class(b, PHASES[1]), "screen phases use different P classes")
    _require(a["runtime_profile"] == b["runtime_profile"], "screen phases use different physical slots or profiles")
    _require(all(a["source_sha256"][name] == b["source_sha256"][name] for name in ("problem.py", "verifier.py")),
             "screen reference problem or verifier source differs")
    return strata


def _group(arm_id, arm):
    argv = arm["argv"]
    if arm_id == "d6-graph-portfolio" or "--d5-graph" in argv:
        return "Graph"
    if arm_id.startswith("dual-") or "dual" in argv:
        return "Dual"
    if arm_id.startswith("packing-") or arm_id == "v05-quota-ladder" or "packing-v06" in argv:
        return "Packing"
    if arm_id == "v05-certified-d6" or "D6" in argv:
        return "D6"
    return "Other"


def _arm_labels(phases):
    labels = {}
    counts = Counter()
    for phase_name, phase in zip(PHASES, phases, strict=True):
        for arm_id, arm in sorted(phase.arms.items()):
            family = _group(arm_id, arm)
            counts[family] += 1
            label = arm_id if SAFE_ARM.fullmatch(arm_id) else f"{family.lower()}-arm-{counts[family]}"
            labels[arm_id] = {"label": label, "family": family, "phase": phase_name}
    return labels


def _optional_full120(path, cases, seeds):
    if path is None:
        return None, None
    raw = merger._read(path, FULL_REGISTRY_LIMIT)
    full = object_document(raw)
    payload_id = full.pop("registry_payload_sha256")
    _require(_digest(_encode(full)) == payload_id, "full120 registry payload digest mismatch")
    _require(full["format"] == "agn.v06.registry.v1" and full["model_id"] == MODEL_ID
             and full["contract"] == CONTRACT_VERSION and full["wall_budget_seconds"] == 120
             and full["design"]["tag"] == merger.DESIGN_TAG,
             "expected a merged official full120 registry in the same reference model")
    coverage = full["coverage"]
    _require(coverage["seeds"] == seeds and coverage["planned_cases"] == len(cases)
             == coverage["inventory_cases"] and coverage["unscheduled_cases"] == 0,
             "full120 registry does not have the same complete population and seed")
    prior = merger._by_id([dict(row, id=row["case_id"]) for row in full["cases"]], "full120 registry", "case")
    _require(set(prior) == set(cases), "full120 registry case IDs differ")
    catalog = full["new_bks_120s"]["references_by_sha256"]
    result = {}
    for case_id, case in cases.items():
        other = prior[case_id]
        keys = ("input_sha256", "problem_digest", "split", "family")
        _require(all(other[key] == case[key] for key in keys), f"{case_id}: full120 input identity differs")
        record = other["new_bks_120s"]
        n, ref = record["n"], record["reference_sha256"]
        status = record["status"]
        _require(_integer(n) and status in ("no_credible_output", "verified_empty", "verified_positive"),
                 f"{case_id}: invalid full120 BKS disposition")
        verified = status != "no_credible_output"
        if verified:
            _require(_pin(ref) and ref in catalog and _digest(_encode(catalog[ref])) == ref
                     and catalog[ref]["case_id"] == case_id and catalog[ref]["n"] == record["verified_n"] == n
                     and catalog[ref]["problem_digest"] == case["problem_digest"]
                     and catalog[ref]["input_sha256"] == case["input_sha256"]
                     and catalog[ref]["wa_interval_mm2"] == record["wa_interval_mm2"]
                     and (n > 0) == (status == "verified_positive"),
                     f"{case_id}: full120 BKS reference does not bind result")
        else:
            _require(n == 0 and ref is None and record["verified_n"] is None
                     and list(map(Fraction, record["wa_interval_mm2"])) == [FULL_SHEET, FULL_SHEET],
                     f"{case_id}: full120 failure penalty mismatch")
        result[case_id] = {
            "n": n, "verified": verified, "wa_interval_mm2": record["wa_interval_mm2"],
            "status": status, "bks_reference_sha256": ref, "best_arms": other["best_arms"],
            "local_bound_gap": other["gap_from_best_verified_to_bound"],
        }
    return result, _digest(raw)


def _area(row):
    low, high = map(Fraction, row["wa_interval_mm2"])
    return (FULL_SHEET - high) / row["n"], (FULL_SHEET - low) / row["n"]


def _wa_delta(left, right):
    diff = right["n"] - left["n"]
    return sorted(diff * area for area in _area(left if left["n"] else right)) if diff else (Fraction(), Fraction())


def _add(a, b):
    return a[0] + b[0], a[1] + b[1]


def _strings(interval):
    return list(map(str, interval))


def _best(outcomes):
    return max(outcomes, key=lambda row: (row["n"], row["verified"]))


def _slim(row):
    return {
        **{key: row[key] for key in ("arm_id", "run_id", "source_phase", "run_dir", "input_path", "execution",
                                     "status", "reported_status", "diagnostic", "verified", "score_treatment", "n",
                                     "wa_interval_mm2", "bound_gap", "output_sha256", "fallback_status",
                                     "recheck_evidence_sha256", "gain_time_status", "n_by_checkpoint")},
        "wall_seconds": row["resources"]["wall_seconds"],
        "first_gain_outer_s_reported": (row["gain_trajectory_reported"][0]["seconds"]
                                        if row["gain_trajectory_reported"] else None),
    }


def _private_cases(registry, strata, full, labels):
    outcomes = defaultdict(list)
    for run in registry["runs"]:
        outcomes[run["case_id"]].append(_slim(run))
    cases = []
    for spec in registry["cases"]:
        case_id = spec["case_id"]
        rows = outcomes[case_id]
        best = _best(rows)
        for row in rows:
            row["kit_loss_to_best"] = best["n"] - row["n"]
            row["wa_loss_to_best_mm2"] = _strings(_wa_delta(row, best))
        winners = spec["best_arms"]
        entry = {
            "case_id": case_id, "input_sha256": spec["input_sha256"], "problem_digest": spec["problem_digest"],
            "stratum": strata[case_id], "local_bound": spec["bound"], "best_credited_n": best["n"],
            "best_verified_n": spec["best_verified_n"], "best_verified_arms": winners,
            "best_verified_families": sorted({labels[arm]["family"] for arm in winners}),
            "best_wa_interval_mm2": best["wa_interval_mm2"],
            "bound_gap_from_best_verified": spec["gap_from_best_verified_to_bound"],
            "failure_penalty_runs": sum(not row["verified"] for row in rows), "arms": rows,
        }
        entry["failure_penalty_wa_interval_mm2"] = [str(FULL_SHEET * entry["failure_penalty_runs"])] * 2
        if full is not None:
            result = full[case_id].copy()
            result["kits_delta_from_short_best"] = result["n"] - best["n"]
            result["wa_delta_from_short_best_mm2"] = _strings(_wa_delta(result, best))
            entry["full120"] = result
        cases.append(entry)
    return cases


def _public_status(row):
    if row["verified"]:
        return "verified_positive" if row["n"] else "verified_empty"
    return row["status"] if row["status"] in FAILURES else "other_failure"


def _totals(rows, bests):
    status = Counter(map(_public_status, rows))
    failed = sum(not row["verified"] for row in rows)
    waste, regret = (Fraction(), Fraction()), (Fraction(), Fraction())
    top, shortfall = 0, 0
    for row, best in zip(rows, bests, strict=True):
        waste = _add(waste, tuple(map(Fraction, row["wa_interval_mm2"])))
        regret = _add(regret, _wa_delta(row, best))
        top += row["verified"] and row["n"] == best["n"]
        shortfall += best["n"] - row["n"]
    return {
        "inputs": len(rows), "status_counts": status, "verified": len(rows) - failed, "failures": failed,
        "kit_total": sum(row["n"] for row in rows), "wa_interval_mm2": _strings(waste),
        "failure_penalty_wa_interval_mm2": [str(FULL_SHEET * failed)] * 2,
        "verified_top_including_ties": top, "kit_loss_to_screen_best_total": shortfall,
        "wa_loss_to_screen_best_interval_mm2": _strings(regret),
        "verified_at_local_bound": sum(row["verified"] and row["bound_gap"] == 0 for row in rows),
        "verified_bound_gap": distribution([row["bound_gap"] for row in rows if row["verified"]]),
    }


def _race(left, right, points=None):
    all_counts, verified_counts = Counter(), Counter()
    delta, verified_delta = (Fraction(), Fraction()), (Fraction(), Fraction())
    verified_kits = 0
    timed = {point: Counter() for point in (points or ())}

    def outcome(a, b):
        return "wins" if a > b else "ties" if a == b else "losses"

    for a, b in zip(left, right, strict=True):
        decision = outcome(a["n"], b["n"])
        interval = _wa_delta(a, b)
        all_counts[decision] += 1
        if a["verified"] and b["verified"]:
            verified_counts[decision] += 1
            verified_delta = _add(verified_delta, interval)
            verified_kits += a["n"] - b["n"]
        delta = _add(delta, interval)
        for point in timed:
            first, second = a["n_by_checkpoint"][point], b["n_by_checkpoint"][point]
            if first is not None and second is not None:
                timed[point][outcome(first, second)] += 1

    def counts(data):
        return {"compared": sum(data.values()), **{key: data[key] for key in ("wins", "ties", "losses")}}

    return {
        "all_inputs": counts(all_counts), "both_verified": counts(verified_counts),
        "kit_delta": sum(row["n"] for row in left) - sum(row["n"] for row in right),
        "wa_delta_interval_mm2": _strings(delta),
        "both_verified_kit_delta": verified_kits if verified_counts else None,
        "both_verified_wa_delta_interval_mm2": _strings(verified_delta) if verified_counts else None,
        "checkpoint_wins_ties_losses": {point: counts(counter) for point, counter in timed.items()},
    }


def _family_observation(rows, points):
    result = _best(rows).copy()
    if points:
        times = {point: [row["n_by_checkpoint"][point] for row in rows] for point in points}
        result["n_by_checkpoint"] = {
            point: max(values) if all(value is not None for value in values) else None
            for point, values in times.items()
        }
    return result


def _aggregate_slice(cases, labels, points, has_full):
    by_arm = defaultdict(list)
    by_family = defaultdict(list)
    bests = []
    for case in cases:
        rows = case["arms"]
        bests.append(_best(rows))
        families = defaultdict(list)
        for row in rows:
            label = labels[row["arm_id"]]
            by_arm[label["label"]].append(row)
            families[label["family"]].append(row)
        for family, members in families.items():
            by_family[family].append(_family_observation(members, points))
    result = {
        "inputs": len(cases), "screen_best": _totals(bests, bests),
        "by_arm": {
            name: {**_totals(rows, bests),
                   "wall_seconds": distribution([row["wall_seconds"] for row in rows if row["wall_seconds"] is not None]),
                   "first_gain_outer_s_reported": distribution([row["first_gain_outer_s_reported"] for row in rows
                                                                 if row["first_gain_outer_s_reported"] is not None])}
            for name, rows in sorted(by_arm.items())
        },
        "by_solver_family_best_of_measured_arms": {
            family: _totals(rows, bests) for family, rows in sorted(by_family.items())
        },
        "arm_races": [{"left": left, "right": right, **_race(by_arm[left], by_arm[right], points)}
                      for left, right in combinations(sorted(by_arm), 2)],
        "solver_family_races": [{"left": left, "right": right, **_race(by_family[left], by_family[right], points)}
                                for left, right in combinations(sorted(by_family), 2)],
    }
    if has_full:
        result["full120_best_vs_short_best"] = _race([case["full120"] for case in cases], bests)
    return result


def _safe_aggregate(cases, labels, wall, seed, points, has_full):
    strata = defaultdict(list)
    for case in cases:
        strata[case["stratum"]].append(case)
    # Construct a public schema from controlled labels and numeric reductions.
    # Never copy private per-case fields or source metadata into this result.
    return {
        "format": "agn.v06.screen-landscape.aggregate.v1", "design": DESIGN, "model_id": MODEL_ID,
        "population": "Official training development inputs", "seed": seed, "outer_budget_seconds": wall,
        "arm_labels": sorted(labels.values(), key=lambda value: value["label"]),
        "scope": {
            "score": "Clean independent R0.7 final reference result. Failures score zero kits with full sheet WA.",
            "pairs": "Same input and seed across separately executed phases. Deltas are left minus right.",
            "solver_family": "Best measured member per input. Families can offer different numbers of arms.",
            "checkpoints": "Before the final budget, races require jointly observed solver-reported gains reconciled "
                           "with final output. A family needs observations for all its members.",
            "full120": "Best respective observed output across two budgets and possibly different arm menus." if has_full else None,
        },
        "all_inputs": _aggregate_slice(cases, labels, points, has_full),
        "by_official_geometry_stratum": {
            name: _aggregate_slice(rows, labels, points, has_full) for name, rows in sorted(strata.items())
        },
    }


def _registry(phases, build, inventory_path, bounds_path):
    phase = phases[0]
    sources = {arm_id: item.root for item in phases for arm_id in item.arms}
    design = {"tag": DESIGN, "cross_phase": True, "arm_source_phase": {arm: path.name for arm, path in sources.items()}}
    merged = {key: phase.manifest[key] for key in ("version", "dataset", "seeds", "wall_seconds", "solver_seconds", "setup")}
    merged.update(cases=merger._absolute_cases(phase), arms=[arm for item in phases for arm in item.arms.values()])
    manifest_file, ledger_file = build / "manifest.json", build / "runs.jsonl"
    manifest_raw = _encode(merged)
    manifest_file.write_bytes(manifest_raw)
    (build / "provenance.json").write_bytes(_encode({
        "manifest_sha256": _digest(manifest_raw), "verifier_version": phase.provenance["verifier_version"],
        "contract": CONTRACT_VERSION, "model_id": MODEL_ID, "dataset": merger.DATASET,
    }))
    with ledger_file.open("xb") as stream:
        for item in phases:
            for row in item.rows:
                stream.write(_encode(row))
    return build_registry(manifest_file, ledger_file, inventory_path=inventory_path, require_full_inventory=True,
                          bounds_path=bounds_path, source_roots=sources, cross_phase_design=design)


def assemble(stage, inventory_path, output, *, bounds_path=None, full120_registry=None):
    stage, output = stage.resolve(), output.resolve()
    _require(not output.exists(), "landscape output directory already exists")
    roots = tuple((stage / name).resolve() for name in PHASES)
    _require(all(output != root and not output.is_relative_to(root) for root in roots),
             "landscape output must be outside the source phases")
    # Reject incomplete campaigns before hashing or parsing any large ledger.
    for root in roots:
        summary = root / "summary.json"
        _require(summary.is_file(), f"{root.name}: no completed summary")
        status = object_document(merger._read(summary, JSON_LIMIT))
        _require(status["status"] == "complete" and status["active_runs"] == 0, f"{root.name}: phase is incomplete")
    phases = tuple(_load_phase(root) for root in roots)
    inventory = merger._read(inventory_path, JSON_LIMIT)
    inventory_hash = _digest(inventory)
    strata = _matched_design(phases, decode(inventory))
    labels = _arm_labels(phases)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".screen-landscape-") as temporary:
        work = Path(temporary)
        registry = _registry(phases, work, inventory_path, bounds_path)
        _require(registry["digests_sha256"]["inventory"] == inventory_hash, "official inventory changed")
        lookup = {case["case_id"]: case for case in registry["cases"]}
        full, full_hash = _optional_full120(full120_registry, lookup, registry["coverage"]["seeds"])
        cases = _private_cases(registry, strata, full, labels)
        points = list(registry["runs"][0]["n_by_checkpoint"])
        public = _safe_aggregate(cases, labels, registry["wall_budget_seconds"],
                                 registry["coverage"]["seeds"][0], points, full is not None)
        private = {
            "format": "agn.v06.screen-landscape.private.v1", "design": DESIGN, "private_workspace_data": True,
            "model_id": MODEL_ID, "seed": registry["coverage"]["seeds"][0],
            "outer_budget_seconds": registry["wall_budget_seconds"],
            "score_scope": public["scope"], "inventory_sha256": inventory_hash, "full120_registry_sha256": full_hash,
            "bounds_ledger_sha256": registry["digests_sha256"].get("bounds"),
            "aggregate_sha256": _digest(_encode(public)),
            "sources": {phase.root.name: {"directory": str(phase.root), "sha256": phase.hashes,
                                          "commit": phase.provenance["code_commit"]} for phase in phases},
            "arms": labels, "cases": cases,
        }
        for phase in phases:
            merger._unchanged(phase)
        _require(merger._hash_file(inventory_path) == inventory_hash, "official inventory changed during assembly")
        if bounds_path is not None:
            _require(merger._hash_file(bounds_path) == private["bounds_ledger_sha256"],
                     "bounds ledger changed during assembly")
        if full120_registry is not None:
            _require(merger._hash_file(full120_registry) == full_hash, "full120 registry changed during assembly")
        bundle = work / "landscape"
        bundle.mkdir()
        (bundle / PRIVATE_NAME).write_bytes(_encode(private))
        (bundle / AGGREGATE_NAME).write_bytes(_encode(public))
        _require(not output.exists(), "landscape output directory was created during assembly")
        bundle.rename(output)
    return public


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, type=Path, help="V06 stage containing completed screen phases")
    parser.add_argument("--inventory", required=True, type=Path, help="Private official-all-ranked.json")
    parser.add_argument("--output", required=True, type=Path, help="New output directory")
    parser.add_argument("--bounds-ledger", type=Path, help="Optional S14 per-case census")
    parser.add_argument("--full120-registry", type=Path, help="Optional completed full120 bundle registry.json")
    args = parser.parse_args(argv)
    try:
        result = assemble(args.stage, args.inventory, args.output, bounds_path=args.bounds_ledger,
                          full120_registry=args.full120_registry)
    except (ArithmeticError, AttributeError, KeyError, OSError, sqlite3.Error, TypeError, ValueError) as exc:
        print(f"Screen landscape rejected: {exc}", file=sys.stderr)
        return 2
    print(f"Wrote {PRIVATE_NAME} and {AGGREGATE_NAME} for {result['all_inputs']['inputs']} inputs in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
