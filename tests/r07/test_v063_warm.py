from dataclasses import asdict, replace
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic
from types import SimpleNamespace

import pytest

import adagraph_nest.r07.v062_warm as a2
import adagraph_nest.r07.v063_warm as warm
import adagraph_nest.r07.v063_warm_conditioned as conditioned
from adagraph_nest.r07.problem import ContractError, Pose, parse, serialize
from adagraph_nest.r07.runner import InvocationResult
from adagraph_nest.r07.v062_warm_insert import blocker_seed
from adagraph_nest.r07.verifier import verify_bytes


RAW = b'{"L":6000,"W":1500,"pieces":[{"id":"p","quantity":2,"vertices":[[17,-23],[117,-23],[117,27],[17,27]]},{"id":"c","quantity":1,"radius":70}]}'


@pytest.fixture
def example(tmp_path):
    input_path = tmp_path / "input.json"
    input_path.write_bytes(RAW)
    backend = tmp_path / "native.exe"
    backend.write_bytes(b"test binary")
    solver = warm.WarmProposalSolver(input_path, work_dir=tmp_path / "work", backend_path=backend,
                                     backend_sha256=sha256(b"test binary").hexdigest(), job_affinity_mask=0x10000)
    source = serialize(solver.problem, [
        Pose("p1", 0, 200, 240, 0, "fixture"), Pose("p2", 0, 2400, 300, 0, "fixture"),
        Pose("c1", 1, 1700, 720, 0, "fixture"),
    ])
    token = verify_bytes(solver.problem, source)
    assert (token.verdict, token.n) == ("VALID", 1)
    return solver, source, token


def _job(argv, *, cwd, stdout_path, stderr_path, wall_seconds, job_memory_limit_bytes, job_affinity_mask,
         status="exited", cleanup=True, **kwargs):
    now = monotonic()
    return InvocationResult(tuple(argv), str(cwd), str(stdout_path), str(stderr_path), now, now, now + wall_seconds,
                            now, status, 123, 0 if status == "exited" else None, status != "exited", cleanup,
                            () if cleanup else ("test cleanup failure",), 0.01, 8192, 1,
                            job_memory_limit_bytes, job_affinity_mask)


def _stub_native(monkeypatch, example, *, status="exited", cleanup=True, candidate=True, incomplete=False):
    solver, source, _ = example
    source_rows, _ = a2._source_rows(solver.problem, source, 1)
    calls = []

    def run(argv, *, cwd, stdout_path, **kwargs):
        assert argv == [str(solver.backend_path)], "proposal path must never launch the verifier"
        request = json.loads((cwd / "request.json").read_bytes())
        seed = a2._pose_rows(cwd / "seed.json") if request["import"] else []
        calls.append((request, seed))
        if status == "exited":
            if seed:
                (cwd / "initial.json").write_bytes(a2._certificate(seed))
            if candidate:
                final = source_rows if incomplete else source_rows + [dict(row, y=row["y"] + 500) for row in source_rows]
                (cwd / "certificate.json").write_bytes(a2._certificate(final))
            stdout_path.write_bytes(a2._json_bytes({"submitted_seed_poses": len(seed), "pieces": 6, "candidate": candidate}))
        return _job(argv, cwd=cwd, stdout_path=stdout_path, status=status, cleanup=cleanup, **kwargs)

    monkeypatch.setattr(a2, "run_invocation", run)
    return calls


@pytest.mark.parametrize("variant, count, slices, persistent", [
    ("cold", 0, 1, False), ("full", 3, 1, False), ("selective", 2, 1, False),
    ("destroy", 2, 1, False), ("perturbed", 3, 1, False),
    ("restart", 3, 3, False), ("persistent", 3, 3, True),
])
def test_a2_variants_keep_a_common_angle_menu_and_project_exact_bytes(monkeypatch, example, variant, count,
                                                                  slices, persistent):
    solver, source, token = example
    calls = _stub_native(monkeypatch, example)
    action = solver.run_action(target_k=2, seed=34, deadline=monotonic() + 5, variant=variant,
                               source=source, source_token=token)
    assert (action.outcome, action.n, action.cleanup_confirmed) == ("projected", 2, True)
    assert action.output == action.receipt_path.with_name("proposal.r07.json").read_bytes()
    assert verify_bytes(solver.problem, action.output).n == 2
    request, native_seed = calls[0]
    assert (len(native_seed), request["slices"], request["persistent"]) == (count, slices, persistent)
    assert not any(row["mirror"] for row in native_seed)
    assert action.receipt_path.with_name("template.json").read_bytes() == a2._template(
        solver.problem, a2._source_rows(solver.problem, source, 1)[0], 1, 0,
    )
    receipt = json.loads(action.receipt_path.read_bytes())
    assert receipt["source_sha256"] == token.byte_sha256
    assert receipt["output_sha256"] == sha256(action.output).hexdigest()
    assert "candidate_invocation" not in receipt
    assert receipt["started_at"] <= receipt["native_invocation"]["finished_at"] <= action.proposed_at < receipt["deadline"]
    assert request["seed"] == 34


