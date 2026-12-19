from dataclasses import asdict, replace
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

import pytest

from adagraph_nest.r07 import sota_native
from adagraph_nest.r07.problem import ContractError, Pose, empty_output, parse, parse_output, serialize
from adagraph_nest.r07.runner import InvocationResult
from adagraph_nest.r07.verifier import verify_bytes


SOURCE = b"""{"L":6000,"W":1500,"pieces":[
  {"id":"panel","quantity":2,"vertices":[[73,15],[573,15],[573,155],[273,155],[273,235],[73,235]]},
  {"id":"disk","quantity":1,"radius":50}
]}"""


@pytest.fixture
def problem_path(tmp_path):
    path = tmp_path / "set_000000.json"
    path.write_bytes(SOURCE)
    return path


def test_stage_problem_preserves_fractional_displacements():
    original = SOURCE.replace(b"[573,15]", b"[573.023461,15]")
    staged = json.loads(sota_native._stage_problem(parse(original)))
    first, second, *_ = staged["pieces"][0]["vertices"]
    assert first == [0, 0] and second == [500.023461, 0]
    assert staged["pieces"][1]["radius"] == 50


def test_team_native_binary_and_windows_job_wrapper(problem_path, tmp_path):
    executable = os.environ.get("AGN_TEAM_NATIVE_EXE")
    if os.name != "nt" or not executable:
        pytest.skip("provide a local team solver build for the Windows native integration test")
    binary = Path(executable).resolve(strict=True)
    problem = parse(SOURCE)
    command = subprocess.run([binary, problem_path, "--seconds", "2", "--seed", "13", "--threads", "1", "--max-k", "3"],
                             capture_output=True, check=True, timeout=4)
    assert json.loads(command.stdout)["n"] == 3
    result = sota_native.search(problem_path, backend_path=binary, work_dir=tmp_path / "work",
                                seed=13, deadline=monotonic() + 6)
    token = verify_bytes(problem, result.raw)
    assert result.cleanup_confirmed and token.verdict == "VALID" and token.n == result.n >= 3


@pytest.mark.skipif(os.name != "nt", reason="independent Windows verifier Job")
def test_wrapper_does_not_admit_native_overlap(problem_path, tmp_path, monkeypatch):
    def counterfeit(*args, cwd, stdout_path, stderr_path, **kwargs):
        pose = {"x": 100, "y": 100, "theta": 0}
        stdout_path.write_text(json.dumps({
            "n": 1, "poses": [pose | {"type_index": 0}] * 2 + [pose | {"type_index": 1}],
        }))
        at = monotonic()
        return InvocationResult((), str(cwd), str(stdout_path), str(stderr_path), at, at + 1, at + 1, at,
                                "exited", 221, 0, False, True, (), 0.0, 1024, 1, None, None)

    monkeypatch.setattr(sota_native, "run_invocation", counterfeit)
    result = sota_native.search(problem_path, backend_path=sys.executable, work_dir=tmp_path / "work",
                                seed=0, deadline=monotonic() + 5)
    assert result.raw == empty_output() and result.cleanup_confirmed


def test_unconfirmed_native_cleanup_does_not_launch_verifier(problem_path, tmp_path, monkeypatch):
    def incomplete(*args, cwd, stdout_path, stderr_path, **kwargs):
        at = monotonic()
        invocation = InvocationResult((), str(cwd), str(stdout_path), str(stderr_path), at, at + 1, at + 1, at,
                                      "timed_out", 221, None, True, True, (), None, None, 1, None, None)
        return replace(invocation, cleanup_confirmed=False)

    monkeypatch.setattr(sota_native, "run_invocation", incomplete)
    result = sota_native.search(problem_path, backend_path=sys.executable, work_dir=tmp_path / "work",
                                seed=0, deadline=monotonic() + 5)
    assert result.raw == empty_output() and not result.cleanup_confirmed


def test_expired_budget_returns_empty(problem_path, tmp_path):
    result = sota_native.search(problem_path, backend_path=sys.executable, work_dir=tmp_path / "work",
                                seed=0, deadline=monotonic() - 1)
    assert result.raw == empty_output() and result.cleanup_confirmed


