from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from adagraph_nest.r07 import v061_adaptive as adaptive
from adagraph_nest.r07 import v06_packing as packing
from adagraph_nest.r07.problem import empty_output, parse
from adagraph_nest.r07.runner import InvocationResult
from adagraph_nest.r07.verifier import verify_bytes


def _problem(vertices=None, quantity=1):
    piece = {"id": "p", "quantity": quantity}
    piece.update({"radius": 100} if vertices is None else {"vertices": vertices})
    return json.dumps({"L": 6000, "W": 1500, "pieces": [piece]}).encode()


def _result(outcome="no_proposal", *, output=None, n=0, verified_at=None, cleanup=True):
    return packing.PackingActionResult(output, n, verified_at, outcome, Path("receipt.json"), 10.0, cleanup)


def test_all_off_matches_frozen_bound_orthogonal_trace(monkeypatch):
    def run(scan, **kwargs):
        calls = []
        now = [10.0]
        gains = {1, 4, 6, 9}

        def action(**decision):
            calls.append(decision)
            now[0] += 0.7
            if len(calls) in gains:
                n = decision["target_k"]
                return _result("verified", output=str(n).encode(), n=n, verified_at=now[0])
            if len(calls) == 12:
                return _result("backend_failure", cleanup=False)
            return _result()

        monkeypatch.setattr(packing, "monotonic", lambda: now[0])
        monkeypatch.setattr(adaptive, "monotonic", lambda: now[0])
        solver = SimpleNamespace(problem=parse(_problem()), upper=30, run_action=action)
        result = scan(solver, seed=77, started=10.0, deadline=25.0, **kwargs)
        return result, calls

    assert run(adaptive.scan, mechanisms=adaptive.Mechanisms()) == run(packing.scan, growth="bound")


def test_near_bound_keeps_quota_adjacent_after_a_gain():
    controller = adaptive._Controller(parse(_problem()), 7, adaptive.Mechanisms(near_bound=True))
    controller.record(controller.plan(10), _result("verified"), True)
    assert (controller.schedule.best, controller.schedule.target, controller.schedule.upper) == (2, 3, 7)
    assert controller.target_reason == "near_bound_adjacent"


def test_stagnation_spends_more_on_adjacent_after_clean_auto_misses_only():
    controller = adaptive._Controller(parse(_problem()), 1, adaptive.Mechanisms(stagnation=True))
    controller.record(controller.plan(50), _result(), False)
    controller.record(controller.plan(50), _result("verifier_failure"), False)
    assert controller.auto_misses == 0
    for _ in range(2):
        controller.record(controller.plan(50), _result("backend_timeout"), False)
    assert controller.plan(50).allowance > controller.schedule.allowance()
    assert controller.plan(11.0).allowance == 11.0
    controller.record(controller.plan(50), _result("verified"), True)
    assert controller.auto_misses == 0
    assert controller.schedule.best == controller.schedule.upper == 1


@pytest.mark.parametrize(("quantity", "expected"), [(1, 2.0), (12, 2.6), (20, 3.8)])
def test_orthogonal_time_scales_by_requested_work(quantity, expected):
    polygon = [[0, 0], [10, 0], [10, 8], [0, 8]]
    mechanisms = adaptive.Mechanisms(adaptive_orthogonal_duration=True)
    controller = adaptive._Controller(parse(_problem(polygon, quantity)), 12, mechanisms)
    assert controller.plan(20).allowance == expected
    assert controller.plan(1.9).allowance == 1.9


@pytest.mark.parametrize("remaining", [6.0, 20.0])
def test_cardinal_retry_keeps_full_angle_fallback(remaining):
    polygon = [[0, 0], [10, 0], [10, 8], [0, 8]]
    mechanisms = adaptive.Mechanisms(cardinal_escalation=True)
    controller = adaptive._Controller(parse(_problem(polygon)), 1, mechanisms)
    controller.record(controller.plan(20), _result("backend_timeout"), False)
    plan = controller.plan(remaining)
    if remaining == 20:
        assert (plan.variant, plan.allowance, plan.kernel_reason) == ("orthogonal", 3.9, "cardinal_retry")
        controller.record(plan, _result(), False)
        assert controller.plan(20).variant == "auto"
    else:
        assert plan.variant == "auto"
    assert (controller.schedule.target, controller.schedule.upper) == (1, 1)


def test_geometry_switches_only_confirmed_cardinal_misfit_to_full_angle():
    diagonal = [[0, 0], [1700, 1700], [1650, 1750], [-50, 50]]
    portrait = [[0, 0], [200, 0], [200, 1700], [0, 1700]]
    mechanisms = adaptive.Mechanisms(geometry_informed=True)
    for vertices in [None, portrait]:
        controller = adaptive._Controller(parse(_problem(vertices)), 5, mechanisms)
        assert controller.plan(12).variant == "orthogonal"
    controller = adaptive._Controller(parse(_problem(diagonal)), 5, mechanisms)
    plan = controller.plan(12)
    assert (plan.variant, plan.kernel_reason) == ("auto", "polygon_cardinal_wall_miss")
    controller.record(plan, _result("verified"), True)
    assert controller.schedule.best == 2 and controller.schedule.upper == 5


