"""Run or resume the matched A5 stages from a pinned Windows worktree."""

import argparse
from collections import defaultdict
from fractions import Fraction
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

from adagraph_nest.r07.v06_parallel import run_benchmark
from v061_measure import read, sha
from v062_campaign import CHECKOUT, pin_json
from v064_campaign import ANGLE, FROZEN_DIRECT, FROZEN_TEAM, PARENT, freeze
from v064_design import STAGE

STAGES = ("D0", "D1", "D2", "D3", "D4")
TEAM = ("team-improved", FROZEN_TEAM)
ADAPTIVE = ("portfolio-stagnation", "portfolio-geometry", "portfolio-adaptive")
REFERENCE_WA_MM2 = Fraction(9_000_000)


def _score(row):
    if row["status"] != "valid":
        return REFERENCE_WA_MM2
    return Fraction(row["wa_upper_mm2"])


def _rows(directory):
    summary = read(directory / "summary.json")
    rows = [json.loads(line) for line in (directory / "runs.jsonl").read_bytes().splitlines() if line]
    if summary["status"] != "complete" or not len(rows) == summary["completed_runs"] == summary["planned_runs"]:
        raise ValueError(f"stage is incomplete: {directory.name}")
    blocks = defaultdict(dict)
    for row in rows:
        block = blocks[row["case_id"], row["seed"]]
        arm = row["arm_id"]
        if arm in block:
            raise ValueError(f"duplicate terminal arm in {directory.name}")
        block[arm] = row
    return blocks


def _shortlist(directory):
    blocks = _rows(directory)
    scores = defaultdict(list)
    for block in blocks.values():
        for arm, row in block.items():
            scores[arm].append(row)
    totals = {}
    for arm, rows in scores.items():
        if len(rows) != len(blocks):
            raise ValueError(f"D2 does not have matched coverage for {arm}")
        totals[arm] = (sum(map(_score, rows)), sum(row["status"] != "valid" for row in rows))

    best_team = min(TEAM, key=totals.__getitem__)
    best_portfolio = min(ADAPTIVE, key=totals.__getitem__)
    arms = [PARENT, ANGLE, best_team, best_portfolio, "direct-reliable"]
    if totals["nestcore"] < totals[best_team]:
        arms.append("nestcore")
    if totals["portfolio-fixed"] < min(totals[best_portfolio], totals[PARENT], totals[ANGLE]):
        arms.append("portfolio-fixed")
    return {
        "basis": "D2 total WA with failure penalties, then terminal failure count, then declared panel order",
        "source_runs_sha256": sha(directory / "runs.jsonl"),
        "scores": {arm: {"wa_upper_mm2": str(wa), "failed_runs": failures}
                   for arm, (wa, failures) in totals.items()},
        "team": best_team, "adaptive": best_portfolio, "d3_arms": arms,
    }


def _controlled_cases(directory, team, adaptive):
    rows = _rows(directory)
    by_case = defaultdict(list)
    for (case, _), block in rows.items():
        by_case[case].append(block)

    def delta(case, challenger):
        return sum(_score(block[challenger]) - _score(block[PARENT]) for block in by_case[case])

    remaining = set(by_case) - {"set_000495", "set_000700", "set_000326"}
    chosen = {"historical_team_admission": "set_000326"}
    for label, arm, sign in (("team_best_pair", team, 1), ("portfolio_best_pair", adaptive, 1),
                             ("portfolio_worst_pair", adaptive, -1)):
        case = min(remaining, key=lambda item: (sign * delta(item, arm), item))
        chosen[label] = case
        remaining.remove(case)
    return chosen


def _options(workspace, private, phase, label, *, cases=None, arms=None, seeds=None):
    return SimpleNamespace(
        workspace=workspace, output=private / f"{label}.json", phase=phase, case=cases, arm=arms, seed=seeds,
        registry=None, input_root=None, a1_checkout=None, search_checkout=None, team_checkout=None,
        verifier_library=workspace / "artifacts/v062-verifier/agn_v062_verifier.dll",
        warm_binary=workspace / "experiments/V062/a2-warm-build-final/v062_warm.exe",
        old_team_binary=workspace / "experiments/V063/A3-A4/private/team-native-build/sota_solver.exe",
        team_binary=private / "team-native-build-v064/v064_team_khoa_v4.exe",
        nestcore_binary=private / "nestcore/nestcore-v064.exe",
        sources=private / "d1-sources", profile_admission=False,
    )


