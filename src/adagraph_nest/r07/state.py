"""Immutable worker layouts and exact-parent delta application."""

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
import math
from typing import Literal

from .problem import CONTRACT_VERSION, ContractError, Pose, Problem

GeometryStatus = Literal["VALID_IN_REGION", "INVALID_IN_REGION", "UNKNOWN"]
RegionKind = Literal["sheet", "strip", "local"]


@dataclass(frozen=True, slots=True)
class GeometryPolicy:
    region: RegionKind
    bounds_mm: tuple[Fraction, Fraction, Fraction, Fraction]
    gap_mm: Fraction = Fraction(1)
    wall_mm: Fraction = Fraction()
    geometry_version: str = "r07-reference-v1"

    def __post_init__(self) -> None:
        if self.region not in ("sheet", "strip", "local") or len(self.bounds_mm) != 4:
            raise ContractError("invalid search region")
        if any(type(x) not in (int, Fraction) for x in (*self.bounds_mm, self.gap_mm, self.wall_mm)):
            raise ContractError("search policy must use exact rational units")
        object.__setattr__(self, "bounds_mm", tuple(self.bounds_mm))
        left, bottom, right, top = self.bounds_mm
        if left >= right or bottom >= top or self.gap_mm < 1 or self.wall_mm < 0:
            raise ContractError("invalid search geometry policy")
        if type(self.geometry_version) is not str or not self.geometry_version:
            raise ContractError("geometry policy must have a version")

    @property
    def digest(self) -> str:
        return _digest([
            CONTRACT_VERSION, self.region, [str(x) for x in self.bounds_mm],
            str(self.gap_mm), str(self.wall_mm), self.geometry_version,
        ])


def _digest(content: object) -> str:
    canonical = json.dumps(content, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return sha256(canonical.encode("ascii")).hexdigest()


@dataclass(frozen=True, slots=True)
class Snapshot:
    problem_digest: str
    policy: GeometryPolicy
    revision: int
    snapshot_digest: str
    poses: tuple[Pose, ...]
    counts: tuple[int, ...]
    geometry_status: GeometryStatus
    target_k: int
    deficits: tuple[int, ...]
    surplus: tuple[int, ...]
    action_id: str
    base_digest: str | None

    @property
    def contract_version(self) -> str:
        return CONTRACT_VERSION


@dataclass(frozen=True, slots=True)
class Delta:
    base_snapshot_digest: str
    base_revision: int
    releases: tuple[str, ...]
    admissions: tuple[Pose, ...]
    result_snapshot_digest: str
    action_id: str


def _pose_bits(number: float) -> str:
    if type(number) not in (int, float):
        raise ContractError("bad canonical pose coordinate")
    try:
        value = float(number)
    except OverflowError as exc:
        raise ContractError("canonical pose coordinate overflow") from exc
    if not math.isfinite(value) or value != number:
        raise ContractError("pose coordinate must be finite and exactly representable in binary64")
    return (0.0 if value == 0 else value).hex()


def snapshot(
    problem: Problem,
    policy: GeometryPolicy,
    poses: tuple[Pose, ...],
    *,
    target_k: int,
    action_id: str,
    revision: int = 0,
    base_digest: str | None = None,
    geometry_status: GeometryStatus = "UNKNOWN",
) -> Snapshot:
    if type(target_k) is not int or target_k < 0 or type(revision) is not int or revision < 0:
        raise ContractError("invalid snapshot target or revision")
    if type(action_id) is not str or not action_id:
        raise ContractError("missing snapshot action")
    if geometry_status not in ("VALID_IN_REGION", "INVALID_IN_REGION", "UNKNOWN"):
        raise ContractError("invalid snapshot geometry status")
    counts = [0] * len(problem.pieces)
    records = []
    seen = set()
    poses = tuple(poses)
    for pose in poses:
        if type(pose.uid) is not str or not pose.uid or pose.uid in seen:
            raise ContractError("invalid snapshot pose UID")
        seen.add(pose.uid)
        index = pose.type_index
        if type(index) is not int or not 0 <= index < len(counts):
            raise ContractError("invalid snapshot pose type")
        if type(pose.provenance) is not str:
            raise ContractError("invalid snapshot pose provenance")
        x, y, theta = (_pose_bits(pose.anchor_x_mm), _pose_bits(pose.anchor_y_mm), _pose_bits(pose.theta_rad))
        if not 0 <= pose.theta_rad < math.tau:
            raise ContractError("invalid snapshot pose angle")
        if problem.pieces[index].radius is not None and pose.theta_rad != 0:
            raise ContractError("disk has no rotation")
        counts[index] += 1
        records.append([pose.uid, index, x, y, theta, pose.provenance])
    difference = tuple(target_k * piece.quantity - count for piece, count in zip(problem.pieces, counts))
    identity = _digest([
        CONTRACT_VERSION, problem.problem_digest, policy.digest, revision, base_digest,
        target_k, action_id, geometry_status, records,
    ])
    return Snapshot(
        problem.problem_digest, policy, revision, identity, poses, tuple(counts), geometry_status,
        target_k, tuple(max(0, n) for n in difference), tuple(max(0, -n) for n in difference),
        action_id, base_digest,
    )


def apply_delta(problem: Problem, base: Snapshot, delta: Delta) -> Snapshot:
    if (
        base.problem_digest != problem.problem_digest
        or delta.base_snapshot_digest != base.snapshot_digest
        or type(delta.base_revision) is not int
        or delta.base_revision != base.revision
    ):
        raise ContractError("delta does not name the current parent")
    releases = set(delta.releases)
    existing = {pose.uid for pose in base.poses}
    if len(releases) != len(delta.releases) or not releases <= existing:
        raise ContractError("invalid delta release")
    retained = tuple(pose for pose in base.poses if pose.uid not in releases)
    result = snapshot(
        problem, base.policy, retained + delta.admissions, target_k=base.target_k,
        action_id=delta.action_id, revision=base.revision + 1, base_digest=base.snapshot_digest,
    )
    if result.snapshot_digest != delta.result_snapshot_digest:
        raise ContractError("delta result digest mismatch")
    return result
