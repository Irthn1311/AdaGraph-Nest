from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

import pytest

from adagraph_nest.r07 import v064_team as team
from adagraph_nest.r07.problem import ContractError, Pose, parse, parse_output, serialize
from adagraph_nest.r07.runner import InvocationResult
from adagraph_nest.r07.verifier import verify_bytes


DISK = b'{"L":6000,"W":1500,"pieces":[{"id":"disk","quantity":1,"radius":740}]}'
MIXED = b'''{"L":6000,"W":1500,"pieces":[
  {"id":"panel","quantity":1,"vertices":[[73,15],[573,15],[573,155],[273,155],[273,235],[73,235]]},
  {"id":"disk","quantity":1,"radius":50}]}
'''


def _wire(problem, centers):
    return serialize(problem, (Pose(str(i), 0, x, y, 0, "test") for i, (x, y) in enumerate(centers)))


def _native(centers, n=None):
    return json.dumps({"n": len(centers) if n is None else n,
                       "poses": [{"type_index": 0, "x": x, "y": y, "theta": 0} for x, y in centers]})


def _fake_job(argv, cwd, stdout_path, stderr_path, wall_seconds, cleanup_reserve_seconds, *, status="exited",
              cleanup=True, late=False):
    started = monotonic()
    deadline = started + wall_seconds
    return InvocationResult(tuple(argv), str(cwd), str(stdout_path), str(stderr_path), started,
                            deadline - cleanup_reserve_seconds, deadline, deadline + 0.1 if late else monotonic(),
                            status, 17, 0 if status == "exited" else None, status == "timed_out", cleanup, (),
                            0.03, 1024, 1, 768 << 20, None)


def _evidence(path, seed_n=None):
    events = [{"event": "team_search", "search_seconds": 0.13}, {"event": "team_workers", "effective_threads": 1},
              {"n": 1, "seconds": 0.025}]
    if seed_n is not None:
        events.insert(1, {"event": "team_seed_loaded", "n": seed_n})
    path.write_text("\n".join(map(json.dumps, events)), encoding="ascii")


@pytest.fixture
def input_path(tmp_path):
    path = tmp_path / "disk.json"
    path.write_bytes(DISK)
    return path


@pytest.fixture
def solver(input_path, tmp_path):
    return team.TeamSolver(input_path, backend_path=sys.executable, work_dir=tmp_path / "team")


def test_source_export_recovers_mixed_rotated_pose_and_rejects_reflection():
    problem = parse(MIXED)
    raw = serialize(problem, (Pose("p", 0, 700, 450, 0.38, "test"), Pose("d", 1, 1750, 650, 0, "test")))
    assert verify_bytes(problem, raw).verdict == "VALID"
    n, data = team.extract_seed_layout(problem, raw)
    assert n == 1
    panel, disk = json.loads(data)["poses"]
    assert (panel["x"], panel["y"], panel["theta"]) == pytest.approx((700, 450, 0.38))
    assert disk == {"type_index": 1, "x": 1750, "y": 650, "theta": 0}
    layout = json.loads(raw)
    for point in layout["placements"][0]["vertices"]:
        point[0] = 1800 - point[0]
    with pytest.raises(ContractError, match="reflected|residual"):
        team.extract_seed_layout(problem, json.dumps(layout).encode())
    with pytest.raises(ContractError, match="nonempty"):
        team.extract_seed_layout(problem, b'{"placements":[]}')


