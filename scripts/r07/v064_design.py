"""Lock official development cohorts and authentic conditioned witnesses for A5."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, parse
from adagraph_nest.r07.v06_registry import _read_verified, _run_directory
from adagraph_nest.r07.verifier import VERIFIER_VERSION
from v062_evidence import read_phase
from v063_campaign import CHECKOUT
from v063_conditioned_sources import _local, _source

STAGE = Path("experiments/V064/A5")
PREVIOUS = Path("experiments/V063/A3-A4")
DIAGNOSTICS = {
    326: "valid team-native source, cross-solver warm and archived verifier cutoff",
    130: "large layout and controlled A3 admission difference",
    495: "A3 verifier cleanup failure and a retrospectively valid next kit",
    700: "A3 outer deadline failure after a reported gain",
    232: "full-range intervention admitted an additional kit in A3",
    755: "historical matched cold and warm next-kit gain",
    98: "official large layout and remaining certified gap",
    229: "initially large terminal headroom in C3 development",
    147: "native persistent intervention admitted an additional kit in A3",
    205: "team-native outperformed the A3 component screen comparator",
    782: "historical negative persistent anytime case",
    409: "large mixed-pose layout and long-budget headroom",
    855: "early source with spare space and positive A3 conditioned evidence",
    592: "large source with replayed strict-geometry import",
    545: "plateau retained even at fresh 300 seconds",
}

DONOR_HINTS = {
    326: ("c4-team-admission", "team-native-hybrid-fit", 306331),
    205: ("c2-components", "team-native", 306321),
    409: ("c5-headroom", "hybrid-warm-angle", 306351),
    592: ("c0-reference", "cardinal-direct", 306301),
    855: ("c0-reference", "cardinal-direct", 306301),
}


def _read(path):
    return json.loads(path.read_bytes())


def _write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
                    encoding="ascii", newline="\n")


def _id(number):
    return f"set_{number:06d}"


def design():
    old = _read(CHECKOUT / PREVIOUS / "CASE_REGISTRY.json")
    cases = {row["id"]: row for row in old["cases"]}
    if len(cases) != 44 or any(row["split"] != "development" for row in cases.values()):
        raise ValueError("expected the prior 44-input development register")
    by_stratum = defaultdict(list)
    for name, row in cases.items():
        by_stratum[row["stratum"]].append(name)
    d1 = [_id(number) for number in DIAGNOSTICS]
    if not set(d1) <= cases.keys():
        raise ValueError("a diagnostic input is missing from the prior register")
    c3 = {name.removesuffix(".json") for name in old["cohorts"]["C3"]["cases"]}
    d2 = list(d1)
    for stratum in sorted(by_stratum):
        order = sorted(by_stratum[stratum], key=lambda name: (name not in c3, name))
        if not any(name in d2 for name in order):
            d2.append(order[0])
    while len(d2) < 24:
        unchosen = cases.keys() - set(d2)
        coverage = {s: sum(cases[n]["stratum"] == s for n in d2) for s in by_stratum}
        d2.append(min(unchosen, key=lambda n: (coverage[cases[n]["stratum"]], n not in c3, n)))
    used = set(d1) | set(d2)
    d3 = []
    for stratum in sorted(by_stratum):
        order = sorted(by_stratum[stratum], key=lambda name: (name in used, name not in c3, name))
        d3.extend(order[:3])
    while len(d3) < 32:
        d3.append(min(cases.keys() - set(d3), key=lambda name: (name in used, name not in c3, name)))
    if len(d1) != 15 or len(d2) != 24 or len(d3) != 32 or len(set(d3) - used) < 8:
        raise ValueError("insufficient development exposure separation or coverage")
    cohorts = {"D0": [_id(n) for n in (130, 232, 326, 495)], "D1": d1, "D2": d2, "D3": d3}
    return {
        "version": 1,
        "split": "development",
        "source": "ADA-DO-03 official 44-input registry",
        "cohorts": {phase: [cases[name]["input"] for name in names] for phase, names in cohorts.items()},
        "d1_roles": {cases[_id(number)]["input"]: role for number, role in DIAGNOSTICS.items()},
        "d2_d3_selection": ("D2 includes D1 and completes stratum coverage before filling 24 slots. "
                            "D3 takes up to three per stratum, preferring inputs absent from D1/D2, "
                            "then fills 32 slots. C3 membership then official name break ties."),
        "d3_unexposed_to_d1_d2": [cases[name]["input"] for name in d3 if name not in used],
        "cases": [cases[name] for name in sorted(cases)],
    }


def _phase_source(phase, row, upper):
    staged = _run_directory(phase.root, row)
    problem = parse(read_bounded_file(staged, MAX_INPUT_BYTES))
    kits, _, evidence = _read_verified(staged, row, problem, phase.manifest["wall_seconds"], VERIFIER_VERSION)
    raw = read_bounded_file(staged.parent / "verify-0001/candidate.json", MAX_OUTPUT_BYTES)
    token = read_bounded_file(staged.parent / "verify-0001/token.json", 4096)
    if (not 0 < kits < upper or sha256(raw).hexdigest() != evidence["candidate.json"]
            or sha256(token).hexdigest() != evidence["token.json"]):
        raise ValueError("source witness does not bind an exact positive incumbent and higher certified target")
    return raw, token, {
        "n": kits, "input_sha256": problem.source_sha256, "problem_digest": problem.problem_digest,
        "seed": row["seed"], "run": row["run"], "arm": row["arm_id"],
        "source_phase": phase.root.name, "source_ledger_sha256": phase.hashes["runs.jsonl"],
        "candidate_sha256": evidence["candidate.json"], "token_sha256": evidence["token.json"],
    }


def stage_d1(workspace, registry, target):
    private = (workspace / STAGE / "private").resolve()
    previous = (workspace / PREVIOUS / "private").resolve()
    if target.exists() or not target.is_relative_to(private):
        raise ValueError("choose a fresh private D1 source directory")
    phases = {name: read_phase(previous / name) for name in
              ("c3-integrated", "c2-components", "c4-team-admission", "c5-headroom", "c0-reference")}
    refs = _read(previous / "v063-case-refs.json")
    cases = {row["input"]: row for row in registry["cases"]}
    collection = {}
    for name in registry["cohorts"]["D1"]:
        case = cases[name]
        n = int(case["id"].removeprefix("set_"))
        upper = case["certified_upper"]
        hint = DONOR_HINTS.get(n, ("c3-integrated", "parent-hybrid-fit", 306331))
        phase = phases[hint[0]]
        eligible = [row for row in phase.rows if row["case_id"] == case["id"] and row["status"] == "valid"
                    and 0 < row["n"] < upper]
        matched = [row for row in eligible if row["arm_id"] == hint[1] and row["seed"] == hint[2]]
        if matched:
            collection[name] = _phase_source(phase, matched[0], upper)
            continue
        if eligible:
            row = min(eligible, key=lambda r: (r["arm_id"] != hint[1], r["seed"] != hint[2], r["run"]))
            collection[name] = _phase_source(phase, row, upper)
            continue
        raw, ref = _source(workspace, name, refs["cases"][name])
        token = read_bounded_file(_local(workspace, ref["token"]), 4096)
        if not 0 < ref["n"] < upper or sha256(token).hexdigest() != ref["token_sha256"]:
            raise ValueError("fallback source does not bind an eligible exact token")
        collection[name] = (raw, token, {key: ref[key] for key in ("n", "candidate_sha256", "token_sha256",
                                                                  "run", "arm", "phase") if key in ref})
    target.mkdir(parents=True)
    tokens = target / "tokens"
    tokens.mkdir()
    for name, (raw, token, _) in collection.items():
        (target / name).write_bytes(raw)
        (tokens / name).write_bytes(token)
    _write(target / "source-receipt-private.json", {"cases": {name: ref for name, (_, _, ref) in collection.items()}})
    return len(collection)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--conditioned", type=Path)
    args = parser.parse_args()
    try:
        ws = args.workspace.resolve(strict=True)
        registry = design()
        if args.registry.exists():
            if _read(args.registry) != registry:
                raise ValueError("an existing frozen A5 register differs")
        else:
            args.registry.parent.mkdir(parents=True, exist_ok=True)
            _write(args.registry, registry)
        print({key: len(value) for key, value in registry["cohorts"].items()},
              "outside D1/D2:", len(registry["d3_unexposed_to_d1_d2"]))
        if args.conditioned:
            print("Staged exact sources:", stage_d1(ws, registry, args.conditioned.resolve()))
    except (OSError, KeyError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
