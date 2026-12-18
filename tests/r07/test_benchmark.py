from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import csv
import ctypes
import json
import os
from pathlib import Path
import sys
import textwrap

import pytest

from adagraph_nest.r07 import benchmark, problem, runner


_INPUT = b'{"L":6000,"W":1500,"pieces":[{"id":"disk","quantity":1,"radius":1}]}'
_VALID = b' { "placements": [{"set_id":1,"piece_id":"disk","center":[1,1]}]}\r\n'
_INVALID = _VALID.replace(b"[1,1]", b"[-2,1]")
_TWO = b'{"placements":[{"set_id":1,"piece_id":"disk","center":[1,1]},' \
       b'{"set_id":2,"piece_id":"disk","center":[4,1]}]}'
_FIXTURE = r"""
    import os
    from pathlib import Path
    import sys
    import time

    input_path, seed, seconds, target, work, literal, mode = sys.argv[1:]
    assert "case {seed} & evidence" in input_path
    assert Path(input_path).name == "input.json"
    assert int(seed) in (13, 17)
    assert float(seconds) > 0 and int(target) in (1, 2)
    assert Path.cwd() == Path(work)
    assert literal == 'argument & "quoted"'
    assert Path(input_path).read_bytes().endswith(b'}')
    output = b' { "placements": [{"set_id":1,"piece_id":"disk","center":[1,1]}]}\r\n'
    if mode == "invalid":
        output = output.replace(b"[1,1]", b"[-2,1]")
    if mode == "oversized":
        output += b" " * (8 * 1024 * 1024)
    if mode == "change_input":
        Path(input_path).write_bytes(b"changed")
    os.write(1, output)
    if mode == "affinity":
        import ctypes

        kernel = ctypes.windll.kernel32
        process_mask = ctypes.c_size_t()
        system_mask = ctypes.c_size_t()
        assert kernel.GetProcessAffinityMask(
            ctypes.c_void_p(-1), ctypes.byref(process_mask), ctypes.byref(system_mask),
        )
        os.write(2, str(process_mask.value).encode("ascii"))
    else:
        os.write(2, b"fixture diagnostic")
    if mode == "timeout":
        time.sleep(10)
    if mode == "nonzero":
        sys.exit(3)
"""
_ANYTIME_FIXTURE = r"""
    from hashlib import sha256
    import json
    import os
    import sys
    from time import monotonic

    started = monotonic()
    input_path, seed, seconds, work, anytime, engines, names, mode = sys.argv[1:]
    assert (anytime, engines, names) == ("--anytime", "--engines", "D0,D6")
    assert int(seed) == 13 and float(seconds) == 3

    def emit(event, **fields):
        fields.setdefault("at", monotonic())
        print(json.dumps({"event": event, **fields}), file=sys.stderr, flush=True)

    outputs = [
        b' { "placements": [{"set_id":1,"piece_id":"disk","center":[1,1]}]}\r\n',
        b'{"placements":[{"set_id":1,"piece_id":"disk","center":[1,1]},'
        b'{"set_id":2,"piece_id":"disk","center":[4,1]}]}',
    ]
    emit("invocation_start", mode="anytime", engines=["D0", "D6"], native_profile="strict", sharing="on")
    for action_id in (1, 2, 3):
        emit("dispatch", action_id=action_id, engine="D0" if action_id == 1 else "D6",
             target_k=action_id, seed=13, b_j=action_id - 1, allocation_seconds=.5,
             transfer={"mode": "cold" if action_id == 1 else "partial_init"})
        if action_id > 1:
            emit("transfer_result", action_id=action_id, source_loaded=True)
        emit("worker_finished", action_id=action_id, status="exited", returncode=0,
             cpu_seconds=.01, reported_peak_job_memory_bytes=4096)
        if action_id == 3:
            break
        byte_hash = sha256(outputs[action_id - 1]).hexdigest()
        emit("proposal", action_id=action_id, b_H=action_id - 1, byte_sha256=byte_hash,
             disposition="queued")
        at = monotonic()
        b_after = 8 if mode == "broken_trace" and action_id == 1 else action_id
        emit("verification", header={"action_id": action_id, "byte_sha256": byte_hash},
             outcome="committed", at=at, elapsed_seconds=at - started,
             b_before=action_id - 1, b_after=b_after)
        emit("commit", action_id=action_id, engine="D0" if action_id == 1 else "D6",
             target_k=action_id, b_C=b_after, elapsed_seconds=at - started,
             source_archived=action_id > 1, byte_sha256=byte_hash)

    output = outputs[-1] if mode != "invalid_final" else outputs[-1].replace(b"[4,1]", b"[2,1]")
    os.write(1, output)
    emit("final", n=2, byte_sha256=sha256(output).hexdigest(), engine_outcome="no_proposal")
"""


