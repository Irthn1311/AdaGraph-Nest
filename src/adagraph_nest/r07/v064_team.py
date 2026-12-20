"""Expose bounded team-native proposals for controller-owned exact admission."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
from tempfile import mkdtemp
from time import monotonic

from .framing import _unique_pairs, read_bounded_file
from .isolated_verify import _read_token
from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, Pose, Problem, parse, serialize
from .runner import InvocationResult, run_invocation
from .sota_native import MEMORY_BYTES, _stage_problem
from .v05_external import _json
from .v063_state import read_verified_wire
from .verifier import MODEL_ID, VERIFIER_VERSION, VerifyResult

ENGINE = "team-v064"
GLS_MODES = ("legacy", "metr", "sparrow")
SWAP_MODES = ("random", "smart")
MOVE_MODES = ("legacy", "fits")
_MIN_LEASE = 0.30
_RESTART_OFFSET = 0xD1B54A32D192ED03
_SEED_MODULUS = 1 << 64
_POSE_LIMIT = 40_000  # Native v4 cap on poses in a proposal or imported seed.
_TRACE_LIMIT = 4 << 20


@dataclass(frozen=True, slots=True)
class _Lease:
    search_cutoff: float
    search_cleanup_deadline: float
    conversion_cutoff: float


def _local_lease(started: float, cutoff: float) -> _Lease:
    wall = max(_MIN_LEASE, cutoff - started)
    cleanup_deadline = cutoff - min(0.25, 0.15 * wall)
    return _Lease(cleanup_deadline - min(0.35, 0.18 * wall), cleanup_deadline, cutoff)


@dataclass(frozen=True, slots=True)
class TeamProposal:
    raw: bytes
    declared_n: int
    sequence: int
    stage: str
    source: str
    path: Path
    byte_sha256: str
    available_at: float
    quota_reached_in_native_seconds: float | None
    job: InvocationResult

    @property
    def n(self) -> int:
        return self.declared_n

    def as_dict(self) -> dict:
        return {
            "sequence": self.sequence, "stage": self.stage, "source": self.source,
            "declared_n": self.declared_n, "path": str(self.path), "byte_sha256": self.byte_sha256,
            "available_at": self.available_at, "job_status": self.job.status, "job_at": self.job.finished_at,
            "cleanup_confirmed": self.job.cleanup_confirmed,
            "quota_reached_in_native_seconds": self.quota_reached_in_native_seconds,
        }


@dataclass(frozen=True, slots=True)
class TeamSlice:
    stage: str
    seed: int
    search_cutoff: float
    search_cleanup_deadline: float
    conversion_cutoff: float
    outcome: str
    cleanup_confirmed: bool
    receipt_path: Path
    job: InvocationResult | None
    effective_threads: int | None
    seed_loaded_n: int | None
    native_budget_seconds: float
    native_search_seconds: float | None


@dataclass(frozen=True, slots=True)
class TeamActionResult:
    proposals: tuple[TeamProposal, ...]
    slices: tuple[TeamSlice, ...]
    outcome: str
    cleanup_confirmed: bool
    started_at: float
    finished_at: float
    deadline: float
    stopped_by_callback: bool
    receipt_path: Path

    @property
    def deadline_met(self) -> bool:
        return self.cleanup_confirmed and self.finished_at <= self.deadline

    def as_dict(self) -> dict:
        return {
            "engine": ENGINE, "outcome": self.outcome, "cleanup_confirmed": self.cleanup_confirmed,
            "started_at": self.started_at, "finished_at": self.finished_at, "deadline": self.deadline,
            "elapsed_seconds": self.finished_at - self.started_at, "deadline_met": self.deadline_met,
            "stopped_by_callback": self.stopped_by_callback, "receipt_path": str(self.receipt_path),
            "proposals": [proposal.as_dict() for proposal in self.proposals],
            "slices": [str(stage.receipt_path) for stage in self.slices],
        }


def _polygon_pose(vertices_local, vertices_world) -> tuple[float, float, float]:
    """Khoa's proper Procrustes export in the native first-vertex frame (3e65b08)."""
    ox, oy = vertices_local[0]
    local = [(float(x - ox), float(y - oy)) for x, y in vertices_local]
    world = [(float(x), float(y)) for x, y in vertices_world]
    count = len(local)
    lx, ly = (sum(axis) / count for axis in zip(*local))
    wx, wy = (sum(axis) / count for axis in zip(*world))
    dot = cross = 0.0
    for (x, y), (submitted_x, submitted_y) in zip(local, world):
        dx, dy = x - lx, y - ly
        sx, sy = submitted_x - wx, submitted_y - wy
        dot += dx * sx + dy * sy
        cross += dx * sy - dy * sx
    if not (math.isfinite(dot) and math.isfinite(cross)) or math.hypot(dot, cross) <= 0.0:
        raise ContractError("degenerate or reflected polygon pose")
    theta = math.atan2(cross, dot) % math.tau
    if theta == math.tau:
        theta = 0.0
    cosine, sine = math.cos(theta), math.sin(theta)
    ax = wx - (cosine * lx - sine * ly)
    ay = wy - (sine * lx + cosine * ly)
    residual = max(math.hypot(ax + cosine * x - sine * y - submitted_x,
                              ay + sine * x + cosine * y - submitted_y)
                   for (x, y), (submitted_x, submitted_y) in zip(local, world))
    if not (math.isfinite(residual) and residual <= 1e-6):
        raise ContractError("polygon seed residual exceeds 1e-6 mm")
    return ax, ay, theta