def _native_binary() -> Path:
    executable = os.environ.get("AGN_TEAM_NATIVE_EXE")
    if os.name != "nt" or not executable:
        pytest.skip("provide a local team solver build for the Windows native integration test")
    return Path(executable).resolve(strict=True)


def _poses_from_native(payload: dict) -> tuple[Pose, ...]:
    return tuple(
        Pose(f"native:{i}", item["type_index"], float(item["x"]), float(item["y"]),
             float(item["theta"]), sota_native.ENGINE)
        for i, item in enumerate(payload["poses"])
    )


def test_native_gls_and_smart_swap_modes(problem_path):
    binary = _native_binary()
    problem = parse(SOURCE)
    for extra_args in (
        ["--gls-mode", "metr"],
        ["--gls-mode", "sparrow"],
        ["--gls-mode", "sparrow", "--swap-mode", "smart"],
    ):
        command = subprocess.run(
            [binary, problem_path, "--seconds", "2", "--seed", "13", "--threads", "1", "--max-k", "3", *extra_args],
            capture_output=True, check=True, timeout=10,
        )
        payload = json.loads(command.stdout)
        assert payload["n"] == 3
        poses = _poses_from_native(payload)
        token = verify_bytes(problem, serialize(problem, poses))
        assert token.verdict == "VALID" and token.n == 3


def test_native_invalid_gls_and_swap_modes_fail(problem_path):
    binary = _native_binary()
    for bad_args in (["--gls-mode", "unknown"], ["--swap-mode", "unknown"]):
        command = subprocess.run(
            [binary, problem_path, "--seconds", "1", "--seed", "13", "--threads", "1", "--max-k", "1", *bad_args],
            capture_output=True, timeout=10,
        )
        assert command.returncode != 0


def test_native_seed_layout_advances_and_blocks_echo(problem_path, tmp_path):
    binary = _native_binary()
    problem = parse(SOURCE)
    seed_payload = {
        "n": 1,
        "poses": [
            {"type_index": 0, "x": 300.0, "y": 10.0, "theta": math.pi / 2},
            {"type_index": 0, "x": 600.0, "y": 10.0, "theta": math.pi / 2},
            {"type_index": 1, "x": 1000.0, "y": 100.0, "theta": 0.0},
        ],
    }
    seed_token = verify_bytes(problem, serialize(problem, _poses_from_native(seed_payload)))
    assert seed_token.verdict == "VALID" and seed_token.n == 1
    seed_path = tmp_path / "seed.json"
    seed_path.write_text(json.dumps(seed_payload), encoding="utf-8")

    advance = subprocess.run(
        [binary, problem_path, "--seed-layout", str(seed_path), "--max-k", "3",
         "--seconds", "2", "--seed", "13", "--threads", "1"],
        capture_output=True, check=True, timeout=10,
    )
    advance_payload = json.loads(advance.stdout)
    assert advance_payload["n"] >= 2
    advance_token = verify_bytes(problem, serialize(problem, _poses_from_native(advance_payload)))
    assert advance_token.verdict == "VALID" and advance_token.n == advance_payload["n"]

    no_echo = subprocess.run(
        [binary, problem_path, "--seed-layout", str(seed_path), "--max-k", "1",
         "--seconds", "1", "--seed", "13", "--threads", "1"],
        capture_output=True, check=True, timeout=10,
    )
    no_echo_payload = json.loads(no_echo.stdout)
    assert no_echo_payload["n"] == 0 and no_echo_payload["poses"] == []


