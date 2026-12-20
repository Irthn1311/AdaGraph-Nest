from collections import Counter
import csv
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

import pytest

from adagraph_nest.r07.benchmark import _solver_trace
from adagraph_nest.r07.problem import CONTRACT_VERSION
from adagraph_nest.r07.verifier import MODEL_ID, VERIFIER_VERSION, verify_bytes
from test_v06_registry import INPUT, PROBLEM, case_record, digest, dump, make_row, write_ledger

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts/r07"
sys.path.insert(0, str(SCRIPTS))
try:
    import v064_retention as retention
finally:
    sys.path.remove(str(SCRIPTS))


def _write_final(folder, row, raw):
    token = verify_bytes(PROBLEM, raw)
    assert token.verdict == "VALID"
    trial = folder / "verify-0001"
    (trial / "candidate.json").write_bytes(raw)
    (folder / "stdout.bin").write_bytes(raw)
    dump(trial / "token.json", asdict(token))
    row.update(n=token.n, verified_n=token.n, stdout_path=str(folder / "stdout.bin"),
               output_sha256=digest(raw), output_bytes=len(raw),
               wa_lower_mm2=str(token.wa_interval[0]), wa_upper_mm2=str(token.wa_interval[1]),
               external_recheck_evidence={path.name: digest(path.read_bytes()) for path in trial.iterdir()})
    return token.n


