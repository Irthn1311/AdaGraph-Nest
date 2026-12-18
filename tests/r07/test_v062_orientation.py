import json
from dataclasses import replace
from hashlib import sha256

import pytest

from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.v062_orientation import (
    CARDINAL, OrientationConfig, cardinal_blocked_types, select_angles, select_attempt, select_target,
)
from adagraph_nest.r07.verifier import verify_bytes
from scripts.r07.v062_orientation_fixture import fixture_bytes, strict_witness


ADAPTIVE = OrientationConfig(angle_policy="adaptive")


def _problem(vertices, *, disks=True):
    raw = json.loads(fixture_bytes())
    if vertices is None:
        raw["pieces"].pop(0)
    else:
        raw["pieces"][0]["vertices"] = vertices
        if not disks:
            raw["pieces"].pop()
    return parse(json.dumps(raw).encode("ascii"))


def test_fixture_requires_noncardinal_and_verifies_exact_witness():
    source, candidate, angle = strict_witness()
    problem = parse(source)
    assert cardinal_blocked_types(problem) == (0,)
    assert min(problem.L, problem.W) < max(problem.L, problem.W) < 6060
    plan = select_angles(problem, target_misses=0, config=ADAPTIVE)
    assert plan.stage == "geometry-discrete" and plan.reason == "cardinal_wall_span"
    assert plan.cardinal_blocked_types == (0,)
    assert angle in plan.domains[0] and angle not in CARDINAL
    assert plan.domains[1] is None
    token = verify_bytes(problem, candidate)
    assert token.verdict == "VALID" and token.n == 1
    assert token.byte_sha256 == sha256(candidate).hexdigest()
    assert select_angles(problem, target_misses=1, config=ADAPTIVE).stage == "full-range"


def test_geometry_escalates_after_configured_miss_counts():
    p = _problem([(0, 0), (400, 300), (376, 332), (-24, 32)])
    config = replace(ADAPTIVE, cardinal_misses=2, geometry_misses=3)
    plans = [select_angles(p, target_misses=i, config=config) for i in range(7)]
    assert [plan.stage for plan in plans] == ["cardinal"] * 2 + ["geometry-discrete"] * 3 + ["full-range"] * 2
    assert plans[0].domains == (CARDINAL, None)
    assert set(plans[2].domains[0]) > set(CARDINAL)
    assert plans[-1].domains == (None, None)
    assert all(plan.cardinal_blocked_types == () for plan in plans)


@pytest.mark.parametrize("policy, stage", [("fixed-cardinal", "cardinal"), ("fixed-free", "full-range")])
def test_fixed_angles_ignore_misses_and_wall_span(policy, stage):
    p = parse(fixture_bytes())
    config = OrientationConfig(angle_policy=policy)
    assert select_angles(p, target_misses=0, config=config) == select_angles(p, target_misses=99, config=config)
    assert select_angles(p, target_misses=0, config=config).stage == stage


def test_exact_wall_fit_does_not_trigger_blocked_and_duplicate_geometry_skips_stage():
    p = _problem([(0, 0), (6000, 0), (6000, 10), (0, 10)])
    assert cardinal_blocked_types(p) == ()
    assert select_angles(p, target_misses=0, config=ADAPTIVE).stage == "cardinal"
    assert select_angles(p, target_misses=1, config=ADAPTIVE).reason == "geometry_adds_no_angles"
    blocked = parse(fixture_bytes())
    disabled = replace(ADAPTIVE, skip_blocked_cardinal=False)
    assert select_angles(blocked, target_misses=0, config=disabled).stage == "cardinal"


def test_disk_only_has_no_angle_restriction_and_no_escalation():
    p = _problem(None)
    assert select_angles(p, target_misses=0, config=ADAPTIVE) == select_angles(p, target_misses=9, config=ADAPTIVE)
    assert select_angles(p, target_misses=9, config=ADAPTIVE).domains == (None,)


@pytest.mark.parametrize("policy, upper, expected", [
    ("locked", 6, 5), ("linear", 6, 3), ("near-bound", 6, 3),
    ("near-bound", 9, 5), ("jump-backfill", 6, 4), ("jump-backfill", 3, 3),
])
def test_quota_policies(policy, upper, expected):
    plan = select_target(n=2, upper=upper, misses={}, locked_target=5,
                         config=OrientationConfig(target_policy=policy))
    assert plan.target_k == expected


def test_jump_backfill_uses_per_quota_history_and_preserves_upper():
    p = parse(fixture_bytes())
    config = replace(ADAPTIVE, target_policy="jump-backfill", jump_step=3, jump_misses=2)
    first = select_attempt(p, n=1, upper=4, misses={2: 1, 4: 1}, config=config)
    assert first.target_k == 4 and first.angle.stage == "full-range"
    backfill = select_attempt(p, n=1, upper=4, misses={4: 2}, config=config)
    assert backfill.target_k == 2 and backfill.angle.stage == "geometry-discrete"
    assert backfill.target_reason == "backfill_after_jump_miss"
    gain = select_attempt(p, n=2, upper=4, misses={}, config=config)
    assert gain.target_k == 4 and gain.angle.stage == "geometry-discrete"
    assert select_attempt(p, n=4, upper=4, misses={}, config=config) is None


