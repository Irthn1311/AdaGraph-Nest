from dataclasses import FrozenInstanceError, asdict
from hashlib import sha256
import json

import pytest

from adagraph_nest.r07.engine_worker import ENGINES, _read_source
from adagraph_nest.r07.problem import CONTRACT_VERSION, Pose, parse, serialize
from adagraph_nest.r07.transfer import CAPABILITIES, CandidateArchive
from adagraph_nest.r07.verifier import verify_bytes


@pytest.fixture
def problem():
    return parse(b"""{"L":6000,"W":1500,"pieces":[
        {"id":"disk","quantity":2,"radius":1},
        {"id":"triangle","quantity":1,"vertices":[[0,0],[2,0],[0,2]]}
    ]}""")


def _proposal(problem, *, n=1, x=10, target_k=None, engine="D0"):
    poses = tuple(
        Pose(f"{type_index}-{index}", type_index, x + 5.0 * index, 5.0 + 10 * type_index, 0.0, engine)
        for type_index, piece in enumerate(problem.pieces)
        for index in range(n * piece.quantity)
    )
    data = {
        "contract_version": CONTRACT_VERSION,
        "problem_digest": problem.problem_digest,
        "engine": engine,
        "target_k": n if target_k is None else target_k,
        "poses": [asdict(pose) for pose in poses],
    }
    return serialize(problem, poses), json.dumps(data, allow_nan=False).encode("utf-8")


def _record(archive, proposal, *, n=1, action_id=1):
    raw, sidecar = proposal
    return archive.record(raw, sidecar, verified_digest=sha256(raw).hexdigest(), n=n, action_id=action_id)


def test_verified_pose_sidecar_round_trips_into_worker(problem, tmp_path):
    raw, sidecar = _proposal(problem, engine="D3", target_k=2)
    token = verify_bytes(problem, raw)
    assert token.verdict == "VALID"
    archive = CandidateArchive(problem, capacity=4)
    assert archive.record(raw, sidecar, verified_digest=token.byte_sha256, n=token.n, action_id=7)

    payload, receipt = archive.select("D4", 3, enabled=True)
    assert payload == sidecar
    assert receipt.mode == "source_requested"
    assert (receipt.engine, receipt.target_k) == ("D4", 3)
    assert receipt.problem_digest == problem.problem_digest
    assert receipt.contract_version == CONTRACT_VERSION
    assert (receipt.source_engine, receipt.source_action_id) == ("D3", 7)
    assert (receipt.source_n, receipt.source_target_k) == (1, 2)
    assert receipt.source_snapshot_digest == sha256(payload).hexdigest()
    assert receipt.source_verified_digest == token.byte_sha256

    path = tmp_path / "source.json"
    path.write_bytes(payload)
    poses, observed_digest = _read_source(problem, path)
    assert serialize(problem, poses) == raw
    assert observed_digest == receipt.source_snapshot_digest

    imported = receipt.as_imported()
    assert imported.mode == "imported"
    assert imported.source_snapshot_digest == receipt.source_snapshot_digest
    assert receipt.mode == "source_requested"
    with pytest.raises(FrozenInstanceError):
        receipt.mode = "imported"


def test_record_rejects_stale_mismatched_output_and_token(problem):
    archive = CandidateArchive(problem, capacity=1)
    raw, sidecar = _proposal(problem)
    other_raw, other_sidecar = _proposal(problem, x=55)
    assert _record(archive, (raw, sidecar))
    assert not _record(archive, (raw, other_sidecar), action_id=2)
    assert not _record(archive, (other_raw, sidecar), action_id=3)
    assert not _record(archive, (raw + b"\n", sidecar), action_id=4)
    assert not _record(archive, (raw, sidecar), n=2, action_id=5)
    assert not archive.record(
        raw, sidecar, verified_digest=sha256(other_raw).hexdigest(), n=1, action_id=6,
    )
    assert archive.select("D4", 2, enabled=True)[0] == sidecar


@pytest.mark.parametrize("field,value", [
    ("contract_version", "agn.r07.future"),
    ("problem_digest", "0" * 64),
    ("engine", "D7"),
    ("target_k", True),
    ("target_k", 0),
    ("target_k", 0.5),
    ("poses", {}),
    ("extra", None),
])
def test_record_requires_exact_sidecar_schema(problem, field, value):
    raw, sidecar = _proposal(problem)
    data = json.loads(sidecar)
    data[field] = value
    archive = CandidateArchive(problem)
    assert not _record(archive, (raw, json.dumps(data).encode()))
    assert len(archive) == 0


@pytest.mark.parametrize("field,value", [
    ("uid", 42),
    ("uid", "0-1"),
    ("uid", ""),
    ("provenance", []),
    ("type_index", True),
    ("type_index", 20),
    ("type_index", 1),  # In-range type, wrong quota.
    ("theta_rad", 1),
    ("theta_rad", False),
    ("anchor_x_mm", "10"),
    ("anchor_x_mm", 2**53 + 1),
    ("anchor_x_mm", float("inf")),
    ("anchor_x_mm", float("nan")),
    ("extra", None),
])
def test_record_rejects_bad_pose_and_quota(problem, field, value):
    raw, sidecar = _proposal(problem)
    data = json.loads(sidecar)
    data["poses"][0][field] = value
    assert not _record(CandidateArchive(problem), (raw, json.dumps(data).encode()))