def test_scan_preserves_incumbent_across_late_wrong_quota_and_dirty_results(monkeypatch, capsys):
    now = [10.0]
    monkeypatch.setattr(adaptive, "monotonic", lambda: now[0])
    received = []

    def run_action(**decision):
        target = decision["target_k"]
        received.append(decision)
        now[0] += 0.5
        if len(received) == 1:
            return _result("verified", output=b"accepted", n=target, verified_at=now[0])
        if len(received) == 2:
            return _result("verified", output=b"late", n=target, verified_at=decision["deadline"])
        if len(received) == 3:
            return _result("verified", output=b"wrong quota", n=target - 1, verified_at=now[0])
        return _result("verified", output=b"dirty", n=target, verified_at=now[0], cleanup=False)

    solver = SimpleNamespace(problem=parse(_problem()), upper=15, run_action=run_action)
    mechanisms = adaptive.Mechanisms()
    assert adaptive.scan(solver, seed=3, started=10.0, deadline=27.0, mechanisms=mechanisms) == (b"accepted", 2)
    assert len(received) == 4
    events = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    commits = [event for event in events if event["event"] == "verification"]
    assert len(commits) == 1 and commits[0]["header"]["byte_sha256"] == sha256(b"accepted").hexdigest()
    assert adaptive.scan(solver, seed=3, started=10.0, deadline=12.0, mechanisms=mechanisms) == (empty_output(), 0)
    assert len(received) == 4


@pytest.mark.parametrize("fault", [None, "digest", "late", "cleanup", "timeout"])
def test_reserve_moves_only_native_cutoff_and_keeps_base_admission(tmp_path, monkeypatch, fault):
    problem_path = tmp_path / "input.json"
    problem_path.write_bytes(_problem())
    backend = tmp_path / "packing.exe"
    backend.touch()
    monkeypatch.setattr(packing, "_digest", lambda path: packing.WINDOWS_BINARY_SHA256)
    solver = adaptive.AdaptivePackingSolver(problem_path, backend_path=backend, work_dir=tmp_path,
                                            adaptive_verifier_reserve=True)
    now = [100.0]
    deadlines = []
    monkeypatch.setattr(adaptive, "monotonic", lambda: now[0])
    monkeypatch.setattr(packing, "monotonic", lambda: now[0])

    def run(argv, *, deadline, folder, stdout, stderr, memory, affinity):
        started = now[0]
        deadlines.append(deadline)
        native = "--certificate" in argv
        status = "exited"
        if native:
            certificate = Path(argv[argv.index("--certificate") + 1])
            items = [{"id": 0, "x": x, "y": 200, "angle": 0, "mirror": False} for x in (200, 500)]
            certificate.write_text(json.dumps({"bins": [{"id": 0, "copies": 1, "items": items}]}))
            now[0] += 0.5
        elif fault == "timeout":
            now[0] = deadline - 0.01
            status = "timed_out"
        else:
            candidate = Path(argv[-1]).read_bytes()
            token = asdict(verify_bytes(solver.problem, candidate))
            if fault == "digest":
                token["byte_sha256"] = "f" * 64
            (folder / stdout).write_text(json.dumps(token, default=str))
            now[0] += 1.2
        return InvocationResult(
            argv=tuple(argv), cwd=str(folder), stdout_path=str(folder / stdout), stderr_path=str(folder / stderr),
            started_at=started, execution_cutoff=deadline - 0.02, deadline=deadline, finished_at=now[0],
            status=status, pid=1, returncode=0 if status == "exited" else None,
            termination_requested=status == "timed_out", cleanup_confirmed=native or fault != "cleanup", errors=(),
            cpu_seconds=None, reported_peak_job_memory_bytes=None, total_processes=1,
            job_memory_limit_bytes=memory, job_affinity_mask=affinity,
        )

    monkeypatch.setattr(packing, "_run_until", run)
    if fault == "late":
        read_token = packing._read_token

        def late_read(path):
            token = read_token(path)
            now[0] = deadlines[-1]
            return token

        monkeypatch.setattr(packing, "_read_token", late_read)
    result = solver.run_action(target_k=2, seed=0, deadline=104.0, variant="orthogonal")
    receipt = json.loads(result.receipt_path.read_bytes())
    assert deadlines == pytest.approx([102.85, 103.90])
    assert receipt["verification_reserve_seconds"] == pytest.approx(1.15)
    assert receipt["base_verification_reserve_seconds"] == pytest.approx(0.65)
    if fault is None:
        assert result.output == (result.receipt_path.parent / "verify-final" / "candidate.json").read_bytes()
        assert result.n == 2 and verify_bytes(solver.problem, result.output).n == 2
        assert receipt["output_sha256"] == sha256(result.output).hexdigest()
        assert solver._reserve(0.65, 4.0) == pytest.approx(1.7)
    else:
        assert result.output is None and result.n == 0
    if fault == "timeout":
        assert receipt["verifier_observations"][0]["censored"]
        assert solver._reserve(0.65, 4.0) == pytest.approx(2.4)
    elif fault == "cleanup":
        assert receipt["verifier_observations"] == [] and not result.cleanup_confirmed