def _run(args, private, phase, label, **selection):
    options = _options(args.workspace, private, phase, label, **selection)
    inputs, arms, seeds = freeze(options)
    result = private / label
    if (result / "summary.json").is_file() and read(result / "summary.json")["status"] == "complete":
        if (result / "manifest.json").read_bytes() != options.output.read_bytes():
            raise ValueError(f"completed manifest mismatch in {label}")
        _rows(result)
        return result
    workers = 1 if phase == "D4" else args.workers
    print(f"{label}: {inputs} inputs, {arms} arms, {seeds} seeds, {workers} P-core slots", flush=True)
    summary = run_benchmark(
        options.output, result, profile="controlled" if phase == "D4" else "throughput",
        workers=workers, slots_count=workers, core_class="performance",
        host_lock=args.workspace / "experiments/v06-benchmark.lock",
        acknowledge_cleanup=label in args.cleanup_audited,
    )
    print(json.dumps(summary, allow_nan=False), flush=True)
    if summary["status"] != "complete":
        raise ValueError(f"{label} stopped with {summary['status']}")
    return result


def _qualify_d0(directory):
    blocks = _rows(directory)
    if any(row["status"] != "valid" or row["deadline_met"] is not True or row["cleanup_confirmed"] is not True
           for block in blocks.values() for row in block.values()):
        raise ValueError("D0 gate requires valid outputs, deadline compliance and confirmed cleanup")
    for arm in ("direct-reliable", "team-improved", "portfolio-stagnation"):
        effective = False
        for block in blocks.values():
            root = Path(block[arm]["stdout_path"]).parent / "work"
            effective |= any(read(p)["effective_variant"] == "hybrid-fit"
                             for p in root.glob("a5-action-*/admission-*/verifier-native.json"))
        if not effective:
            raise ValueError(f"D0 has no confirmed hybrid-fit verifier execution for {arm}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--start", choices=STAGES, default="D0")
    parser.add_argument("--stop-after", choices=STAGES, default="D4")
    parser.add_argument("--workers", type=int, choices=range(1, 7), default=6)
    parser.add_argument("--cleanup-audited", action="append", default=[])
    args = parser.parse_args()
    args.workspace = args.workspace.resolve(strict=True)
    start, stop = STAGES.index(args.start), STAGES.index(args.stop_after)
    if start > stop:
        parser.error("start is after stop-after")
    if Path.cwd().resolve() != CHECKOUT.resolve():
        parser.error("run from the pinned runner checkout")
    os.environ.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", RAYON_NUM_THREADS="1")
    private = args.workspace / STAGE / "private"
    try:
        if start == 0:
            _qualify_d0(_run(args, private, "D0", "d0-qualified"))
        else:
            _qualify_d0(private / "d0-qualified")
        if start <= 1 <= stop:
            _run(args, private, "D1", "d1-conditioned")
        if start <= 2 <= stop:
            _run(args, private, "D2", "d2-components")
        if stop >= 3:
            selection = _shortlist(private / "d2-components")
            pin_json(private / "d3-selection.json", selection)
            if start <= 3:
                _run(args, private, "D3", "d3-integrated", arms=selection["d3_arms"])
        if stop == 4:
            cases = _controlled_cases(private / "d3-integrated", selection["team"], selection["adaptive"])
            pin_json(private / "d4-selection.json", cases)
            arms = [PARENT, ANGLE, selection["team"], selection["adaptive"], "direct-reliable"]
            _run(args, private, "D4", "d4-controlled", arms=arms, cases=list(cases.values()))
            _run(args, private, "D4", "d4-deadline", arms=[FROZEN_DIRECT, PARENT, "direct-reliable"],
                 cases=["set_000495", "set_000700"], seeds=[306333])
    except (OSError, ValueError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
