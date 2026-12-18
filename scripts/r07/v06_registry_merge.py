"""Assemble a private score-registry bundle from completed R0 full120 phases.

Reads the R0 evidence and checkpoint without starting or resuming a benchmark.
Output archives the frozen plans, source ledgers and provenance. Candidate,
verification and profile bytes stay at their recorded source attempt paths.
"""

import argparse
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from itertools import product
import json
from pathlib import Path, PureWindowsPath
import sqlite3
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.problem import CONTRACT_VERSION
from adagraph_nest.r07.verifier import MODEL_ID
from adagraph_nest.r07.v06_registry import (
    _digest, _encode, _file_sha256, _integer, _pin, _require, _run_directory, build_registry,
)
from adagraph_nest.r07.v06_registry_profile import JSON_LIMIT, LEDGER_LIMIT, decode, object_document, records


DESIGN_TAG = "official-full120-cross-phase"
OFFICIAL_COUNT = 1000
DATASET = "IT Hackathon official training"
BASELINES = {"v05-certified-d6", "v05-quota-ladder"}
_BASELINE_WRAPPERS = {"v05-certified-d6": "v05_pinned_solver.py", "v05-quota-ladder": "v06_pinned_ladder.py"}
_OFFICIAL_SPLIT_NOTES = {
    "training development, with reserved external holdout excluded",
    "development, with reserved external holdout excluded",
}
ROLES = ("packing_variant", "dual_portfolio", "v06_integrated")
PHASES = ("full120-baselines", "full120-v06-challengers")
PHASE_FILES = {
    "manifest.json": JSON_LIMIT, "provenance.json": JSON_LIMIT, "schedule.json": JSON_LIMIT,
    "progress.json": JSON_LIMIT, "summary.json": JSON_LIMIT,
    "runs.jsonl": LEDGER_LIMIT, "attempts.jsonl": LEDGER_LIMIT,
}


@dataclass(frozen=True)
class Phase:
    root: Path
    raw: dict
    hashes: dict
    manifest: dict
    provenance: dict
    rows: list
    arms: dict
    cases: dict


def _read(path, limit):
    return read_bounded_file(path, limit)


def _hash_file(path):
    with path.open("rb") as stream:
        return _file_sha256(stream)


def _require_closed_checkpoint(path):
    wal = path.with_name(path.name + "-wal")
    _require(not wal.exists() or wal.stat().st_size == 0,
             f"{path.parent.name}: checkpoint WAL is still present and nonempty")


def _key(row):
    return row["case_id"], row["seed"], row["arm_id"]


def _by_id(items, phase, kind):
    result = {}
    for item in items:
        identifier = item["id"]
        _require(type(identifier) is str and identifier and identifier not in result,
                 f"{phase}: duplicate or invalid {kind} ID {identifier!r}")
        result[identifier] = item
    return result


def _case_identity(case):
    return case["sha256"], case["family"], case["split"], case.get("target_k")


def _attempts_by_key(rows, phase):
    result = {}
    for row in rows:
        key = row["run"], row["attempt"]
        _require(all(_integer(i) and i > 0 for i in key) and key not in result,
                 f"{phase}: duplicate or invalid attempt {key!r}")
        result[key] = _encode(row)
    return result


def _checkpoint(root, attempt_rows, final_rows):
    path = root / "checkpoint.sqlite3"
    _require_closed_checkpoint(path)
    before = _hash_file(path)
    checkpoint_attempts, checkpoint_final = [], []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as connection:
        for index, attempt, raw, terminal in connection.execute("SELECT run,attempt,row,terminal FROM attempts"):
            _require(raw is not None and terminal in (0, 1), f"{root.name}: unfinished or malformed checkpoint attempt")
            row = object_document(raw)
            _require((row["run"], row["attempt"]) == (index, attempt),
                     f"{root.name}: checkpoint key does not bind attempt row")
            checkpoint_attempts.append(row)
            if terminal:
                checkpoint_final.append(row)
    for name, ledger, committed in (("attempts.jsonl", attempt_rows, checkpoint_attempts),
                                    ("runs.jsonl", final_rows, checkpoint_final)):
        _require(_attempts_by_key(ledger, root.name) == _attempts_by_key(committed, root.name),
                 f"{root.name}: stale {name}: it differs from the R0 checkpoint")
    _require_closed_checkpoint(path)
    _require(before == _hash_file(path), f"{root.name}: checkpoint changed during read")
    return before


