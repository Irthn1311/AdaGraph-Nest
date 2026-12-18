from collections import Counter
from contextlib import closing
from pathlib import Path
import json
import sqlite3

import pytest

from adagraph_nest.r07.problem import CONTRACT_VERSION
from adagraph_nest.r07.v05_bks import add_from_ledger
from adagraph_nest.r07.v06_registry import _encode
from adagraph_nest.r07.verifier import MODEL_ID, VERIFIER_VERSION
from scripts.r07 import v061_headroom as headroom
from test_v06_registry import INPUT, PROBLEM, case_record, digest, dump, make_row, write_ledger


ALIAS = "agn-0000000000000001"
UNSCHEDULED = "agn-0000000000000002"
CHALLENGER = "private-challenger-name"


@pytest.fixture
def frozen(tmp_path):
    case = case_record(tmp_path, ALIAS, INPUT)
    other = case_record(tmp_path, UNSCHEDULED, INPUT.replace(b"705", b"706"))
    manifest = tmp_path / "CASE_MANIFEST.json"
    dump(manifest, {"version": 1, "cases": [case, other], "long_case_ids": [ALIAS]})
    return case, manifest


def closed_phase(root, case, budget, observations):
    root.mkdir()
    arms = [{"id": name, "mode": "anytime", "argv": [name, "{seconds}"], "artifacts": {}} for name in observations]
    commit = "a" * 40
    limits = {"wall_seconds": budget, "cleanup_reserve_seconds": .35, "sample_working_set": True,
              "job_memory_limit_bytes": 10000}
    manifest = {"version": 1, "dataset": headroom.DATASET, "code_commit": commit, "setup": {},
                "order": {"strategy": "counterbalance", "seed": 7}, "seeds": [7], "cases": [case],
                "solver_seconds": budget - 1.25, "recheck_seconds": 24, "recheck_memory_limit_bytes": 8000,
                "arms": arms, **limits}
    pin = dump(root / "manifest.json", manifest)
    schedule_pin = dump(root / "schedule.json", [{"case_id": case["id"], "seed": 7,
                                                 "cpu_slot": 0, "arm_ids": list(observations)}])
    dump(root / "provenance.json", {"version": 1, "dataset": headroom.DATASET, "model_id": MODEL_ID,
                                     "verifier_version": VERIFIER_VERSION, "contract": CONTRACT_VERSION,
                                     "manifest_sha256": pin, "schedule_sha256": schedule_pin, "budget": limits,
                                     "code_commit": commit, "observed_git_head": commit, "r07_source_dirty": False,
                                     "solver_seconds": manifest["solver_seconds"], "arms": arms,
                                     "planned_runs": len(arms), "runtime_profile": {"core_class": "performance",
                                                                                    "slots": [[1, 1]]},
                                     "source_sha256": {"problem.py": "c" * 64, "verifier.py": "d" * 64},
                                     "python_executable_sha256": "b" * 64,
                                     "external_recheck_budget": {"seconds": 24, "memory_bytes": 8000}})
    rows = []
    for number, (arm, data) in enumerate(observations.items(), 1):
        n, gains = data
        folder, row = make_row(root, case, arm, number, n=n or 0)
        identifier = json.dumps([pin, case["id"], 7, arm], separators=(",", ":")).encode("ascii")
        row.update(run_id=digest(identifier), block=0, cpu_slot=0, workers_requested=1, efficiency_class=1,
                   requested_job_affinity_mask=1, runner_job_affinity_mask=1, attempt=1, wall_seconds=budget - 1,
                   started_at=400)
        if n is None:
            row.update(status="nonzero_exit", verified_n=None, verdict=None, n=0, returncode=2)
        elif gains is not None:
            events, reported = [], []
            previous = 0
            for index, (time, after) in enumerate(gains, 1):
                gain = {"action_id": index, "n_before": previous, "n_after": after,
                        "outer_elapsed_seconds": time, "solver_elapsed_seconds": time, "action_elapsed_seconds": None}
                body = {"event": "verification", "outcome": "committed", "b_before": previous, "b_after": after,
                        "at": 400 + time, "header": {"byte_sha256": row["output_sha256"]}}
                events.append({"reported": body, **{k: v for k, v in gain.items() if k not in ("n_before", "n_after")}})
                reported.append(gain)
                previous = after
            events.append({"reported": {"event": "final", "n": n, "byte_sha256": row["output_sha256"]}})
            path = folder / "timeline.jsonl"
            write_ledger(path, events)
            row.update(timeline_sha256=digest(path.read_bytes()), trace_gain_chain="consistent",
                       gain_trajectory_reported=reported)
        rows.append(row)
        dump(folder / "result.json", row)
    write_ledger(root / "attempts.jsonl", rows)
    write_ledger(root / "runs.jsonl", rows)
    summary = {"status": "complete", "active_runs": 0, "planned_inputs": 1, "completed_inputs": 1,
               "planned_runs": len(rows), "completed_runs": len(rows),
               "status_counts": Counter(row["status"] for row in rows)}
    dump(root / "summary.json", summary)
    dump(root / "progress.json", summary)
    with closing(sqlite3.connect(root / "checkpoint.sqlite3")) as db, db:
        db.execute("CREATE TABLE attempts (run INTEGER, attempt INTEGER, row TEXT, terminal INTEGER)")
        db.executemany("INSERT INTO attempts VALUES (?,?,?,1)", [
            (row["run"], row["attempt"], _encode(row).decode("ascii")) for row in rows
        ])
    return root


