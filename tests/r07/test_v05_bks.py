from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from adagraph_nest.r07.problem import CONTRACT_VERSION, ContractError, parse
from adagraph_nest.r07.v05_bks import add_from_ledger, best_entry, main, verify_entry
from adagraph_nest.r07.verifier import MODEL_ID, VERIFIER_VERSION, verify_bytes


_INPUT = b'{"L":6000,"W":1500,"pieces":[{"id":"p01","quantity":1,"radius":705}]}'
_COMMIT = "a" * 40


def _json(value):
    return (json.dumps(value, default=str, indent=None) + "\n").encode()


def _hash(raw):
    return sha256(raw).hexdigest()


def _evidence(root, *, wall=120, n=4, forged=False):
    root.mkdir()
    run = root / "runs" / "000001"
    trial = run / "verify-0001"
    trial.mkdir(parents=True)
    problem = parse(_INPUT)
    placements = [
        {"set_id": i + 1, "piece_id": "p01", "center": [705 + i * 1411, 705]} for i in range(n)
    ]
    raw = b" " + _json({"placements": placements}) + b"\n"
    token = asdict(verify_bytes(problem, raw))
    assert token["verdict"] == "VALID"
    if forged:
        placements[-1]["center"] = placements[0]["center"]
        raw = _json({"placements": placements})
        # Every stored digest and historic verdict is internally consistent.
        token["byte_sha256"] = _hash(raw)

    contract = {
        "cleanup_confirmed": True, "deadline_met": True, "returncode": 0, "errors": [],
    }
    evidence = {
        "candidate.json": raw, "token.json": _json(token), "verifier.stderr": b"",
        "invocation.json": _json({"status": "exited", **contract}),
    }
    for name, data in evidence.items():
        (trial / name).write_bytes(data)
    (run / "input.json").write_bytes(_INPUT)
    manifest = _json({
        "version": 1, "dataset": "fixture", "code_commit": _COMMIT, "wall_seconds": wall,
        "solver_seconds": wall - 2, "seeds": [11], "arms": [{"id": "D6"}],
        "cases": [{"id": "plate", "sha256": _hash(_INPUT), "family": "plates", "split": "heldout"}],
    })
    schedule = _json([{"case_id": "plate", "seed": 11, "arm_ids": ["D6"]}])
    (root / "manifest.json").write_bytes(manifest)
    (root / "schedule.json").write_bytes(schedule)
    provenance = {
        "version": 1, "dataset": "fixture", "contract": CONTRACT_VERSION,
        "model_id": MODEL_ID, "verifier_version": VERIFIER_VERSION, "budget": {"wall_seconds": wall},
        "solver_seconds": wall - 2, "manifest_sha256": _hash(manifest), "schedule_sha256": _hash(schedule),
        "code_commit": _COMMIT, "observed_git_head": _COMMIT, "r07_source_dirty": False,
        "source_sha256": {"verifier.py": "b" * 64, "problem.py": "c" * 64},
    }
    (root / "provenance.json").write_bytes(_json(provenance))
    row = {
        "run": 1, "case_id": "plate", "seed": 11, "arm_id": "D6", "split": "heldout", "family": "plates",
        "input_path": "/historic/path/to/input.json", "stdout_path": "/historic/path/to/stdout.bin",
        "status": "valid", "verdict": "VALID", "runner_status": "exited", "n": n, "verified_n": n,
        "wall_seconds": 2, "wa_lower_mm2": str(token["wa_interval"][0]),
        "wa_upper_mm2": str(token["wa_interval"][1]), "problem_digest": problem.problem_digest,
        "input_sha256": _hash(_INPUT), "input_sha256_after": _hash(_INPUT), "output_sha256": _hash(raw),
        "output_bytes": len(raw), "external_recheck_cleanup_confirmed": True,
        "external_recheck_evidence": {name: _hash(data) for name, data in evidence.items()}, **contract,
    }
    ledger = root / "runs.jsonl"
    ledger.write_bytes(_json(row))
    return ledger, raw


def test_capsule_keeps_exact_raw_and_replays_after_origin_moves(tmp_path):
    registry = tmp_path / "registry"
    ledger, raw = _evidence(tmp_path / "original")
    pinned = _hash(ledger.read_bytes())
    capsule = add_from_ledger(registry, ledger, run_id=1, tier="historic", expected_ledger_sha256=pinned)
    saved = capsule.read_bytes()
    assert add_from_ledger(registry, ledger, run_id=1, tier="historic") == capsule
    assert capsule.read_bytes() == saved
    ledger.parent.rename(tmp_path / "moved")
    record = verify_entry(capsule)
    assert record["n"] == 4 and record["optimality"] is None
    assert record["source"]["code_commit"] == _COMMIT
    assert record["files_sha256"]["runs.jsonl"] == pinned
    with ZipFile(capsule) as archive:
        assert archive.read("candidate.json") == raw
        assert archive.read("input.json") == _INPUT