def _p_class(provenance, phase):
    runtime = provenance["runtime_profile"]
    slots = runtime["slots"]
    _require(runtime["core_class"] == "performance" and type(slots) is list and bool(slots),
             f"{phase}: missing P-class runtime provenance")
    efficiencies, masks = set(), set()
    for mask, efficiency in slots:
        _require(_integer(mask) and mask > 0 and mask.bit_count() == 1 and mask not in masks
                 and _integer(efficiency), f"{phase}: invalid physical-core slot")
        masks.add(mask)
        efficiencies.add(efficiency)
    _require(len(efficiencies) == 1, f"{phase}: mixed Windows efficiency classes")
    return efficiencies.pop()


def _planned(schedule, cases, seeds, arms, manifest_hash, slots, phase):
    expected_blocks = set(product(cases, seeds))
    plan, seen = {}, set()
    _require(type(schedule) is list, f"{phase}: schedule must contain ordered blocks")
    for block, step in enumerate(schedule):
        case_id, seed, arm_ids, slot = (step[k] for k in ("case_id", "seed", "arm_ids", "cpu_slot"))
        block_key = case_id, seed
        _require(_integer(seed) and block_key in expected_blocks and block_key not in seen
                 and type(arm_ids) is list and len(arm_ids) == len(arms) and set(arm_ids) == set(arms)
                 and _integer(slot) and slot < len(slots), f"{phase}: malformed or duplicate schedule block {block}")
        seen.add(block_key)
        for arm_id in arm_ids:
            # Match the documented R0 run identity, which includes the phase's manifest hash.
            key = case_id, seed, arm_id
            raw = json.dumps([manifest_hash, *key], ensure_ascii=True, separators=(",", ":")).encode("ascii")
            plan[key] = len(plan) + 1, block, slot, _digest(raw)
    _require(seen == expected_blocks, f"{phase}: schedule does not cover the full phase manifest")
    return plan


def _validate_ledgers(root, summary, plan, rows, attempts, efficiency, slots):
    phase = root.name
    complete = summary["status"] == "complete" and summary["active_runs"] == 0
    input_count = len({key[0] for key in plan})
    _require(complete and summary["planned_runs"] == len(plan) == summary["completed_runs"] == len(rows)
             and summary["planned_inputs"] == input_count == summary["completed_inputs"],
             f"{phase}: phase has no complete matching R0 summary")
    counts = Counter(row["status"] for row in rows)
    _require(summary["status_counts"] == counts, f"{phase}: stale summary status counts")
    actual = set()
    for row in rows:
        key = _key(row)
        _require(key not in actual and key in plan and row["status"] not in ("interrupted", "infrastructure_retry"),
                 f"{phase}: invalid or duplicate final run {key!r}")
        actual.add(key)
        _require(type(row.get("efficiency_class")) is int and row["efficiency_class"] == efficiency
                 and _integer(row["cpu_slot"]) and row["cpu_slot"] < len(slots),
                 f"{phase}: final run has no matching P-class CPU slot {key!r}")
        affinity = slots[row["cpu_slot"]][0]
        for field in ("requested_job_affinity_mask", "runner_job_affinity_mask"):
            if row.get(field) is not None:
                _require(row[field] == affinity, f"{phase}: final run affinity disagrees with its slot")
        path = _run_directory(root, row).parent / "result.json"
        _require(_encode(object_document(_read(path, JSON_LIMIT))) == _encode(row),
                 f"{phase}: final attempt receipt and ledger disagree at {path}")
    for row in attempts:
        key = _key(row)
        identity = row["run"], row["block"], row["cpu_slot"], row["run_id"]
        _require(all(_integer(i) for i in identity[:3]) and plan.get(key) == identity,
                 f"{phase}: stale or foreign attempt identity for {key!r}")