def _manifest(tmp_path, modes=("valid",)):
    (tmp_path / "original input.json").write_bytes(_INPUT)
    script = tmp_path / "fake solver.py"
    script.write_text(textwrap.dedent(_FIXTURE), encoding="utf-8")
    argv = [
        sys.executable, "-B", str(script), "{input}", "{seed}", "{seconds}", "{target_k}", "{work_dir}",
        'argument & "quoted"',
    ]
    return {
        "version": 1,
        "dataset": "synthetic fixtures",
        "setup": {
            "cache_policy": "fresh run paths",
            "host_conditions": "functional subprocess tests",
            "split_notes": "synthetic group labels",
        },
        "wall_seconds": 4,
        "solver_seconds": 3,
        "cleanup_reserve_seconds": 0.3,
        "job_memory_limit_bytes": 128 << 20,
        "seeds": [13],
        "cases": [{
            "id": "dev", "input": "original input.json", "split": "development",
            "target_k": 2, "family": "disk-one", "sha256": sha256(_INPUT).hexdigest(),
        }],
        "arms": [{
            "id": mode, "argv": [*argv, mode],
            "artifacts": {script.name: sha256(script.read_bytes()).hexdigest()},
        } for mode in modes],
    }


def _write_manifest(tmp_path, manifest):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def _add_holdout(tmp_path, manifest, raw, family="disk-two"):
    (tmp_path / "holdout.json").write_bytes(raw)
    manifest["cases"].append({
        "id": "held", "input": "holdout.json", "split": "heldout",
        "target_k": 1, "family": family, "sha256": sha256(raw).hexdigest(),
    })


def _jsonl(output):
    return [json.loads(line) for line in (output / "runs.jsonl").read_text().splitlines()]


@pytest.mark.skipif(os.name != "nt", reason="uses the Windows measured runner")
def test_benchmark_cli_records_exact_bytes_and_matched_order(tmp_path):
    manifest = _manifest(tmp_path, ("valid", "invalid"))
    held_raw = _INPUT.replace(b'"radius":1', b'"radius":2')
    _add_holdout(tmp_path, manifest, held_raw)
    manifest["seeds"].append(17)
    path = _write_manifest(tmp_path, manifest)
    output = tmp_path / "case {seed} & evidence"
    cli = runner.run_invocation(
        [sys.executable, "-m", "adagraph_nest.r07.benchmark", str(path), str(output)],
        cwd=tmp_path, stdout_path=tmp_path / "cli.out", stderr_path=tmp_path / "cli.err",
        wall_seconds=25,
    )
    assert cli.returncode == 0, (tmp_path / "cli.err").read_text()
    rows = _jsonl(output)
    assert [(r["case_id"], r["seed"], r["arm_id"]) for r in rows] == [
        (case, seed, arm) for case in ("dev", "held") for seed in (13, 17) for arm in ("valid", "invalid")
    ]
    for row in rows:
        expected_input = _INPUT if row["split"] == "development" else held_raw
        accepted = row["case_id"] == "dev" and row["arm_id"] == "valid"
        expected_output = _VALID if row["arm_id"] == "valid" else _INVALID
        assert Path(row["input_path"]).read_bytes() == expected_input
        assert Path(row["stdout_path"]).read_bytes() == expected_output
        assert row["input_sha256"] == row["input_sha256_after"] == sha256(expected_input).hexdigest()
        assert row["output_sha256"] == sha256(expected_output).hexdigest()
        assert row["stderr_sha256"] == sha256(b"fixture diagnostic").hexdigest()
        assert row["status"] == ("valid" if accepted else "invalid")
        assert row["n"] == int(accepted)
        assert row["verified_n"] == (1 if accepted else None)
        lo, hi = problem.waste_area_interval(problem.parse(expected_input), int(accepted))
        assert (Fraction(row["wa_lower_mm2"]), Fraction(row["wa_upper_mm2"])) == (lo, hi)
        assert row["wall_seconds"] == row["finished_at"] - row["started_at"]
        assert row["finished_at"] <= row["deadline"]
        assert row["external_recheck_seconds"] > 0
        assert row["deadline_met"] and row["cleanup_confirmed"]
        assert row["runner_status"] == "exited"
        assert row["requested_job_affinity_mask"] is None and row["runner_job_affinity_mask"] is None
        assert row["job_memory_limit_bytes"] == manifest["job_memory_limit_bytes"]
    with (output / "runs.csv").open(newline="", encoding="utf-8") as stream:
        assert [r["output_sha256"] for r in csv.DictReader(stream)] == [r["output_sha256"] for r in rows]
    provenance = json.loads((output / "provenance.json").read_text())
    assert (output / "manifest.json").read_bytes() == path.read_bytes()
    assert provenance["manifest_sha256"] == sha256(path.read_bytes()).hexdigest()
    assert provenance["budget"]["wall_seconds"] == 4
    assert provenance["arms"][0]["executable_sha256"] == sha256(Path(sys.executable).read_bytes()).hexdigest()
    summary = json.loads((output / "summary.json").read_text())
    assert summary["status"] == "complete" and summary["completed_runs"] == 8
    assert {(r["split"], r["arm_id"], r["valid_fraction"]) for r in summary["by_split_arm_seed"]} == {
        ("development", "valid", 1), ("development", "invalid", 0),
        ("heldout", "valid", 0), ("heldout", "invalid", 0),
    }
    with pytest.raises(FileExistsError):
        benchmark.run_benchmark(path, output)