@pytest.mark.parametrize("change", ["bytes", "problem", "version", "quota", "missing"])
def test_source_requires_a_matching_token_even_on_a_cache_hit(tmp_path, monkeypatch, example, change):
    solver, source, token = example
    calls = _stub_native(monkeypatch, example)
    source_path = tmp_path / "source.json"
    source_path.write_bytes(source)
    token_path = tmp_path / "token.json"
    token_path.write_text(json.dumps(asdict(token), default=str), encoding="ascii")
    action = dict(target_k=2, seed=3, variant="full", source=source_path)
    assert solver.run_action(**action, source_token=token_path, deadline=monotonic() + 5).n == 2
    if change == "bytes":
        source_path.write_bytes(source + b" ")
    bad_token = {
        "bytes": token, "problem": replace(token, problem_digest="f" * 64),
        "version": replace(token, verifier_version="other"), "quota": replace(token, n=2), "missing": None,
    }[change]
    rejected = solver.run_action(**action, source_token=bad_token, deadline=monotonic() + 5)
    assert (rejected.outcome, rejected.n, rejected.output) == ("source_invalid", 0, None)
    assert len(calls) == 1


def test_session_reuses_only_exact_source_and_template_and_keeps_native_isolation(monkeypatch, example):
    solver, source, token = example
    _stub_native(monkeypatch, example)
    results = []
    for rotation in ("source", "source", "source-plus-cardinal"):
        run = solver.run_action(target_k=2, seed=97, deadline=monotonic() + 5, variant="full", rotation=rotation,
                                source=source, source_token=token)
        results.append(json.loads(run.receipt_path.read_bytes()))
        template = json.loads(run.receipt_path.with_name("template.json").read_bytes())
        assert len(template["item_types"][0]["allowed_rotations"]) == (4 if rotation.endswith("cardinal") else 1)
    assert [r["source_conversion_cache_hit"] for r in results] == [False, True, True]
    assert [r["template_cache_hit"] for r in results] == [False, True, False]
    assert len({r["native_invocation"]["cwd"] for r in results}) == 3


def test_cold_without_incumbent_and_exact_binary_pin(monkeypatch, example):
    solver, _, _ = example
    calls = _stub_native(monkeypatch, example, candidate=False)
    result = solver.run_action(target_k=2, seed=83, deadline=monotonic() + 3)
    assert (result.outcome, result.n) == ("no_proposal", 0)
    assert len(calls) == 1 and not calls[0][0]["import"]
    monkeypatch.setattr(warm, "_default_backend_path", lambda: solver.backend_path)
    with pytest.raises(ContractError, match="executable digest mismatch"):
        warm.WarmProposalSolver(solver.input_path, work_dir=solver.work_dir)


def test_expired_action_and_incomplete_native_quota(monkeypatch, example):
    solver, source, token = example
    calls = _stub_native(monkeypatch, example, incomplete=True)
    args = dict(target_k=2, seed=32, source=source, source_token=token, variant="full")
    now = monotonic()
    with monkeypatch.context() as frozen:
        frozen.setattr(warm, "monotonic", lambda: now)
        expired = solver.run_action(**args, deadline=now - 1)
        assert expired.outcome == "action_timeout" and not calls
        starved = solver.run_action(**args, deadline=now + 0.2)
        assert starved.outcome == "insufficient_native_time" and not calls
    partial = solver.run_action(**args, deadline=monotonic() + 3)
    assert partial.outcome == "adapter_failure" and partial.output is None and len(calls) == 1
    assert "incomplete target counts" in json.loads(partial.receipt_path.read_bytes())["diagnostic"]


def test_projection_crossing_cutoff_returns_no_bytes(monkeypatch, example):
    solver, source, token = example
    initial_time = monotonic()
    clock = [initial_time]

    def late_search(*args, **kwargs):
        clock[0] = initial_time + 4
        return source, "projected"

    monkeypatch.setattr(warm, "monotonic", lambda: clock[0])
    monkeypatch.setattr(warm._ProposalAction, "search", late_search)
    rejected = solver.run_action(target_k=2, seed=3, deadline=initial_time + 3, source=source, source_token=token,
                                 variant="full")
    assert (rejected.output, rejected.proposed_at, rejected.outcome) == (None, None, "action_timeout")
    assert not rejected.receipt_path.with_name("proposal.r07.json").exists()


@pytest.mark.parametrize("cleanup", [False, True])
def test_timeout_drained_is_distinct_from_unconfirmed_cleanup(monkeypatch, example, cleanup):
    solver, source, token = example
    calls = _stub_native(monkeypatch, example, status="timed_out", cleanup=cleanup)
    kwargs = dict(target_k=2, seed=0, source=source, source_token=token, variant="full")
    result = solver.run_action(**kwargs, deadline=monotonic() + 3)
    assert result.outcome == ("native_timeout" if cleanup else "cleanup_unconfirmed")
    assert result.output is None and result.cleanup_confirmed is cleanup
    result = solver.run_action(**kwargs, deadline=monotonic() + 3)
    assert result.outcome == ("native_timeout" if cleanup else "session_cleanup_unconfirmed")
    assert len(calls) == (2 if cleanup else 1)