def _read_phase(root):
    phase = root.name
    raw = {name: _read(root / name, limit) for name, limit in PHASE_FILES.items()}
    hashes = {name: _digest(data) for name, data in raw.items()}
    manifest, provenance, summary = (
        object_document(raw[name]) for name in ("manifest.json", "provenance.json", "summary.json")
    )
    _require(object_document(raw["progress.json"]) == summary, f"{phase}: progress and summary disagree")
    _require(provenance["manifest_sha256"] == hashes["manifest.json"]
             and provenance["schedule_sha256"] == hashes["schedule.json"],
             f"{phase}: stale manifest or schedule against provenance")
    _require(manifest["version"] == provenance["version"] == 1
             and manifest["dataset"] == provenance["dataset"] == DATASET
             and manifest["wall_seconds"] == provenance["budget"]["wall_seconds"] == 120
             and manifest["solver_seconds"] == provenance["solver_seconds"]
             and provenance["contract"] == CONTRACT_VERSION and provenance["model_id"] == MODEL_ID,
             f"{phase}: unexpected dataset, model or full120 budget")
    commit = manifest["code_commit"]
    _require(type(commit) is str and len(commit) in (40, 64)
             and all(char in "0123456789abcdef" for char in commit)
             and commit == provenance["code_commit"] == provenance["observed_git_head"]
             and provenance["r07_source_dirty"] is False, f"{phase}: unbound or dirty harness checkout")
    for field in ("cleanup_reserve_seconds", "job_memory_limit_bytes", "sample_working_set"):
        _require(manifest.get(field) == provenance["budget"].get(field),
                 f"{phase}: manifest and provenance disagree on {field}")
    for field, source in (("seconds", "recheck_seconds"), ("memory_bytes", "recheck_memory_limit_bytes")):
        _require(manifest.get(source) == provenance["external_recheck_budget"].get(field),
                 f"{phase}: manifest and provenance disagree on {source}")
    _require(type(manifest["seeds"]) is list and len(manifest["seeds"]) == 1 and _integer(manifest["seeds"][0]),
             f"{phase}: expected the single frozen full120 seed")
    cases = _by_id(manifest["cases"], phase, "case")
    arms = _by_id(manifest["arms"], phase, "arm")
    observed_arms = _by_id(provenance["arms"], phase, "observed arm")
    _require(set(arms) == set(observed_arms), f"{phase}: arm provenance coverage differs")
    # R0 resolves executable/artifact paths at preflight. The frozen campaign declares absolute paths.
    for arm_id, arm in arms.items():
        observed = observed_arms[arm_id]
        for field, default in (("argv", None), ("mode", "fixed"), ("artifacts", {})):
            _require(arm.get(field, default) == observed.get(field, default),
                     f"{phase}: arm {arm_id} disagrees with provenance on {field}")
    efficiency = _p_class(provenance, phase)
    slots = provenance["runtime_profile"]["slots"]
    plan = _planned(decode(raw["schedule.json"]), cases, manifest["seeds"], arms, hashes["manifest.json"], slots, phase)
    _require(provenance["planned_runs"] == len(plan), f"{phase}: stale provenance run count")
    rows, attempts = (records(raw[name]) for name in ("runs.jsonl", "attempts.jsonl"))
    hashes["checkpoint.sqlite3"] = _checkpoint(root, attempts, rows)
    _validate_ledgers(root, summary, plan, rows, attempts, efficiency, slots)
    return Phase(root, raw, hashes, manifest, provenance, rows, arms, cases)


