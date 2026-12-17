"""W4 adapter checks. Configure AGN_R07_D2_EXE and AGN_R07_D3_PYTHON for native probes."""

from dataclasses import asdict, dataclass
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import mkdtemp
from time import monotonic

import pytest

from adagraph_nest.r07 import native_engines as native
from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.verifier import verify_bytes


def problem_for(*pieces):
    return parse(json.dumps({"L": 6000, "W": 1500, "pieces": pieces}).encode())


MIXED = problem_for(
    {"id": "L", "quantity": 1, "vertices": [[7, 11], [27, 11], [27, 16], [12, 16], [12, 31], [7, 31]]},
    {"id": "disk", "quantity": 1, "radius": 3},
)
EXACT = problem_for(
    {"id": "R", "quantity": 1, "vertices": [[0, 0], [2999.5, 0], [2999.5, 1500], [0, 1500]]},
)
OVERSIZE = problem_for(
    {"id": "R", "quantity": 1, "vertices": [[0, 0], [3200, 0], [3200, 1200], [0, 1200]]},
)
TWO_DISKS = problem_for({"id": "A", "quantity": 1, "radius": 3}, {"id": "B", "quantity": 1, "radius": 3})


def test_d3_does_not_spawn_for_infeasible_child_time_budget(tmp_path, monkeypatch):
    backend = tmp_path / "python.exe"
    backend.touch()
    monkeypatch.setattr(native, "monotonic", lambda: 100.0)

    def unexpected_spawn(*args, **kwargs):
        pytest.fail("a partial-second lease must not start a native process")

    monkeypatch.setattr(native, "run_invocation", unexpected_spawn)
    result = native.run_d3(TWO_DISKS, target_k=1, deadline=100.8, seed=7,
                            sandbox=tmp_path, backend_path=backend)
    assert result == ()
    receipt = json.loads(next(tmp_path.glob("d3-*/receipt.json")).read_bytes())
    assert receipt["outcome"] == "insufficient_backend_budget"


def disk(uid, i, x, y):
    return Pose(uid, i, x, y, 0.0, "synthetic-strip")


def test_native_closed_crop_checks_original_quota_and_contact():
    strip = (disk("a", 0, 3, 3), disk("b", 1, 5997, 3), disk("surplus", 0, 7000, 3))
    candidate = native.crop_d3(TWO_DISKS, strip, deadline=monotonic() + 2)
    assert tuple(pose.uid for pose in candidate) == ("a", "b")
    assert verify_bytes(TWO_DISKS, serialize(TWO_DISKS, candidate)).n == 1
    assert native._fit_window(
        TWO_DISKS, strip[:2], monotonic() + 2, crop=True, wall_mm=Fraction(1, 16),
    ) == ()


@pytest.mark.parametrize("second", [disk("b", 1, 9.99, 3), disk("b", 1, 9.99, 1498)])
def test_native_crop_rejects_too_close_or_no_common_vertical_shift(second):
    assert native.crop_d3(TWO_DISKS, (disk("a", 0, 3, 3), second), deadline=monotonic() + 2) == ()


def test_native_retained_y_fit_uses_only_complete_kits_and_keeps_strict_checks():
    # Only the two near disks complete a kit inside the first optimal x window.
    strip = (disk("a", 0, 3, 3), disk("b", 1, 10, 3), disk("surplus", 0, 7000, 1500))
    assert native.crop_d3(TWO_DISKS, strip, deadline=monotonic() + 2) == ()
    poses = native.crop_d3(TWO_DISKS, strip, deadline=monotonic() + 2, retained_y_only=True)
    assert tuple(pose.uid for pose in poses) == ("a", "b")
    assert verify_bytes(TWO_DISKS, serialize(TWO_DISKS, poses)).n == 1

    for second in (disk("b", 1, 9.99, 3), disk("b", 1, 10, 1498)):
        assert native.crop_d3(
            TWO_DISKS, (strip[0], second, strip[2]), deadline=monotonic() + 2, retained_y_only=True,
        ) == ()


@dataclass
class _Exited:
    status: str = "exited"
    returncode: int = 0
    deadline_met: bool = True


