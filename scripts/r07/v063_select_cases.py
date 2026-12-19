"""Freeze A3/A4 development cohorts or resolve their archived replay sources offline."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
import re

from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.verifier import VERIFIER_VERSION
from adagraph_nest.r07.v06_registry import _read_verified, _run_directory

from v061_headroom import landscape_phase
from v061_measure import read, rows, sha
from v062_campaign import A1, CHECKOUT, indexed_a1, load_locked, require

A2 = Path("experiments/V062/A2")
REFERENCE = "cardinal-direct"
A1_REPLAY_PHASES = {"horizon120": 120, "horizon120-ladder": 120, "horizon300": 300}
REPLAY_PHASES = {"b2-team": 120, **A1_REPLAY_PHASES}
C1_ANCHORS = {
    "set_000326.json": "Persistent +4 vs A1 on the B3 seed; B2 cache regression.",
    "set_000592.json": "Persistent ties A1 and cold in B3; strict repair and cutoff replay.",
    "set_000755.json": "B3 full-movable cleanup failure; persistent +1 vs A1.",
    "set_000782.json": "Persistent -1 vs A1 and cold in B3.",
    "set_000359.json": "Strict repair exhausted trim cap on a 340-piece archived layout.",
    "set_000855.json": "Strict repair and partial-seed regressions at k=5; two conditioned sources.",
    "set_000382.json": "B2 near-bound lost one kit against the same-seed Cardinal-Direct control.",
    "set_000205.json": "B2 frozen v0.6 terminal timeout; clean A1 source available.",
    "set_000726.json": "Archived B1 coordinator cutoff candidate subsequently verified at k=6.",
}
C2_ANCHORS = {"set_000326.json", "set_000782.json", "set_000592.json", "set_000205.json"}
C4_PROPOSED = {
    "set_000326.json": "Warm positive and cache loss.",
    "set_000782.json": "Warm negative.",
    "set_000755.json": "Full-movable cleanup regression.",
    "set_000382.json": "Near-bound loss.",
    "set_000205.json": "Outer cutoff regression.",
    "set_000095.json": "Original B4 replay; lower-complexity shape.",
    "set_000583.json": "Original B4 replay; high vertex count.",
}
C5_PROPOSED = {
    "set_000755.json": "A1 fresh 300 s gained five vs its same-seed fresh 120 s.",
    "set_000855.json": "A1 fresh 300 s gained after 120 s; B2 later found a fresh k=10.",
    "set_000326.json": "Nine kits below its B2 certified upper.",
    "set_000382.json": "Eight kits below the B2 upper; same counts in A1 fresh 120/300 s.",
    "set_000545.json": "Long B2 terminal plateau with four kits of certificate headroom.",
    "set_000409.json": "Largest B2 reference layout by placement count.",
}


def read_pool(workspace):
    locked = load_locked(workspace)
    pool = {Path(case["input"]).name: case for case in locked.values()}
    path = CHECKOUT / A2 / "CASE_REGISTRY.json"
    registry = read(path)
    cases = {row["input"]: row for row in registry["cases"]}
    require(registry["split"] == "development" and len(cases) == len(registry["cases"]) == 44
            and cases.keys() == pool.keys(), "A2 public and A1 locked development names differ")
    for name, row in cases.items():
        require(re.fullmatch(r"set_[0-9]{6}\.json", name) and row["id"] == Path(name).stem
                and all(row[key] == pool[name]["metadata"][key]
                        for key in ("stratum", "role", "long_horizon")), f"{name}: locked case mismatch")
    return pool, cases


def a2_runs(workspace, phase_names=None):
    index = read(CHECKOUT / A2 / "EXPERIMENT_LEDGER/evidence-index.json")["phase_sources"]
    for name in sorted(index if phase_names is None else phase_names):
        root = workspace / A2 / "private" / name
        path = root / "runs.jsonl"
        pin = index[name]
        require(sha(path) == pin["hashes"]["runs.jsonl"], f"A2 {name}: run ledger pin differs")
        ledger = rows(path)
        require(len(ledger) == pin["rows"], f"A2 {name}: incomplete terminal ledger")
        yield name, root, ledger


def join(ledger, pool, *, phase):
    by_digest = {case["sha256"]: (name, case) for name, case in pool.items()}
    seen = set()
    for row in ledger:
        require(row["split"] == "development", f"{phase}: non-development row")
        if phase == "factorial12" and row["input_sha256"] not in by_digest:
            continue  # The A1 fixed-target pilot used ten official inputs outside the locked 44.
        name, case = by_digest[row["input_sha256"]]
        key = name, row["arm_id"], row["seed"]
        require(key not in seen and Path(row["source_input_path"]).name == name
                and row["case_id"] in (case["id"], Path(name).stem)
                and row["problem_digest"] == case["metadata"]["problem_digest"],
                f"{phase}: duplicate or mismatched row for {name}")
        seen.add(key)
        yield name, row


def candidates(workspace, pool, public_cases):
    a1_labels = defaultdict(list)
    a2_labels = defaultdict(list)
    baseline = {}
    for phase, _, ledger in indexed_a1(workspace / A1):
        for name in {name for name, _ in join(ledger, pool, phase=phase)}:
            a1_labels[name].append(phase)
    for phase, _, ledger in a2_runs(workspace):
        for name, row in join(ledger, pool, phase=phase):
            if phase not in a2_labels[name]:
                a2_labels[name].append(phase)
            if phase == "b2-team" and row["arm_id"] == REFERENCE:
                require(row["seed"] == 206211 and row["status"] == "valid"
                        and row["trace_gain_chain"] == "consistent" and not row["trace_truncated"],
                        f"{name}: B2 reference timeline is unusable")
                baseline[name] = row
    require(baseline.keys() == {name for name, row in public_cases.items() if row["b2_selected"]},
            "B2 reference coverage differs from the A2 register")
    cases = {}
    for name, row in sorted(public_cases.items()):
        fields = pool[name]["metadata"]
        upper = fields["judge_model_combined_upper_bound"]
        signal = None
        if name in baseline:
            run = baseline[name]
            best = run["time_to_last_gain_outer_seconds_reported"]
            n = run["verified_n"]
            require(0 < n <= upper and 0 <= best <= run["wall_seconds"], f"{name}: bad timing or bound")
            signal = {"kits": n, "placements": n * fields["kit_pieces"], "certified_gap": upper - n,
                      "terminal_no_gain_seconds": run["wall_seconds"] - best}
        cases[name] = {"id": row["id"], "input": name, "split": "development", "family": pool[name]["family"],
                       "stratum": row["stratum"], "a1_role": row["role"],
                       "a1_indexed_phases": sorted(a1_labels[name]), "a2_scored_phases": sorted(a2_labels[name]),
                       "certified_upper": upper, "kit_pieces": fields["kit_pieces"],
                       "vertices_with_multiplicity": fields["vertices_with_multiplicity"], "b2_reference": signal}
    return cases


def exposure(case):
    a1 = "horizon120" in case["a1_indexed_phases"]
    b2 = case["b2_reference"] is not None
    return f"{'A1' if a1 else 'no-A1'} / {'B2' if b2 else 'no-B2'}"


def choose_cohorts(cases):
    c1 = dict(C1_ANCHORS)
    for field, count, reason, direction in (
        ("terminal_no_gain_seconds", 2, "Longest remaining B2 terminal plateaus.", -1),
        ("certified_gap", 1, "Largest remaining B2 certificate gap.", -1),
        ("placements", 1, "Largest remaining B2 reference layout.", -1),
        ("vertices_with_multiplicity", 1, "Highest remaining multiplicity-weighted vertex count in B2.", -1),
        ("certified_gap", 1, "Smallest remaining B2 certificate gap.", 1),
    ):
        available = [name for name, case in cases.items() if case["b2_reference"] and name not in c1]

        def order(name):
            case = cases[name]
            value = (case if field == "vertices_with_multiplicity" else case["b2_reference"])[field]
            return direction * value, name

        c1.update({name: reason for name in sorted(available, key=order)[:count]})

    by_stratum = defaultdict(list)
    for name, case in cases.items():
        by_stratum[case["stratum"]].append(name)
    c2, c3 = [], []
    for stratum, names in sorted(by_stratum.items()):
        b2_names = [name for name in names if cases[name]["b2_reference"]]
        b2 = min(b2_names, key=lambda name: (name not in C2_ANCHORS, name in c1,
                                             bool(cases[name]["a1_indexed_phases"]), name))
        other = min((name for name in names if name != b2),
                    key=lambda name: (name in b2_names, name in c1, bool(cases[name]["a1_indexed_phases"]), name))
        c2.extend((b2, other))
    extra_strata = sorted(by_stratum, key=lambda key: (-len(by_stratum[key]), key))[:2]
    for stratum, names in sorted(by_stratum.items()):

        def order(name):
            case = cases[name]
            return (case["b2_reference"] is not None, bool(case["a1_indexed_phases"]),
                    len(case["a2_scored_phases"]), name in c1, name in c2, case["a1_role"] != "stratified", name)

        c3.extend(sorted(names, key=order)[:3 + (stratum in extra_strata)])

    return {
        "C1": ("frozen", "Diagnostic and conditioned: named outcomes, then extreme B2 observations.", c1),
        "C2": ("frozen", "Component ablation: two per stratum, one B2 anchor and one outside B2 where available.",
               dict.fromkeys(c2)),
        "C3": ("frozen", "Integrated fresh 120 s: at least three per stratum, prioritizing lower indexed exposure.",
               dict.fromkeys(c3)),
        "C4": ("proposed", "Controlled replay: single physical P-core.", C4_PROPOSED),
        "C5": ("proposed", "Fresh 300 s headroom investigation.", C5_PROPOSED),
    }


def freeze(workspace):
    pool, public_cases = read_pool(workspace)
    cases = candidates(workspace, pool, public_cases)
    groups = {}
    for key, (status, design, selection) in choose_cohorts(cases).items():
        selected = sorted(selection)
        require(set(selected) <= cases.keys(), f"{key}: selection left the locked development pool")
        groups[key] = {"state": status, "design": design, "cases": selected,
                       "reasons": {name: selection[name] for name in selected if selection[name]},
                       "strata": dict(sorted(Counter(cases[name]["stratum"] for name in selected).items())),
                       "indexed_exposure": dict(sorted(Counter(exposure(cases[name]) for name in selected).items()))}
    overlap = {f"{left}/{right}": sorted(set(groups[left]["cases"]) & set(groups[right]["cases"]))
               for left, right in combinations(groups, 2)}
    return {"version": 1, "split": "development", "source": (A2 / "CASE_REGISTRY.json").as_posix(),
            "exposure_definition": "A1 = indexed fresh horizon120. B2 = indexed A2 b2-team. Other historical "
                                   "and diagnostic exposures may exist. C1-C3 are development.",
            "cohorts": groups, "overlap": overlap, "cases": list(cases.values())}


def relative(workspace, path):
    return path.resolve(strict=True).relative_to(workspace).as_posix()


def replay_ref(workspace, phase, root, row, problem, budget):
    require(row["split"] == "development" and row["status"] == "valid", "source row is outside valid development")
    stage = _run_directory(root, row)
    n, wa, hashes = _read_verified(stage, row, problem, budget, VERIFIER_VERSION)
    stdout = (root / row["stdout_path"]).resolve(strict=True)
    require(stdout == stage.parent / "stdout.bin" and sha(stdout) == hashes["candidate.json"],
            f"{phase} run {row['run']}: original stdout does not match the verified bytes")
    recheck = stage.parent / "verify-0001"
    return {"phase": phase, "arm": row["arm_id"], "seed": row["seed"], "n": n,
            "wa_interval_mm2": list(map(str, wa)), "outer_budget_seconds": budget,
            "run": row["run"], "attempt": row["attempt"], "ledger": relative(workspace, root / "runs.jsonl"),
            "staged_input": relative(workspace, stage), "stdout": relative(workspace, stdout),
            "candidate": relative(workspace, recheck / "candidate.json"), "token": relative(workspace, recheck / "token.json"),
            "candidate_sha256": hashes["candidate.json"], "token_sha256": hashes["token.json"]}


def historical_ref(workspace, witness, problem, cached_phases):
    phase = witness["phase"]
    require(witness["source"] == "historical_landscape_receipt"
            and re.fullmatch(r"V0[3-6]/[A-Za-z0-9_-]+", phase)
            and not re.search(r"holdout|heldout", phase, flags=re.I), "unsupported historical witness")
    root = (workspace / "experiments" / phase).resolve(strict=True)
    require(root.is_relative_to(workspace / "experiments"), "historical phase leaves the workspace archive")
    if phase not in cached_phases:
        cached_phases[phase] = landscape_phase(root)
    manifest, _, _, ledger_hash, ledger = cached_phases[phase]
    row = ledger[witness["run"]]
    budget = manifest["wall_seconds"]
    require(row["split"] == "development" and row["status"] == "valid" and row["target_k"] is None
            and row["input_sha256"] == witness["input_sha256"] == problem.source_sha256
            and row["problem_digest"] == witness["problem_digest"] == problem.problem_digest
            and ledger_hash == witness["ledger_sha256"] and budget == witness["budget_seconds"] <= 120
            and (row["arm_id"], row["seed"], row["attempt"]) == (witness["arm"], witness["seed"], witness["attempt"]),
            "historical witness disagrees with its ledger")
    ref = replay_ref(workspace, phase, root, row, problem, budget)
    require(ref["n"] == witness["n"] and ref["candidate_sha256"] == witness["artifact_sha256"]
            and ref["token_sha256"] == witness["receipt_sha256"]["token.json"], "historical receipt pin differs")
    return ref


def case_references(workspace, registry, cohort):
    pool, _ = read_pool(workspace)
    require(registry["version"] == 1 and registry["split"] == "development", "wrong registry scope")
    names = [case["input"] for case in registry["cases"]] if cohort is None else registry["cohorts"][cohort]["cases"]
    require(names and len(set(names)) == len(names) and set(names) <= pool.keys(), "cases are outside the locked pool")
    problems = {name: parse(Path(pool[name]["input"]).read_bytes()) for name in names}
    refs = defaultdict(list)
    a1 = ((phase, root, ledger) for phase, root, ledger in indexed_a1(workspace / A1)
          if phase in A1_REPLAY_PHASES)
    archives = [*a2_runs(workspace, {"b2-team"}), *a1]
    for phase, root, ledger in archives:
        for name, row in join(ledger, pool, phase=phase):
            if name not in problems or row["status"] != "valid" or row["n"] == 0:
                continue
            if phase in ("b2-team", "horizon300") and row["arm_id"] != REFERENCE:
                continue
            refs[name].append(replay_ref(workspace, phase, root, row, problems[name], REPLAY_PHASES[phase]))

    overlay = workspace / A2 / "private/evidence-final/bks-overlay-private.json"
    pin = read(CHECKOUT / A2 / "EXPERIMENT_LEDGER/evidence-index.json")["private_bks_sha256"]
    require(sha(overlay) == pin, "historical witness overlay pin differs")
    witnesses = read(overlay)["after"]
    cache, output = {}, {}
    for name, problem in sorted(problems.items()):
        sources = refs[name]  # B2 A1 first, then the archived A1 fresh runs, then historical fallback.
        eligible = [i for i, ref in enumerate(sources) if ref["outer_budget_seconds"] <= 120]
        if not eligible:
            eligible = [len(sources)]
            sources.append(historical_ref(workspace, witnesses[name]["terminal_le_120s"], problem, cache))
        preferred = min(eligible, key=lambda i: (sources[i]["arm"] != REFERENCE, i))
        output[name] = {"id": Path(name).stem, "input": relative(workspace, Path(pool[name]["input"])),
                        "input_sha256": problem.source_sha256, "problem_digest": problem.problem_digest,
                        "preferred_source_index": preferred, "sources": sources}
    return {"version": 1, "split": "development", "path_base": "workspace", "cohort": cohort, "cases": output}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new JSON destination")
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("freeze")
    refs = subs.add_parser("refs", help="write a local path and digest map from a frozen register")
    refs.add_argument("--registry", type=Path, required=True)
    refs.add_argument("--cohort", choices=("C1", "C2", "C3", "C4", "C5"))
    args = parser.parse_args(argv)
    try:
        workspace = args.workspace.resolve(strict=True)
        document = (freeze(workspace) if args.command == "freeze"
                    else case_references(workspace, read(args.registry), args.cohort))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(document, ensure_ascii=False, indent=2) + "\n")
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
