from collections import Counter
import json
import sqlite3

import pytest

from adagraph_nest.r07.problem import CONTRACT_VERSION, waste_area_interval
from adagraph_nest.r07.v06_registry import _encode
from adagraph_nest.r07.verifier import MODEL_ID, VERIFIER_VERSION
from scripts.r07 import v06_screen_landscape as screen
from test_v06_registry import INPUT, PROBLEM, case_record, digest, dump, make_row, write_ledger


PRIVATE_ARM = "dual-private-set_000000-E:/not-for-release"
BASELINE_KITS = {"v05-certified-d6": (2, 1), "v05-quota-ladder": (1, 2)}
CHALLENGER_KITS = {"d6-graph-portfolio": (4, 1), "packing-adaptive-orthogonal": (3, None), PRIVATE_ARM: (0, 3)}


def make_phase(root, cases, kits, *, seed=7, wall=15):
    root.mkdir()
    arms = [{"id": arm_id, "mode": "anytime", "argv": ["fixture"], "artifacts": {}} for arm_id in kits]
    budget = {"wall_seconds": wall, "cleanup_reserve_seconds": 0.35,
              "job_memory_limit_bytes": 10000, "sample_working_set": True, "job_affinity_mask": None}
    commit = "a" * 40
    manifest_sha = dump(root / "manifest.json", {
        "version": 1, "dataset": screen.merger.DATASET, "code_commit": commit, "seeds": [seed], "cases": cases,
        "arms": arms, "setup": {}, "solver_seconds": wall - 1, "recheck_seconds": 16, "recheck_memory_limit_bytes": 8000,
        **budget,
    })
    schedule = [{"case_id": case["id"], "seed": seed, "arm_ids": list(kits), "cpu_slot": 0} for case in cases]
    schedule_sha = dump(root / "schedule.json", schedule)
    dump(root / "provenance.json", {
        "version": 1, "manifest_sha256": manifest_sha, "schedule_sha256": schedule_sha,
        "dataset": screen.merger.DATASET, "contract": CONTRACT_VERSION, "model_id": MODEL_ID,
        "verifier_version": VERIFIER_VERSION, "runtime_profile": {"core_class": "performance", "slots": [[1, 1]]},
        "platform": "Windows", "python_executable_sha256": "b" * 64, "setup": {},
        "source_sha256": {"problem.py": "c" * 64, "verifier.py": "d" * 64}, "budget": budget, "solver_seconds": wall - 1,
        "external_recheck_budget": {"seconds": 16, "memory_bytes": 8000}, "arms": arms,
        "planned_runs": len(cases) * len(arms), "code_commit": commit, "observed_git_head": commit,
        "r07_source_dirty": False,
    })
    rows = []
    for block, case in enumerate(cases):
        for arm_id, outcomes in kits.items():
            wanted = outcomes[block]
            n = wanted or 0
            run = len(rows) + 1
            folder, row = make_row(root, case, arm_id, run, n=n)
            identity = json.dumps([manifest_sha, case["id"], seed, arm_id], separators=(",", ":")).encode("ascii")
            row.update(run_id=digest(identity), seed=seed, block=block, cpu_slot=0, workers_requested=1, efficiency_class=1,
                       requested_job_affinity_mask=1, runner_job_affinity_mask=1, attempt=1)
            if wanted is None:
                row.update(status="infrastructure_error", n=0, deadline_met=False,
                           verified_n=None, verdict=None, diagnostic="E:/private/set_000001")
                row.pop("input_path")
            elif arm_id in ("v05-certified-d6", "d6-graph-portfolio"):
                timeline = folder / "timeline.jsonl"
                write_ledger(timeline, [{"reported": {"event": "dispatch"}}])
                row.update(timeline_sha256=digest(timeline.read_bytes()), trace_gain_chain="consistent",
                           gain_trajectory_reported=[{"n_before": 0, "n_after": n,
                                                      "outer_elapsed_seconds": 1 if arm_id == "v05-certified-d6" else 2.5}])
            dump(folder / "result.json", row)
            rows.append(row)
    for name in ("runs.jsonl", "attempts.jsonl"):
        write_ledger(root / name, rows)
    stats = {"status": "complete", "active_runs": 0, "planned_runs": len(rows), "completed_runs": len(rows),
             "planned_inputs": len(cases), "completed_inputs": len(cases), "status_counts": Counter(row["status"] for row in rows)}
    dump(root / "summary.json", stats)
    dump(root / "progress.json", stats)
    with sqlite3.connect(root / "checkpoint.sqlite3") as connection:
        connection.execute("CREATE TABLE attempts (run INTEGER, attempt INTEGER, row TEXT, terminal INTEGER)")
        connection.executemany("INSERT INTO attempts VALUES (?,?,?,?)", [
            (row["run"], row["attempt"], _encode(row).decode("ascii"), 1) for row in rows
        ])
    connection.close()
    return rows


