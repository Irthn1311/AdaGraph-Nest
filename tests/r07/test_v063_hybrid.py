from dataclasses import asdict, replace
from fractions import Fraction
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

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