def test_separate_horizons_reported_checkpoint_and_bks_ties(tmp_path, frozen):
    case, manifest = frozen
    control = headroom.CONTROL
    short = closed_phase(tmp_path / "ablation30", case, 30, {control: (2, [(5, 2)]), CHALLENGER: (3, [(10, 3)])})
    fresh = closed_phase(tmp_path / "horizon120", case, 120, {control: (3, [(10, 3)]), CHALLENGER: (3, [(20, 3)])})
    long = closed_phase(tmp_path / "horizon300", case, 300,
                        {control: (4, [(12, 3), (200, 4)]), CHALLENGER: (3, [(10, 1), (120, 2), (170, 3)])})
    index = tmp_path / "bks-index-private.json"
    capsule = add_from_ledger(tmp_path / "bks", fresh / "runs.jsonl", run_id=2, tier="120s")
    source = json.loads((fresh / "runs/000002/result.json").read_bytes())
    dump(index, {"problems": {PROBLEM.problem_digest: {"entries": {"120s": {
        "capsule": capsule.relative_to(tmp_path).as_posix(), "capsule_sha256": digest(capsule.read_bytes()),
        "solution_sha256": source["output_sha256"], "input_sha256": case["sha256"], "n": 3,
        "seed": 7, "wall_budget_s": 120,
    }}}}})
    old_index = index.read_bytes()
    out = tmp_path / "reports"
    private, public = headroom.write(out, [long, short, fresh], manifest, index)
    assert index.read_bytes() == old_index
    assert len(private["cases"]) == 2
    assert private["cases"][UNSCHEDULED]["L"] is None
    case_results = private["cases"][ALIAS]
    assert case_results["L"] == 4 and case_results["U_minus_L"] == 0
    short_tier, long_tier = (case_results["tiers"][key] for key in ("le120", "long"))
    assert short_tier["bks"] == 3 and len(short_tier["ties"]) == 4
    assert short_tier["historical_best"]["bks"] == 3
    assert long_tier["bks"] == 4 and long_tier["proven_optimal_in_r07"]
    assert long_tier["upper_minus_bks"] == 0
    for address, ref in private["references_by_sha256"].items():
        assert digest(_encode(ref)) == address
        assert ref["budget_seconds"] in (30, 120, 300)
        assert ref["clock"] == "outer_wall_run_elapsed" and ref["verifier"] == VERIFIER_VERSION
    points = {row["arm"]: row for row in private["runs"] if row["treatment"] == headroom.CHECKPOINT}
    assert points[CHALLENGER]["n"] == 2 and points[CHALLENGER]["best_gain_seconds"] == 120
    assert points[CHALLENGER]["L"] is None and points[CHALLENGER]["terminal_no_gain_seconds"] == 0
    assert any(pair["scope"] == "fresh_120_vs_reported_checkpoint"
               and pair["matched_available"]["kit_delta_right_minus_left"] == -1
               and pair["both_independent_finals"]["pairs"] == 0 for pair in public["paired"])
    public_raw = (out / "headroom-summary.json").read_text()
    assert ALIAS not in public_raw and CHALLENGER not in public_raw and str(Path(short)) not in public_raw
    assert case["sha256"] not in public_raw
    assert json.loads(public_raw) == public


def test_failed_run_valid_empty_and_missing_checkpoint_are_distinct(tmp_path, frozen):
    case, manifest = frozen
    short = closed_phase(tmp_path / "horizon300", case, 300, {headroom.CONTROL: (0, []), CHALLENGER: (None, None)})
    private, public = headroom.build([short], manifest, None)
    observed = {row["arm"]: row for row in private["runs"] if row["treatment"] == "fresh_300"}
    assert observed[headroom.CONTROL]["verified_n"] == 0
    assert observed[CHALLENGER]["verified_n"] is None and observed[CHALLENGER]["wa_interval_mm2"] == ["9000000"] * 2
    assert private["cases"][ALIAS]["tiers"]["long"]["bks"] == 0
    paired = [pair for pair in public["paired"] if pair["scope"] == "within_300_reported_prefix_vs_independent_final"]
    assert sorted(pair["left_unavailable"] for pair in paired) == [0, 1]


@pytest.mark.parametrize("damage,match", [
    ("summary.json", "not closed"), ("runs.jsonl", "stale runs.jsonl"), ("token.json", "recheck token.json SHA"),
])
def test_refuses_open_stale_or_bad_receipt(tmp_path, frozen, damage, match):
    case, manifest = frozen
    root = closed_phase(tmp_path / "ablation30", case, 30,
                        {headroom.CONTROL: (2, [(6, 2)]), CHALLENGER: (1, [(5, 1)])})
    if damage == "summary.json":
        (root / damage).unlink()
    else:
        path = root / damage if damage == "runs.jsonl" else root / "runs/000001/verify-0001/token.json"
        path.write_bytes(b"")
    out = tmp_path / "no-output"
    with pytest.raises(ValueError, match=match):
        headroom.write(out, [root], manifest, None)
    assert not out.exists()


def test_missing_clock_with_valid_final_has_no_trace_checkpoint(tmp_path, frozen):
    case, manifest = frozen
    root = closed_phase(tmp_path / "horizon300", case, 300,
                        {headroom.CONTROL: (2, None), CHALLENGER: (3, [(121, 3)])})
    private, _ = headroom.build([root], manifest, None)
    trace_rows = [row for row in private["runs"] if row["treatment"] == headroom.CHECKPOINT]
    assert len(trace_rows) == 1 and trace_rows[0]["n"] == 0
    assert private["cases"][ALIAS]["tiers"]["le120"]["bks"] is None
