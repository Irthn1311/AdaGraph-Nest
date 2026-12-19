from dataclasses import asdict, replace
from fractions import Fraction
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from adagraph_nest.r07 import sota_native
from adagraph_nest.r07 import v063_hybrid as hybrid
from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.runner import InvocationResult
from adagraph_nest.r07.verifier import verify_bytes


def test_plateau_policy_uses_eligible_target_misses_and_time():
    choose = hybrid.choose_operator
    state = dict(n=8, target=9, misses=2, stagnant_seconds=16, miss_trigger=2, time_trigger=16)
    assert choose("static", **state) == "direct"
    assert choose("stagnation-warm", **state) == "persistent"
    assert choose("repair", **state) == "D4"
    assert choose("hybrid", **(state | {"misses": 3})) == "direct"
    assert choose("hybrid", **(state | {"misses": 4})) == "blockers"
    assert choose("hybrid", **(state | {"misses": 8})) == "D4"
    assert choose("hybrid", **(state | {"misses": 8}), repair_operator="none") == "persistent"
    for change in ({"target": 10}, {"misses": 1}, {"stagnant_seconds": 15.99}, {"n": 0}):
        assert choose("hybrid", **(state | change)) == "direct"
    assert choose("warm", **(state | {"target": 10, "misses": 0})) == "persistent"


def test_only_exactly_targeted_and_on_time_result_can_replace_incumbent(monkeypatch):
    monkeypatch.setattr(hybrid, "monotonic", lambda: 11.9)
    result = hybrid.Action(b"exact", 5, 11.0, "verified", Path("receipt.json"), True)
    context = dict(before=4, target=5, dispatched=10.0, cutoff=12.0, deadline=12.2)
    assert hybrid._within_lease(result, **context)
    for change in ({"n": 4}, {"n": 6}, {"verified_at": 12.0}, {"verified_at": 9.9},
                   {"verified_at": None}, {"output": None}, {"output": bytearray(b"exact")},
                   {"cleanup_confirmed": False}):
        assert not hybrid._within_lease(replace(result, **change), **context)
    assert not hybrid._within_lease(result, **(context | {"deadline": 11.9}))


@pytest.fixture
def admission(tmp_path, monkeypatch):
    problem = parse(b'{"L":6000,"W":1500,"pieces":[{"id":"disk","radius":25,"quantity":1}]}')
    raw = serialize(problem, [Pose("disk-1", 0, 100, 100, 0, "fixture")])
    token = verify_bytes(problem, raw)
    solver = object.__new__(hybrid.DirectSolver)
    solver.problem = problem
    solver.upper = 100
    monkeypatch.setattr(hybrid, "monotonic", lambda: 3.0)

    def install(response, **changes):
        def verify(candidate, folder, deadline, **kwargs):
            assert candidate == raw
            folder.mkdir()
            (folder / "token.json").write_text(json.dumps(asdict(response), default=str), encoding="utf-8")
            result = InvocationResult((), str(folder), "", "", 1.0, 8.0, deadline, 2.0,
                                      "exited", 42, 0, False, True, (), None, None, 1, None, None)
            return replace(result, **changes)
        solver._verify = verify
        return solver.admit(raw, token.n, 8.0, tmp_path / "admit")

    return token, raw, install


@pytest.mark.parametrize(("change", "outcome"), [
    ({"byte_sha256": "0" * 64}, "admission_identity_failure"),
    ({"problem_digest": "0" * 64}, "admission_identity_failure"),
    ({"n": 2}, "admission_rejected"),
    ({"wa_interval": (Fraction(0), Fraction(0))}, "admission_rejected"),
    ({"verifier_version": "unexpected"}, "admission_token_failure"),
])
def test_admission_binds_the_complete_token(admission, change, outcome):
    token, _, invoke = admission
    assert token.verdict == "VALID" and token.n == 1
    result = invoke(replace(token, **change))
    assert result.outcome == outcome and result.output is None


def test_admission_holds_exact_verified_bytes(admission):
    token, raw, invoke = admission
    result = invoke(token)
    assert result.output is raw
    assert result.n == 1 and result.verified_at == 3.0 and result.cleanup_confirmed


def test_unconfirmed_admission_cleanup_drops_even_a_valid_token(admission):
    token, _, invoke = admission
    result = invoke(token, cleanup_confirmed=False)
    assert not result.cleanup_confirmed and result.outcome == "admission_cleanup_failure" and result.output is None