def test_staged_early_offer_remains_exact_if_terminal_geometry_fails(solver, monkeypatch):
    admitted = []
    offer_verdicts = []

    def run(argv, *, cwd, stdout_path, stderr_path, wall_seconds, cleanup_reserve_seconds, **kwargs):
        early = cwd.name == "01-early"
        assert argv[argv.index("--max-k") + 1] == "2"
        assert "--seed-layout" not in argv
        if early:
            stdout_path.write_text(_native([(900, 750)]))
        else:
            assert len(admitted) == 1  # Controller already handled the early bytes.
            stdout_path.write_text(_native([(900, 750), (900, 750)]))
        (cwd / "first.json").write_text(_native([(900, 750)]))
        _evidence(stderr_path)
        return _fake_job(argv, cwd, stdout_path, stderr_path, wall_seconds, cleanup_reserve_seconds)

    def verify(proposal):
        token = verify_bytes(solver.problem, proposal.raw)
        offer_verdicts.append(token.verdict)
        if token.verdict == "VALID":
            admitted.append((proposal, token))

    monkeypatch.setattr(team, "run_invocation", run)
    start = monotonic()
    result = solver.run_action(seed=31, target_k=2, search_cutoff=start + 2, search_cleanup_deadline=start + 2.2,
                               conversion_cutoff=start + 2.6, on_proposal=verify)
    assert result.cleanup_confirmed and result.deadline_met and result.outcome == "proposals"
    assert offer_verdicts == ["VALID", "INVALID"]
    assert [p.sequence for p in result.proposals] == [1, 2]
    proposal, token = admitted[0]
    assert proposal.declared_n == token.n == 1 and proposal.quota_reached_in_native_seconds == 0.025
    assert proposal.job.cleanup_confirmed and proposal.available_at >= proposal.job.finished_at
    assert proposal.path.read_bytes() == proposal.raw and token.byte_sha256 == proposal.byte_sha256
    early, terminal = result.slices
    assert early.stage == "early" and terminal.stage == "terminal" and early.seed != terminal.seed
    assert terminal.search_cutoff == start + 2
    assert terminal.search_cleanup_deadline == start + 2.2 and terminal.conversion_cutoff == start + 2.6
    assert terminal.job.deadline - terminal.job.execution_cutoff == pytest.approx(0.2)
    assert terminal.native_budget_seconds < 2 and terminal.native_search_seconds == 0.13


@pytest.mark.parametrize("status,cleanup,late,expected", [
    ("timed_out", True, False, "first"),
    ("exited", True, False, "first"),
    ("timed_out", False, False, None),
    ("timed_out", True, True, None),
])
def test_snapshot_recovery_requires_safe_job_and_complete_atomic_file(solver, monkeypatch, status, cleanup, late,
                                                                     expected):
    def run(argv, *, cwd, stdout_path, stderr_path, wall_seconds, cleanup_reserve_seconds, **kwargs):
        stdout_path.write_text('{"n":2,"poses":[')  # Interrupted or malformed terminal proposal.
        (cwd / "previous.json").write_text(_native([(800, 750)], n=2))
        (cwd / "first.json.tmp").write_text(_native([(850, 750)]))
        (cwd / "first.json").write_text(_native([(900, 750)]))
        _evidence(stderr_path)
        return _fake_job(argv, cwd, stdout_path, stderr_path, wall_seconds, cleanup_reserve_seconds,
                         status=status, cleanup=cleanup, late=late)

    monkeypatch.setattr(team, "run_invocation", run)
    result = solver.run_action(seed=7, deadline=monotonic() + 2, mode="single")
    assert result.cleanup_confirmed is cleanup
    if expected is None:
        assert not result.proposals
    else:
        (proposal,) = result.proposals
        assert proposal.source == expected and verify_bytes(solver.problem, proposal.raw).n == 1
        assert parse_output(solver.problem, proposal.raw)[0].center[0] == 900


def test_callback_stop_avoids_terminal_job_and_expired_action_is_inert(solver, monkeypatch):
    def run(argv, *, cwd, stdout_path, stderr_path, wall_seconds, cleanup_reserve_seconds, **kwargs):
        assert cwd.name == "01-early"
        stdout_path.write_text(_native([(900, 750)]))
        _evidence(stderr_path)
        return _fake_job(argv, cwd, stdout_path, stderr_path, wall_seconds, cleanup_reserve_seconds)

    monkeypatch.setattr(team, "run_invocation", run)
    result = solver.run_action(seed=7, deadline=monotonic() + 3, on_proposal=lambda _: False)
    assert result.stopped_by_callback and len(result.slices) == len(result.proposals) == 1
    late = solver.run_action(seed=7, deadline=monotonic() - 1)
    assert late.outcome == "budget_exhausted" and not late.slices and not late.proposals