def test_blocker_removes_neighborhood_and_keeps_a_vacant_slot_per_type():
    problem = parse(b'{"L":6000,"W":1500,"pieces":[{"id":"disk","quantity":2,"radius":100}]}')
    rows = [dict(id=0, x=x, y=750, angle=0.0, mirror=False, center_x=x) for x in (1000, 3000)]

    def select(deadline):
        return blocker_seed(problem, rows, target_k=2, seed=23, deadline=deadline, gap=1, wall=0)

    selected, evidence = select(monotonic() + 2)
    assert (selected, evidence) == select(monotonic() + 2)
    assert evidence["outcome"] == "removed_blockers" and len(evidence["removed_source_indices"]) == 1
    assert evidence["preinserted_poses"] == 1 and len(selected) == 2 < 4
    assert selected[-1] not in rows
    assert select(monotonic() - 1)[0] == rows


def test_blocker_variant_passes_movable_partial_seed(monkeypatch, example):
    solver, source, token = example
    calls = _stub_native(monkeypatch, example)
    action = solver.run_action(target_k=2, seed=23, deadline=monotonic() + 5, source=source, source_token=token,
                               variant="blocker")
    receipt = json.loads(action.receipt_path.read_bytes())
    assert action.outcome == "projected" and receipt["blocker"]["outcome"] == "removed_blockers"
    _, native_seed = calls[0]
    assert 0 < sum(row["id"] == 0 for row in native_seed) < 4
    assert sum(row["id"] == 1 for row in native_seed) < 2
    assert not any("fixed" in row for row in native_seed)


@pytest.mark.parametrize("direct", [False, True])
@pytest.mark.parametrize("verdict", ["target", "mismatch", "timed_out", "undrained"])
def test_conditioned_arms_share_exact_admission_and_fallback(tmp_path, monkeypatch, example, direct, verdict):
    solver, source, token = example
    source_rows, _ = a2._source_rows(solver.problem, source, 1)
    proposed = serialize(solver.problem, a2.complete_candidate(solver.problem, 2, a2._certificate(
        source_rows + [dict(row, y=row["y"] + 500) for row in source_rows],
    )))
    checked = verify_bytes(solver.problem, proposed)
    assert checked.n == 2
    calls = []

    class Solver:
        def __init__(self, *args, **kwargs):
            self.__dict__.update(solver.__dict__)
            if direct:
                assert (kwargs["rotation"], kwargs["native_engine"]) == ("cardinal", "direct")

        def run_action(self, **kwargs):
            assert not direct and kwargs["source_token"] == token
            return self.run_proposal(**kwargs)

        def run_proposal(self, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(raw=proposed, output=proposed, outcome="projected",
                                   receipt_path=tmp_path / "proposal.json", cleanup_confirmed=True)

    def verify_job(argv, *, stdout_path, stderr_path, cwd, **kwargs):
        assert Path(argv[-1]).read_bytes() == proposed
        assert kwargs["job_affinity_mask"] == 0x10000
        if verdict in ("target", "mismatch"):
            v = checked if verdict == "target" else replace(checked, byte_sha256="0" * 64)
            stdout_path.write_text(json.dumps(asdict(v), default=str), encoding="ascii")
            return _job(argv, cwd=cwd, stdout_path=stdout_path, stderr_path=stderr_path, **kwargs)
        return _job(argv, cwd=cwd, stdout_path=stdout_path, stderr_path=stderr_path,
                    status="timed_out", cleanup=verdict != "undrained", **kwargs)

    monkeypatch.setattr(conditioned, "FactorialSolver" if direct else "WarmProposalSolver", Solver)
    monkeypatch.setattr(conditioned, "run_invocation", verify_job)
    folder = tmp_path / "trial"
    folder.mkdir()
    args = SimpleNamespace(arm=conditioned.DIRECT_ARM if direct else "full", seed=4, target_k=2, source=source,
                           source_token=token, seconds=10, admission_seconds=2, rotation="source", slices=None,
                           native_seconds=None, input=solver.input_path, backend_path=solver.backend_path,
                           job_affinity_mask=0x10000, memory_limit_bytes=solver.memory_limit_bytes)
    started = monotonic()
    output, code, receipt = conditioned._conditioned(args, started, folder)
    assert calls[0]["deadline"] == pytest.approx(started + 8)
    assert receipt["outcome"] == {"target": "verified_target", "mismatch": "verification_rejected",
                                  "timed_out": "verification_timeout", "undrained": "verification_cleanup_unconfirmed"}[verdict]
    assert receipt["gain"] == (1 if verdict == "target" else 0)
    assert output == (proposed if verdict == "target" else source)
    assert code == (2 if verdict == "undrained" else 0)