def test_native_seed_layout_accepts_tight_1mm_seed(problem_path, tmp_path):
    binary = _native_binary()
    problem = parse(SOURCE)
    seed_payload = {
        "n": 1,
        "poses": [
            {"type_index": 0, "x": 10.0, "y": 10.0, "theta": 0.0},
            {"type_index": 0, "x": 511.0002, "y": 10.0, "theta": 0.0},
            {"type_index": 1, "x": 1200.0, "y": 100.0, "theta": 0.0},
        ],
    }
    seed_token = verify_bytes(problem, serialize(problem, _poses_from_native(seed_payload)))
    assert seed_token.verdict == "VALID" and seed_token.n == 1
    seed_path = tmp_path / "tight_seed.json"
    seed_path.write_text(json.dumps(seed_payload), encoding="utf-8")

    command = subprocess.run(
        [binary, problem_path, "--seed-layout", str(seed_path), "--max-k", "2",
         "--seconds", "2", "--seed", "13", "--threads", "1"],
        capture_output=True, check=True, timeout=10,
    )
    payload = json.loads(command.stdout)
    assert payload["n"] == 2
    token = verify_bytes(problem, serialize(problem, _poses_from_native(payload)))
    assert token.verdict == "VALID" and token.n == 2


def _valid_1kit_poses() -> tuple[Pose, ...]:
    return (
        Pose("s:0", 0, 300.0, 10.0, math.pi / 2, "seed"),
        Pose("s:1", 0, 600.0, 10.0, math.pi / 2, "seed"),
        Pose("s:2", 1, 1000.0, 100.0, 0.0, "seed"),
    )


def _valid_2kit_native_payload() -> dict:
    return {
        "n": 2,
        "poses": [
            {"type_index": 0, "x": 300.0, "y": 10.0, "theta": math.pi / 2},
            {"type_index": 0, "x": 600.0, "y": 10.0, "theta": math.pi / 2},
            {"type_index": 0, "x": 900.0, "y": 10.0, "theta": math.pi / 2},
            {"type_index": 0, "x": 1200.0, "y": 10.0, "theta": math.pi / 2},
            {"type_index": 1, "x": 1500.0, "y": 100.0, "theta": 0.0},
            {"type_index": 1, "x": 1700.0, "y": 100.0, "theta": 0.0},
        ],
    }


def test_extract_seed_layout_roundtrip_nonconvex_and_circle():
    problem = parse(SOURCE)
    poses = (
        Pose("p:0", 0, 350.0, 100.0, 1.1, "test"),
        Pose("p:1", 0, 950.0, 100.0, 1.1, "test"),
        Pose("p:2", 1, 1500.0, 250.0, 0.0, "test"),
    )
    raw = serialize(problem, poses)

    n, seed_bytes = sota_native.extract_seed_layout(problem, raw)
    assert n == 1
    payload = json.loads(seed_bytes)
    assert payload["n"] == 1
    assert len(payload["poses"]) == 3

    disk_pose = next(item for item in payload["poses"] if item["type_index"] == 1)
    assert disk_pose["x"] == pytest.approx(1500.0, abs=1e-12)
    assert disk_pose["y"] == pytest.approx(250.0, abs=1e-12)
    assert disk_pose["theta"] == 0.0

    recovered = tuple(
        Pose(f"rec:{i}", item["type_index"], float(item["x"]), float(item["y"]), float(item["theta"]), "seed")
        for i, item in enumerate(payload["poses"])
    )
    reserialized = serialize(problem, recovered)
    expected_placements = parse_output(problem, raw)
    actual_placements = parse_output(problem, reserialized)
    for exp, act in zip(expected_placements, actual_placements):
        assert exp.type_index == act.type_index
        if exp.center is not None:
            assert math.hypot(float(exp.center[0] - act.center[0]), float(exp.center[1] - act.center[1])) <= 1e-6
        else:
            max_err = max(
                math.hypot(float(ev[0] - av[0]), float(ev[1] - av[1]))
                for ev, av in zip(exp.vertices, act.vertices)
            )
            assert max_err <= 1e-6


def test_extract_seed_layout_rejects_reflected_or_empty():
    problem = parse(SOURCE)
    with pytest.raises(ContractError):
        sota_native.extract_seed_layout(problem, empty_output())

    raw = serialize(problem, _valid_1kit_poses())
    doc = json.loads(raw)
    for placement in doc["placements"]:
        if "vertices" in placement:
            placement["vertices"] = [[x, 1000.0 - y] for x, y in placement["vertices"]]
            break
    mirrored_raw = json.dumps(doc).encode("utf-8")
    with pytest.raises(ContractError):
        sota_native.extract_seed_layout(problem, mirrored_raw)