@pytest.fixture
def closed_d1(tmp_path):
    root = tmp_path / "r0"
    root.mkdir()
    case = case_record(root, "set_000001", INPUT)
    case["input"] = str(root / case["input"])
    name = Path(case["input"]).name
    sources = tmp_path / "private-source"
    tokens = sources / "tokens"
    tokens.mkdir(parents=True)
    source = b'{"placements":[{"piece_id":"p","set_id":1,"center":[705,705]}]}'
    source_token = verify_bytes(PROBLEM, source)
    assert source_token.verdict == "VALID"
    (sources / name).write_bytes(source)
    token_sha = dump(tokens / name, asdict(source_token))
    dump(sources / "source-receipt-private.json", {"cases": {name: {
        "n": 1, "candidate_sha256": digest(source), "token_sha256": token_sha,
        "input_sha256": PROBLEM.source_sha256, "problem_digest": PROBLEM.problem_digest,
    }}})

    # These are bytes to hash as frozen artifacts, never executables to launch.
    binary = tmp_path / "native.exe"
    binary.write_bytes(b"synthetic native artifact")
    binary_sha = digest(binary.read_bytes())
    unchanged = b'{"placements":[{"center":[2116,705],"set_id":8,"piece_id":"p"},{"center":[705.0,705],"set_id":9,"piece_id":"p"}]}'
    moved = unchanged.replace(b"705.0", b"710").replace(b"2116", b"2122")
    specs = {
        "d1-direct": ("direct", "cold", source),
        "d1-native-cold": ("warm", "cold", unchanged),
        "d1-full": ("warm", "full", moved),
        "d1-destroy": ("warm", "destroy", source),
        "d1-team-cold": ("team", "cold", source),
        "d1-team-warm": ("team", "full", unchanged),
    }
    arms = []
    for name_arm, (operator, _, _) in specs.items():
        argv = ["python", "--operator", retention.PROBES[name_arm],
                "--conditioned-sources", str(sources), "--conditioned-tokens", str(tokens),
                "--conditioned-case", "{input_name}", "--conditioned-allowance", "18"]
        pins = {str(sources / name): digest(source), str(tokens / name): token_sha}
        if operator in ("warm", "team"):
            argv.extend(("--warm-backend" if operator == "warm" else "--team-backend", str(binary)))
            pins[str(binary)] = binary_sha
        arms.append({"id": name_arm, "mode": "anytime", "argv": argv, "artifacts": pins})
    budget = {"wall_seconds": 24, "cleanup_reserve_seconds": 0.35, "job_memory_limit_bytes": 100_000,
              "sample_working_set": True}
    commit = "a" * 40
    manifest_sha = dump(root / "manifest.json", {
        "version": 1, "dataset": retention.DATASET, "code_commit": commit, "seeds": [7], "cases": [case],
        "arms": arms, "solver_seconds": 22.75, "recheck_seconds": 24, "recheck_memory_limit_bytes": 8000,
        "dataset_metadata": {"phase": "D1", "conditioned": True}, **budget,
    })
    schedule_sha = dump(root / "schedule.json", [
        {"case_id": case["id"], "seed": 7, "arm_ids": list(specs), "cpu_slot": 0}
    ])
    dump(root / "provenance.json", {
        "version": 1, "manifest_sha256": manifest_sha, "schedule_sha256": schedule_sha,
        "dataset": retention.DATASET, "contract": CONTRACT_VERSION, "model_id": MODEL_ID,
        "verifier_version": VERIFIER_VERSION, "budget": budget, "solver_seconds": 22.75,
        "external_recheck_budget": {"seconds": 24, "memory_bytes": 8000},
        "runtime_profile": {"profile": "controlled", "core_class": "performance", "slots": [[1, 1]]},
        "arms": arms, "planned_runs": len(specs), "code_commit": commit, "observed_git_head": commit,
        "r07_source_dirty": False,
    })
    rows = []
    for run, (arm, (operator, mode, raw)) in enumerate(specs.items(), 1):
        folder, row = make_row(root, case, arm, run, n=1)
        n = _write_final(folder, row, raw)
        identity = json.dumps([manifest_sha, case["id"], 7, arm], separators=(",", ":")).encode("ascii")
        row.update(run_id=digest(identity), attempt=1, block=0, cpu_slot=0, efficiency_class=1)
        trace = [
            {"event": "verification", "action_id": 0, "phase": "conditioned_source", "outcome": "committed",
             "b_before": 0, "b_after": 1, "at": 10.25, "header": {"byte_sha256": digest(source)}},
            {"event": "dispatch", "action_id": 1, "operator": operator, "source_mode": mode, "seed": 7,
             "target_mode": "exact", "target_k": 2, "n": 1, "at": 10.5, "lease": {"action_deadline": 12.5}},
        ]
        if n > 1:
            trace.append({"event": "verification", "action_id": 1, "outcome": "committed", "b_before": 1,
                          "b_after": n, "at": 11.5, "header": {"byte_sha256": digest(raw)}})
        trace.extend([{"event": "action_outcome", "action_id": 1, "gain": n - 1, "seconds": 1.5, "at": 12},
                      {"event": "final", "n": n, "byte_sha256": digest(raw), "at": 12.25}])
        stderr = folder / "stderr.bin"
        write_ledger(stderr, trace)
        row.update(_solver_trace(stderr, folder / "timeline.jsonl", SimpleNamespace(
            started_at=10.0, finished_at=13.0, elapsed_seconds=3.0), digest(raw), n))
        dump(folder / "result.json", row)
        rows.append(row)

        # Leave the team cold receipt absent to exercise independent retention/receipt scope.
        if operator == "direct" or arm == "d1-team-cold":
            continue
        area = folder / "work/a5-action-0001"
        area.mkdir(parents=True)
        native = folder / "work/native-receipt"
        native.mkdir()
        seed_bytes = b'{"poses":[]}'
        (native / "seed.json").write_bytes(seed_bytes)
        base = {"seed": 7, "target_k": 2, "backend_sha256": binary_sha, "cleanup_confirmed": True,
                "input_sha256": PROBLEM.source_sha256, "problem_digest": PROBLEM.problem_digest,
                "source_n": 1, "source_sha256": digest(source)}
        if operator == "warm":
            receipt = native / "receipt.json"
            submitted = int(mode != "cold")
            dump(receipt, {**base, "engine": "packing-warm-v063", "variant": mode,
                           "proposed_n": 2 if n == 2 else 0, "output_sha256": digest(raw) if n == 2 else None,
                           "source_poses": 1, "source_model_id": MODEL_ID, "source_verifier_version": VERIFIER_VERSION,
                           "requested_seed_poses": submitted, "native_seed_sha256": digest(seed_bytes),
                           "initial_poses": 2, "native_profile": {"submitted_seed_poses": submitted,
                               "slices": [{"search_seconds": 0.75, "initialize_seconds": 0.25}]}})
        else:
            receipt = native / "action.json"
            stage = native / "slice.json"
            proposal = {"byte_sha256": digest(raw), "declared_n": 2}
            dump(stage, {"stage": "single", "seed": 7, "cleanup_confirmed": True, "seed_loaded_n": 1,
                         "captured": [proposal], "native_search_seconds": 0.5})
            dump(receipt, {**base, "engine": "team-v064", "mode": "single", "source_token_bound": True,
                           "seed_layout_sha256": digest(seed_bytes), "proposals": [proposal], "slices": [str(stage)]})
        dump(area / "origin.json", {"receipt": str(receipt)})

    write_ledger(root / "runs.jsonl", rows)
    write_ledger(root / "attempts.jsonl", rows)
    summary = {"status": "complete", "active_runs": 0, "planned_runs": len(rows), "completed_runs": len(rows),
               "planned_inputs": 1, "completed_inputs": 1, "status_counts": Counter(row["status"] for row in rows)}
    dump(root / "summary.json", summary)
    dump(root / "progress.json", summary)
    with sqlite3.connect(root / "checkpoint.sqlite3") as checkpoint:
        checkpoint.execute("CREATE TABLE attempts (run INTEGER, attempt INTEGER, row TEXT, terminal INTEGER)")
        checkpoint.executemany("INSERT INTO attempts VALUES (?, 1, ?, 1)", [(row["run"], json.dumps(row)) for row in rows])
    checkpoint.close()
    return root, sources, tmp_path / "export", name