def extract_seed_layout(problem: Problem, raw: bytes) -> tuple[int, bytes]:
    """Export caller-admitted R0.7 bytes to Khoa's movable pose layout protocol."""
    wire = read_verified_wire(problem, raw)
    if not 0 < len(wire.placements) <= _POSE_LIMIT:
        raise ContractError("seed must be nonempty and within the native pose limit")
    poses = []
    for row in wire.placements:
        if row.center is not None:
            x, y = map(float, row.center)
            theta = 0.0
        else:
            x, y, theta = _polygon_pose(problem.pieces[row.type_index].vertices, row.vertices)
        poses.append({"type_index": row.type_index, "x": x, "y": y, "theta": theta})
    data = json.dumps({"n": wire.n, "poses": poses}, allow_nan=False, separators=(",", ":")).encode("ascii")
    if len(data) > MAX_OUTPUT_BYTES:
        raise ContractError("seed pose layout exceeds the native byte limit")
    return wire.n, data


def _proposal_bytes(problem: Problem, path: Path, *, seed_n: int, max_k: int | None) -> tuple[int, bytes] | None:
    data = json.loads(read_bounded_file(path, MAX_OUTPUT_BYTES), object_pairs_hook=_unique_pairs)
    if not isinstance(data, dict) or set(data) != {"n", "poses"}:
        raise ContractError("invalid native proposal fields")
    n, rows = data["n"], data["poses"]
    kit_size = sum(piece.quantity for piece in problem.pieces)
    if (type(n) is not int or not 0 <= n <= _POSE_LIMIT // kit_size or
            type(rows) is not list or len(rows) != n * kit_size or (max_k is not None and n > max_k)):
        raise ContractError("native proposal quota mismatch")
    if n <= seed_n:
        return None
    # Six bytes per vertex is a lower bound on its wire length, aside from the
    # last comma. The enclosing record more than accounts for that separator.
    min_kit_bytes = sum(6 * len(piece.vertices or ()) * piece.quantity for piece in problem.pieces)
    if n * min_kit_bytes > MAX_OUTPUT_BYTES:
        raise ContractError("native geometry cannot fit within the wire byte limit")
    poses = []
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {"type_index", "x", "y", "theta"} or
                any(type(row[key]) not in (int, float) for key in ("x", "y", "theta"))):
            raise ContractError("invalid native pose")
        poses.append(Pose(str(len(poses)), row["type_index"], row["x"], row["y"], row["theta"], ENGINE))
    raw = serialize(problem, poses)
    if len(raw) > MAX_OUTPUT_BYTES:
        raise ContractError("serialized proposal exceeds the wire byte limit")
    return n, raw