@pytest.mark.skipif(os.name != "nt", reason="independent Windows verifier Job")
def test_search_and_run_proposal_pass_gls_swap_and_seed_flags(problem_path, tmp_path, monkeypatch):
    problem = parse(SOURCE)
    seed_raw = serialize(problem, _valid_1kit_poses())
    recorded = []

    def fake_run(argv, *, cwd, stdout_path, stderr_path, **kwargs):
        seed_file = Path(cwd) / "seed.json"
        assert seed_file.is_file()
        seed_doc = json.loads(seed_file.read_text(encoding="utf-8"))
        assert seed_doc["n"] == 1
        recorded.append(list(argv))
        stdout_path.write_text(json.dumps(_valid_2kit_native_payload()), encoding="utf-8")
        at = monotonic()
        return InvocationResult(tuple(argv), str(cwd), str(stdout_path), str(stderr_path), at, at + 0.1, at + 0.1, at,
                                "exited", 221, 0, False, True, (), 0.0, 1024, 1, None, None)

    monkeypatch.setattr(sota_native, "run_invocation", fake_run)

    proposal = sota_native.run_proposal(
        problem_path,
        backend_path=sys.executable,
        work_dir=tmp_path / "work-proposal",
        seed=7,
        deadline=monotonic() + 5,
        gls_mode="sparrow",
        swap_mode="smart",
        seed_raw=seed_raw,
        max_k=3,
    )
    assert proposal.cleanup_confirmed
    assert proposal.n == 2
    assert proposal.raw is not None
    assert proposal.receipt_path.is_file()

    result = sota_native.search(
        problem_path,
        backend_path=sys.executable,
        work_dir=tmp_path / "work-search",
        seed=7,
        deadline=monotonic() + 5,
        gls_mode="sparrow",
        swap_mode="smart",
        seed_raw=seed_raw,
        max_k=3,
    )
    assert result.cleanup_confirmed
    assert result.n == 2

    assert len(recorded) == 2
    for argv in recorded:
        pairs = list(zip(argv, argv[1:]))
        assert ("--gls-mode", "sparrow") in pairs
        assert ("--swap-mode", "smart") in pairs
        assert ("--seed-layout", "seed.json") in pairs
        assert ("--max-k", "3") in pairs


def test_search_warm_end_to_end_native(problem_path, tmp_path):
    binary = _native_binary()
    problem = parse(SOURCE)
    valid_1kit_raw = serialize(problem, _valid_1kit_poses())
    assert verify_bytes(problem, valid_1kit_raw).verdict == "VALID"

    result = sota_native.search(
        problem_path,
        backend_path=binary,
        work_dir=tmp_path / "work",
        seed=13,
        deadline=monotonic() + 6,
        gls_mode="sparrow",
        swap_mode="smart",
        seed_raw=valid_1kit_raw,
        max_k=3,
    )
    assert result.cleanup_confirmed
    assert result.n >= 2
    assert verify_bytes(problem, result.raw).verdict == "VALID"


def test_run_proposal_skips_verifier_and_enforces_strict_seed_improvement(problem_path, tmp_path, monkeypatch):
    problem = parse(SOURCE)
    seed_raw = serialize(problem, _valid_1kit_poses())

    def forbid_verifier(*args, **kwargs):
        raise AssertionError("run_proposal must not invoke IsolatedVerifier")

    def echo_run(argv, *, cwd, stdout_path, stderr_path, **kwargs):
        stdout_path.write_text(json.dumps(json.loads((Path(cwd) / "seed.json").read_text(encoding="utf-8"))), encoding="utf-8")
        at = monotonic()
        return InvocationResult(tuple(argv), str(cwd), str(stdout_path), str(stderr_path), at, at + 0.1, at + 0.1, at,
                                "exited", 221, 0, False, True, (), 0.0, 1024, 1, None, None)

    monkeypatch.setattr(sota_native, "IsolatedVerifier", forbid_verifier)
    monkeypatch.setattr(sota_native, "run_invocation", echo_run)
    proposal = sota_native.run_proposal(
        problem_path,
        backend_path=sys.executable,
        work_dir=tmp_path / "work-echo",
        seed=5,
        deadline=monotonic() + 5,
        seed_raw=seed_raw,
    )
    assert proposal.raw is None and proposal.n == 0 and proposal.outcome == "no_proposal"
    assert proposal.cleanup_confirmed and proposal.receipt_path.is_file()