def test_registry_best_reads_one_tier_and_requires_global_proof(tmp_path):
    registry = tmp_path / "registry"
    full, _ = _evidence(tmp_path / "full")
    partial, _ = _evidence(tmp_path / "partial", n=3)
    add_from_ledger(registry, partial, run_id=1, tier="120s")
    expected = add_from_ledger(registry, full, run_id=1, tier="120s")
    proof = add_from_ledger(registry, full, run_id=1, tier="proven_optimal")
    record = verify_entry(proof)
    assert record["optimality"]["scope"] == MODEL_ID
    assert record["optimality"]["upper"] == record["n"] == 4
    assert [c["method"] for c in record["optimality"]["certificates"]] == ["equal_disk_projection"]
    assert best_entry(registry, record["problem_digest"], "120s")[0] == expected
    assert best_entry(registry, record["problem_digest"], "historic") is None
    with pytest.raises(ContractError, match="must equal"):
        add_from_ledger(registry, partial, run_id=1, tier="proven_optimal")
    with pytest.raises(ContractError, match="budget"):
        add_from_ledger(registry, full, run_id=1, tier="long")

    long, _ = _evidence(tmp_path / "extended", wall=180)
    assert verify_entry(add_from_ledger(registry, long, run_id=1, tier="long"))["source"]["wall_budget_seconds"] == 180
    with pytest.raises(ContractError, match="budget"):
        add_from_ledger(registry, long, run_id=1, tier="120s")


def test_independent_replay_rejects_internally_consistent_forged_token(tmp_path):
    ledger, _ = _evidence(tmp_path / "forged", forged=True)
    registry = tmp_path / "registry"
    with pytest.raises(ContractError, match="independent replay returned INVALID"):
        add_from_ledger(registry, ledger, run_id=1, tier="120s")
    assert not registry.exists()


@pytest.mark.parametrize("member", ["candidate.json", "token.json", "invocation.json"])
def test_tampered_archived_bytes_are_rejected_before_replay(tmp_path, member):
    ledger, _ = _evidence(tmp_path / "original")
    added = add_from_ledger(tmp_path / "registry", ledger, run_id=1, tier="120s")
    with ZipFile(added) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    files[member] += b" "
    with ZipFile(added, "w") as archive:
        for name, raw in files.items():
            archive.writestr(name, raw)
    with pytest.raises(ContractError, match="does not match the archived bytes"):
        verify_entry(added)
    with pytest.raises(ContractError):
        add_from_ledger(tmp_path / "registry", ledger, run_id=1, tier="120s")


def test_ledger_pin_and_full_commit_are_enforced(tmp_path):
    ledger, _ = _evidence(tmp_path / "original")
    registry = tmp_path / "registry"
    with pytest.raises(ContractError, match="full lowercase SHA-256"):
        add_from_ledger(registry, ledger, run_id=1, tier="120s", expected_ledger_sha256="ab")
    with pytest.raises(ContractError, match="pinned ledger SHA-256 does not match"):
        add_from_ledger(registry, ledger, run_id=1, tier="120s", expected_ledger_sha256="b" * 64)
    path = ledger.parent / "provenance.json"
    provenance = json.loads(path.read_bytes())
    provenance["code_commit"] = provenance["observed_git_head"] = "aaaaaaa"
    path.write_bytes(_json(provenance))
    with pytest.raises(ContractError, match="full observed Git SHA"):
        add_from_ledger(registry, ledger, run_id=1, tier="historic")


def test_cli_add_and_verify_use_relocatable_archive(tmp_path, monkeypatch, capsys):
    ledger, _ = _evidence(tmp_path / "original")
    monkeypatch.setattr("sys.argv", [
        "v05_bks", "add", "--registry", str(tmp_path / "registry"), "--ledger", str(ledger),
        "--run-id", "1", "--tier", "120s",
    ])
    assert main() == 0
    capsule = Path(json.loads(capsys.readouterr().out))
    monkeypatch.setattr("sys.argv", ["v05_bks", "verify", str(capsule)])
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["n"] == 4
