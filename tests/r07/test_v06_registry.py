from dataclasses import asdict
from hashlib import sha256
import json

import pytest

from adagraph_nest.r07.problem import CONTRACT_VERSION, parse
from adagraph_nest.r07.v05_bks import add_from_ledger
from adagraph_nest.r07.v06_registry import _encode, build_registry, main
from adagraph_nest.r07.verifier import MODEL_ID, VERIFIER_VERSION, verify_bytes


INPUT = b'{"L":6000,"W":1500,"pieces":[{"id":"p","quantity":1,"radius":705}]}'
PROBLEM = parse(INPUT)
CLEAN = {"returncode": 0, "errors": [], "deadline_met": True, "cleanup_confirmed": True}


def digest(raw):
    return sha256(raw).hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, default=str) + "\n", encoding="utf-8")
    return digest(path.read_bytes())


def write_ledger(path, rows):
    path.write_bytes(b"".join(_encode(row) for row in rows))


def case_record(root, case_id, raw):
    path = root / f"{case_id}.json"
    path.write_bytes(raw)
    return {
        "id": case_id, "input": path.name, "sha256": digest(raw), "family": "fixture",
        "split": "development", "metadata": {"stratum": "large_disks"},
    }


def make_row(root, case, arm, run, *, n, status="valid", retry=False):
    folder = root / "runs" / f"{run:06d}"
    if retry:
        folder = folder / "attempt-02"
    trial = folder / "verify-0001"
    trial.mkdir(parents=True)
    (folder / "input.json").write_bytes(INPUT)
    raw = _encode({"placements": [
        {"set_id": i + 1, "piece_id": "p", "center": [705 + 1411 * i, 705]} for i in range(n)
    ]})
    token = verify_bytes(PROBLEM, raw)
    assert token.verdict == "VALID"
    (trial / "candidate.json").write_bytes(raw)
    (trial / "verifier.stderr").write_bytes(b"")
    dump(trial / "token.json", asdict(token))
    dump(trial / "invocation.json", {"status": "exited", **CLEAN})
    row = {
        "run": run, "case_id": case["id"], "arm_id": arm, "seed": 7, "family": case["family"],
        "split": case["split"], "mode": "anytime", "target_k": None, "status": status, "verdict": "VALID",
        "input_path": str(folder / "input.json"), "problem_digest": PROBLEM.problem_digest,
        "input_sha256": PROBLEM.source_sha256, "input_sha256_after": PROBLEM.source_sha256,
        "n": n, "verified_n": n, "wa_lower_mm2": str(token.wa_interval[0]), "wa_upper_mm2": str(token.wa_interval[1]),
        "output_sha256": token.byte_sha256, "output_bytes": len(raw), "runner_status": "exited", "wall_seconds": 3,
        "external_recheck_cleanup_confirmed": True,
        "external_recheck_evidence": {path.name: digest(path.read_bytes()) for path in trial.iterdir()},
        **CLEAN,
    }
    if retry:
        row.update(run_id=digest(b"stable"), attempt_index=2, block_index=0, cpu_slot=3)
    return folder, row