def _native_evidence(path: Path) -> tuple[dict, dict[int, float]]:
    """Read the native process's own measurements, separate from Job accounting."""
    evidence, gains = {}, {}
    try:
        raw = read_bounded_file(path, _TRACE_LIMIT)
    except (OSError, ContractError):
        return evidence, gains
    for line in raw.splitlines():
        try:
            event = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if not isinstance(event, dict):
            continue
        kind, n = event.get("event"), event.get("n")
        if kind == "team_workers" and type(event.get("effective_threads")) is int:
            evidence["effective_threads"] = event["effective_threads"]
        elif kind == "team_seed_loaded" and type(n) is int:
            evidence["seed_loaded_n"] = n
        elif kind == "team_search":
            seconds = event.get("search_seconds")
            if type(seconds) in (int, float) and 0 <= seconds <= 86_400:
                evidence["native_search_seconds"] = seconds
        elif kind is None and type(n) is int:
            seconds = event.get("seconds")
            if type(seconds) in (int, float) and 0 <= seconds <= 86_400:
                gains.setdefault(n, seconds)
    return evidence, gains


class TeamSolver:
    """One problem and pinned backend. Actions use separate native Job sandboxes."""

    def __init__(self, input_path, *, backend_path, work_dir, threads: int = 1,
                 memory_bytes: int = MEMORY_BYTES, job_affinity_mask: int | None = None,
                 gls_mode: str = "sparrow", swap_mode: str = "random", move_mode: str = "legacy",
                 backend_sha256: str | None = None):
        if type(threads) is not int or not 1 <= threads <= 64 or type(memory_bytes) is not int or memory_bytes <= 0:
            raise ValueError("invalid native threads or memory cap")
        if gls_mode not in GLS_MODES or swap_mode not in SWAP_MODES or move_mode not in MOVE_MODES:
            raise ValueError("invalid V064 native search mode")
        self.backend = Path(backend_path).resolve(strict=True)
        if not self.backend.is_file():
            raise ValueError("expected a prebuilt V064 native executable")
        with self.backend.open("rb") as stream:
            digest = sha256()
            for chunk in iter(lambda: stream.read(1 << 20), b""):
                digest.update(chunk)
        self.backend_sha256 = digest.hexdigest()
        if backend_sha256 is not None and backend_sha256.lower() != self.backend_sha256:
            raise ValueError("V064 native executable SHA-256 mismatch")
        self.problem = parse(read_bounded_file(Path(input_path), MAX_INPUT_BYTES))
        self._native_input = _stage_problem(self.problem)
        self.work_dir = Path(work_dir).resolve()
        self.threads, self.memory_bytes, self.job_affinity_mask = threads, memory_bytes, job_affinity_mask
        self.gls_mode, self.swap_mode, self.move_mode = gls_mode, swap_mode, move_mode

    def run_action(self, *, seed: int, target_k: int | None = None, deadline: float | None = None,
                   search_cutoff: float | None = None, search_cleanup_deadline: float | None = None,
                   conversion_cutoff: float | None = None, seed_raw: bytes | None = None,
                   seed_token: VerifyResult | None = None, seed_sha256: str | None = None,
                   mode: str = "staged", early_seconds: float | None = None,
                   on_proposal: Callable[[TeamProposal], bool | None] | None = None) -> TeamActionResult:
        """Offer raw wire bytes after cleanup, under one absolute monotonic deadline.

        `seed_raw` must come from the caller's admitted incumbent. Each slice
        starts independently from those same bytes. A callback can return False
        to stop further offers and native dispatches.
        """
        started = monotonic()
        if type(seed) is not int or mode not in ("single", "staged"):
            raise ValueError("invalid action seed or mode")
        deadlines = (search_cutoff, search_cleanup_deadline, conversion_cutoff)
        if deadline is None:
            if (any(value is None or not math.isfinite(value) for value in deadlines) or
                    not search_cutoff < search_cleanup_deadline <= conversion_cutoff):
                raise ValueError("expected ordered search, cleanup and conversion cutoffs")
            lease = _Lease(*deadlines)
        else:
            if not math.isfinite(deadline) or any(value is not None for value in deadlines):
                raise ValueError("supply either a finite deadline or the three lease cutoffs")
            lease = _local_lease(started, deadline)
        if target_k is not None and (type(target_k) is not int or not 1 <= target_k <= _POSE_LIMIT):
            raise ValueError("target_k must be in [1, 40000]")
        if early_seconds is not None and (mode != "staged" or not math.isfinite(early_seconds) or early_seconds <= 0):
            raise ValueError("early_seconds requires staged mode and a positive finite lease")
        if seed_raw is not None and (type(seed_raw) is not bytes or not 0 < len(seed_raw) <= MAX_OUTPUT_BYTES):
            raise ContractError("invalid source wire bytes")
        source_hash = sha256(seed_raw).hexdigest() if seed_raw is not None else None
        if seed_sha256 is not None and seed_sha256.lower() != source_hash:
            raise ContractError("source wire SHA-256 mismatch")
        if seed_token is not None and (
            source_hash is None or seed_token.verdict != "VALID" or seed_token.problem_digest != self.problem.problem_digest
            or seed_token.byte_sha256 != source_hash or type(seed_token.n) is not int or seed_token.n <= 0
            or seed_token.model_id != MODEL_ID or seed_token.verifier_version != VERIFIER_VERSION
        ):
            raise ContractError("source token does not bind this verified incumbent")
        self.work_dir.mkdir(parents=True, exist_ok=True)
        work = Path(mkdtemp(prefix=f"{ENGINE}-", dir=self.work_dir))
        seed_n = 0
        state = None
        slices, proposals = [], []
        stopped = False
        if lease.search_cutoff - monotonic() >= _MIN_LEASE:
            (work / "native.json").write_bytes(self._native_input)
            if seed_raw is not None:
                seed_n, state = extract_seed_layout(self.problem, seed_raw)
                if seed_token is not None and seed_token.n != seed_n:
                    raise ContractError("source token quota mismatch")
                (work / "seed.json").write_bytes(state)

        ready_at = monotonic()
        available = lease.search_cutoff - ready_at
        if mode == "staged" and available >= 4 * _MIN_LEASE:
            early = early_seconds if early_seconds is not None else min(5.0, max(0.60, 0.20 * available))
            early = max(_MIN_LEASE * 1.5, min(early, available - 2 * _MIN_LEASE))
            schedule = (("early", seed, _local_lease(ready_at, ready_at + early)),
                        ("terminal", seed + _RESTART_OFFSET, lease))
        else:
            schedule = (("single", seed, lease),)
        seen = set()
        for name, native_seed, window in schedule:
            if window.search_cutoff - monotonic() < _MIN_LEASE or (seed_raw is not None and seed_n == 0):
                continue
            stage, captured = self._run_slice(work / f"{len(slices) + 1:02d}-{name}", name,
                                              native_seed % _SEED_MODULUS, window,
                                              seed_n=seed_n, max_k=target_k, seen=seen)
            slices.append(stage)
            for proposal in captured:
                if monotonic() >= lease.conversion_cutoff:
                    break
                proposals.append(proposal)
                if on_proposal is not None and on_proposal(proposal) is False:
                    stopped = True
                    break
            if stopped or not stage.cleanup_confirmed:
                break

        cleanup = all(stage.cleanup_confirmed for stage in slices)
        outcome = slices[-1].outcome if slices else "budget_exhausted"
        if cleanup and proposals:
            outcome = "proposals"
        receipt = work / "action.json"
        result = TeamActionResult(tuple(proposals), tuple(slices), outcome, cleanup, started, monotonic(),
                                  lease.conversion_cutoff, stopped, receipt)
        _json(receipt, {**result.as_dict(), **asdict(lease), "mode": mode, "input_sha256": self.problem.source_sha256,
                        "problem_digest": self.problem.problem_digest, "backend": str(self.backend),
                        "backend_sha256": self.backend_sha256, "target_k": target_k, "seed": seed,
                        "early_seconds": early_seconds, "source_sha256": source_hash, "source_n": seed_n,
                        "source_token_bound": seed_token is not None,
                        "seed_layout_sha256": sha256(state).hexdigest() if state is not None else None})
        return result

    def _run_slice(self, work, stage, seed, lease, *, seed_n, max_k, seen):
        work.mkdir()
        receipt = work / "slice.json"
        stdout, stderr = work / "native.stdout", work / "native.stderr"
        search_remaining = lease.search_cutoff - monotonic()
        cleanup_reserve = lease.search_cleanup_deadline - lease.search_cutoff
        native_seconds = min(86_400.0, max(0.0, search_remaining - min(0.15, search_remaining * 0.25)))
        argv = [str(self.backend), "../native.json", "--seconds", f"{native_seconds:.9f}", "--seed", str(seed),
                "--threads", str(self.threads), "--checkpoint", "previous.json", "--first-proposal", "first.json",
                "--admission-headroom", "off", "--gls-mode", self.gls_mode, "--swap-mode", self.swap_mode,
                "--move-mode", self.move_mode]
        if seed_n:
            argv.extend(("--seed-layout", "../seed.json"))
        if max_k is not None:
            argv.extend(("--max-k", str(max_k)))

        job = None
        cleanup = True
        captured, rejected = [], []
        evidence = {}
        wall = lease.search_cleanup_deadline - monotonic()
        if native_seconds <= 0.02 or wall <= cleanup_reserve:
            outcome = "budget_exhausted"
        else:
            try:
                job = run_invocation(argv, cwd=work, stdout_path=stdout, stderr_path=stderr, wall_seconds=wall,
                                     cleanup_reserve_seconds=cleanup_reserve, job_memory_limit_bytes=self.memory_bytes,
                                     job_affinity_mask=self.job_affinity_mask)
            except OSError as exc:
                cleanup = False
                outcome = "native_cleanup_unconfirmed"
                rejected.append({"source": "job", "reason": str(exc)})
            else:
                cleanup = job.cleanup_confirmed
                if not cleanup:
                    outcome = "native_cleanup_unconfirmed"
                else:
                    evidence, gains = _native_evidence(stderr)
                    outcome = "native_job_failed"
                    if job.deadline_met and not job.errors and job.finished_at <= lease.search_cleanup_deadline:
                        if seed_n and evidence.get("seed_loaded_n") != seed_n:
                            outcome = "native_seed_unconfirmed"
                        else:
                            outcome = self._capture(work, stage, job, lease.conversion_cutoff, seed_n, max_k, gains, seen,
                                                    captured, rejected)
        _json(receipt, {"stage": stage, "seed": seed, **asdict(lease), "outcome": outcome,
                        "cleanup_confirmed": cleanup, "requested_threads": self.threads,
                        "native_budget_seconds": native_seconds, **evidence,
                        "job": None if job is None else {**asdict(job), "deadline_met": job.deadline_met,
                                                         "elapsed_seconds": job.elapsed_seconds},
                        "captured": [p.as_dict() for p in captured], "rejected": rejected})
        return TeamSlice(stage, seed, lease.search_cutoff, lease.search_cleanup_deadline, lease.conversion_cutoff,
                         outcome, cleanup, receipt, job, evidence.get("effective_threads"),
                         evidence.get("seed_loaded_n"), native_seconds, evidence.get("native_search_seconds")), captured

    def _capture(self, work, stage, job, deadline, seed_n, max_k, gains, seen, captured, rejected):
        exited = job.status == "exited" and job.returncode == 0
        sources = (("final", "native.stdout"), ("previous", "previous.json")) if exited else ()
        for source, name in (*sources, ("first", "first.json")):
            if monotonic() >= deadline:
                break
            try:
                candidate = _proposal_bytes(self.problem, work / name, seed_n=seed_n, max_k=max_k)
                if candidate is None:
                    continue
                n, raw = candidate
                digest = sha256(raw).hexdigest()
                if digest in seen or monotonic() >= deadline:
                    continue
                sequence = len(seen) + 1
                path = work.parent / f"proposal-{sequence:02d}.json"
                path.write_bytes(raw)
            except FileNotFoundError:
                continue
            except (OSError, ValueError, OverflowError, RecursionError) as exc:
                rejected.append({"source": source, "reason": str(exc)})
                continue
            at = monotonic()
            if at < deadline:
                seen.add(digest)
                captured.append(TeamProposal(raw, n, sequence, stage, source, path, digest, at, gains.get(n), job))
        if captured:
            return "proposals"
        return "no_proposal" if exited else "native_job_failed"