def test_source_token_binding_and_seed_acknowledgment(solver, monkeypatch):
    source = _wire(solver.problem, [(900, 750)])
    token = verify_bytes(solver.problem, source)
    calls = []

    def run(argv, *, cwd, stdout_path, stderr_path, wall_seconds, cleanup_reserve_seconds, **kwargs):
        assert argv[argv.index("--seed-layout") + 1] == "../seed.json"
        assert json.loads((cwd.parent / "seed.json").read_bytes())["n"] == 1
        assert "--max-k" not in argv  # Free target.
        calls.append(argv)
        _evidence(stderr_path, seed_n=1 if len(calls) == 2 else None)
        stdout_path.write_text(_native([(741, 750), (2223, 750)]))
        (cwd / "first.json").write_text(_native([(900, 750)]))  # Seed echo.
        return _fake_job(argv, cwd, stdout_path, stderr_path, wall_seconds, cleanup_reserve_seconds)

    monkeypatch.setattr(team, "run_invocation", run)
    for wrong in (replace(token, byte_sha256="0" * 64), replace(token, n=2), replace(token, problem_digest="0" * 64)):
        with pytest.raises(ContractError, match="source token"):
            solver.run_action(seed=1, seed_raw=source, seed_token=wrong, deadline=monotonic() + 2)
    assert not calls
    params = {"seed": 1, "seed_raw": source, "seed_token": token, "mode": "single"}
    missing_ack = solver.run_action(**params, deadline=monotonic() + 2)
    assert missing_ack.outcome == "native_seed_unconfirmed" and not missing_ack.proposals
    result = solver.run_action(**params, deadline=monotonic() + 2)
    assert result.slices[0].seed_loaded_n == 1 and [p.declared_n for p in result.proposals] == [2]
    assert json.loads(result.receipt_path.read_bytes())["source_sha256"] == token.byte_sha256


@pytest.fixture
def native_options():
    binary = os.getenv("AGN_V064_TEAM_EXE")
    if os.name != "nt" or not binary:
        pytest.skip("provide the local Windows V064-only team solver build")
    options = {"backend_path": Path(binary).resolve(strict=True)}
    if mask := os.getenv("AGN_V064_TEAM_AFFINITY"):
        options["job_affinity_mask"] = int(mask, 0)
    return options


def test_native_movable_seed_improves_and_cannot_be_echoed(input_path, tmp_path, native_options):
    solver = team.TeamSolver(input_path, work_dir=tmp_path / "native", **native_options)
    source = _wire(solver.problem, [(900, 750), (3000, 750), (5100, 750)])
    source_token = verify_bytes(solver.problem, source)
    assert source_token.verdict == "VALID" and source_token.n == 3
    # Any fixed-source candidate disk would be within 1050 mm horizontally and
    # 11 mm vertically of one of the old centers. It needs a distance >1480 mm.
    params = {"seed": 13, "seed_raw": source, "seed_token": source_token, "mode": "single"}
    result = solver.run_action(**params, target_k=4, deadline=monotonic() + 3)
    assert result.cleanup_confirmed and result.deadline_met
    stage = result.slices[0]
    assert stage.job.status == "exited" and stage.job.returncode == 0 and stage.job.total_processes == 1
    assert stage.effective_threads == 1 and stage.seed_loaded_n == 3
    assert (stage.receipt_path.parent / "first.json").is_file()
    (gain,) = result.proposals  # Exact duplicate checkpoint is suppressed.
    verified = verify_bytes(solver.problem, gain.raw)
    assert verified.verdict == "VALID" and verified.n == gain.declared_n == 4
    assert verified.byte_sha256 == sha256(gain.path.read_bytes()).hexdigest()
    echo = solver.run_action(**params, target_k=3, deadline=monotonic() + 2)
    assert echo.cleanup_confirmed and not echo.proposals and echo.slices[0].seed_loaded_n == 3
    assert echo.slices[0].effective_threads == 0


def test_native_cli_offers_independently_valid_early_proposal(input_path, tmp_path, native_options):
    command = [sys.executable, "-m", "adagraph_nest.r07.v064_team", str(input_path), "--engine", team.ENGINE,
               "--backend-path", str(native_options["backend_path"]), "--work-dir", str(tmp_path / "native-cli"),
               "--seconds", "4", "--seed", "13", "--target-k", "2", "--mode", "staged", "--early-seconds", "1"]
    if "job_affinity_mask" in native_options:
        command.extend(("--job-affinity-mask", hex(native_options["job_affinity_mask"])))
    done = subprocess.run(command, capture_output=True, check=True, timeout=8)
    *proposals, finished = [json.loads(line) for line in done.stdout.splitlines()]
    assert finished["event"] == "action_finished" and finished["cleanup_confirmed"] and finished["deadline_met"]
    assert proposals[0]["event"] == "proposal" and proposals[0]["stage"] == "early"
    token = verify_bytes(parse(DISK), Path(proposals[0]["path"]).read_bytes())
    assert token.verdict == "VALID" and token.n == proposals[0]["declared_n"] == 2