def test_main_forwards_gls_swap_seed_output_and_max_k(problem_path, tmp_path, monkeypatch):
    problem = parse(SOURCE)
    seed_raw = serialize(problem, _valid_1kit_poses())
    seed_output = tmp_path / "seed_out.json"
    seed_output.write_bytes(seed_raw)
    captured = {}

    def fake_search(path, **kwargs):
        captured["path"] = path
        captured.update(kwargs)
        return sota_native.SearchResult(empty_output(), 0, None, True)

    monkeypatch.setattr(sota_native, "search", fake_search)
    rc = sota_native.main([
        str(problem_path),
        "--backend-path", sys.executable,
        "--work-dir", str(tmp_path / "work-cli"),
        "--seconds", "2",
        "--seed", "9",
        "--threads", "1",
        "--anytime",
        "--engine", sota_native.ENGINE,
        "--gls-mode", "metr",
        "--swap-mode", "smart",
        "--seed-output", str(seed_output),
        "--max-k", "4",
    ])
    assert rc == 0
    assert captured["path"] == problem_path
    assert captured["gls_mode"] == "metr"
    assert captured["swap_mode"] == "smart"
    assert captured["seed_raw"] == seed_raw
    assert captured["max_k"] == 4


def _valid_1kit_native_payload() -> dict:
    return {
        "n": 1,
        "poses": [
            {"type_index": 0, "x": 300.0, "y": 10.0, "theta": math.pi / 2},
            {"type_index": 0, "x": 600.0, "y": 10.0, "theta": math.pi / 2},
            {"type_index": 1, "x": 1000.0, "y": 100.0, "theta": 0.0},
        ],
    }


def test_search_rejects_hybrid_verifier_without_library(problem_path, tmp_path, monkeypatch):
    def forbid_run(*args, **kwargs):
        raise AssertionError("run_invocation must not be called when verifier config is invalid")

    monkeypatch.setattr(sota_native, "run_invocation", forbid_run)

    with pytest.raises(ValueError):
        sota_native.search(
            problem_path,
            backend_path=sys.executable,
            work_dir=tmp_path / "work-none",
            seed=1,
            deadline=monotonic() + 5,
            verifier="hybrid-fit",
            native_library=None,
        )

    with pytest.raises(ValueError):
        sota_native.search(
            problem_path,
            backend_path=sys.executable,
            work_dir=tmp_path / "work-missing",
            seed=1,
            deadline=monotonic() + 5,
            verifier="hybrid-fit",
            native_library=tmp_path / "missing.dll",
        )

    with pytest.raises(ValueError):
        sota_native.search(
            problem_path,
            backend_path=sys.executable,
            work_dir=tmp_path / "work-dir-not-file",
            seed=1,
            deadline=monotonic() + 5,
            verifier="hybrid",
            native_library=tmp_path,
        )

    with pytest.raises(ValueError):
        sota_native.search(
            problem_path,
            backend_path=sys.executable,
            work_dir=tmp_path / "work-unknown",
            seed=1,
            deadline=monotonic() + 5,
            verifier="bogus",
        )


