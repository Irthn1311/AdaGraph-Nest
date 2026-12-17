from hashlib import sha256
from io import BytesIO
import json
from struct import pack

import pytest

from adagraph_nest.r07.framing import read_proposal_body, read_proposal_header, write_proposal
from adagraph_nest.r07.problem import CONTRACT_VERSION, ContractError


def test_frame_roundtrip_keeps_exact_candidate_bytes():
    raw = b'{"placements":[]}\n'
    stream = BytesIO()
    write_proposal(stream, 3, "a" * 64, raw)
    stream.seek(0)
    header = read_proposal_header(stream)
    assert header.action_id == 3
    assert header.byte_sha256 == sha256(raw).hexdigest()
    assert read_proposal_body(stream, header.byte_length) == raw


def test_excessive_worker_payload_is_rejected_before_body_read():
    header = json.dumps({
        "contract_version": CONTRACT_VERSION, "action_id": 2, "problem_digest": "a" * 64,
        "byte_length": 100_000_000, "byte_sha256": "b" * 64,
    }).encode("utf-8")
    stream = BytesIO(pack(">4sI", b"AGN1", len(header)) + header + b"trailer")
    with pytest.raises(ContractError, match="length"):
        read_proposal_header(stream)
    assert stream.read() == b"trailer"


@pytest.mark.parametrize("frame", [b"AGN1", pack(">4sI", b"AGN1", 900), pack(">4sI", b"AGN1", 4) + b"{}"])
def test_truncated_or_oversized_header(frame):
    with pytest.raises(ContractError):
        read_proposal_header(BytesIO(frame))


@pytest.mark.parametrize("body", [b"ab", b"abc-extra"])
def test_truncated_or_extra_body(body):
    with pytest.raises(ContractError):
        read_proposal_body(BytesIO(body), 3)