@pytest.mark.skipif(os.name != "nt", reason="uses the Windows measured runner")
def test_benchmark_fails_closed_and_keeps_diagnostics(tmp_path):
    manifest = _manifest(tmp_path, ("timeout", "nonzero", "oversized", "change_input"))
    manifest.update(wall_seconds=2, solver_seconds=1, cleanup_reserve_seconds=0.4)
    output = tmp_path / "case {seed} & evidence"
    summary = benchmark.run_benchmark(_write_manifest(tmp_path, manifest), output)
    assert summary["status"] == "complete"
    rows = _jsonl(output)
    assert [row["status"] for row in rows] == ["timeout", "nonzero_exit", "invalid", "input_changed"]
    assert rows[0]["returncode"] is None and rows[0]["cleanup_confirmed"]
    assert rows[1]["returncode"] == 3
    assert rows[2]["output_sha256"] == sha256(_VALID + b" " * (8 * 1024 * 1024)).hexdigest()
    assert rows[2]["output_bytes"] > problem.MAX_OUTPUT_BYTES
    assert rows[3]["input_sha256_after"] == sha256(b"changed").hexdigest()
    assert all(row["n"] == 0 and row["verified_n"] is None for row in rows)
    assert all(row["wa_lower_mm2"] == row["wa_upper_mm2"] == "9000000" for row in rows)
    assert all(row["external_recheck_seconds"] is None for row in rows)
    assert all(row["output_sha256"] == sha256(_VALID).hexdigest() for row in [rows[0], rows[1], rows[3]])


@pytest.mark.parametrize("change, message", [
    ("hash", "input SHA-256 mismatch"),
    ("artifact", "artifact SHA-256 mismatch"),
    ("template", "invalid placeholder"),
    ("family", "family .* crosses"),
    ("canonical", "canonical input crosses"),
    ("budget", "must fit"),
    ("affinity", "job_affinity_mask must be an integer"),
    ("duplicate", "duplicate seed"),
])
def test_manifest_preflights_entire_campaign(tmp_path, change, message):
    manifest = _manifest(tmp_path)
    if change == "hash":
        manifest["cases"][0]["sha256"] = "0" * 64
    elif change == "artifact":
        manifest["arms"][0]["artifacts"]["fake solver.py"] = "0" * 64
    elif change == "template":
        manifest["arms"][0]["argv"][4] = "--seed={seed}"
    elif change == "family":
        _add_holdout(tmp_path, manifest, _INPUT.replace(b'"radius":1', b'"radius":2'), "disk-one")
    elif change == "canonical":
        _add_holdout(tmp_path, manifest, b" " + _INPUT)
    elif change == "budget":
        manifest["solver_seconds"] = 3.8
    elif change == "affinity":
        manifest["job_affinity_mask"] = True
    else:
        manifest["seeds"].append(13)
    path = _write_manifest(tmp_path, manifest)
    output = tmp_path / "absent"
    with pytest.raises(ValueError, match=message):
        benchmark.run_benchmark(path, output)
    assert not output.exists()