@pytest.mark.parametrize(("gap_shortfall", "byte_verdict"), [
    (0, "VALID"), (2**-20, "VALID"), (2**-19, "INVALID"),
])
@pytest.mark.parametrize("enabled", [False, True])
def test_d2_certificate_fallback_at_exact_gap_thresholds(tmp_path, monkeypatch, gap_shortfall, byte_verdict, enabled):
    second_x = 10 - gap_shortfall
    original = (disk("a", 0, 3, 3), disk("b", 1, second_x, 3))
    raw = serialize(TWO_DISKS, original)
    expected = verify_bytes(TWO_DISKS, raw)
    assert expected.verdict == byte_verdict
    assert native._strict_sheet(TWO_DISKS, original, monotonic() + 2) == (gap_shortfall == 0)

    def fake_invocation(argv, *, cwd, **kwargs):
        certificate = {"bins": [{"id": 0, "copies": 1, "items": [
            {"id": pose.type_index, "x": pose.anchor_x_mm, "y": pose.anchor_y_mm,
             "angle": 0, "mirror": False}
            for pose in original
        ]}]}
        native._json_file(cwd / "backend-result.json", certificate)
        return _Exited()

    backend = tmp_path / "test-binary"
    backend.touch()
    monkeypatch.setattr(native.packing_direct, "WINDOWS_BINARY_SHA256", sha256(b"").hexdigest())
    monkeypatch.setattr(native, "run_invocation", fake_invocation)
    poses = native.run_d2(
        TWO_DISKS, target_k=1, deadline=monotonic() + 2, seed=42, sandbox=tmp_path,
        backend_path=backend, allow_verifier_fallback=enabled,
    )
    receipt = json.loads(next(tmp_path.glob("d2-*/receipt.json")).read_bytes())
    assert bool(poses) == (gap_shortfall == 0 or enabled and byte_verdict == "VALID")
    if enabled and gap_shortfall:
        verification = receipt["local_byte_verification"]
        assert verification["verdict"] == byte_verdict
        assert verification["byte_sha256"] == sha256(raw).hexdigest()
        assert verification["wa_interval"] == (list(map(str, expected.wa_interval)) if poses else None)
    else:
        assert "local_byte_verification" not in receipt
    if poses:
        assert serialize(TWO_DISKS, poses) == raw


@pytest.mark.parametrize("run", [native.run_d2, native.run_d3])
@pytest.mark.parametrize("supplied", ["full", "partial", "expired"])
def test_native_cold_mode_rejects_source_or_expired_budget(run, supplied, tmp_path):
    deadline = monotonic() + 2
    source = (disk("a", 0, 3, 3), disk("b", 1, 10, 3))
    if supplied == "partial":
        source = source[:1]
    elif supplied == "expired":
        deadline = monotonic()
        source = ()
    assert run(
        TWO_DISKS, target_k=1, deadline=deadline, seed=42, source=source,
        sandbox=tmp_path, backend_path=tmp_path / "must-not-launch.exe",
    ) == ()
    receipt = json.loads(next(tmp_path.glob("*/receipt.json")).read_bytes())
    assert receipt["outcome"] == ("deadline_expired" if supplied == "expired" else "unsupported_pose_seed")
    assert "invocation" not in receipt
    assert receipt["profile"] == "strict"
    if run is native.run_d3:
        assert receipt["continuation"] == {
            "typed_same_target": "supported_inside_backend_process",
            "external_poses": "unsupported_by_adapter",
            "checkpoint_resume": "unsupported_by_adapter",
            "used": False,
        }


@pytest.mark.parametrize("run", [native.run_d2, native.run_d3])
def test_native_unknown_profile_does_not_launch(run, tmp_path):
    assert run(
        TWO_DISKS, target_k=1, deadline=monotonic() + 2, seed=42,
        sandbox=tmp_path, backend_path=tmp_path / "must-not-launch.exe", profile="relaxed",
    ) == ()
    receipt = json.loads(next(tmp_path.glob("*/receipt.json")).read_bytes())
    assert receipt["outcome"] == "unsupported_profile"
    assert "invocation" not in receipt


def native_paths(tmp_path, engine, case):
    executable = os.environ.get("AGN_R07_D2_EXE" if engine == "d2" else "AGN_R07_D3_PYTHON")
    if not executable:
        pytest.skip(f"pinned {engine} executable not configured")
    root = Path(os.environ.get("AGN_R07_NATIVE_EVIDENCE_DIR", tmp_path))
    sandbox = root / case
    existing = set(sandbox.glob("*/receipt.json"))
    return Path(executable), sandbox, existing