def test_expired_lease_cannot_launch_admission(tmp_path, monkeypatch):
    monkeypatch.setattr(hybrid, "monotonic", lambda: 8.0)
    solver = object.__new__(hybrid.DirectSolver)
    assert solver.admit(b"ignored", 2, 8.0, tmp_path / "would-spawn").outcome == "admission_cutoff"
    assert not (tmp_path / "would-spawn").exists()


def test_scan_keeps_preceding_incumbent_if_a_later_action_has_unconfirmed_cleanup(monkeypatch):
    monkeypatch.setattr(hybrid, "monotonic", lambda: 10.0)
    args = SimpleNamespace(policy="static", miss_trigger=2, time_trigger=16, warm_operator="persistent",
                           repair_operator="D4", seed=1, admission="parent", verifier="reference")
    session = SimpleNamespace(args=args, direct=SimpleNamespace(upper=5))

    def dispatch(operator, *, target, seed, cutoff, incumbent, action_id, misses):
        if action_id == 1:
            return hybrid.Action(b"first bytes", target, 10.0, "verified", Path("first"), True)
        return hybrid.Action(b"unused later bytes", target, 10.0, "cleanup", Path("later"), False)

    session.dispatch = dispatch
    incumbent, cleanup = hybrid.scan(session, started=9.0, deadline=60.0)
    assert not cleanup and incumbent.n == 2 and incumbent.raw == b"first bytes"


def test_choose_operator_supports_team_warm():
    assert "team-warm" in hybrid.WARM_OPERATORS
    assert "team-warm" in hybrid.OPERATORS
    choose = hybrid.choose_operator
    state = dict(n=2, target=3, misses=2, stagnant_seconds=20.0, miss_trigger=2, time_trigger=16.0,
                 warm_operator="team-warm")
    assert choose("stagnation-warm", **state) == "team-warm"
    assert choose("stagnation-warm", **(state | {"misses": 3})) == "direct"
    assert choose("warm", **(state | {"target": 4, "misses": 0})) == "team-warm"
    assert choose("hybrid", **state) == "team-warm"
    assert choose("hybrid", **(state | {"misses": 4})) == "blockers"


def test_session_dispatch_team_warm_admits_via_parent(tmp_path, monkeypatch):
    work_dir = tmp_path / "work"
    work_dir.mkdir()
    input_path = tmp_path / "problem.json"
    team_backend = tmp_path / "sota_solver.exe"
    candidate_raw = b'{"sets":3}'
    incumbent = hybrid.Incumbent(b'{"sets":2}', 2, 1.0)
    receipt_path = work_dir / "team-warm-0007" / "native-invocation.json"

    admit_calls = []
    proposal_calls = []

    def fake_run_proposal(problem_path, **kwargs):
        proposal_calls.append((problem_path, kwargs))
        return sota_native.ProposalResult(candidate_raw, 3, "proposed", receipt_path, True)

    def fake_admit(raw, target, deadline, folder):
        admit_calls.append((raw, target, deadline, folder))
        return hybrid.Action(raw, target, 12.0, "verified", folder / "invocation.json", True)

    monkeypatch.setattr(sota_native, "run_proposal", fake_run_proposal)
    monkeypatch.setattr(hybrid, "monotonic", lambda: 10.0)

    session = object.__new__(hybrid.Session)
    session.args = SimpleNamespace(
        team_backend_path=team_backend,
        memory_limit_bytes=768 << 20,
        team_gls_mode="sparrow",
        team_swap_mode="smart",
        team_move_mode="fits",
        verifier="reference",
    )
    session.direct = SimpleNamespace(input_path=input_path, work_dir=work_dir, admit=fake_admit)

    cutoff = 50.0
    action = session.dispatch("team-warm", target=3, seed=42, cutoff=cutoff, incumbent=incumbent,
                              action_id=7, misses=2)
    assert action.n == 3 and action.output == candidate_raw and action.outcome == "verified"
    assert len(proposal_calls) == 1
    problem_arg, kwargs = proposal_calls[0]
    assert problem_arg == input_path
    assert kwargs["backend_path"] == team_backend
    assert kwargs["work_dir"] == work_dir / "team-warm-0007"
    assert (work_dir / "team-warm-0007").is_dir()
    assert kwargs["seed"] == 42
    assert kwargs["deadline"] == pytest.approx(cutoff - 6.0)
    assert kwargs["threads"] == 1
    assert kwargs["memory_bytes"] == (768 << 20)
    assert kwargs["gls_mode"] == "sparrow"
    assert kwargs["swap_mode"] == "smart"
    assert kwargs["move_mode"] == "fits"
    assert kwargs["seed_raw"] is incumbent.raw
    assert kwargs["max_k"] == 3
    assert admit_calls == [(candidate_raw, 3, cutoff, work_dir / "team-warm-0007" / "coordinator-admission")]

    session.args.verifier = "hybrid-fit"
    session.dispatch("team-warm", target=3, seed=43, cutoff=cutoff, incumbent=incumbent,
                     action_id=8, misses=2)
    assert proposal_calls[1][1]["deadline"] == pytest.approx(cutoff - 4.0)

    admit_calls.clear()
    monkeypatch.setattr(
        sota_native,
        "run_proposal",
        lambda *args, **kwargs: sota_native.ProposalResult(None, 0, "no_proposal", receipt_path, True),
    )
    missed = session.dispatch("team-warm", target=3, seed=44, cutoff=cutoff, incumbent=incumbent,
                              action_id=9, misses=2)
    assert missed == hybrid.Action(None, 0, None, "no_proposal", receipt_path, True)
    assert admit_calls == []

    monkeypatch.setattr(
        sota_native,
        "run_proposal",
        lambda *args, **kwargs: sota_native.ProposalResult(
            candidate_raw, 3, "native_cleanup_unconfirmed", receipt_path, False
        ),
    )
    unconfirmed = session.dispatch("team-warm", target=3, seed=45, cutoff=cutoff, incumbent=incumbent,
                                   action_id=10, misses=2)
    assert unconfirmed == hybrid.Action(None, 0, None, "native_cleanup_unconfirmed", receipt_path, False)
    assert admit_calls == []


