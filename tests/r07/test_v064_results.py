from collections import Counter
import csv
import json
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

import pytest

from adagraph_nest.r07.benchmark import _solver_trace
from adagraph_nest.r07.problem import CONTRACT_VERSION
from adagraph_nest.r07.verifier import MODEL_ID, VERIFIER_VERSION
from test_v06_registry import INPUT, case_record, digest, dump, make_row, write_ledger

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts/r07"
sys.path.insert(0, str(SCRIPTS))
try:
    import v064_results as results
finally:
    sys.path.remove(str(SCRIPTS))


PRIVATE_MARKER = "C:/private-witness-location"


def _decision():
    return {"profile": "P5", "context": {"n": 0, "upper": 4, "seconds_remaining": 8.0},
            "menu": [{"operator": name, "target_k": 2, "slice_seconds": 5, "source_mode": "cold"}
                     for name in ("direct", "team")],
            "selected_index": 1, "propensity": 0.25, "action_probabilities": [0.75, 0.25],
            "reason": "test-choice"}


def _build_phase(root, case, stage, sizes):
    root.mkdir()
    wall = results.BUDGETS[stage]
    dataset, commit = f"{results.DATASET} {stage}", "a" * 40
    budget = {"wall_seconds": wall, "cleanup_reserve_seconds": 0.35,
              "job_memory_limit_bytes": 100_000, "sample_working_set": True}
    arms = [{"id": name, "mode": "anytime", "argv": ["python", "--profile", "P5"], "artifacts": {}}
            for name in sizes]
    if stage == "D1":
        arms[0]["argv"].extend(["--conditioned-sources", PRIVATE_MARKER, "--conditioned-tokens", PRIVATE_MARKER])
    manifest = {"version": 1, "dataset": dataset, "code_commit": commit, "seeds": [7], "cases": [case], "arms": arms,
                "setup": {}, "solver_seconds": wall - 1.25, "recheck_seconds": 16, "recheck_memory_limit_bytes": 8000,
                "dataset_metadata": {"phase": stage, "conditioned": stage == "D1"},
                "order": {"strategy": "counterbalance", "seed": 7}, **budget}
    manifest_hash = dump(root / "manifest.json", manifest)
    schedule_hash = dump(root / "schedule.json", [
        {"case_id": case["id"], "seed": 7, "arm_ids": list(sizes), "cpu_slot": 0},
    ])
    dump(root / "provenance.json", {
        "version": 1, "manifest_sha256": manifest_hash, "schedule_sha256": schedule_hash,
        "dataset": dataset, "contract": CONTRACT_VERSION, "model_id": MODEL_ID, "verifier_version": VERIFIER_VERSION,
        "runtime_profile": {"profile": "controlled", "core_class": "performance", "slots": [[1, 1]]},
        "platform": "Windows", "python_executable_sha256": "b" * 64, "setup": {},
        "source_sha256": {"problem.py": "c" * 64, "verifier.py": "d" * 64},
        "budget": budget, "solver_seconds": manifest["solver_seconds"],
        "external_recheck_budget": {"seconds": 16, "memory_bytes": 8000},
        "arms": arms, "planned_runs": len(arms), "code_commit": commit, "observed_git_head": commit,
        "r07_source_dirty": False,
    })
    rows = []
    for run, (arm, n) in enumerate(sizes.items(), 1):
        folder, row = make_row(root, case, arm, run, n=0 if n is None else n)
        (folder / "stdout.bin").write_bytes((folder / "verify-0001/candidate.json").read_bytes())
        identity = json.dumps([manifest_hash, case["id"], 7, arm], separators=(",", ":")).encode("ascii")
        row.update(run_id=digest(identity), block=0, cpu_slot=0, efficiency_class=1, workers_requested=1,
                   requested_job_affinity_mask=1, runner_job_affinity_mask=1, attempt=1, started_at=10.0,
                   stdout_path=str(folder / "stdout.bin"))
        if n is None:
            row.update(status="timeout", deadline_met=False, runner_status="timed_out", verdict=None, verified_n=None)
        else:
            starting_n = 3 if stage == "D1" else 0
            trace = []
            if starting_n:
                trace.extend([
                    {"event": "verification", "action_id": 0, "phase": "conditioned_source", "outcome": "committed",
                     "b_before": 0, "b_after": starting_n, "at": 10.25, "elapsed_seconds": 0.25,
                     "header": {"byte_sha256": "a" * 64}},
                    {"event": "conditioned_source", "outcome": "verified", "n": starting_n, "at": 10.26},
                ])
            operator = "direct" if starting_n else "team"
            target = starting_n + 1 if starting_n else 2
            if not starting_n:
                trace.append({"event": "policy_decision", "action_id": 1, "at": 10.3, "decision": _decision()})
            trace.append({"event": "dispatch", "action_id": 1, "operator": operator, "source_mode": "cold",
                          "n": starting_n, "target_k": target, "at": 10.5, "allocation_seconds": 2.0})
            if n > starting_n:
                trace.append({"event": "verification", "action_id": 1, "outcome": "committed", "b_before": starting_n,
                              "b_after": n, "at": 11.5, "elapsed_seconds": 1.5, "header": {"byte_sha256": row["output_sha256"]}})
            trace.extend([
                {"event": "action_outcome", "action_id": 1, "operator": operator, "n": n, "gain": n - starting_n,
                 "seconds": 1.5, "at": 12, "cleanup": True, "censored": False,
                 "receipt_path": PRIVATE_MARKER, "outcome": "verified" if n else "no_proposal"},
                {"event": "final", "at": 12.2, "n": n, "byte_sha256": row["output_sha256"]},
            ])
            stderr = folder / "stderr.bin"
            write_ledger(stderr, trace)
            row.update(_solver_trace(stderr, folder / "timeline.jsonl", SimpleNamespace(
                started_at=10.0, finished_at=13.0, elapsed_seconds=3.0), row["output_sha256"], n))
        dump(folder / "result.json", row)
        rows.append(row)
    write_ledger(root / "runs.jsonl", rows)
    write_ledger(root / "attempts.jsonl", rows)
    summary = {"status": "complete", "active_runs": 0, "planned_runs": len(rows), "completed_runs": len(rows),
               "planned_inputs": 1, "completed_inputs": 1, "status_counts": Counter(row["status"] for row in rows)}
    dump(root / "summary.json", summary)
    dump(root / "progress.json", summary)
    with sqlite3.connect(root / "checkpoint.sqlite3") as checkpoint:
        checkpoint.execute("CREATE TABLE attempts (run INTEGER, attempt INTEGER, row TEXT, terminal INTEGER)")
        checkpoint.executemany("INSERT INTO attempts VALUES (?, 1, ?, 1)",
                               [(row["run"], json.dumps(row)) for row in rows])
    checkpoint.close()
    return root


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    case = case_record(tmp_path, "set_000001", INPUT)
    case["input"] = str(tmp_path / case["input"])
    case["metadata"] = {"stratum": "area-q1-complexity-low", "role": "stratified"}
    monkeypatch.setattr(results, "load_locked", lambda _: {case["id"]: case})
    path = tmp_path / results.PRIOR
    path.parent.mkdir(parents=True)
    old = {"alias": "set_000001.json", "n": 1, "candidate_path": PRIVATE_MARKER, "origin": PRIVATE_MARKER,
           "budget_seconds": 120}
    dump(path, {"after": {old["alias"]: {"terminal_le_120s": old, "fresh_120s": old}}})
    return tmp_path, case