def test_record_rejects_duplicate_keys_non_utf8_and_nonempty_requirement(problem):
    raw, sidecar = _proposal(problem)
    duplicated = b'{"engine":"D6",' + sidecar[1:]
    duplicate_pose_key = sidecar.replace(b'{"uid":', b'{"uid":"duplicate","uid":', 1)
    archive = CandidateArchive(problem)
    for malformed in (duplicated, duplicate_pose_key, b"\xff" + sidecar, b"\xef\xbb\xbf" + sidecar):
        assert not _record(archive, (raw, malformed))
    assert not _record(archive, _proposal(problem, n=0, target_k=1), n=0)


def test_cold_and_unsupported_receipts(problem):
    archive = CandidateArchive(problem)
    assert _record(archive, _proposal(problem))
    assert set(CAPABILITIES) == set(ENGINES)
    for engine in ENGINES:
        payload, receipt = archive.select(engine, 2, enabled=False)
        assert payload is None
        assert (receipt.mode, receipt.reason) == ("cold", "transfer_disabled")
        assert receipt.source_action_id is None
        with pytest.raises(ValueError):
            receipt.as_imported()

        payload, receipt = archive.select(engine, 2, enabled=True)
        if engine in ("D2", "D3"):
            assert payload is None
            assert receipt.mode == "unsupported"
            assert receipt.source_snapshot_digest is None
        else:
            assert payload is not None
            assert receipt.mode == "source_requested"

    _, receipt = archive.select("unknown", 2, enabled=True)
    assert receipt.mode == "unsupported"
    payload, receipt = CandidateArchive(problem).select("D4", 2, enabled=True)
    assert payload is None
    assert (receipt.mode, receipt.reason) == ("cold", "no_eligible_source")


def test_select_uses_lower_or_same_target_and_breaks_exact_ties_by_action(problem):
    archive = CandidateArchive(problem)
    one = _proposal(problem)
    two_early_action = _proposal(problem, n=2, engine="D6")
    two_late_action = _proposal(problem, n=2, x=25)
    two_at_three = _proposal(problem, n=2, x=40, target_k=3)
    three = _proposal(problem, n=3, x=55)
    assert _record(archive, one)
    assert _record(archive, two_late_action, n=2, action_id=4)
    assert _record(archive, two_early_action, n=2, action_id=3)
    assert _record(archive, two_at_three, n=2, action_id=2)
    assert _record(archive, three, n=3, action_id=5)
    assert archive.select("D0", 1, enabled=True)[0] == one[1]
    assert archive.select("D5", 2, enabled=True)[0] == two_early_action[1]
    assert archive.select("D6", 3, enabled=True)[0] == three[1]

    archive = CandidateArchive(problem)
    assert _record(archive, two_early_action, n=2, action_id=3)
    assert _record(archive, two_at_three, n=2, action_id=2)
    assert archive.select("D6", 1, enabled=True)[0] is None
    assert archive.select("D6", 3, enabled=True)[0] == two_at_three[1]


def test_capacity_evicts_fifo_and_preserves_requested_bytes(problem):
    archive = CandidateArchive(problem, capacity=2)
    first, second, third = (_proposal(problem, x=x) for x in (10, 25, 40))
    assert _record(archive, first)
    pinned, receipt = archive.select("D4", 1, enabled=True)
    assert not _record(archive, first)
    assert _record(archive, second, action_id=2)
    assert _record(archive, third, action_id=3)
    assert len(archive) == 2
    assert archive.select("D4", 1, enabled=True)[0] == second[1]
    assert pinned == first[1]
    assert receipt.source_action_id == 1
    assert not _record(CandidateArchive(problem, capacity=0), first)


def test_total_byte_bound_and_per_sidecar_limit(problem):
    first, second = (_proposal(problem, x=x) for x in (10, 25))
    byte_limit = len(first[1])
    archive = CandidateArchive(problem, capacity=4, max_bytes=byte_limit)
    assert _record(archive, first)
    assert not _record(archive, (second[0], second[1] + b" "), action_id=2)
    assert archive.select("D4", 1, enabled=True)[0] == first[1]
    assert _record(archive, second, action_id=2)
    assert len(archive) == 1
    assert archive.select("D4", 1, enabled=True)[0] == second[1]


def test_wire_digest_and_canonical_state_digest(problem):
    raw, sidecar = _proposal(problem)
    reordered = json.dumps(json.loads(sidecar), sort_keys=True, separators=(",", ":")).encode()
    first = CandidateArchive(problem)
    second = CandidateArchive(problem)
    assert _record(first, (raw, sidecar))
    assert _record(second, (raw, reordered))
    _, a = first.select("D1", 1, enabled=True)
    _, b = second.select("D1", 1, enabled=True)
    assert a.source_snapshot_digest != b.source_snapshot_digest
    assert a.source_state_digest == b.source_state_digest