@pytest.mark.skipif(os.name != "nt", reason="uses Windows manifest paths")
def test_unconfirmed_cleanup_records_failure_and_stops_campaign(tmp_path, monkeypatch):
    manifest = _manifest(tmp_path, ("valid", "invalid"))
    run_invocation = runner.run_invocation

    def invoke(*args, **kwargs):
        result = run_invocation(*args, **kwargs)
        assert result.status == "exited" and result.returncode == 0 and result.cleanup_confirmed
        return replace(
            result, finished_at=result.deadline + 0.1, termination_requested=True,
            cleanup_confirmed=False, errors=("fixture unconfirmed drain",),
        )

    monkeypatch.setattr(benchmark.runner, "run_invocation", invoke)
    output = tmp_path / "case {seed} & evidence"
    summary = benchmark.run_benchmark(_write_manifest(tmp_path, manifest), output)
    assert summary["status"] == "aborted_cleanup_unconfirmed"
    assert summary["completed_runs"] == 1 and summary["planned_runs"] == 2
    row, = _jsonl(output)
    assert row["status"] == "timeout" and not row["deadline_met"]
    assert row["n"] == 0 and row["external_recheck_seconds"] is None
    assert row["output_sha256"] == sha256(_VALID).hexdigest()


@pytest.mark.skipif(os.name != "nt", reason="uses the Windows measured runner")
def test_requested_affinity_reaches_the_native_process(tmp_path):
    kernel = ctypes.windll.kernel32
    process_mask = ctypes.c_size_t()
    system_mask = ctypes.c_size_t()
    assert kernel.GetProcessAffinityMask(
        ctypes.c_void_p(-1), ctypes.byref(process_mask), ctypes.byref(system_mask),
    )
    mask = process_mask.value & -process_mask.value
    manifest = _manifest(tmp_path, ("affinity",))
    manifest["job_affinity_mask"] = mask
    output = tmp_path / "case {seed} & evidence"
    benchmark.run_benchmark(_write_manifest(tmp_path, manifest), output)
    row, = _jsonl(output)
    assert row["status"] == "valid", row["errors"]
    assert row["requested_job_affinity_mask"] == row["runner_job_affinity_mask"] == mask
    assert int(Path(row["stderr_path"]).read_bytes()) == mask
    assert json.loads((output / "provenance.json").read_text())["budget"]["job_affinity_mask"] == mask


def _anytime_manifest(tmp_path, modes=("valid", "invalid_final", "broken_trace")):
    manifest = _manifest(tmp_path)
    script = tmp_path / "fake anytime.py"
    script.write_text(textwrap.dedent(_ANYTIME_FIXTURE), encoding="utf-8")
    del manifest["cases"][0]["target_k"]
    manifest["cases"][0]["metadata"] = {"shape": ["disk"], "size_group": "tiny"}
    manifest["dataset_metadata"] = {"revision": "test", "stratification": ["shape", "size_group"]}
    manifest["order"] = {"strategy": "counterbalance", "seed": 11}
    manifest["arms"] = [{
        "id": mode, "mode": "anytime",
        "argv": [sys.executable, "-B", str(script), "{input}", "{seed}", "{seconds}", "{work_dir}",
                 "--anytime", "--engines", "D0,D6", mode],
        "artifacts": {script.name: sha256(script.read_bytes()).hexdigest()},
    } for mode in modes]
    return manifest