def test_main_requires_team_backend_for_team_warm(tmp_path, monkeypatch, capsys):
    base = [
        str(tmp_path / "set_000001.json"),
        "--anytime",
        "--engine", hybrid.ENGINE,
        "--backend-path", str(tmp_path / "packing.exe"),
        "--work-dir", str(tmp_path / "work"),
        "--seconds", "10",
        "--seed", "1",
    ]
    for extra, expected_flag in (
        (["--policy", "stagnation-warm", "--warm-operator", "team-warm"], "--team-backend-path"),
        (["--policy", "warm", "--warm-operator", "team-warm"], "--team-backend-path"),
        (["--policy", "hybrid", "--warm-operator", "team-warm", "--warm-backend", str(tmp_path / "warm.exe")],
         "--team-backend-path"),
        (["--policy", "hybrid", "--warm-operator", "team-warm", "--team-backend-path", str(tmp_path / "team.exe")],
         "--warm-backend"),
        (["--conditioned-sources", str(tmp_path / "sources"), "--operator", "team-warm"], "--team-backend-path"),
        (["--policy", "stagnation-warm", "--warm-operator", "persistent"], "--warm-backend"),
    ):
        with pytest.raises(SystemExit):
            hybrid.main([*base, *extra])
        assert expected_flag in capsys.readouterr().err

    captured = {}

    class DummySession:
        def __init__(self, args):
            captured["args"] = args

    monkeypatch.setattr(hybrid, "Session", DummySession)
    monkeypatch.setattr(hybrid, "scan", lambda session, started, deadline: (hybrid.Incumbent(b"{}", 0, 1.0), True))
    monkeypatch.setattr(hybrid, "conditioned",
                        lambda session, started, deadline: (hybrid.Incumbent(b"{}", 0, 1.0), True))

    rel_team = Path("relative_team_solver.exe")
    rc = hybrid.main([*base, "--policy", "stagnation-warm", "--warm-operator", "team-warm",
                      "--team-backend-path", str(rel_team)])
    assert rc == 0
    assert captured["args"].team_backend_path == rel_team.resolve()
    assert captured["args"].team_gls_mode == "sparrow"
    assert captured["args"].team_swap_mode == "random"
    assert captured["args"].team_move_mode == "fits"

    rc2 = hybrid.main([*base, "--conditioned-sources", str(tmp_path / "sources"), "--operator", "team-warm",
                       "--team-backend-path", str(rel_team), "--team-gls-mode", "metr",
                       "--team-swap-mode", "smart", "--team-move-mode", "legacy"])
    assert rc2 == 0
    assert captured["args"].team_gls_mode == "metr"
    assert captured["args"].team_swap_mode == "smart"
    assert captured["args"].team_move_mode == "legacy"