@pytest.mark.parametrize(("engine", "case", "problem", "target", "profile", "valid_counts"), [
    ("d2", "d2-mixed", MIXED, 1, "strict", {1}),
    ("d2", "d2-exact-contact", EXACT, 2, "strict", {2}),
    ("d2", "d2-mixed-slack", MIXED, 1, "slack", {1}),
    ("d3", "d3-mixed", MIXED, 1, "strict", {1}),
    ("d3", "d3-exact-contact", EXACT, 2, "strict", {0, 1}),
    ("d3", "d3-mixed-slack", MIXED, 1, "slack", {1}),
    ("d3", "d3-oversize-crop", OVERSIZE, 2, "strict", {1}),
])
def test_native_pinned_fixtures(engine, case, problem, target, profile, valid_counts, tmp_path):
    backend, sandbox, existing = native_paths(tmp_path, engine, case)
    run = native.run_d2 if engine == "d2" else native.run_d3
    poses = run(
        problem, target_k=target, deadline=monotonic() + 5, seed=42,
        sandbox=sandbox, backend_path=backend, profile=profile,
    )
    (path,) = set(sandbox.glob("*/receipt.json")) - existing
    receipt = json.loads(path.read_bytes())
    gap, wall = (1, 0) if profile == "strict" else (1.0625, 0.0625)
    assert receipt["profile"] == profile
    assert receipt["search_policy"] == {"gap_mm": gap, "wall_mm": wall}
    assert receipt["acceptance_policy"]["gap_mm"] == 1
    assert receipt["acceptance_policy"]["wall_mm"] == 0
    instance_bytes = (path.parent / "instance.json").read_bytes()
    assert receipt["backend_input_sha256"] == sha256(instance_bytes).hexdigest()
    instance = json.loads(instance_bytes)
    invocation = receipt["invocation"]
    assert invocation["cleanup_confirmed"] and invocation["deadline_met"], receipt
    assert invocation["job_memory_limit_bytes"] == native.JOB_MEMORY_BYTES
    if engine == "d2":
        seed_index = invocation["argv"].index("--seed")
        assert invocation["argv"][seed_index + 1] == "42"
        assert instance["parameters"]["item_item_minimum_spacing"] == gap
        assert instance["bin_types"][0]["item_bin_minimum_spacing"] == wall
    else:
        assert instance["height_mm"] == problem.W + 2 * (gap - wall)
        assert instance["config"]["min_items_separation"] == gap
        assert receipt["strip_mapping"]["original_crop_width_mm"] == problem.L - 2 * wall
        assert receipt["strip_mapping"]["original_crop_height_mm"] == problem.W - 2 * wall
    kits = len(poses) // sum(piece.quantity for piece in problem.pieces)
    assert kits == receipt["returned_k"] and kits in valid_counts, receipt
    assert invocation["status"] == "exited", receipt
    if poses:
        assert receipt["outcome"] == "candidate"
        assert native._strict_sheet(problem, poses, monotonic() + 2)
        raw = serialize(problem, poses)
        result = verify_bytes(problem, raw)
        (path.parent / "candidate-official.json").write_bytes(raw)
        (path.parent / "local-verification.json").write_text(
            json.dumps(asdict(result), default=str, indent=2) + "\n", encoding="utf-8",
        )
        assert result.verdict == "VALID"
        assert result.n == kits
    else:
        assert receipt["outcome"] in {"backend_failure", "no_strict_sheet_candidate"}, receipt
        if receipt["outcome"] == "backend_failure":
            assert invocation["returncode"] != 0
            assert "initial placement" in (path.parent / "stderr.log").read_text()


def test_native_d3_short_deadline_reaps_and_rejects_late_results(tmp_path, monkeypatch):
    backend, sandbox, existing = native_paths(tmp_path, "d3", "d3-short-deadline")
    invoke = native.run_invocation

    def delayed_native_response(argv, **kwargs):
        return invoke([argv[0], "-I", "-c", "from time import sleep; sleep(30)"], **kwargs)

    monkeypatch.setattr(native, "run_invocation", delayed_native_response)
    assert native.run_d3(
        MIXED, target_k=24, deadline=monotonic() + 2, seed=42, sandbox=sandbox, backend_path=backend,
    ) == ()
    (path,) = set(sandbox.glob("*/receipt.json")) - existing
    receipt = json.loads(path.read_bytes())
    assert receipt["outcome"] == "backend_timeout", receipt
    assert receipt["invocation"]["termination_requested"]
    assert receipt["invocation"]["cleanup_confirmed"]
    assert receipt["invocation"]["job_memory_limit_bytes"] == native.JOB_MEMORY_BYTES


