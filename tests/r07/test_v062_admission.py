from collections import deque
from hashlib import sha256
import json
from time import monotonic

import pytest

from adagraph_nest.r07 import v06_packing
from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.v062_packing import _Exposure, _InstanceEncoding, _Work, _apply_domains, _encode, _shape_reserve
from adagraph_nest.r07.verifier import verify_bytes

from test_v06_packing import _certificate, _fake_runner, solver


def test_worker_proposal_is_never_reported_as_verified(solver, monkeypatch):
    calls = _fake_runner(monkeypatch, solver, native_bytes=_certificate(target=2, overlaps=True))
    result = solver.run_proposal(target_k=2, seed=0, deadline=monotonic() + 7)
    receipt = json.loads(result.receipt_path.read_bytes())
    assert result.outcome == "projected" and result.cleanup_confirmed and len(calls) == 1
    assert receipt["n"] == 0 and receipt["verified_at"] is None
    assert receipt["output_sha256"] == sha256(result.raw).hexdigest()
    assert verify_bytes(solver.problem, result.raw).verdict == "INVALID"


def test_unconfirmed_cleanup_discards_projected_candidate(solver, monkeypatch):
    _fake_runner(monkeypatch, solver, native_bytes=_certificate(), cleanup=False)
    result = solver.run_proposal(target_k=1, seed=0, deadline=monotonic() + 7)
    assert not result.cleanup_confirmed and result.raw is None and result.outcome == "backend_failure"


def test_reserve_tracks_censoring_and_respects_native_window():
    small = _Work(20, 80, 20, 1000)
    large = _Work(180, 2000, 170, 50000)
    measured = deque([_Exposure(small, 1.1, False)])
    censored = deque([_Exposure(small, 1.1, True)])
    assert _shape_reserve(0.65, 8, small, censored) > _shape_reserve(0.65, 8, small, measured)
    assert _shape_reserve(0.65, 8, large, measured) > _shape_reserve(0.65, 8, small, measured)
    assert 0.65 <= _shape_reserve(0.65, 1.8, large, censored) <= 0.8


@pytest.mark.parametrize("domains", [None, (None, (0.0, 45.5, 90.0)), (None, None)])
def test_cached_geometry_preserves_exact_native_instance_across_targets(domains):
    problem = parse(b'{"L":6000,"W":1500,"pieces":['
                    b'{"id":"C","quantity":2,"radius":50},'
                    b'{"id":"P","quantity":3,"vertices":[[2.25,0],[3.5,0],[3.5,2],[2.25,2]]}]}')
    cache = _InstanceEncoding(problem, domains)
    for target in (1, 2, 17, 400):
        expected = v06_packing._instance(problem, target, "orthogonal" if domains is None else "auto")
        if domains is not None:
            data = json.loads(expected)
            _apply_domains(data, domains)
            expected = _encode(data)
        assert cache.encode(target) == expected