def test_exports_closed_campaign_with_matched_scopes_private_actions_and_bks(workspace):
    root, case = workspace
    output = root / results.PRIVATE / "closed"
    sources = [_build_phase(root / stage, case, stage, arms) for stage, arms in (
        ("D0", {"direct": 4, "empty": 0}), ("D1", {"d1-direct": 4}), ("D2", {"adaptive": 2, "timed-out": None}),
    )]
    assert results.close(root, output, [f"{source.name}={source}" for source in sources]) == 5
    summary = json.loads((output / "summary-public.json").read_bytes())["phases"]
    assert summary["D0"]["match"]["common_valid"]["arms"]["empty"]["valid_empty"] == 1
    match = summary["D2"]["by_seed"]["7"]
    assert match["all_blocks"] == 1 and match["common_valid_blocks"] == 0
    assert match["all"]["arms"]["timed-out"]["wa_interval_mm2"] == ["9000000", "9000000"]
    assert summary["D2"]["by_stratum"]["area-q1-complexity-low"]["all_blocks"] == 1
    overlay = json.loads((output / "bks-overlay-private.json").read_bytes())
    assert overlay["after"]["set_000001.json"]["terminal_le_120s"]["n"] == 2
    assert overlay["after"]["set_000001.json"]["fresh_120s"]["n"] == 1
    assert "short_le_15s" not in overlay["after"]["set_000001.json"]
    with (output / "results.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    conditioned, = [row for row in rows if row["stage"] == "D1"]
    assert conditioned["input"] == "set_000001.json"
    assert conditioned["conditioned_new_kits"] == "1" and conditioned["first_gain_seconds"] == "1.5"
    assert conditioned["gap_prior_bks_kits"] == conditioned["gap_updated_bks_kits"] == ""
    action, = [json.loads(line) for line in (output / "actions-private.jsonl").read_text().splitlines() if '"D2"' in line]
    assert (action["decision"]["selected_index"], action["decision"]["propensity"], action["time_to_gain"]) == (1, 0.25, 1.0)
    assert action["observation"] == "observed_gain" and action["gain_reconciled"] == 2
    assert summary["D2"]["learning_support"]["fully_supported_multi_action_menus"] == 1
    assert summary["D2"]["learning_support"]["observed_gains"] == 1
    for path in output.iterdir():
        text = path.read_text(encoding="utf-8")
        assert PRIVATE_MARKER not in text and "receipt_path" not in text and '"placements"' not in text


def test_keeps_missing_censor_and_undispatched_distinct_from_observed_zero():
    def envelope(event, **data):
        return {"action_id": 1, "reported": {"event": event, **data}}

    choice = envelope("policy_decision", decision=_decision())
    launch = envelope("dispatch", n=0, operator="team", source_mode="cold", target_k=2)
    end = envelope("action_outcome", gain=0, cleanup_confirmed=True, seconds=1.0)
    score = {"status": "valid", "verified_gains": []}
    for timeline, expected in (([choice], "undispatched"), ([choice, launch], "missing_outcome"),
                               ([choice, launch, end], "unknown")):
        row, = results._action_rows(timeline, {}, score)
        assert row["observation"] == expected and row["gain_reconciled"] is None
    for value, expected, gain in ((True, "censored", None), (False, "observed_zero", 0)):
        end["reported"]["censored"] = value
        row, = results._action_rows([choice, launch, end], {}, score)
        assert row["observation"] == expected and row["gain_reconciled"] == gain


@pytest.mark.parametrize("tamper, message", [("summary", "complete matching"), ("timeline", "terminal timeline SHA-256")])
def test_rejects_bad_evidence_without_output(workspace, tamper, message):
    root, case = workspace
    source = _build_phase(root / "D3", case, "D3", {"direct": 2})
    output = root / results.PRIVATE / "closed"
    if tamper == "summary":
        summary = json.loads((source / "summary.json").read_bytes()) | {"status": "session_incomplete"}
        for name in ("progress.json", "summary.json"):
            dump(source / name, summary)
    else:
        (source / "runs/000001/timeline.jsonl").write_bytes(b"{}\n")
    with pytest.raises(ValueError, match=message):
        results.close(root, output, [f"D3={source}"])
    assert not output.exists()