def test_search_uses_v063_verify_worker_for_hybrid_fit(problem_path, tmp_path, monkeypatch):
    problem = parse(SOURCE)
    dummy_dll = tmp_path / "dummy_verifier.dll"
    dummy_dll.write_bytes(b"dummy-dll-bytes")
    expected_sha = sha256(dummy_dll.read_bytes()).hexdigest()
    recorded = []

    def fake_run(argv, *, cwd, stdout_path, stderr_path, **kwargs):
        recorded.append((list(argv), Path(cwd)))
        at = monotonic()
        if len(recorded) == 1:
            stdout_path.write_text(json.dumps(_valid_1kit_native_payload()), encoding="utf-8")
        else:
            candidate_raw = (Path(cwd) / "candidate.json").read_bytes()
            token = verify_bytes(problem, candidate_raw)
            stdout_path.write_text(json.dumps(asdict(token), default=str, separators=(",", ":")), encoding="utf-8")
        return InvocationResult(tuple(argv), str(cwd), str(stdout_path), str(stderr_path), at, at + 0.05, at + 0.05,
                                at, "exited", 221, 0, False, True, (), 0.0, 1024, 1, None, None)

    monkeypatch.setattr(sota_native, "run_invocation", fake_run)
    result = sota_native.search(
        problem_path,
        backend_path=sys.executable,
        work_dir=tmp_path / "work-hybrid-fit",
        seed=3,
        deadline=monotonic() + 10,
        verifier="hybrid-fit",
        native_library=dummy_dll,
    )

    assert len(recorded) == 2
    verify_argv, verify_cwd = recorded[1]
    assert "v063_verify_worker" in " ".join(verify_argv)
    pairs = list(zip(verify_argv, verify_argv[1:]))
    assert ("--variant", "hybrid-fit") in pairs
    assert ("--native-library", str(dummy_dll.resolve())) in pairs
    assert ("--native-library-sha256", expected_sha) in pairs
    assert (verify_cwd / "invocation.json").is_file()
    assert result.n == 1
    assert result.cleanup_confirmed is True
    assert result.verified_at is not None


def test_search_hybrid_verifier_unconfirmed_cleanup_fails_closed(problem_path, tmp_path, monkeypatch):
    dummy_dll = tmp_path / "dummy_verifier.dll"
    dummy_dll.write_bytes(b"dummy-dll-bytes")
    call_count = 0

    def fake_run(argv, *, cwd, stdout_path, stderr_path, **kwargs):
        nonlocal call_count
        call_count += 1
        at = monotonic()
        if call_count == 1:
            stdout_path.write_text(json.dumps(_valid_1kit_native_payload()), encoding="utf-8")
            return InvocationResult(tuple(argv), str(cwd), str(stdout_path), str(stderr_path), at, at + 0.05,
                                    at + 0.05, at, "exited", 221, 0, False, True, (), 0.0, 1024, 1, None, None)
        return InvocationResult(tuple(argv), str(cwd), str(stdout_path), str(stderr_path), at, at + 0.05, at + 0.05,
                                at, "timed_out", 221, None, True, False, (), None, None, 1, None, None)

    monkeypatch.setattr(sota_native, "run_invocation", fake_run)
    result = sota_native.search(
        problem_path,
        backend_path=sys.executable,
        work_dir=tmp_path / "work-unconfirmed",
        seed=3,
        deadline=monotonic() + 10,
        verifier="hybrid-fit",
        native_library=dummy_dll,
    )
    assert call_count == 2
    assert result.raw == empty_output()
    assert result.n == 0
    assert not result.cleanup_confirmed


@pytest.mark.parametrize("failure_mode", ["timeout", "nonzero", "malformed_token"])
def test_search_hybrid_verifier_rejects_timeout_nonzero_and_malformed_token(failure_mode, problem_path, tmp_path,
                                                                           monkeypatch):
    dummy_dll = tmp_path / "dummy_verifier.dll"
    dummy_dll.write_bytes(b"dummy-dll-bytes")
    call_count = 0

    def fake_run(argv, *, cwd, stdout_path, stderr_path, **kwargs):
        nonlocal call_count
        call_count += 1
        at = monotonic()
        if call_count == 1:
            stdout_path.write_text(json.dumps(_valid_1kit_native_payload()), encoding="utf-8")
            return InvocationResult(tuple(argv), str(cwd), str(stdout_path), str(stderr_path), at, at + 0.05,
                                    at + 0.05, at, "exited", 221, 0, False, True, (), 0.0, 1024, 1, None, None)
        if failure_mode == "timeout":
            return InvocationResult(tuple(argv), str(cwd), str(stdout_path), str(stderr_path), at, at + 0.05,
                                    at + 0.05, at, "timed_out", 221, None, True, True, (), None, None, 1, None, None)
        if failure_mode == "nonzero":
            return InvocationResult(tuple(argv), str(cwd), str(stdout_path), str(stderr_path), at, at + 0.05,
                                    at + 0.05, at, "exited", 221, 2, False, True, (), 0.0, 1024, 1, None, None)
        stdout_path.write_text("{not-valid-json", encoding="utf-8")
        return InvocationResult(tuple(argv), str(cwd), str(stdout_path), str(stderr_path), at, at + 0.05, at + 0.05,
                                at, "exited", 221, 0, False, True, (), 0.0, 1024, 1, None, None)

    monkeypatch.setattr(sota_native, "run_invocation", fake_run)
    result = sota_native.search(
        problem_path,
        backend_path=sys.executable,
        work_dir=tmp_path / f"work-{failure_mode}",
        seed=3,
        deadline=monotonic() + 10,
        verifier="hybrid",
        native_library=dummy_dll,
    )
    assert call_count == 2
    assert result.raw == empty_output()
    assert result.n == 0
    assert result.cleanup_confirmed is True