@pytest.mark.skipif(os.name != "nt", reason="uses the Windows measured runner")
def test_anytime_timeline_and_independent_paired_quality(tmp_path):
    manifest = _anytime_manifest(tmp_path)
    observed_head = benchmark._code_provenance(None)["observed_git_head"]
    if observed_head is not None:
        manifest["code_commit"] = observed_head
    output = tmp_path / "evidence"
    summary = benchmark.run_benchmark(_write_manifest(tmp_path, manifest), output)
    assert summary["status"] == "complete"
    ordered = _jsonl(output)
    rows = {row["arm_id"]: row for row in ordered}
    assert {arm: (row["status"], row["n"]) for arm, row in rows.items()} == {
        "valid": ("valid", 2), "invalid_final": ("invalid", 0), "broken_trace": ("valid", 2),
    }
    for row in ordered:
        assert row["mode"] == "anytime" and row["target_k"] is None and "--target-k" not in row["argv"]
        assert row["engine_outcome_reported"] == "no_proposal"
        assert row["deadline"] - row["started_at"] == pytest.approx(manifest["wall_seconds"])
        assert row["cpu_seconds"] >= 0 and row["reported_peak_job_memory_bytes"] > 0
        assert row["external_recheck_cleanup_confirmed"]
        assert row["external_recheck_cpu_seconds"] >= 0
        assert row["external_recheck_reported_peak_job_memory_bytes"] > 0
        assert row["external_recheck_total_processes"] >= 1

    valid = rows["valid"]
    assert Path(valid["stdout_path"]).read_bytes() == _TWO
    assert valid["trace_gain_chain"] == "consistent"
    assert [g["n_after"] for g in valid["gain_trajectory_reported"]] == [1, 2]
    assert all(g["action_elapsed_seconds"] > 0 for g in valid["gain_trajectory_reported"])
    assert valid["time_to_first_gain_solver_seconds_reported"] < valid["time_to_last_gain_solver_seconds_reported"]
    assert 0 <= valid["time_to_first_gain_outer_seconds_reported"] < valid["time_to_last_gain_outer_seconds_reported"]
    assert valid["trace_event_counts"]["dispatch"] == 3 and valid["trace_event_counts"]["commit"] == 2
    timeline_raw = Path(valid["timeline_path"]).read_bytes()
    assert valid["timeline_sha256"] == sha256(timeline_raw).hexdigest()
    timeline = [json.loads(line) for line in timeline_raw.splitlines()]
    action2 = {e["reported"]["event"]: e["reported"] for e in timeline if e["action_id"] == 2}
    assert action2["dispatch"]["transfer"]["mode"] == "partial_init"
    assert action2["transfer_result"]["source_loaded"]
    assert action2["proposal"]["b_H"] == 1
    assert action2["worker_finished"]["reported_peak_job_memory_bytes"] == 4096
    trial = Path(valid["stdout_path"]).parent / "verify-0001"
    assert (trial / "candidate.json").read_bytes() == _TWO
    for name, digest in valid["external_recheck_evidence"].items():
        assert sha256((trial / name).read_bytes()).hexdigest() == digest
    assert rows["broken_trace"]["trace_gain_chain"] == "unreconciled"
    assert rows["invalid_final"]["trace_gain_chain"] == "unreconciled"
    assert rows["broken_trace"]["time_to_first_gain_outer_seconds_reported"] is None

    provenance = json.loads((output / "provenance.json").read_bytes())
    schedule = (output / "schedule.json").read_bytes()
    assert provenance["schedule_sha256"] == sha256(schedule).hexdigest()
    assert json.loads(schedule)[0]["arm_ids"] == [row["arm_id"] for row in ordered]
    assert provenance["dataset_metadata"] == manifest["dataset_metadata"]
    assert provenance["code_commit"] == provenance["declared_code_commit"] == observed_head
    assert provenance["source_sha256"]["benchmark.py"] == sha256(Path(benchmark.__file__).read_bytes()).hexdigest()
    quality = json.loads((output / summary["matched_quality_path"]).read_bytes())
    assert quality["complete_blocks"] == quality["planned_blocks"] == 1
    paired = {(p["arm_a"], p["arm_b"]): p for p in quality["pairs"]}
    win = paired["valid", "invalid_final"]
    assert (win["a"]["status"], win["b"]["status"], win["outcome_for_a"]) == ("valid", "invalid", "win")
    assert Fraction(win["wa_b_minus_a_lower_mm2"]) == 2 * problem.PI_LOWER
    tie = paired["valid", "broken_trace"]
    assert tie["outcome_for_a"] == "tie" and tie["wa_b_minus_a_lower_mm2"] == tie["wa_b_minus_a_upper_mm2"] == "0"