@pytest.mark.parametrize(("profile", "fallback", "kits"), [
    ("strict", False, 0), ("strict", True, 2), ("slack", False, 2),
])
def test_d2_pinned_set_000000_boundary(tmp_path, profile, fallback, kits):
    source = os.environ.get("AGN_R07_D2_S5_CASE")
    if not source:
        pytest.skip("authorized set_000000 probe input is not configured")
    problem = parse(Path(source).read_bytes())
    assert problem.source_sha256 == "9ca66088c7a4171280de7b3fb00b8c330e8f3cbe343439dc042834d3dfc7972f"
    backend, sandbox, existing = native_paths(tmp_path, "d2", f"d2-boundary-{profile}-fallback-{fallback}")
    poses = native.run_d2(
        problem, target_k=2, deadline=monotonic() + 6, seed=13, sandbox=sandbox,
        backend_path=backend, profile=profile, allow_verifier_fallback=fallback,
    )
    (path,) = set(sandbox.glob("*/receipt.json")) - existing
    receipt = json.loads(path.read_bytes())
    assert receipt["invocation"]["returncode"] == 0
    assert receipt["invocation"]["deadline_met"]
    assert receipt["returned_k"] == kits
    assert receipt["outcome"] == ("candidate" if kits else "no_strict_sheet_candidate")
    if not kits:
        assert poses == ()
        return
    raw = serialize(problem, poses)
    verified = verify_bytes(problem, raw)
    (path.parent / "candidate-bytes.json").write_bytes(raw)
    (path.parent / "local-verification.json").write_text(json.dumps(asdict(verified), default=str), encoding="utf-8")
    assert verified.verdict == "VALID" and verified.n == kits
    if fallback:
        assert receipt["candidate_acceptance"] == "local_byte_verifier"
        assert receipt["local_byte_verification"]["byte_sha256"] == verified.byte_sha256


@pytest.mark.parametrize(("height", "initialized"), [(1502, False), (1502.125, True)])
def test_d3_pinned_fixed_orientation_exact_fit_probe(tmp_path, height, initialized):
    python, sandbox, _ = native_paths(tmp_path, "d3", f"d3-fixed-exact-{height}")
    sandbox.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(dir=sandbox)).resolve()
    data = native._d3_input(EXACT, 2, 42, 1, gap_mm=1, wall_mm=0)
    data["height_mm"] = height
    data["items"][0]["allowed_orientations"] = [0]
    data["config"]["max_evaluations"] = 100
    native._json_file(folder / "instance.json", data)
    package_root = Path(native.__file__).resolve().parents[2]
    result = native.run_invocation(
        [str(python.resolve()), "-I", "-c",
         "import sys; sys.path.insert(0, sys.argv[1]); "
         "from adagraph_nest.r07.native_engines import _spyrrow_child; _spyrrow_child()",
         str(package_root)],
        cwd=folder, stdout_path=folder / "stdout.log", stderr_path=folder / "stderr.log",
        wall_seconds=5, job_memory_limit_bytes=native.JOB_MEMORY_BYTES,
    )
    native._json_file(folder / "invocation.json", asdict(result))
    assert result.status == "exited" and result.deadline_met
    if not initialized:
        assert result.returncode != 0
        assert "initial placement" in (folder / "stderr.log").read_text()
        return
    assert result.returncode == 0
    strip = native._d3_candidate(EXACT, 2, (folder / "backend-result.json").read_bytes())
    assert all(pose.theta_rad == 0 for pose in strip)
    assert abs(Fraction(strip[0].anchor_x_mm) - Fraction(strip[1].anchor_x_mm)) > Fraction(6001, 2)
    assert strip[0].anchor_y_mm != strip[1].anchor_y_mm
    assert native.crop_d3(EXACT, strip, deadline=monotonic() + 2) == ()
    poses = native.crop_d3(EXACT, strip, deadline=monotonic() + 2, retained_y_only=True)
    assert len(poses) == 1 and poses[0].anchor_y_mm == 0
    raw = serialize(EXACT, poses)
    verified = verify_bytes(EXACT, raw)
    (folder / "candidate.json").write_bytes(raw)
    (folder / "local-verification.json").write_text(json.dumps(asdict(verified), default=str), encoding="utf-8")
    assert verified.verdict == "VALID" and verified.n == 1