@pytest.fixture
def phase(tmp_path):
    case = case_record(tmp_path, "disks", INPUT)
    other = case_record(tmp_path, "other", INPUT.replace(b"705", b"706"))
    manifest = tmp_path / "manifest.json"
    commit = "a" * 40
    manifest_hash = dump(manifest, {
        "version": 1, "dataset": "fixture", "wall_seconds": 120, "solver_seconds": 118,
        "seeds": [7], "cases": [case], "arms": [{"id": "base", "mode": "anytime"},
                                              {"id": "retry", "mode": "external"},
                                              {"id": "empty", "mode": "anytime"}],
        "code_commit": commit,
    })
    schedule_hash = dump(tmp_path / "schedule.json", [{"case_id": case["id"], "seed": 7,
                                                     "arm_ids": ["base", "retry", "empty"]}])
    dump(tmp_path / "provenance.json", {
        "version": 1, "dataset": "fixture", "manifest_sha256": manifest_hash, "schedule_sha256": schedule_hash,
        "model_id": MODEL_ID, "verifier_version": VERIFIER_VERSION, "contract": CONTRACT_VERSION,
        "budget": {"wall_seconds": 120}, "solver_seconds": 118, "code_commit": commit,
        "observed_git_head": commit, "r07_source_dirty": False,
        "source_sha256": {"problem.py": "b" * 64, "verifier.py": "c" * 64},
    })
    base_dir, base = make_row(tmp_path, case, "base", 1, n=2)
    retry_dir, retry = make_row(tmp_path, case, "retry", 2, n=3, status="timeout", retry=True)
    retry.update(mode="external", block=0, completed_utc="2026-12-18T02:00:00+00:00")
    _, empty = make_row(tmp_path, case, "empty", 3, n=0)
    native = retry_dir / "work" / "backend"
    native.mkdir(parents=True)
    dump(native / "receipt.json", {"native": {
        "invocation": {"started_at": 4, "finished_at": 7, "status": "timed_out"},
        "recovered_pre_timeout_snapshot": True,
    }})
    dump(native / "native-receipt.json", {
        "native_invocation": {"started_at": 8, "finished_at": 9, "status": "exited"},
        "certificate_checks": [{"source": "snapshot", "outcome": "verified"}],
    })
    dump(native / "worker-phases.json", {"phases": {"search": {"wall_ns": 2_000_000, "calls": 1}},
                                         "counts": {"checks": 4}})
    timeline = base_dir / "timeline.jsonl"
    write_ledger(timeline, [{"reported": {
        "event": "dispatch", "policy_profile": "E3", "policy_reason": "e3_model_unsupported_e1",
    }}, {"reported": {"event": "action_outcome", "verification_drain_seconds": 0.2}}])
    base.update(timeline_sha256=digest(timeline.read_bytes()), trace_gain_chain="consistent",
                gain_trajectory_reported=[{"n_before": 0, "n_after": 2, "outer_elapsed_seconds": 2.1}])
    inventory = tmp_path / "inventory.json"
    dump(inventory, [other, case])
    ledger = tmp_path / "runs.jsonl"
    rows = [base, retry, empty]
    write_ledger(ledger, rows)
    # The selected retry is in the final ledger. Transient attempts are not scores.
    (tmp_path / "attempts.jsonl").write_bytes(b'{"unfinished":true}\n')
    return manifest, ledger, inventory, rows


def test_final_scores_coverage_profiles_and_digests(phase):
    manifest, ledger, inventory, rows = phase
    result = build_registry(manifest, ledger, inventory_path=inventory, baseline="base")
    assert result["coverage"]["inventory_cases"] == 2
    assert result["coverage"]["unscheduled_cases"] == 1
    assert result["coverage"]["final_runs"] == 3
    assert [case["best_verified_n"] for case in result["cases"]] == [2, None]
    assert result["cases"][1]["landscape_flags"] == ["not_scheduled"]
    assert result["matched_baseline"]["retry"]["all_pairs"] == [0, 0, 1]
    assert result["matched_baseline"]["retry"]["both_verified_pairs"] == [0, 0, 0]
    retry = next(row for row in result["runs"] if row["arm_id"] == "retry")
    assert retry["run_id"] == rows[1]["run_id"]
    assert retry["run_dir"].endswith("attempt-02")
    assert retry["execution"]["completed_utc"] == rows[1]["completed_utc"]
    assert (retry["reported_n"], retry["n"], retry["wa_interval_mm2"]) == (3, 0, ["9000000"] * 2)
    assert retry["fallback_status"] == "reported"
    assert retry["score_treatment"] == "full_sheet_penalty"
    totals = result["by_arm"]["retry"]
    assert totals["profiling"]["per_observation"]["native/process_wall_s"]["median"] == 2
    assert totals["profiling"]["outcomes"]["certificate/verified"] == 1
    assert totals["profiling"]["fallback_signals"]["native/snapshot_verified"] == 1
    assert totals["profiling"]["counters"]["checks"] == 4
    assert totals["all_runs"]["wa_upper_m2"] == 9
    assert result["by_arm"]["empty"]["status"] == {"valid_empty": 1}
    assert result["by_arm"]["base"]["quality_over_time"]["5"] == {"observations": 1, "kits": 2}
    payload_id = result.pop("registry_payload_sha256")
    assert payload_id == digest(_encode(result))
    assert result["digests_sha256"]["ledger"] == digest(ledger.read_bytes())