def _same_official_setup(first, second):
    if first == second:
        return True
    return (first.get("split_notes") in _OFFICIAL_SPLIT_NOTES and second.get("split_notes") in _OFFICIAL_SPLIT_NOTES
            and {k: v for k, v in first.items() if k != "split_notes"}
            == {k: v for k, v in second.items() if k != "split_notes"})


def _same_recipe(arm_id, first, second):
    if first == second:
        return True
    wrapper_name = _BASELINE_WRAPPERS.get(arm_id)
    if wrapper_name is None:
        return False
    normalized = []
    for recipe in (first, second):
        argv = recipe.get("argv", ())
        if len(argv) < 2:
            return False
        script = PureWindowsPath(argv[1])
        artifacts = recipe.get("artifacts", {})
        sha = artifacts.get(argv[1])
        if not script.is_absolute() or script.name != wrapper_name or not _pin(sha):
            return False
        normalized.append(({k: v for k, v in recipe.items() if k not in ("argv", "artifacts")},
                           (argv[0], *argv[2:]), {k: v for k, v in artifacts.items() if k != argv[1]}, sha))
    return normalized[0] == normalized[1]


def _validate_design(baseline, challenger, inventory, freeze, selection_sha):
    official = {f"set_{i:06d}" for i in range(OFFICIAL_COUNT)}
    expected = _by_id(inventory, "inventory", "case")
    _require(set(expected) == official, "inventory does not contain the exact official case identifiers")
    for case_id, record in expected.items():
        identity = _case_identity(record)
        _require(_pin(identity[0]) and identity[1:] == ("contest-training", "development", None),
                 f"{case_id}: unexpected official input identity/metadata")
    for phase in (baseline, challenger):
        actual = {key: _case_identity(value) for key, value in phase.cases.items()}
        _require(actual == {key: _case_identity(value) for key, value in expected.items()},
                 f"{phase.root.name}: manifest differs from the official inventory")
    a, b = baseline.provenance, challenger.provenance
    for key in ("budget", "external_recheck_budget", "solver_seconds", "verifier_version", "platform",
                "python_executable_sha256"):
        _require(a[key] == b[key], f"cross-phase provenance differs on {key}")
    _require(_same_official_setup(a["setup"], b["setup"]), "cross-phase provenance differs on setup")
    _require(_p_class(a, baseline.root.name) == _p_class(b, challenger.root.name),
             "cross-phase Windows P-class identifier differs")
    _require(a["runtime_profile"] == b["runtime_profile"], "cross-phase physical slots or runtime profile differ")
    _require(a["source_sha256"]["problem.py"] == b["source_sha256"]["problem.py"]
             and a["source_sha256"]["verifier.py"] == b["source_sha256"]["verifier.py"],
             "cross-phase reference problem or verifier source changed")
    _require(freeze["version"] == 1 and freeze["outer_budget_seconds"] == 120
             and freeze["selection_ledger_sha256"] == selection_sha
             and _integer(freeze["full_seed"]) and baseline.manifest["seeds"] == challenger.manifest["seeds"]
             == [freeze["full_seed"]] and freeze["code_commit"] == challenger.manifest["code_commit"],
             "stale freeze or mismatched full120 seed, budget or challenger commit")
    roles = freeze["record_mapping"]
    _require(type(roles) is dict and set(roles) == set(ROLES), "unexpected frozen report roles")
    arm_ids = list(dict.fromkeys(roles[role] for role in ROLES))
    recipes = _by_id(freeze["arms"], "freeze", "arm")
    _require(freeze["deduplicated_arm_ids"] == arm_ids and set(arm_ids) == set(recipes),
             "freeze role aliases and deduplicated recipes disagree")
    _require(set(baseline.arms) == BASELINES and set(challenger.arms) == set(arm_ids) - BASELINES
             and not set(baseline.arms) & set(challenger.arms), "phase arms do not match freeze and historical baselines")
    for arm_id, recipe in recipes.items():
        actual = baseline.arms[arm_id] if arm_id in BASELINES else challenger.arms[arm_id]
        _require(_same_recipe(arm_id, recipe, actual), f"frozen recipe {arm_id} differs from its measured arm")
    return roles