def test_main_forwards_verifier_and_native_library(problem_path, tmp_path, monkeypatch):
    dummy_dll = tmp_path / "dummy_verifier.dll"
    dummy_dll.write_bytes(b"dummy-dll-bytes")
    captured = {}

    def fake_search(path, **kwargs):
        captured["path"] = path
        captured.update(kwargs)
        return sota_native.SearchResult(empty_output(), 0, None, True)

    monkeypatch.setattr(sota_native, "search", fake_search)
    rc = sota_native.main([
        str(problem_path),
        "--backend-path", sys.executable,
        "--work-dir", str(tmp_path / "work-cli"),
        "--seconds", "2",
        "--seed", "9",
        "--threads", "1",
        "--anytime",
        "--engine", sota_native.ENGINE,
        "--verifier", "hybrid-fit",
        "--native-library", str(dummy_dll),
    ])
    assert rc == 0
    assert captured["verifier"] == "hybrid-fit"
    assert captured["native_library"] == dummy_dll

    with pytest.raises(SystemExit):
        sota_native.main([
            str(problem_path),
            "--backend-path", sys.executable,
            "--work-dir", str(tmp_path / "work-cli-missing-lib"),
            "--seconds", "2",
            "--seed", "9",
            "--threads", "1",
            "--anytime",
            "--engine", sota_native.ENGINE,
            "--verifier", "hybrid-fit",
        ])


def test_run_proposal_does_not_double_reserve_verifier_time(problem_path, tmp_path, monkeypatch):
    recorded_seconds = []

    def fake_run(argv, *, cwd, stdout_path, stderr_path, **kwargs):
        idx = argv.index("--seconds")
        recorded_seconds.append(float(argv[idx + 1]))
        at = monotonic()
        return InvocationResult(tuple(argv), str(cwd), str(stdout_path), str(stderr_path), at, at + 0.05, at + 0.05,
                                at, "exited", 221, 0, False, True, (), 0.0, 1024, 1, None, None)

    monkeypatch.setattr(sota_native, "run_invocation", fake_run)

    proposal = sota_native.run_proposal(
        problem_path,
        backend_path=sys.executable,
        work_dir=tmp_path / "work-proposal",
        seed=7,
        deadline=monotonic() + 10.0,
    )
    assert proposal.cleanup_confirmed
    assert len(recorded_seconds) == 1
    assert recorded_seconds[0] > 8.5

    result = sota_native.search(
        problem_path,
        backend_path=sys.executable,
        work_dir=tmp_path / "work-search",
        seed=7,
        deadline=monotonic() + 10.0,
        verifier="reference",
    )
    assert result.cleanup_confirmed
    assert len(recorded_seconds) == 2
    assert recorded_seconds[1] < 6.5


def test_native_seed_layout_rejects_huge_n_cleanly(problem_path, tmp_path):
    binary = _native_binary()
    seed_path = tmp_path / "huge_n_seed.json"
    seed_path.write_text('{"n": 1e100, "poses": []}', encoding="utf-8")
    command = subprocess.run(
        [binary, problem_path, "--seed-layout", str(seed_path), "--seconds", "1", "--seed", "13", "--threads", "1"],
        capture_output=True, text=True, timeout=10,
    )
    assert command.returncode != 0
    assert "invalid seed kit count" in command.stderr


