"""Export completed ADA-DO-04 R0 evidence without launching solvers or rechecks."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory

from adagraph_nest.r07.benchmark import readable_result
from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.v06_registry import _run_directory
from adagraph_nest.r07.v06_registry_profile import JSON_LIMIT, LEDGER_LIMIT, object_document, records, seconds
from v062_campaign import load_locked, require
from v062_evidence import STRATA, bks_overlay, group_scores, phase_scores, read_phase
from v063_results import _budget_tier, _public_recipe, _write


BUDGETS = {"D0": 12, "D1": 24, "D2": 30, "D3": 120, "D4": 120}
DATASET = "AdaGraph-Nest ADA-DO-04"
PRIVATE = Path("experiments/V064/A5/private")
PRIOR = Path("experiments/V063/A3-A4/private/evidence-v063-complete/bks-overlay-private.json")
BKS_PHASES = {"D2", "D3", "D4"}
BKS_TIERS = ("short_le_15s", "terminal_le_120s", "fresh_120s", "terminal_gt_120s")
OFFICIAL = re.compile(r"set_[0-9]{6}\.json")
LABEL = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}")
OPERATORS = {"direct", "team", "widen", "warm", "repair", "geometry", "nestcore"}
SOURCE_MODES = {"cold", "full", "selective", "persistent", "destroy"}
ENGINE_OPERATORS = {"nestcore-v064": "nestcore", "packing-v062": "direct", "team-native": "team"}


def _count(value):
    return value if type(value) is int and value >= 0 else None


def _label(value, fallback=None):
    return value if isinstance(value, str) and LABEL.fullmatch(value) else fallback


def _bool(value):
    return value if type(value) is bool else None


def _trace(phase, row):
    if not row.get("timeline_path"):
        return []
    directory = _run_directory(phase.root, row).parent
    path = (phase.root / row["timeline_path"]).resolve(strict=True)
    require(path == directory / "timeline.jsonl", "timeline leaves its final R0 attempt")
    raw = read_bounded_file(path, LEDGER_LIMIT)
    require(sha256(raw).hexdigest() == row["timeline_sha256"], "terminal timeline SHA-256 differs")
    return records(raw)


def _decision(raw):
    """Project the policy ABI onto numeric observations and controlled labels."""
    context = raw["context"]
    n, upper, remaining = _count(context["n"]), _count(context["upper"]), seconds(context["seconds_remaining"])
    profile = raw["profile"]
    require(n is not None and upper is not None and remaining is not None and upper >= n
            and profile in {f"P{k}" for k in range(7)}, "invalid policy context")
    menu = []
    for item in raw["menu"]:
        operator, mode = item["operator"], item["source_mode"]
        target, span = _count(item["target_k"]), seconds(item["slice_seconds"])
        require(operator in OPERATORS and mode in SOURCE_MODES and target is not None and n < target <= upper
                and span is not None and 0 < span <= remaining, "invalid policy menu action")
        menu.append({"operator": operator, "source_mode": mode, "target_k": target, "slice_seconds": float(span)})
    selected = _count(raw["selected_index"])
    probabilities = [seconds(value) for value in raw["action_probabilities"]]
    propensity = seconds(raw["propensity"])
    require(selected is not None and selected < len(menu) == len(probabilities)
            and len({tuple(item.values()) for item in menu}) == len(menu)
            and all(value is not None and value <= 1 for value in probabilities)
            and isclose(sum(probabilities), 1.0, abs_tol=1e-9)
            and propensity is not None and propensity > 0
            and isclose(propensity, probabilities[selected], rel_tol=1e-9, abs_tol=0), "invalid policy propensity")
    geometry = context.get("geometry")
    if geometry is not None:
        geometry = {key: _count(geometry.get(key)) for key in ("kit_pieces", "vertex_count", "cardinal_blocked_types")} | {
            "circle_fraction": seconds(geometry.get("circle_fraction"))}
    return {"profile": profile, "context": {"n": n, "upper": upper, "seconds_remaining": remaining,
                                           "geometry": geometry},
            "menu": menu, "selected_index": selected, "action_probabilities": probabilities, "propensity": propensity,
            "reason": _label(raw.get("reason")), "explored": _bool(raw.get("explored")),
            "exploration_rate": seconds(raw.get("exploration_rate"))}


def _action_rows(timeline, run, score):
    events = defaultdict(dict)
    duplicate = set()
    for index, entry in enumerate(timeline):
        report = entry["reported"]
        kind, ident = report["event"], entry.get("action_id")
        if not _count(ident) or kind not in {"policy_decision", "dispatch", "action_outcome", "verification"}:
            continue
        if kind == "verification" and report.get("outcome") != "committed":
            continue
        if kind in events[ident]:
            duplicate.add(ident)
        events[ident][kind] = index, entry

    trace_ok = score["status"] == "valid" and score["verified_gains"] is not None
    for ident, batch in events.items():
        choice_index, choice_event = batch.get("policy_decision", (-1, {}))
        start_index, start_event = batch.get("dispatch", (-1, {}))
        end_index, end_event = batch.get("action_outcome", (-1, {}))
        commit_index, commit_event = batch.get("verification", (-1, {}))
        start, end, commit = (event.get("reported", {}) for event in (start_event, end_event, commit_event))
        if not choice_event and not start_event and not end_event:
            continue
        decision = None
        if choice_event:
            try:
                decision = _decision(choice_event["reported"]["decision"])
            except (KeyError, TypeError, ValueError):
                duplicate.add(ident)
        before = _count(start.get("n", start.get("b_j", commit.get("b_before") if trace_ok else None)))
        target = _count(start.get("target_k", end.get("target_k")))
        engine = _label(start.get("engine", end.get("engine")))
        operator = _label(start.get("operator", end.get("operator")), ENGINE_OPERATORS.get(engine, "unreported"))
        mode = _label(start.get("source_mode", end.get("source_mode")))
        if decision is not None:
            selected = decision["menu"][decision["selected_index"]]
            if start and (before, target, operator, mode or "cold") != (
                decision["context"]["n"], selected["target_k"], selected["operator"], selected["source_mode"]
            ):
                duplicate.add(ident)
            operator, mode, target = selected["operator"], selected["source_mode"], selected["target_k"]
            before = decision["context"]["n"]
        cleanup = _bool(end.get("cleanup_confirmed", end.get("cleanup")))
        censored = _bool(end.get("censored"))
        duration = seconds(end.get("seconds"))
        if cleanup is False:
            censored = True
        gain = _count(end.get("gain"))
        after = _count(end.get("n"))
        outcome_matches = (all(key not in end or end[key] == value for key, value in
                               (("operator", operator), ("source_mode", mode), ("target_k", target)))
                           and ("n" not in end or (before is not None and gain is not None and after == before + gain)))
        serial = not choice_event or choice_index < start_index
        ordered = start_index >= 0 and end_index > start_index and serial
        recorded_gain = (commit.get("b_after", 0) - commit["b_before"]) if trace_ok and commit else None
        time_to_gain = seconds(commit_event.get("action_elapsed_seconds"))
        gain_reconciled = (trace_ok and ordered and start_index < commit_index < end_index
                           and before == commit.get("b_before") and gain == recorded_gain and outcome_matches
                           and time_to_gain is not None and (duration is None or time_to_gain <= duration + 1e-6))
        if ident in duplicate or (end and not ordered) or (gain and not gain_reconciled) or not outcome_matches:
            observation = "unreconciled"
        elif not start:
            observation = "undispatched"
        elif not end:
            observation = "missing_outcome"
        elif gain_reconciled and cleanup is True:
            observation = "observed_gain"
        elif censored is True:
            observation = "censored"
        elif trace_ok and not commit and gain == 0 and censored is False and duration is not None and cleanup is True:
            observation = "observed_zero"
        else:
            observation = "unknown"
        yield {**run, "action_id": ident, "operator": operator, "source_mode": mode, "target_k": target,
               "n_before": before, "n_after_reported": after, "decision": decision, "executed": bool(start),
               "decision_seconds": seconds(choice_event.get("outer_elapsed_seconds")),
               "start_seconds": seconds(start_event.get("outer_elapsed_seconds")),
               "finish_seconds": seconds(end_event.get("outer_elapsed_seconds")),
               "allocation_seconds": seconds(start.get("allocation_seconds")), "seconds": duration,
               "time_to_gain": time_to_gain if gain_reconciled else None,
               "outcome": _label(end.get("outcome")), "observation": observation, "censored": censored,
               "cleanup_confirmed": cleanup, "lease_met": _bool(end.get("lease_met")),
               "gain_reported": gain, "gain_reconciled": gain if observation == "observed_gain"
               else 0 if observation == "observed_zero" else None}


def _learning_support(actions):
    """Count empirical support by exact menu cell and report the overlap in logged propensities."""
    cells = defaultdict(Counter)
    observed_cases = defaultdict(set)
    summary = Counter(decisions=0, multi_action_menus=0, fully_supported_multi_action_menus=0,
                      executed_stochastic_selections=0, observed_gains=0, observed_zeros=0)
    for row in actions:
        decision = row["decision"]
        if decision is None:
            continue
        summary["decisions"] += 1
        probabilities = decision["action_probabilities"]
        summary["multi_action_menus"] += len(probabilities) > 1
        summary["fully_supported_multi_action_menus"] += len(probabilities) > 1 and min(probabilities) > 0
        summary["executed_stochastic_selections"] += row["executed"] and decision["propensity"] < 1
        summary["observed_gains"] += row["observation"] == "observed_gain"
        summary["observed_zeros"] += row["observation"] == "observed_zero"
        for index, (item, probability) in enumerate(zip(decision["menu"], probabilities, strict=True)):
            key = (decision["profile"], item["operator"], item["source_mode"],
                   item["target_k"] - decision["context"]["n"], item["slice_seconds"])
            cell = cells[key]
            cell["offered"] += 1
            cell["positive_propensity"] += probability > 0
            if index == decision["selected_index"]:
                cell["selected"] += 1
                cell["executed"] += row["executed"]
                cell[row["observation"]] += 1
                if row["observation"] in {"observed_gain", "observed_zero"}:
                    observed_cases[key].add(row["input"])
    dimensions = ("profile", "operator", "source_mode", "target_gap", "slice_seconds")
    return {**summary, "cells": [dict(zip(dimensions, key, strict=True)) | dict(counts)
                                 | {"distinct_observed_inputs": len(observed_cases[key])}
                                 for key, counts in sorted(cells.items())]}


def _match(scores, names):
    valid_blocks = Counter((row["case"], row["seed"]) for row in scores if row["status"] == "valid")
    common = [row for row in scores if valid_blocks[row["case"], row["seed"]] == len(names)]
    return {"all": group_scores(scores, names), "common_valid": group_scores(common, names),
            "all_blocks": len(scores) // len(names), "common_valid_blocks": len(common) // len(names)}


def _recipe(phase):
    result = _public_recipe(phase)
    for arm, observed in zip(result["arms"], phase.provenance["arms"], strict=True):
        argv = observed["argv"]
        for key in ("profile", "conditioned-allowance", "stagnation-seconds", "late-guard-seconds",
                    "angle-misses", "final-pad-seconds", "team-threads"):
            option = "--" + key
            if option in argv:
                value = argv[argv.index(option) + 1]
                require(re.fullmatch(r"P[0-6]" if key == "profile" else r"[0-9]+(?:\.[0-9]+)?", value),
                        "unsafe public portfolio option")
                arm["options"][key] = value
        arm["shared_menu"] = "--shared-menu" in argv
    require(_label(result["profile"]) is not None, "unsafe public runtime profile")
    return result


def _witness(ref):
    # Digests and attempt IDs link to local evidence without reproducing paths or candidate bytes.
    return {key: ref[key] for key in ("alias", "n", "wa_interval_mm2", "budget_seconds", "arm", "seed", "attempt",
                                     "run_id", "code_commit", "ledger_sha256", "candidate_sha256", "phase") if key in ref}


def _phase(phase, permitted, prior, label):
    manifest = phase.manifest
    category = manifest["dataset_metadata"]["phase"]
    conditioned = category == "D1"
    wall = manifest["wall_seconds"]
    require(category in BUDGETS and wall == BUDGETS[category] and manifest["dataset"] == f"{DATASET} {category}"
            and manifest["dataset_metadata"]["conditioned"] is conditioned, "wrong campaign phase, budget or conditioning")
    require(phase.arms and all(_label(arm) for arm in phase.arms), "unsafe public arm ID")
    names = {arm: arm for arm in phase.arms}
    scores, witnesses = phase_scores(phase, permitted)
    table, actions, starting_layouts = [], [], {}
    by_arm, by_seed, by_stratum = defaultdict(list), defaultdict(list), defaultdict(list)
    tier = _budget_tier(wall)
    for row, score in zip(phase.rows, scores, strict=True):
        name = score["case"] + ".json"
        require(OFFICIAL.fullmatch(name) and row["case_id"] == score["case"] and score["stratum"] in STRATA,
                "case ID or stratum is outside the official registry")
        require(_label(row["status"]), "unsafe terminal status")
        prior_ref = prior[name].get(tier) if category in BKS_PHASES else None
        gap = prior_ref["n"] - score["n"] if prior_ref and score["status"] == "valid" else None
        score["gap_to_observed_bks"] = gap
        by_seed[str(row["seed"])].append(score)
        by_stratum[score["stratum"]].append(score)
        trace = _trace(phase, row)
        identity = {"phase": label, "stage": category, "input": name, "arm": score["arm"], "seed": score["seed"],
                    "run_id": row["run_id"], "attempt": row["attempt"], "status": score["status"],
                    "verified_n": score["n"] if score["status"] == "valid" else None}
        run_actions = list(_action_rows(trace, identity, score))
        actions.extend(run_actions)
        by_arm[score["arm"]].extend(run_actions)

        starting_n = None
        if conditioned:
            sources = [item["reported"] for item in trace if item["reported"]["event"] == "conditioned_source"
                       and item["reported"].get("outcome") == "verified"]
            require(len(sources) <= 1, "duplicate conditioned starting layout")
            if sources:
                starting_n = _count(sources[0].get("n"))
                starts = [item["reported"] for item in trace if item["reported"]["event"] == "verification"
                          and item["reported"].get("phase") == "conditioned_source"]
                digest = starts[0].get("header", {}).get("byte_sha256") if len(starts) == 1 else None
                if starting_n and digest is not None:
                    start = starting_n, digest
                    require(starting_layouts.setdefault(name, start) == start, "conditioned arms used different starting layouts")
            # The action comparison times only new work, excluding the donated incumbent.
            gains = [gain["seconds"] for gain in score["verified_gains"] or () if starting_n and gain["n"] > starting_n]
            score["gain_seconds"] = gains[0] if gains else None
            score["best_gain_seconds"] = gains[-1] if gains else None
            score["terminal_no_gain"] = row["wall_seconds"] - gains[-1] if gains else None
        next_kit_delta = score["n"] - starting_n if starting_n and score["status"] == "valid" else None
        require(next_kit_delta is None or next_kit_delta in (0, 1), "conditioned result differs from its exact next-kit quota")
        table.append({"phase": label, "stage": category, **readable_result(row, name, wall),
                      "stratum": score["stratum"], "wa_lower_mm2": str(score["wa"][0]), "wa_upper_mm2": str(score["wa"][1]),
                      "penalty": score["status"] != "valid", "verified_kits": identity["verified_n"],
                      "attempt": row["attempt"], "cpu_seconds": score["cpu_seconds"],
                      "working_set_bytes": score["working_set_bytes"],
                      "external_recheck_seconds": row.get("external_recheck_seconds"),
                      "external_recheck_cleanup_confirmed": row.get("external_recheck_cleanup_confirmed"),
                      "first_gain_seconds": score["gain_seconds"], "best_gain_seconds": score["best_gain_seconds"],
                      "trace_gain_chain": _label(row.get("trace_gain_chain")), "trace_truncated": _bool(row.get("trace_truncated")),
                      "gap_certified_kits": score["gap_certified"], "gap_prior_bks_kits": gap,
                      "conditioned_starting_kits": starting_n, "conditioned_new_kits": next_kit_delta,
                      "action_dispatches": sum(action["executed"] for action in run_actions)})

    attempt_statuses = Counter(_label(item["status"], "other") for item in records(phase.raw["attempts.jsonl"]))
    summary = {"stage": category, "conditioned": conditioned, "inputs": len(phase.cases), "seeds": manifest["seeds"],
               "outer_seconds": wall, "solver_seconds": manifest["solver_seconds"], "phase_hashes": phase.hashes,
               "match": _match(scores, names), "by_seed": {key: _match(subset, names) for key, subset in by_seed.items()},
               "by_stratum": {key: _match(subset, names) for key, subset in by_stratum.items()},
               "execution": {"attempt_statuses": attempt_statuses,
                             "solver_deadline_misses": sum(row["deadline_met"] is False for row in table),
                             "solver_cleanup_unconfirmed": sum(row["cleanup_confirmed"] is False for row in table),
                             "recheck_cleanup_unconfirmed": sum(row["external_recheck_cleanup_confirmed"] is False for row in table)},
               "actions": {arm: {"dispatched_by_operator": Counter(row["operator"] for row in by_arm[arm] if row["executed"]),
                                 "observations": Counter(row["observation"] for row in by_arm[arm]),
                                 "outcomes": Counter(row["outcome"] for row in by_arm[arm] if row["outcome"] is not None),
                                 "conditioned_start_reported": sum(row["arm"] == arm and row["conditioned_starting_kits"] is not None
                                                                   for row in table),
                                 "conditioned_next_kit": sum(row["arm"] == arm and row["conditioned_new_kits"] == 1 for row in table)}
                           for arm in names},
               "learning_support": _learning_support(actions)}
    witnesses = [_witness(dict(ref, alias=ref["alias"] + ".json", phase=label)) for ref in witnesses] if category in BKS_PHASES else []
    return summary, table, witnesses, actions


def close(workspace, output, phases):
    """Reconcile the selected complete phases, then publish one new local bundle."""
    private = (workspace / PRIVATE).resolve()
    output = output.resolve()
    require(not output.exists() and output != private and output.is_relative_to(private), "choose a new A5 private output directory")
    permitted = {row["sha256"]: {**row, "id": Path(row["input"]).stem} for row in load_locked(workspace).values()}
    prior_raw = read_bounded_file(workspace / PRIOR, JSON_LIMIT)
    old = object_document(prior_raw)["after"]
    require(old.keys() == {Path(record["input"]).name for record in permitted.values()}, "prior BKS uses a different development register")
    prior = {name: {tier: _witness(ref) for tier, ref in entries.items()} for name, entries in old.items()}
    summaries, recipes, results, refs, actions, seen = {}, {}, [], [], [], set()
    for spec in phases:
        label, delimiter, directory = spec.partition("=")
        require(delimiter and directory and _label(label) and label not in summaries, "expected distinct LABEL=COMPLETE_R0_DIRECTORY")
        path = Path(directory).resolve(strict=True)
        require(path not in seen, "duplicate R0 phase directory")
        seen.add(path)
        phase = read_phase(path, efficiency_datasets=tuple(f"{DATASET} {key}" for key in BUDGETS))
        summaries[label], table, witnesses, action_rows = _phase(phase, permitted, prior, label)
        recipes[label] = _recipe(phase)
        results.extend(table)
        refs.extend(witnesses)
        actions.extend(action_rows)
    require(bool(results), "expected at least one complete R0 phase")
    updated = bks_overlay(prior, refs, prior)
    for row in results:
        gap = None
        if row["stage"] in BKS_PHASES and row["status"] == "valid":
            witness = updated[row["input"]][_budget_tier(row["budget_seconds"])]
            gap = witness["n"] - row["kits"]
            require(gap >= 0, "BKS catalog omitted a valid terminal result")
        row["gap_updated_bks_kits"] = gap
    counts = {tier: {"witnesses": sum(tier in value for value in updated.values()),
                     "new_or_improved": sum(tier in value and (tier not in prior[name]
                                            or value[tier]["n"] > prior[name][tier]["n"]) for name, value in updated.items())}
              for tier in BKS_TIERS}

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".v064-export-", dir=output.parent) as scratch:
        pending = Path(scratch) / "evidence"
        pending.mkdir()
        _write(pending / "summary-public.json", {"version": 1, "phases": summaries, "observed_bks_tiers": counts})
        _write(pending / "benchmark-recipes.json", {"version": 1, "phases": recipes})
        _write(pending / "bks-overlay-private.json", {"version": 1, "prior_ledger_sha256": sha256(prior_raw).hexdigest(),
                                                       "before": prior, "after": updated})
        with (pending / "results.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, lineterminator="\n", fieldnames=list(results[0]))
            writer.writeheader()
            writer.writerows(results)
        with (pending / "actions-private.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
            for row in actions:
                stream.write(json.dumps(row, ensure_ascii=True, allow_nan=False) + "\n")
        require(not output.exists(), "output was created during the export")
        pending.rename(output)
    return len(results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--phase", action="append", required=True, metavar="LABEL=COMPLETE_R0_DIRECTORY")
    args = parser.parse_args()
    try:
        count = close(args.workspace.resolve(strict=True), args.output, args.phase)
    except (OSError, KeyError, TypeError, ValueError, sqlite3.Error) as exc:
        parser.exit(2, f"{exc}\n")
    print(f"Reconciled {count} terminal ADA-DO-04 runs.")


if __name__ == "__main__":
    main()
