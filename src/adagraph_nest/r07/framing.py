"""Bounded binary envelopes for local worker proposals."""

from hashlib import sha256
import json
from pathlib import Path
import re
from struct import Struct
from typing import BinaryIO

from .problem import CONTRACT_VERSION, ContractError, MAX_OUTPUT_BYTES
from .supervisor import ProposalHeader

_PREFIX = Struct(">4sI")
_MAGIC = b"AGN1"
_MAX_HEADER_BYTES = 512
_SHA256 = re.compile("[0-9a-f]{64}")


def read_bounded_file(path: Path, limit: int) -> bytes:
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ContractError("file exceeds the configured byte limit")
    return raw


def write_proposal(stream: BinaryIO, action_id: int, problem_digest: str, raw: bytes) -> None:
    if type(action_id) is not int or action_id <= 0 or not _SHA256.fullmatch(problem_digest):
        raise ContractError("invalid proposal identity")
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_OUTPUT_BYTES:
        raise ContractError("proposal payload exceeds byte limit")
    header = json.dumps({
        "contract_version": CONTRACT_VERSION, "action_id": action_id,
        "problem_digest": problem_digest, "byte_length": len(raw), "byte_sha256": sha256(raw).hexdigest(),
    }, separators=(",", ":")).encode("ascii")
    if len(header) > _MAX_HEADER_BYTES:
        raise ContractError("proposal header exceeds byte limit")
    stream.write(_PREFIX.pack(_MAGIC, len(header)))
    stream.write(header)
    stream.write(raw)
    stream.flush()


def read_proposal_header(stream: BinaryIO, *, max_bytes: int = MAX_OUTPUT_BYTES) -> ProposalHeader:
    prefix = stream.read(_PREFIX.size)
    if len(prefix) != _PREFIX.size:
        raise ContractError("truncated proposal prefix")
    magic, length = _PREFIX.unpack(prefix)
    if magic != _MAGIC or not 0 < length <= _MAX_HEADER_BYTES:
        raise ContractError("invalid proposal prefix")
    header = stream.read(length)
    if len(header) != length:
        raise ContractError("truncated proposal header")
    try:
        record = json.loads(header.decode("ascii"), object_pairs_hook=_unique_pairs)
        if type(record) is not dict or set(record) != {
            "contract_version", "action_id", "problem_digest", "byte_length", "byte_sha256",
        }:
            raise ContractError("invalid proposal fields")
        decoded = ProposalHeader(**record)
    except (ValueError, TypeError, RecursionError) as exc:
        raise ContractError("malformed proposal header") from exc
    if (
        decoded.contract_version != CONTRACT_VERSION
        or type(decoded.action_id) is not int or decoded.action_id <= 0
        or type(decoded.byte_length) is not int or not 0 < decoded.byte_length <= max_bytes
        or type(decoded.problem_digest) is not str or not _SHA256.fullmatch(decoded.problem_digest)
        or type(decoded.byte_sha256) is not str or not _SHA256.fullmatch(decoded.byte_sha256)
    ):
        raise ContractError("invalid proposal identity or length")
    return decoded


def _unique_pairs(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ContractError("duplicate proposal field")
    return result


def read_proposal_body(stream: BinaryIO, length: int) -> bytes:
    if type(length) is not int or not 0 < length <= MAX_OUTPUT_BYTES:
        raise ContractError("invalid proposal body length")
    raw = stream.read(length)
    if len(raw) != length or stream.read(1):
        raise ContractError("truncated proposal or trailing bytes")
    return raw
