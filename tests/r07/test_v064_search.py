from collections import Counter
from hashlib import sha256
import json
from math import radians
import os
from pathlib import Path
import sys
from time import monotonic

import pytest

from adagraph_nest.r07 import v064_search
from adagraph_nest.r07.isolated_verify import IsolatedVerifier
from adagraph_nest.r07.problem import MAX_OUTPUT_BYTES, Pose, empty_output, parse, parse_output, serialize
from adagraph_nest.r07.v05_external import _isolated_python
from adagraph_nest.r07.v06_packing import _run_until
from adagraph_nest.r07.verifier import verify_bytes


def _problem_bytes(*pieces):
    return json.dumps({"L": 6000, "W": 1500, "pieces": pieces}).encode()


def _disk(radius=100, quantity=1):
    return {"id": "disk", "radius": radius, "quantity": quantity}


def _pose(uid, kind, x, y, angle=0.0):
    return Pose(uid, kind, x, y, angle, "test")


def _relocation_source():
    input_bytes = _problem_bytes(_disk(radius=740))
    raw = serialize(parse(input_bytes), (_pose("a", 0, 1900, 750), _pose("b", 0, 4100, 750)))
    return input_bytes, raw


def _run(problem, raw, target, *, pin=None, deadline=None):
    report = {}
    proposal = v064_search.run_escape(
        problem, raw=raw, source_sha256=pin or sha256(raw).hexdigest(), target_k=target,
        seed=106101, deadline=monotonic() + 4 if deadline is None else deadline, diagnostic=report,
    )
    return proposal, report


def test_gain_requires_rehousing_one_source_blocker(monkeypatch):
    input_bytes, raw = _relocation_source()
    problem = parse(input_bytes)
    assert (verify_bytes(problem, raw).verdict, verify_bytes(problem, raw).n) == ("VALID", 2)

    proposal, report = _run(problem, raw, 3)
    token = verify_bytes(problem, proposal)
    assert (token.verdict, token.n, token.byte_sha256) == ("VALID", 3, report["candidate_sha256"])
    assert report["missing_types"] == [] and report["seed_trimmed"] == 0
    assert report["sweeps"][0]["relocated_type_index"] == 0
    assert report["type_search"][0]["relocation_trials"] == 1
    before = {placement.center for placement in parse_output(problem, raw)}
    after = {placement.center for placement in parse_output(problem, proposal)}
    assert len(before & after) == 1

    monkeypatch.setattr(v064_search, "_RELOCATION_TRIALS", 0)
    proposal, report = _run(problem, raw, 3)
    assert proposal is None
    assert (report["status"], report["reason"]) == ("search_miss", "sampled_frontier_exhausted")
    assert report["missing_types"] == [{"type_index": 0, "missing": 1}]
    assert report["type_search"][0]["single_source_blocker_probes"] > 0


def test_mixed_quota_and_same_seed_replay():
    rectangle = {"id": "rect", "quantity": 1, "vertices": [[10, 4], [490, 4], [490, 250], [10, 250]]}
    problem = parse(_problem_bytes(_disk(quantity=2), rectangle))
    raw = serialize(problem, (_pose("a", 0, 200, 200), _pose("b", 0, 500, 200), _pose("c", 1, 950, 200, .11)))
    assert verify_bytes(problem, raw).verdict == "VALID"
    proposal, report = _run(problem, raw, 2)
    replay, second = _run(problem, raw, 2)
    assert proposal == replay
    assert report["candidate_sha256"] == second["candidate_sha256"]
    token = verify_bytes(problem, proposal)
    assert (token.verdict, token.n) == ("VALID", 2)
    counts = Counter((p.set_id, p.type_index) for p in parse_output(problem, proposal))
    assert counts == {(1, 0): 2, (2, 0): 2, (1, 1): 1, (2, 1): 1}


def test_tilted_source_angle_enables_contact_insertion_without_a_free_box():
    bar = {"id": "bar", "quantity": 1, "vertices": [[100, 200], [6160, 200], [6160, 240], [100, 240]]}
    problem = parse(_problem_bytes(bar))
    raw = serialize(problem, (_pose("a", 0, 25, 30, radians(12)),))
    assert verify_bytes(problem, raw).verdict == "VALID"

    proposal, report = _run(problem, raw, 2)
    token = verify_bytes(problem, proposal)
    assert (token.verdict, token.n) == ("VALID", 2)
    assert report["piece_opportunity"][0]["sheet_fit_orientations"] == 1
    assert report["type_search"][0]["contact_probes"] > 0
    assert report["sweeps"][0]["relocated_type_index"] is None