def _absolute_cases(phase):
    cases = []
    for case in phase.manifest["cases"]:
        cases.append(dict(case, input=str((phase.root / case["input"]).resolve(strict=True))))
    return cases


def _phase_archive(build, phase):
    destination = build / "sources" / phase.root.name
    destination.mkdir(parents=True)
    for name, data in phase.raw.items():
        (destination / name).write_bytes(data)
    return {
        "source_directory": str(phase.root), "archive_directory": destination.relative_to(build).as_posix(),
        "sha256": phase.hashes, "code_commit": phase.provenance["code_commit"],
        "runtime_profile": phase.provenance["runtime_profile"],
        "workers_requested": sorted({row["workers_requested"] for row in phase.rows}),
        "final_runs": len(phase.rows), "status_counts": Counter(row["status"] for row in phase.rows),
    }


def _unchanged(phase):
    for name, expected in phase.hashes.items():
        if name == "checkpoint.sqlite3":
            _require_closed_checkpoint(phase.root / name)
        _require(_hash_file(phase.root / name) == expected, f"{phase.root.name}: {name} changed during assembly")


def assemble(stage: Path, output: Path, *, inventory_path: Path, freeze_path: Path | None = None,
             selection_ledger: Path | None = None, bounds_path: Path | None = None, bks_index: Path | None = None,
             baseline_arm: str = "v05-certified-d6"):
    """Validate complete frozen evidence and publish an atomic, private bundle."""
    stage, output = stage.resolve(), output.resolve()
    _require(not output.exists(), "bundle output already exists")
    freeze_path = freeze_path or stage / "official-finalists-freeze.json"
    selection_ledger = selection_ledger or freeze_path.parent / "finalist-development-120" / "runs.jsonl"
    historical_index = stage.parent / "V05" / "bks-index-private.json"
    if bks_index is None and historical_index.is_file():
        bks_index = historical_index
    freeze_raw, inventory_raw = _read(freeze_path, JSON_LIMIT), _read(inventory_path, JSON_LIMIT)
    selection_raw = _read(selection_ledger, LEDGER_LIMIT)
    historical_raw = _read(bks_index, JSON_LIMIT) if bks_index is not None else None
    baseline, challenger = (_read_phase(stage / name) for name in PHASES)
    for phase in (baseline, challenger):
        _require(not output.is_relative_to(phase.root), "bundle output must be outside the source phase directories")
    roles = _validate_design(baseline, challenger, decode(inventory_raw), object_document(freeze_raw),
                             _digest(selection_raw))
    source_phases = {arm_id: phase.root.name for phase in (baseline, challenger) for arm_id in phase.arms}
    source_roots = {arm_id: phase.root for phase in (baseline, challenger) for arm_id in phase.arms}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".registry-merge-") as temporary:
        build = Path(temporary) / "bundle"
        build.mkdir()
        originals = {phase.root.name: _phase_archive(build, phase) for phase in (baseline, challenger)}
        (build / "sources" / "official-finalists-freeze.json").write_bytes(freeze_raw)
        (build / "sources" / "finalist-development-runs.jsonl").write_bytes(selection_raw)
        (build / "sources" / "official-inventory.json").write_bytes(inventory_raw)
        meta = {
            "tag": DESIGN_TAG, "cross_phase": True,
            "comparison_scope": "Common case, seed and budget across separately executed phases. "
                                "Case pairing describes score deltas. Runtime and ordering remain phase-specific.",
            "record_mapping": roles, "arm_source_phase": source_phases, "sources": originals,
            "frozen_sha256": _digest(freeze_raw), "selection_ledger_sha256": _digest(selection_raw),
            "inventory_sha256": _digest(inventory_raw),
        }
        if historical_raw is not None:
            archived_index = build / "sources" / "bks-index-private.json"
            archived_index.write_bytes(historical_raw)
            meta["historical_bks_index"] = {
                "source_path": str(bks_index.resolve()), "sha256": _digest(historical_raw),
                "archive_path": archived_index.relative_to(build).as_posix(),
            }
        manifest = {key: baseline.manifest[key] for key in ("version", "dataset", "seeds", "wall_seconds",
                                                           "solver_seconds", "setup")}
        manifest.update(cases=_absolute_cases(baseline), arms=[*baseline.arms.values(), *challenger.arms.values()],
                        dataset_metadata={"design": DESIGN_TAG, "record_mapping": roles})
        manifest_path, ledger_path = build / "manifest.json", build / "runs.jsonl"
        manifest_raw = _encode(manifest)
        manifest_path.write_bytes(manifest_raw)
        with ledger_path.open("xb") as ledger:
            for phase in (baseline, challenger):
                for row in phase.rows:
                    ledger.write(_encode(row))
        provenance = {
            "version": 1, "manifest_sha256": _digest(manifest_raw), "dataset": DATASET,
            "contract": CONTRACT_VERSION, "model_id": MODEL_ID,
            "verifier_version": baseline.provenance["verifier_version"],
            "budget": baseline.provenance["budget"], "solver_seconds": manifest["solver_seconds"],
            "merged_design": DESIGN_TAG,
        }
        (build / "provenance.json").write_bytes(_encode(provenance))
        (build / "merge-context.json").write_bytes(_encode(meta))
        pool_hash = _hash_file(ledger_path)
        registry = build_registry(
            manifest_path, ledger_path, inventory_path=inventory_path, require_full_inventory=True,
            bounds_path=bounds_path, bks_index_path=bks_index, baseline=baseline_arm, ledger_sha256=pool_hash,
            cross_phase_design=meta, source_roots=source_roots,
        )
        _require(registry["digests_sha256"]["inventory"] == meta["inventory_sha256"],
                 "official inventory changed during assembly")
        if historical_raw is not None:
            _require(registry["digests_sha256"]["bks_index"] == meta["historical_bks_index"]["sha256"]
                     == _hash_file(bks_index), "historical BKS index changed during assembly")
        (build / "registry.json").write_bytes(_encode(registry))
        for phase in (baseline, challenger):
            _unchanged(phase)
        for path, original in ((freeze_path, freeze_raw), (selection_ledger, selection_raw),
                               (inventory_path, inventory_raw)):
            _require(_hash_file(path) == _digest(original), f"{path} changed during assembly")
        checksums = "".join(f"{_hash_file(path)}  {path.relative_to(build).as_posix()}\n"
                            for path in sorted(build.rglob("*")) if path.is_file())
        (build / "SHA256SUMS").write_text(checksums, encoding="ascii", newline="\n")
        _require(not output.exists(), "bundle destination was created during assembly")
        build.rename(output)
    return registry


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New private bundle directory outside the phases")
    parser.add_argument("--inventory", required=True, type=Path, help="Official v0.5 full case register")
    parser.add_argument("--freeze", type=Path)
    parser.add_argument("--selection-ledger", type=Path)
    parser.add_argument("--bounds-ledger", type=Path)
    parser.add_argument("--bks-index", type=Path)
    parser.add_argument("--baseline", default="v05-certified-d6")
    args = parser.parse_args(argv)
    try:
        registry = assemble(args.stage, args.output, inventory_path=args.inventory, freeze_path=args.freeze,
                            selection_ledger=args.selection_ledger, bounds_path=args.bounds_ledger,
                            bks_index=args.bks_index, baseline_arm=args.baseline)
    except (ArithmeticError, AttributeError, BadZipFile, KeyError, OSError, sqlite3.Error, TypeError, ValueError) as exc:
        print(f"Registry bundle rejected: {exc}", file=sys.stderr)
        return 2
    print(f"Registered {registry['coverage']['final_runs']} final runs in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