@pytest.fixture
def screen_fixture(tmp_path, monkeypatch):
    monkeypatch.setattr(screen.merger, "OFFICIAL_COUNT", 2)
    cases = []
    for index, stratum in enumerate(("area-q1-complexity-low", "area-q5-complexity-high")):
        case = case_record(tmp_path, f"set_{index:06d}", INPUT)
        case.update(input=str(tmp_path / case["input"]), family="contest-training", metadata={"stratum": stratum})
        cases.append(case)
    inventory = tmp_path / "inventory.json"
    dump(inventory, cases)
    left = make_phase(tmp_path / screen.PHASES[0], cases, BASELINE_KITS)
    right = make_phase(tmp_path / screen.PHASES[1], cases, CHALLENGER_KITS)
    return tmp_path, inventory, cases, left, right


def test_screen_landscape_retains_penalties_and_reduces_safe_geometry_races(screen_fixture):
    stage, inventory, _, _, _ = screen_fixture
    output = stage / "landscape"
    public = screen.assemble(stage, inventory, output)
    assert {path.name for path in output.iterdir()} == {screen.PRIVATE_NAME, screen.AGGREGATE_NAME}
    private = json.loads((output / screen.PRIVATE_NAME).read_bytes())
    public_raw = (output / screen.AGGREGATE_NAME).read_bytes()
    assert private["aggregate_sha256"] == digest(public_raw)
    assert private["cases"][0]["best_verified_arms"] == ["d6-graph-portfolio"]
    assert private["cases"][0]["bound_gap_from_best_verified"] == 0
    assert private["cases"][1]["best_verified_arms"] == [PRIVATE_ARM]
    second = {row["arm_id"]: row for row in private["cases"][1]["arms"]}
    failure = second["packing-adaptive-orthogonal"]
    assert failure["n"] == 0 and failure["status"] == "infrastructure_error"
    assert failure["kit_loss_to_best"] == 3 and failure["wa_interval_mm2"] == ["9000000", "9000000"]
    assert private["cases"][1]["failure_penalty_wa_interval_mm2"] == ["9000000", "9000000"]
    assert public["all_inputs"]["by_arm"]["packing-adaptive-orthogonal"]["failures"] == 1
    assert "dual-arm-1" in public["all_inputs"]["by_arm"]
    group = public["by_official_geometry_stratum"]["area-q1-complexity-low"]
    race = next(row for row in group["arm_races"]
                if row["left"] == "d6-graph-portfolio" and row["right"] == "v05-certified-d6")
    assert race["all_inputs"] == {"compared": 1, "wins": 1, "ties": 0, "losses": 0}
    assert race["checkpoint_wins_ties_losses"]["2"]["losses"] == 1
    assert race["checkpoint_wins_ties_losses"]["5"]["wins"] == 1
    assert race["kit_delta"] == race["both_verified_kit_delta"] == 2
    assert group["by_solver_family_best_of_measured_arms"]["Graph"]["kit_total"] == 4
    for private_fragment in ("case_id", "path", "set_00000", "E:/", "coordinates", "problem_digest"):
        assert private_fragment.encode() not in public_raw