@pytest.mark.skipif(os.name != "nt", reason="uses the Windows measured runner")
def test_external_recheck_timeout_preserves_files_and_scores_zero(tmp_path, monkeypatch):
    manifest = _manifest(tmp_path)
    manifest["recheck_seconds"] = 1
    output = tmp_path / "case {seed} & evidence"

    def invoke(argv, **options):
        assert argv[2] == "adagraph_nest.r07.isolated_verify"
        return runner.run_invocation(
            [sys.executable, "-c", "import time; print('recheck fixture', flush=True); time.sleep(10)"], **options,
        )

    monkeypatch.setattr(benchmark.isolated_verify, "run_invocation", invoke)
    summary = benchmark.run_benchmark(_write_manifest(tmp_path, manifest), output)
    assert summary["status"] == "complete"
    row, = _jsonl(output)
    assert row["status"] == "recheck_timeout" and row["external_recheck_cleanup_confirmed"]
    assert row["n"] == 0 and row["verified_n"] is None
    trial = Path(row["stdout_path"]).parent / "verify-0001"
    assert (trial / "candidate.json").read_bytes() == _VALID
    assert (trial / "token.json").read_bytes().strip() == b"recheck fixture"
    assert json.loads((trial / "invocation.json").read_bytes())["status"] == "timed_out"


def test_predeclared_order_retains_blocks_and_balances_positions(tmp_path):
    manifest = _anytime_manifest(tmp_path)
    second = _INPUT.replace(b'"radius":1', b'"radius":2')
    _add_holdout(tmp_path, manifest, second)
    manifest["seeds"] = [13, 17, 23]
    _, seeds, cases, arms, *_ = benchmark._read_manifest(json.dumps(manifest).encode(), tmp_path)
    order = manifest["order"]
    counterbalanced = benchmark._ordered_blocks(cases, seeds, arms, order)
    assert counterbalanced == benchmark._ordered_blocks(cases, seeds, arms, order)
    assert {(case.id, seed) for case, seed, _ in counterbalanced} == {
        (case.id, seed) for case in cases for seed in seeds
    }
    for position in range(len(arms)):
        assert sorted(block_arms[position].id for _, _, block_arms in counterbalanced) == sorted(
            arm.id for arm in arms for _ in range(2)
        )
    shuffled = benchmark._ordered_blocks(cases, seeds, arms, {**order, "strategy": "shuffle"})
    assert [(case.id, seed) for case, seed, _ in shuffled] == [
        (case.id, seed) for case, seed, _ in counterbalanced
    ]
    assert all(set(a.id for a in block_arms) == set(a.id for a in arms) for _, _, block_arms in shuffled)


@pytest.mark.parametrize("change, pattern", [
    ("target", "cannot bind a fixed target"), ("mixed", "needs target_k"),
    ("mode", "must declare mode anytime"), ("order", "invalid fields in order"),
    ("metadata", "dataset_metadata must be an object"), ("commit", "full Git SHA"),
])
def test_anytime_manifest_rejects_invalid_fields(tmp_path, change, pattern):
    manifest = _anytime_manifest(tmp_path)
    arm = manifest["arms"][0]
    if change == "target":
        arm["argv"].append("{target_k}")
    elif change == "mixed":
        arm["mode"] = "fixed"
        arm["argv"].remove("--anytime")
    elif change == "mode":
        del arm["mode"]
    elif change == "order":
        manifest["order"]["undeclared"] = 1
    elif change == "metadata":
        manifest["dataset_metadata"] = []
    else:
        manifest["code_commit"] = "47d81b0"
    with pytest.raises(ValueError, match=pattern):
        benchmark._read_manifest(json.dumps(manifest).encode(), tmp_path)


def test_manifest_without_manual_hashes(tmp_path):
    manifest = _manifest(tmp_path)
    manifest["cases"][0].pop("sha256")
    manifest["cases"][0]["id"] = "set_000001"
    manifest["arms"][0]["artifacts"] = ["fake solver.py"]
    _, _, cases, arms, _, _, _ = benchmark._read_manifest(json.dumps(manifest).encode(), tmp_path)
    assert cases[0].id == "set_000001"
    assert cases[0].problem.source_sha256 == sha256(_INPUT).hexdigest()
    assert arms[0].artifacts[str(tmp_path / "fake solver.py")] == sha256((tmp_path / "fake solver.py").read_bytes()).hexdigest()


def test_readable_results_have_names_and_no_hashes():
    row = {"case_id": "agn-legacy", "arm_id": "D0", "seed": 13, "status": "valid", "n": 2,
           "wa_lower_mm2": "1234567", "wa_upper_mm2": "1234567", "wall_seconds": 1.25,
           "deadline_met": True, "cleanup_confirmed": True, "input_sha256": "a" * 64}
    result = benchmark.readable_result(row, "set_000123.json", 120)
    assert result["input"] == "set_000123.json" and result["arm"] == "D0"
    assert result["kits"] == 2 and result["wa_upper_m2"] == "1.234567"
    assert not any("sha" in key for key in result)
