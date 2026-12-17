from dataclasses import FrozenInstanceError, asdict, replace
from hashlib import sha256
import json
from time import monotonic

import pytest

from adagraph_nest.r07.engine_worker import ENGINES, _engine, _read_source
from adagraph_nest.r07.problem import CONTRACT_VERSION, Pose, parse, serialize
from adagraph_nest.r07.transfer import CAPABILITIES, CandidateArchive, replay_source_selection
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


def _verified_source(archive, problem, poses, *, engine, target_k, action_id):
    raw = serialize(problem, poses)
    token = verify_bytes(problem, raw)
    assert token.verdict == "VALID", token.diagnostic
    sidecar = json.dumps({
        "contract_version": CONTRACT_VERSION, "problem_digest": problem.problem_digest,
        "engine": engine, "target_k": target_k, "poses": [asdict(pose) for pose in poses],
    }).encode()
    assert archive.record(raw, sidecar, verified_digest=token.byte_sha256, n=token.n, action_id=action_id)
    return sidecar


def test_pose_space_can_select_lower_n_and_replay_exact_same_menu():
    problem = parse(b'{"L":6000,"W":1500,"pieces":[{"id":"disk","quantity":2,"radius":10}]}')
    archive = CandidateArchive(problem, capacity=2)
    compact = tuple(Pose(str(i), 0, x, 11.0, 0.0, "D6") for i, x in enumerate((11.0, 35.0)))
    spread = tuple(Pose(str(i), 0, 1200.0 * i, 300.0 * i, 0.0, "D4") for i in range(1, 5))
    a = _verified_source(archive, problem, compact, engine="D6", target_k=1, action_id=1)
    b = _verified_source(archive, problem, spread, engine="D4", target_k=2, action_id=2)

    assert archive.select("D4", 3, enabled=True)[0] == b
    raw, receipt, selection = archive.select_with_replay("D4", 3, enabled=True, ranking="pose_space")
    assert archive.select("D4", 3, enabled=True, ranking="pose_space") == (raw, receipt)
    assert raw == a and receipt.source_action_id == selection.selected_action_id == 1
    assert receipt.source_snapshot_digest == sha256(a).hexdigest()
    assert receipt.mode == "source_requested"
    compact_feature, spread_feature = selection.candidates
    assert (compact_feature.free_x_bp, compact_feature.free_y_bp) == (9923, 9853)
    assert (spread_feature.free_x_bp, spread_feature.free_y_bp) == (1982, 1927)

    # Completing the requested quota takes precedence, and the same-engine
    # mask applies before ranking.
    assert archive.select("D4", 2, enabled=True, ranking="pose_space")[0] == b
    assert archive.select("D4", 3, enabled=True, same_engine=True, ranking="pose_space")[0] == b
    _verified_source(archive, problem, compact, engine="D6", target_k=1, action_id=3)
    assert archive.select("D4", 3, enabled=True, ranking="pose_space")[1].source_action_id == 3
    logged = json.loads(json.dumps(asdict(selection)))
    assert replay_source_selection(logged) == 1
    assert replay_source_selection(logged, ranking="incumbent") == 2


def test_replay_excludes_out_of_scope_sources_and_keeps_cold_receipts(problem):
    archive = CandidateArchive(problem)
    assert _record(archive, _proposal(problem, engine="D6", target_k=2))
    assert _record(archive, _proposal(problem, engine="D4", target_k=3), action_id=2)
    for engine, target, enabled, same_engine, mode, reason in (
        ("D0", 3, False, False, "cold", "transfer_disabled"),
        ("D2", 3, True, False, "unsupported", "canonical_source_unsupported"),
        ("D3", 3, True, False, "unsupported", "canonical_source_unsupported"),
        ("D0", 1, True, False, "cold", "no_eligible_source"),
        ("D4", 2, True, True, "cold", "no_eligible_source"),
    ):
        raw, receipt, menu = archive.select_with_replay(
            engine, target, enabled=enabled, same_engine=same_engine, ranking="pose_space",
        )
        assert raw is None and (receipt.mode, receipt.reason) == (mode, reason)
        assert menu.candidates == () and replay_source_selection(menu) is None


def test_retention_requires_import_lineage_and_affects_only_later_matching_decisions(problem):
    archive = CandidateArchive(problem)
    for action_id in (1, 2):
        assert _record(archive, _proposal(problem), action_id=action_id)
    _, receipt, before = archive.select_with_replay("D5", 2, enabled=True)
    assert before.selected_action_id == 1
    imported = receipt.as_imported()
    feedback = {"action_id": 3, "passed_pose_count": 3, "retained_positions_in_proposal": 0}
    assert not archive.observe_retention(receipt, **feedback)
    assert not archive.observe_retention(replace(imported, source_verified_digest="0" * 64), **feedback)
    assert not archive.observe_retention(replace(imported, source_action_id=3), **feedback)
    assert not archive.observe_retention(imported, **{**feedback, "action_id": 1})
    assert not archive.observe_retention(imported, **{**feedback, "passed_pose_count": 2})
    assert not archive.observe_retention(imported, **{**feedback, "retained_positions_in_proposal": 4})
    assert archive.observe_retention(imported, **feedback)
    assert not archive.observe_retention(imported, **feedback)
    assert replay_source_selection(before, ranking="pose_space") == 1
    _, after_receipt, after = archive.select_with_replay("D5", 2, enabled=True, ranking="pose_space")
    assert after_receipt.source_action_id == 2 and after_receipt.mode == "source_requested"
    assert after.candidates[0].retention.action_id == 3
    assert replay_source_selection(json.loads(json.dumps(asdict(after)))) == 2
    assert replay_source_selection(after, ranking="incumbent") == 1
    for engine, target in (("D4", 2), ("D5", 3)):
        _, other, replay = archive.select_with_replay(engine, target, enabled=True, ranking="pose_space")
        assert other.source_action_id == 1 and replay.candidates[0].retention is None


def test_verified_d6_source_can_seed_both_repair_engines(tmp_path):
    problem = parse(b'{"L":6000,"W":1500,"pieces":[{"id":"disk","quantity":1,"radius":10}]}')
    archive = CandidateArchive(problem)
    initial = _engine("D6")(problem, target_k=1, deadline=monotonic() + 5, seed=17)
    sidecar = _verified_source(archive, problem, initial, engine="D6", target_k=1, action_id=1)
    path = tmp_path / "source.json"
    for engine in ("D4", "D5"):
        raw, receipt = archive.select(engine, 2, enabled=True, ranking="pose_space")
        assert raw == sidecar
        path.write_bytes(raw)
        poses, digest = _read_source(problem, path)
        assert digest == receipt.source_snapshot_digest
        repaired = _engine(engine)(problem, target_k=2, deadline=monotonic() + 5, seed=17, source=poses)
        result = verify_bytes(problem, serialize(problem, repaired))
        assert (result.verdict, result.n) == ("VALID", 2)
        assert all(pose in repaired for pose in initial)