def test_optional_full120_verifies_reference_and_join(screen_fixture):
    stage, inventory, cases, _, _ = screen_fixture
    payload = {
        "format": "agn.v06.registry.v1", "model_id": MODEL_ID, "contract": CONTRACT_VERSION,
        "wall_budget_seconds": 120, "design": {"tag": screen.merger.DESIGN_TAG},
        "coverage": {"seeds": [7], "planned_cases": 2, "inventory_cases": 2, "unscheduled_cases": 0},
        "cases": [], "new_bks_120s": {"references_by_sha256": {}},
    }
    for index, case in enumerate(cases):
        n = 3 if not index else 0
        wa = list(map(str, waste_area_interval(PROBLEM, n)))
        reference = {
            "case_id": case["id"], "input_sha256": case["sha256"], "problem_digest": PROBLEM.problem_digest,
            "n": n, "wa_interval_mm2": wa, "candidate_path": "E:/private",
        }
        ref = digest(_encode(reference)) if n else None
        if ref:
            payload["new_bks_120s"]["references_by_sha256"][ref] = reference
        payload["cases"].append({
            "case_id": case["id"], "input_sha256": case["sha256"], "problem_digest": PROBLEM.problem_digest,
            "split": case["split"], "family": case["family"], "best_arms": [PRIVATE_ARM] if n else [],
            "gap_from_best_verified_to_bound": 4 - n if n else None,
            "new_bks_120s": {"n": n, "reference_sha256": ref, "wa_interval_mm2": wa, "verified_n": n if n else None,
                            "status": "verified_positive" if n else "no_credible_output"},
        })
    full = stage / "full120.json"
    full.write_bytes(_encode(dict(payload, registry_payload_sha256=digest(_encode(payload)))))
    output = stage / "landscape"
    public = screen.assemble(stage, inventory, output, full120_registry=full)
    current = public["all_inputs"]["full120_best_vs_short_best"]
    assert current["all_inputs"] == {"compared": 2, "wins": 0, "ties": 0, "losses": 2}
    assert current["both_verified"]["compared"] == 1
    private = json.loads((output / screen.PRIVATE_NAME).read_bytes())
    assert private["cases"][0]["full120"]["bks_reference_sha256"] is not None
    assert private["cases"][1]["full120"]["status"] == "no_credible_output"
    assert b"E:/private" not in (output / screen.AGGREGATE_NAME).read_bytes()


@pytest.mark.parametrize("mutation,match", [
    ("stale", "stale runs.jsonl"), ("incomplete", "phase is incomplete"),
    ("seed", "different seeds"), ("duplicate_arm", "distinct arm IDs"),
    ("budget", "differ on budget"), ("receipt", "receipt and ledger disagree"), ("full120", "payload digest mismatch"),
])
def test_screen_rejects_incompatible_or_stale_inputs(screen_fixture, mutation, match):
    stage, inventory, cases, _, right = screen_fixture
    challenger = stage / screen.PHASES[1]
    full = None
    if mutation == "stale":
        write_ledger(challenger / "runs.jsonl", [dict(right[0], n=0), *right[1:]])
    elif mutation == "incomplete":
        dump(challenger / "summary.json", {"status": "running", "active_runs": 1})
    elif mutation in ("seed", "budget"):
        make_phase(stage / "new-challenger", cases, CHALLENGER_KITS,
                   seed=8 if mutation == "seed" else 7, wall=16 if mutation == "budget" else 15)
        baseline, second = (screen._load_phase(path) for path in (stage / screen.PHASES[0], stage / "new-challenger"))
        with pytest.raises(ValueError, match=match):
            screen._matched_design((baseline, second), cases)
        return
    elif mutation == "duplicate_arm":
        make_phase(stage / "new-challenger", cases, {"v05-certified-d6": (1, 1)})
        baseline, second = (screen._load_phase(path) for path in (stage / screen.PHASES[0], stage / "new-challenger"))
        with pytest.raises(ValueError, match=match):
            screen._matched_design((baseline, second), cases)
        return
    elif mutation == "receipt":
        dump(challenger / "runs" / "000001" / "result.json", dict(right[0], n=0))
    else:
        full = stage / "full120.json"
        dump(full, {"registry_payload_sha256": "0" * 64})
    output = stage / "landscape"
    with pytest.raises(ValueError, match=match):
        screen.assemble(stage, inventory, output, full120_registry=full)
    assert not output.exists()