def test_one_factor_policy_switches_for_same_pre_dispatch_state():
    p = parse(fixture_bytes())
    args = dict(n=1, upper=5, locked_target=4, misses={})
    locked = OrientationConfig(target_policy="locked")
    baseline = select_attempt(p, **args, config=locked)
    angle_only = select_attempt(p, **args, config=replace(locked, angle_policy="adaptive"))
    target_only = select_attempt(p, **args, config=replace(locked, target_policy="linear"))
    assert (baseline.target_k, baseline.target_reason) == (angle_only.target_k, angle_only.target_reason)
    assert baseline.angle == target_only.angle
    assert angle_only.angle != baseline.angle and target_only.target_k != baseline.target_k


@pytest.mark.parametrize("kwargs", [{"angle_policy": "auto"}, {"jump_step": 1}, {"geometry_misses": False}])
def test_bad_configs_raise(kwargs):
    with pytest.raises(ValueError):
        OrientationConfig(**kwargs)


def test_invalid_quota_and_miss_inputs_raise():
    with pytest.raises(ValueError):
        select_target(n=2, upper=1, misses={})
    with pytest.raises(ValueError):
        select_target(n=2, upper=4, misses={}, locked_target=5, config=OrientationConfig(target_policy="locked"))
    with pytest.raises(ValueError):
        select_angles(parse(fixture_bytes()), target_misses=-1, config=ADAPTIVE)


def test_b1_arms_change_one_flag_against_in_wrapper_control():
    from scripts.r07.v062_orientation_b1 import FACTORS, orientation_arms

    reference = {
        "id": "cardinal-direct", "mode": "anytime", "artifacts": {"packing.exe": "pin"},
        "argv": ["python.exe", "-m", "adagraph_nest.r07.v061_factorial", "{input}", "--rotation", "cardinal",
                 "--native-engine", "direct", "--engine", "packing-v061-factorial", "--anytime"],
    }
    fresh, control, *arms = orientation_arms(reference, tuple(FACTORS))
    assert fresh == reference
    assert "--rotation" in reference["argv"] and "--rotation" not in control["argv"]
    assert "adagraph_nest.r07.v062_packing" in control["argv"]
    for arm, (flag, value) in zip(arms, FACTORS.values(), strict=True):
        actual = arm["argv"]
        control_argv = control["argv"]
        assert len(actual) == len(control_argv)
        changed = [index for index, (old, new) in enumerate(zip(control_argv, actual)) if old != new]
        assert changed == [control_argv.index(flag) + 1]
        assert actual[changed[0]] == value
        assert arm["artifacts"] == control["artifacts"]


def test_b1_refuses_nondevelopment_cohort_before_opening_ledger(tmp_path):
    from scripts.r07.v062_orientation_b1 import prepare_manifest

    donor = {"cases": [{"split": "heldout"}] * 12}
    (tmp_path / "manifest.json").write_text(json.dumps(donor), encoding="utf-8")
    with pytest.raises(ValueError, match="12 archived development"):
        prepare_manifest(tmp_path, "a" * 40, ("adaptive",))


def test_prepared_angles_only_build_blocked_type_once_across_serial_attempts(monkeypatch):
    from adagraph_nest.r07 import v062_orientation as orientation

    raw = json.loads(fixture_bytes())
    raw["pieces"].append({"id": "oblique", "quantity": 1,
                          "vertices": [(0, 0), (400, 300), (376, 332), (-24, 32)]})
    problem = parse(json.dumps(raw).encode("ascii"))
    geometry_angles = orientation._geometry_angles
    requested = []

    def record(vertices, length, width):
        requested.append(vertices)
        return geometry_angles(vertices, length, width)

    monkeypatch.setattr(orientation, "_geometry_angles", record)
    prepared = orientation.PreparedAngles(problem)
    config = replace(ADAPTIVE, geometry_misses=2)
    assert requested == []
    first = prepared.select(target_misses=0, config=config)
    assert first.domains[1:] == (None, CARDINAL)
    assert first.domains is prepared.select(target_misses=1, config=config).domains
    assert first.domains is prepared.select(target_misses=0, config=config).domains
    assert prepared.select(target_misses=2, config=config).domains == (None, None, None)
    assert requested == [problem.pieces[0].vertices]


def test_fixture_cli_writes_exact_verifier_evidence(tmp_path, monkeypatch):
    from scripts.r07.v062_orientation_fixture import main

    out = tmp_path / "fixture"
    monkeypatch.setattr("sys.argv", ["v062_orientation_fixture.py", str(out)])
    main()
    witness = json.loads((out / "witness.json").read_bytes())
    candidate = (out / "candidate.json").read_bytes()
    assert witness["polygon_angle_degrees"] not in CARDINAL
    assert witness["token"]["verdict"] == "VALID"
    assert witness["token"]["n"] == 1
    assert witness["token"]["byte_sha256"] == sha256(candidate).hexdigest()