def test_native_move_mode_fits_cold_and_warm_and_invalid(problem_path, tmp_path):
    binary = _native_binary()
    problem = parse(SOURCE)

    cold = subprocess.run(
        [binary, problem_path, "--seconds", "2", "--seed", "13", "--threads", "1", "--max-k", "3",
         "--gls-mode", "sparrow", "--move-mode", "fits"],
        capture_output=True, check=True, timeout=10,
    )
    cold_payload = json.loads(cold.stdout)
    assert cold_payload["n"] == 3
    cold_token = verify_bytes(problem, serialize(problem, _poses_from_native(cold_payload)))
    assert cold_token.verdict == "VALID" and cold_token.n == 3

    valid_1kit_raw = serialize(problem, _valid_1kit_poses())
    warm = sota_native.search(
        problem_path,
        backend_path=binary,
        work_dir=tmp_path / "work-fits-warm",
        seed=13,
        deadline=monotonic() + 6,
        gls_mode="sparrow",
        swap_mode="random",
        move_mode="fits",
        seed_raw=valid_1kit_raw,
        max_k=3,
    )
    assert warm.cleanup_confirmed
    assert warm.n >= 2
    warm_token = verify_bytes(problem, warm.raw)
    assert warm_token.verdict == "VALID" and warm_token.n == warm.n

    invalid = subprocess.run(
        [binary, problem_path, "--seconds", "1", "--seed", "13", "--threads", "1", "--max-k", "1",
         "--move-mode", "unknown"],
        capture_output=True, text=True, timeout=10,
    )
    assert invalid.returncode != 0
    assert "invalid --move-mode" in invalid.stderr


def test_python_move_mode_forwarding_and_validation(problem_path, tmp_path, monkeypatch):
    recorded = []

    def fake_run(argv, *, cwd, stdout_path, stderr_path, **kwargs):
        recorded.append(list(argv))
        at = monotonic()
        return InvocationResult(tuple(argv), str(cwd), str(stdout_path), str(stderr_path), at, at + 0.05, at + 0.05,
                                at, "exited", 221, 0, False, True, (), 0.0, 1024, 1, None, None)

    monkeypatch.setattr(sota_native, "run_invocation", fake_run)

    with pytest.raises(ValueError, match="invalid move_mode"):
        sota_native.run_proposal(
            problem_path,
            backend_path=sys.executable,
            work_dir=tmp_path / "work-bad-prop",
            seed=1,
            deadline=monotonic() + 5,
            move_mode="unknown",
        )

    with pytest.raises(ValueError, match="invalid move_mode"):
        sota_native.search(
            problem_path,
            backend_path=sys.executable,
            work_dir=tmp_path / "work-bad-search",
            seed=1,
            deadline=monotonic() + 5,
            move_mode="unknown",
        )

    sota_native.run_proposal(
        problem_path,
        backend_path=sys.executable,
        work_dir=tmp_path / "work-fits-prop",
        seed=7,
        deadline=monotonic() + 5,
        move_mode="fits",
    )
    sota_native.search(
        problem_path,
        backend_path=sys.executable,
        work_dir=tmp_path / "work-fits-search",
        seed=7,
        deadline=monotonic() + 5,
        move_mode="fits",
    )
    assert len(recorded) == 2
    for argv in recorded:
        pairs = list(zip(argv, argv[1:]))
        assert ("--move-mode", "fits") in pairs

    captured = {}

    def fake_search(path, **kwargs):
        captured.update(kwargs)
        return sota_native.SearchResult(empty_output(), 0, None, True)

    monkeypatch.setattr(sota_native, "search", fake_search)
    rc = sota_native.main([
        str(problem_path),
        "--backend-path", sys.executable,
        "--work-dir", str(tmp_path / "work-cli-fits"),
        "--seconds", "2",
        "--seed", "9",
        "--threads", "1",
        "--anytime",
        "--engine", sota_native.ENGINE,
        "--move-mode", "fits",
    ])
    assert rc == 0
    assert captured["move_mode"] == "fits"
