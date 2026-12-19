"""Select controlled 120 s and headroom 300 s replays after a closed C3."""

import argparse
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from v061_measure import read
from v062_campaign import pin_json, require
from v062_evidence import read_phase
from v063_campaign import CHECKOUT, FROZEN, STAGE, TEAM_NATIVE, _case_ids


def _wa(row):
    return Fraction(row["wa_upper_mm2"])


def _deltas(phase, arm):
    baseline = {(row["case_id"], row["seed"]): row for row in phase.rows if row["arm_id"] == FROZEN}
    alternative = {(row["case_id"], row["seed"]): row for row in phase.rows if row["arm_id"] == arm}
    require(baseline and baseline.keys() == alternative.keys(), "comparison is missing matched rows")
    totals = defaultdict(Fraction)
    for key, row in baseline.items():
        totals[key[0]] += _wa(row) - _wa(alternative[key])
    return totals


def _phase(label, name, cases, arms, seed, *, controlled):
    return {"label": label, "phase": name, "cases": cases, "arms": list(dict.fromkeys(arms)), "seed": seed,
            "workers": 1 if controlled else 6, "profile": "controlled" if controlled else "throughput"}


def followup(workspace, output):
    private = (workspace / STAGE / "private").resolve()
    require(output.is_relative_to(private), "write the followup manifest within private campaign staging")
    c3 = read_phase(private / "c3-integrated")
    c2 = read_phase(private / "c2-components")
    registry = read(CHECKOUT / STAGE / "CASE_REGISTRY.json")
    require(c3.manifest["dataset_metadata"]["phase"] == "C3" and len(c3.manifest["seeds"]) == 2
            and c3.manifest["wall_seconds"] == 120 and c3.cases.keys() == set(_case_ids(registry, "C3"))
            and c2.manifest["dataset_metadata"]["phase"] == "C2" and c2.manifest["wall_seconds"] == 30,
            "unexpected frozen campaign population or budget")
    candidates = ["parent-hybrid-fit", "warm-hybrid", "hybrid-warm-angle", TEAM_NATIVE]
    totals = {arm: sum(_wa(row) for row in c3.rows if row["arm_id"] == arm) for arm in c3.arms}
    available = [arm for arm in candidates if arm in totals]
    require(FROZEN in totals and available, "C3 needs the frozen reference and at least one challenger")
    challenger = min(available, key=totals.__getitem__)
    deltas = _deltas(c3, challenger)
    best = max(deltas, key=lambda case: (deltas[case], case))
    worst = min(set(deltas) - {best}, key=lambda case: (deltas[case], case))
    phases = [_phase("c4-controlled", "C4", [best, worst],
                     (FROZEN, "parent-hybrid", "parent-hybrid-fit", challenger), c3.manifest["seeds"][0], controlled=True)]
    if TEAM_NATIVE in c2.arms:
        team_deltas = _deltas(c2, TEAM_NATIVE)
        team_case = max(team_deltas, key=lambda case: (team_deltas[case], case))
        if team_deltas[team_case] > 0:
            phases.append(_phase("c4-team", "C4", [team_case], (FROZEN, TEAM_NATIVE),
                                 c3.manifest["seeds"][0], controlled=True))
    phases.append(_phase("c5-headroom", "C5", _case_ids(registry, "C5"),
                         (FROZEN, challenger, "hybrid-warm-angle"), 306351, controlled=False))
    value = {
        "version": 1, "c3_commit": c3.manifest["code_commit"], "c3_ledger_sha256": c3.hashes["runs.jsonl"],
        "c2_ledger_sha256": c2.hashes["runs.jsonl"], "challenger": challenger,
        "c3_wa_upper_mm2": {arm: str(value) for arm, value in totals.items()}, "phases": phases,
    }
    pin_json(output, value)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = followup(args.workspace.resolve(strict=True), args.output.resolve())
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    print("Frozen followup for", result["challenger"], [phase["label"] for phase in result["phases"]])


if __name__ == "__main__":
    main()