def test_epsilon_valid_source_is_reconciled_before_strict_search():
    problem = parse(_problem_bytes(_disk(radius=350)))
    raw = serialize(problem, (_pose("a", 0, 1000, 349.9999995), _pose("b", 0, 1700.9999995, 349.9999995)))
    assert verify_bytes(problem, raw).verdict == "VALID"

    proposal, report = _run(problem, raw, 3)
    assert report["seed_nudged"] == 2
    assert report["seed_issues"] and report["seed_residual_issues"] == {}
    assert verify_bytes(problem, proposal).n == 3


def test_partial_quota_is_a_miss_with_missing_copy_count():
    problem = parse(_problem_bytes(_disk(radius=750, quantity=2)))
    raw = serialize(problem, (_pose("a", 0, 750, 750), _pose("b", 0, 2251, 750)))
    assert verify_bytes(problem, raw).n == 1

    proposal, report = _run(problem, raw, 2)
    assert proposal is None and report["reason"] == "sampled_frontier_exhausted"
    assert report["missing_types"] == [{"type_index": 0, "missing": 1}]
    assert max(sweep["inserted"] for sweep in report["sweeps"]) == 1


def test_no_sampled_sheet_fit_stops_before_frontier_and_identifies_missing_type():
    problem = parse(_problem_bytes(_disk(radius=751)))
    proposal, report = _run(problem, empty_output(), 1)
    assert proposal is None and report["reason"] == "sampled_orientations_lack_sheet_fit"
    assert report["piece_opportunity"][0]["sheet_fit_orientations"] == 0
    assert report["missing_types"] == [{"type_index": 0, "missing": 1}]


def test_digest_binds_exact_bytes_and_target_is_one_step():
    input_bytes, raw = _relocation_source()
    problem = parse(input_bytes)
    digest = sha256(raw).hexdigest()
    copy = raw + b"\n"
    assert parse_output(problem, copy) == parse_output(problem, raw)

    proposal, report = _run(problem, copy, 3, pin=digest)
    assert proposal is None and report["reason"] == "source_digest_mismatch"
    assert report["source_sha256"] == sha256(copy).hexdigest()
    assert report["expected_source_sha256"] == digest and report["phase"] == "wire"

    proposal, report = _run(problem, raw, 4)
    assert proposal is None and report["reason"] == "target_is_not_next_kit"


def test_invalid_source_geometry_is_an_import_failure():
    problem = parse(_problem_bytes(_disk()))
    raw = serialize(problem, (_pose("a", 0, 120, 120), _pose("b", 0, 150, 150)))
    assert verify_bytes(problem, raw).verdict == "INVALID"
    proposal, report = _run(problem, raw, 3)
    assert proposal is None
    assert (report["status"], report["reason"]) == ("import_failed", "source_clearance_outside_repair_band")


def test_expired_and_nonfinite_deadlines():
    problem = parse(_problem_bytes(_disk()))
    proposal, report = _run(problem, empty_output(), 1, deadline=monotonic() - 1)
    assert proposal is None and (report["status"], report["phase"]) == ("deadline", "wire")
    with pytest.raises(ValueError, match="finite deadline"):
        _run(problem, empty_output(), 1, deadline=float("inf"))


@pytest.mark.skipif(os.name != "nt", reason="requires the Windows Job Object runner")
def test_worker_job_and_independent_verifier(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENBLAS_NUM_THREADS", "1")
    input_bytes, raw = _relocation_source()
    problem = parse(input_bytes)
    input_path, source_path = (tmp_path / name for name in ("input.json", "source.json"))
    input_path.write_bytes(input_bytes)
    source_path.write_bytes(raw)
    source_digest = sha256(raw).hexdigest()
    deadline = monotonic() + 12
    search_deadline = deadline - 4
    memory = 512 << 20
    argv = _isolated_python(Path(sys.executable), "v064_search_worker", "main")
    argv.extend((str(input_path), str(source_path), "3", "106101", str(search_deadline),
                 "--source-sha256", source_digest))
    invocation = _run_until(argv, deadline=search_deadline + 1, folder=tmp_path, stdout="candidate.json",
                            stderr="search.json", memory=memory, affinity=None)
    assert invocation.status == "exited" and invocation.returncode == 0
    assert invocation.deadline_met and invocation.cleanup_confirmed and not invocation.errors
    report = json.loads((tmp_path / "search.json").read_bytes())
    proposal = (tmp_path / "candidate.json").read_bytes()
    assert report["event"] == "escape_proposal" and report["emitted_at"] < search_deadline
    assert report["source_sha256"] == source_digest and source_path.read_bytes() == raw
    assert report["candidate_bytes"] == len(proposal)

    token = IsolatedVerifier(input_path, tmp_path, memory)(problem, proposal, MAX_OUTPUT_BYTES, deadline)
    assert (token.verdict, token.n, token.byte_sha256) == ("VALID", 3, report["candidate_sha256"])