def test_binds_referee_and_reports_wire_retention_independently_of_import(closed_d1):
    root, sources, out, name = closed_d1
    assert retention.main(["--phase", str(root), "--sources", str(sources), "--output", str(out)]) is None
    with (out / "retention.csv").open(newline="", encoding="utf-8") as stream:
        rows = {row["arm"]: row for row in csv.DictReader(stream)}
    assert len(rows) == 6
    assert {row["input"] for row in rows.values()} == {name}
    cold, warm, destroy = (rows[key] for key in ("d1-native-cold", "d1-full", "d1-destroy"))
    assert (cold["wire_retained_poses"], cold["import_stage"]) == ("1", "not_requested")
    assert (warm["wire_retained_poses"], warm["import_stage"], warm["acknowledged_poses"]) == ("0", "native_initialized", "1")
    assert warm["time_to_next_kit_seconds"] == "1.0"
    assert destroy["wire_retained_poses"] == "" and destroy["acknowledged_poses"] == "1"
    assert rows["d1-team-cold"]["receipt_status"] == "missing"
    assert rows["d1-team-warm"]["import_stage"] == "native_loaded"
    summary = json.loads((out / "summary.json").read_bytes())
    assert summary["matched"]["d1-full"]["matched_wire_retained_pose_delta"]["median"] == -1
    assert summary["matched"]["d1-team-warm"]["only_challenger_next_kit"] == 1
    assert {path.name for path in out.iterdir()} == {"retention.csv", "summary.json"}
    for path in out.iterdir():
        assert "private-source" not in path.read_text() and "placements" not in path.read_text().replace("wire placements", "")


@pytest.mark.parametrize("damage, message", [
    ("open", "complete R0 summary"),
    ("stdout", "stdout differs"),
    ("source", "witnessed source token or SHA-256 differs"),
])
def test_rejects_missing_completion_or_required_byte_binding(closed_d1, damage, message):
    root, sources, out, name = closed_d1
    if damage == "open":
        (root / "summary.json").unlink()
        (root / "runs.jsonl").write_bytes(b"must not read a live ledger")
    elif damage == "stdout":
        (root / "runs/000002/stdout.bin").write_bytes(b"modified stdout")
    else:
        # This private copy differs, even though the phase still pins the true witness and token.
        original = sources
        sources = sources.parent / "wrong-witness"
        (sources / "tokens").mkdir(parents=True)
        (sources / "source-receipt-private.json").write_bytes((original / "source-receipt-private.json").read_bytes())
        (sources / name).write_bytes((original / name).read_bytes() + b" ")
        (sources / "tokens" / name).write_bytes((original / "tokens" / name).read_bytes())
    with pytest.raises(ValueError, match=message):
        retention.export(root, sources, out)
    assert not out.exists()