def main(argv=None) -> int:
    started = monotonic()
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("--engine", choices=(ENGINE,), default=ENGINE)
    cli.add_argument("--backend-path", type=Path, required=True)
    cli.add_argument("--backend-sha256")
    cli.add_argument("--work-dir", type=Path, required=True)
    cli.add_argument("--seconds", type=float, required=True)
    cli.add_argument("--seed", type=int, required=True)
    cli.add_argument("--mode", choices=("single", "staged"), default="staged")
    cli.add_argument("--early-seconds", type=float)
    cli.add_argument("--target-k", "--max-k", type=int)
    cli.add_argument("--seed-output", type=Path, help="R0.7 JSON bytes previously admitted by the controller")
    cli.add_argument("--seed-output-sha256")
    cli.add_argument("--seed-token", type=Path, help="optional preserved R0.7 verifier token JSON for --seed-output")
    cli.add_argument("--threads", type=int, default=1)
    cli.add_argument("--memory-limit-bytes", type=int, default=MEMORY_BYTES)
    cli.add_argument("--job-affinity-mask", type=lambda value: int(value, 0))
    cli.add_argument("--gls-mode", choices=GLS_MODES, default="sparrow")
    cli.add_argument("--swap-mode", choices=SWAP_MODES, default="random")
    cli.add_argument("--move-mode", choices=MOVE_MODES, default="legacy")
    args = cli.parse_args(argv)
    if not math.isfinite(args.seconds) or args.seconds <= 0:
        cli.error("expected positive finite seconds")

    def emit(proposal):
        print(json.dumps({"event": "proposal", **proposal.as_dict()}, allow_nan=False), flush=True)

    try:
        solver = TeamSolver(args.input, backend_path=args.backend_path, work_dir=args.work_dir,
                            threads=args.threads, memory_bytes=args.memory_limit_bytes,
                            job_affinity_mask=args.job_affinity_mask, backend_sha256=args.backend_sha256,
                            gls_mode=args.gls_mode, swap_mode=args.swap_mode, move_mode=args.move_mode)
        raw = read_bounded_file(args.seed_output, MAX_OUTPUT_BYTES) if args.seed_output is not None else None
        token = _read_token(args.seed_token) if args.seed_token is not None else None
        result = solver.run_action(seed=args.seed, deadline=started + args.seconds, target_k=args.target_k, seed_raw=raw,
                                   seed_token=token, seed_sha256=args.seed_output_sha256, mode=args.mode,
                                   early_seconds=args.early_seconds, on_proposal=emit)
    except (OSError, ValueError) as exc:
        cli.error(str(exc))
    print(json.dumps({"event": "action_finished", **result.as_dict()}, allow_nan=False), flush=True)
    return 0 if result.cleanup_confirmed else 2


if __name__ == "__main__":
    raise SystemExit(main())