@pytest.mark.parametrize("mutation,match", [
    ("missing", "missing 1 final runs"), ("duplicate", "duplicate final run"),
    ("wrong_seed", "unexpected final run"), ("wrong_input", "input identity mismatch"),
])
def test_incomplete_or_mixed_ledger_is_rejected(phase, mutation, match):
    manifest, ledger, _, rows = phase
    if mutation == "missing":
        rows.pop()
    elif mutation == "duplicate":
        rows.append(rows[-1])
    elif mutation == "wrong_seed":
        rows[-1]["seed"] += 1
    else:
        rows[-1]["input_sha256"] = "0" * 64
    write_ledger(ledger, rows)
    with pytest.raises(ValueError, match=match):
        build_registry(manifest, ledger)


def test_tampered_token_penalized_and_timeline_cannot_create_credit(phase):
    manifest, ledger, _, _ = phase
    base = ledger.parent / "runs" / "000001"
    (base / "verify-0001" / "token.json").write_text("{}")
    (base / "timeline.jsonl").write_text("{}")
    result = build_registry(manifest, ledger)
    row = result["runs"][0]
    assert row["arm_id"] == "base"
    assert row["status"] == "evidence_error"
    assert row["n"] == 0
    assert "token.json SHA-256 mismatch" in row["diagnostic"]
    assert row["profile"]["trace_status"] == "unusable"
    assert row["n_by_checkpoint"]["5"] is None


def test_reference_bounds_and_bks_replay(phase):
    manifest, ledger, inventory, rows = phase
    base = rows[0]
    capsule = add_from_ledger(ledger.parent / "bks", ledger, run_id=1, tier="120s")
    index = ledger.parent / "bks-index-private.json"
    dump(index, {"problems": {PROBLEM.problem_digest: {"entries": {"120s": {
        "capsule": capsule.relative_to(ledger.parent).as_posix(), "capsule_sha256": digest(capsule.read_bytes()),
        "solution_sha256": base["output_sha256"], "n": 2, "wall_budget_s": 120,
    }}}}})
    bounds = ledger.parent / "bounds.jsonl"
    write_ledger(bounds, [{
        "id": "disks", "source_sha256": PROBLEM.source_sha256, "problem_digest": PROBLEM.problem_digest,
        "model_id": MODEL_ID, "certificate_version": "fixture-v2", "baseline_upper": 4, "upper": 4,
        "bounds_by_method": {"projection": 4},
    }])
    result = build_registry(manifest, ledger, inventory_path=inventory, bks_index_path=index, bounds_path=bounds)
    assert result["coverage"]["cases_with_v06_bounds"] == 1
    assert result["by_arm"]["retry"]["bks_120s"]["kit_shortfall_sum"] == 2
    assert result["cases"][0]["bks"]["120s"]["n"] == 2
    capsule.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="BKS capsule SHA-256 mismatch"):
        build_registry(manifest, ledger, bks_index_path=index)


def test_cli_checks_pinned_digest_inventory_and_atomic_output(phase):
    manifest, ledger, inventory, _ = phase
    output = manifest.parent / "registry.json"
    args = ["--manifest", str(manifest), "--ledger", str(ledger), "--inventory", str(inventory),
            "--output", str(output)]
    assert main([*args, "--require-full-inventory"]) == 2
    assert main([*args, "--ledger-sha256", "0" * 64]) == 2
    assert not output.exists()
    assert main([*args, "--ledger-sha256", digest(ledger.read_bytes())]) == 0
    before = output.read_bytes()
    assert main(args) == 2
    assert output.read_bytes() == before
