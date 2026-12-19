"""Run the team's experimental C++ search with independent R0.7 admission."""

import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from tempfile import mkdtemp
from time import monotonic

from .framing import read_bounded_file
from .isolated_verify import IsolatedVerifier, _read_token
from .problem import (
    COORDINATE_SCALE, MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, Pose, Problem, empty_output, parse,
    parse_output, serialize,
)
from .runner import run_invocation
from .v05_external import _event, _isolated_python, _json
from .verifier import VerifyResult

SOURCE = Path(__file__).with_name("cpp") / "sota_solver.cpp"
ENGINE = "team-native"
MEMORY_BYTES = 768 << 20
GLS_MODES = ("legacy", "metr", "sparrow")
SWAP_MODES = ("random", "smart")
MOVE_MODES = ("legacy", "fits", "slide")
VERIFIERS = ("reference", "hybrid", "hybrid-fit")


@dataclass(frozen=True, slots=True)
class SearchResult:
    raw: bytes
    n: int
    verified_at: float | None
    cleanup_confirmed: bool


@dataclass(frozen=True, slots=True)
class ProposalResult:
    raw: bytes | None
    n: int
    outcome: str
    receipt_path: Path
    cleanup_confirmed: bool


def _decimal(value):
    scaled = int(value * COORDINATE_SCALE)
    whole, fraction = divmod(abs(scaled), COORDINATE_SCALE)
    return f"{'-' if scaled < 0 else ''}{whole}.{fraction:06d}"


def _stage_problem(problem) -> bytes:
    """Preserve canonical decimals and local polygon coordinates for native search."""
    pieces = []
    for piece in problem.pieces:
        header = f'{{"id":{json.dumps(piece.id)},"quantity":{piece.quantity}'
        if piece.vertices is None:
            pieces.append(f'{header},"radius":{piece.radius}}}')
            continue
        ox, oy = piece.vertices[0]
        vertices = ",".join(f"[{_decimal(x-ox)},{_decimal(y-oy)}]" for x, y in piece.vertices)
        pieces.append(f'{header},"vertices":[{vertices}]}}')
    return f'{{"L":{problem.L},"W":{problem.W},"pieces":[{",".join(pieces)}]}}'.encode("ascii")


def _read_candidate(path):
    candidate = json.loads(read_bounded_file(path, MAX_OUTPUT_BYTES))
    kits = candidate["n"]
    if type(kits) is not int or kits <= 0:
        return 0, ()
    poses = tuple(Pose(f"team:{i}", item["type_index"], float(item["x"]), float(item["y"]),
                       float(item["theta"]), ENGINE) for i, item in enumerate(candidate["poses"]))
    return kits, poses


def _extract_polygon_pose(vertices_local, vertices_world) -> tuple[float, float, float]:
    """Fit a rigid proper 2D pose (anchor_x, anchor_y, theta) via Procrustes."""
    ox, oy = vertices_local[0]
    local = [(float(vx - ox), float(vy - oy)) for vx, vy in vertices_local]
    world = [(float(wx), float(wy)) for wx, wy in vertices_world]
    count = len(local)
    lx_mean = sum(x for x, _ in local) / count
    ly_mean = sum(y for _, y in local) / count
    wx_mean = sum(x for x, _ in world) / count
    wy_mean = sum(y for _, y in world) / count
    u = 0.0
    v = 0.0
    for (lx, ly), (wx, wy) in zip(local, world):
        dx, dy = lx - lx_mean, ly - ly_mean
        sx, sy = wx - wx_mean, wy - wy_mean
        u += dx * sx + dy * sy
        v += dx * sy - dy * sx
    if not (math.isfinite(u) and math.isfinite(v)) or math.hypot(u, v) <= 0.0:
        raise ContractError("degenerate or reflected polygon pose")
    theta = math.atan2(v, u) % math.tau
    if theta >= math.tau:
        theta = 0.0
    cosine, sine = math.cos(theta), math.sin(theta)
    ax = wx_mean - (cosine * lx_mean - sine * ly_mean)
    ay = wy_mean - (sine * lx_mean + cosine * ly_mean)
    if not (math.isfinite(ax) and math.isfinite(ay)):
        raise ContractError("non-finite polygon anchor")
    residual = max(
        math.hypot((ax + cosine * lx - sine * ly) - wx, (ay + sine * lx + cosine * ly) - wy)
        for (lx, ly), (wx, wy) in zip(local, world)
    )
    if not math.isfinite(residual) or residual > 1e-6:
        raise ContractError("polygon pose residual exceeds 1e-6 mm")
    return ax, ay, theta


def extract_seed_layout(problem: Problem, raw: bytes) -> tuple[int, bytes]:
    """Recover native anchor-frame poses from R0.7 output bytes without reflection."""
    placements = parse_output(problem, raw)
    n = len({placement.set_id for placement in placements})
    if n == 0:
        raise ContractError("seed layout cannot be empty")
    poses = []
    for placement in placements:
        piece = problem.pieces[placement.type_index]
        if piece.vertices is None:
            ax, ay = float(placement.center[0]), float(placement.center[1])
            if not (math.isfinite(ax) and math.isfinite(ay)):
                raise ContractError("non-finite circle center")
            theta = 0.0
        else:
            ax, ay, theta = _extract_polygon_pose(piece.vertices, placement.vertices)
        poses.append({"type_index": placement.type_index, "x": ax, "y": ay, "theta": theta})
    payload = json.dumps({"n": n, "poses": poses}, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii")
    return n, payload


@dataclass(frozen=True, slots=True)
class _NativeContext:
    problem: Problem
    work: Path
    reference_input: Path
    stdout: Path
    fallback: Path
    receipt_path: Path
    seed_n: int
    emit_reserve: float
    outcome: str | None
    cleanup_confirmed: bool


def _resolve_verifier(verifier: str, native_library) -> tuple[Path | None, str | None]:
    if verifier not in VERIFIERS:
        raise ValueError(f"invalid verifier: {verifier!r}")
    if verifier == "reference":
        return None, None
    if native_library is None:
        raise ValueError(f"verifier {verifier!r} requires native_library")
    try:
        lib_path = Path(native_library).resolve(strict=True)
    except OSError as exc:
        raise ValueError(f"native_library not found: {native_library}") from exc
    if not lib_path.is_file():
        raise ValueError(f"native_library is not a file: {lib_path}")
    digest = sha256()
    with lib_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return lib_path, digest.hexdigest()


def _invoke_native(
    problem_path,
    *,
    backend_path,
    work_dir,
    seed,
    deadline,
    threads,
    memory_bytes,
    gls_mode,
    swap_mode,
    move_mode: str = "legacy",
    seed_raw,
    max_k,
    emit_events: bool,
    verifier: str = "reference",
    reserve_for_verifier: bool = True,
) -> _NativeContext:
    if (not math.isfinite(deadline) or type(threads) is not int or not 1 <= threads <= 64
            or type(memory_bytes) is not int or memory_bytes <= 0):
        raise ValueError("invalid team native deadline, threads or memory")
    if gls_mode not in GLS_MODES:
        raise ValueError(f"invalid gls_mode: {gls_mode!r}")
    if swap_mode not in SWAP_MODES:
        raise ValueError(f"invalid swap_mode: {swap_mode!r}")
    if move_mode not in MOVE_MODES:
        raise ValueError(f"invalid move_mode: {move_mode!r}")
    if max_k is not None and (type(max_k) is not int or max_k < 1):
        raise ValueError("invalid max_k")
    backend = Path(backend_path).resolve(strict=True)
    if not backend.is_file():
        raise ValueError("expected a prebuilt team solver executable")
    original = read_bounded_file(Path(problem_path), MAX_INPUT_BYTES)
    problem = parse(original)
    seed_n, seed_bytes = extract_seed_layout(problem, seed_raw) if seed_raw is not None else (0, None)
    root = Path(work_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(prefix="team-native-", dir=root))
    receipt_path = work / "native-invocation.json"
    native_input, reference_input = work / "native.json", work / "problem.json"
    native_input.write_bytes(_stage_problem(problem))
    reference_input.write_bytes(original)
    if seed_bytes is not None:
        (work / "seed.json").write_bytes(seed_bytes)
    stdout, fallback = work / "native.stdout", work / "previous.json"

    started = monotonic()
    total = deadline - started
    min_total = 0.5 if reserve_for_verifier else 0.2
    if total < min_total:
        return _NativeContext(problem, work, reference_input, stdout, fallback, receipt_path, seed_n, 0.0,
                              "budget_exhausted", True)
    emit_reserve = min(0.1, 0.04 * total)
    if reserve_for_verifier:
        reserve_cap = 4.0 if verifier != "reference" else (16.0 if total >= 40.0 else 8.0)
        reserve = min(reserve_cap, max(1.5, 0.40 * total), 0.60 * total)
    else:
        reserve = 0.0
    native_cutoff = deadline - reserve - emit_reserve
    lease = native_cutoff - monotonic()
    cleanup_reserve = min(0.35, lease * 0.20)
    native_seconds = lease - cleanup_reserve - min(0.15, lease * 0.30)
    if native_seconds <= 0.02:
        return _NativeContext(problem, work, reference_input, stdout, fallback, receipt_path, seed_n, emit_reserve,
                              "budget_exhausted", True)

    argv = [
        str(backend), native_input.name,
        "--seconds", f"{native_seconds:.9f}",
        "--seed", str(seed % (1 << 64)),
        "--threads", str(threads),
        "--checkpoint", fallback.name,
        "--gls-mode", gls_mode,
        "--swap-mode", swap_mode,
        "--move-mode", move_mode,
    ]
    if seed_bytes is not None:
        argv.extend(("--seed-layout", "seed.json"))
    if max_k is not None:
        argv.extend(("--max-k", str(max_k)))

    if emit_events:
        _event("dispatch", engine=ENGINE, action_id=1, seed=seed, threads=threads, at=started, allocation_seconds=lease)
    job = run_invocation(argv, cwd=work, stdout_path=stdout, stderr_path=work / "native.stderr", wall_seconds=lease,
                         job_memory_limit_bytes=memory_bytes, cleanup_reserve_seconds=cleanup_reserve)
    _json(receipt_path, {**asdict(job), "deadline_met": job.deadline_met})
    if not job.cleanup_confirmed:
        if emit_events:
            _event("action_outcome", action_id=1, engine=ENGINE, outcome="native_cleanup_unconfirmed", at=monotonic())
        return _NativeContext(problem, work, reference_input, stdout, fallback, receipt_path, seed_n, emit_reserve,
                              "native_cleanup_unconfirmed", False)
    if not job.deadline_met or job.errors or job.status != "exited" or job.returncode != 0:
        if emit_events:
            _event("action_outcome", action_id=1, engine=ENGINE, outcome="native_job_failed", at=monotonic())
        return _NativeContext(problem, work, reference_input, stdout, fallback, receipt_path, seed_n, emit_reserve,
                              "native_job_failed", True)
    return _NativeContext(problem, work, reference_input, stdout, fallback, receipt_path, seed_n, emit_reserve,
                          None, True)


def _load_serialized_candidate(problem: Problem, candidate: Path, *, seed_n: int) -> tuple[int, bytes | None]:
    n, poses = _read_candidate(candidate)
    if n <= seed_n:
        return 0, None
    raw = serialize(problem, poses)
    if len(raw) > MAX_OUTPUT_BYTES:
        return 0, None
    return n, raw


def run_proposal(
    problem_path,
    *,
    backend_path,
    work_dir,
    seed,
    deadline,
    threads=1,
    memory_bytes=MEMORY_BYTES,
    gls_mode="legacy",
    swap_mode="random",
    move_mode="legacy",
    seed_raw=None,
    max_k=None,
) -> ProposalResult:
    """Run native search in one bounded Windows Job and serialize a candidate without verifying it."""
    ctx = _invoke_native(
        problem_path, backend_path=backend_path, work_dir=work_dir, seed=seed, deadline=deadline,
        threads=threads, memory_bytes=memory_bytes, gls_mode=gls_mode, swap_mode=swap_mode,
        move_mode=move_mode, seed_raw=seed_raw, max_k=max_k, emit_events=False, reserve_for_verifier=False,
    )
    if ctx.outcome is not None:
        return ProposalResult(None, 0, ctx.outcome, ctx.receipt_path, ctx.cleanup_confirmed)
    for candidate in (ctx.stdout, ctx.fallback):
        if not candidate.is_file():
            continue
        try:
            n, raw = _load_serialized_candidate(ctx.problem, candidate, seed_n=ctx.seed_n)
        except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
            continue
        if raw is not None:
            return ProposalResult(raw, n, "proposed", ctx.receipt_path, True)
    return ProposalResult(None, 0, "no_proposal", ctx.receipt_path, True)


def _verify_hybrid(
    ctx: _NativeContext,
    source_name: str,
    raw: bytes,
    *,
    attempt: int,
    cutoff: float,
    memory_bytes: int,
    verifier: str,
    lib_path: Path,
    lib_sha: str,
) -> tuple[VerifyResult | None, bool]:
    trial = ctx.work / f"verify-{attempt:04d}"
    trial.mkdir()
    candidate = trial / "candidate.json"
    token_path = trial / "token.json"
    candidate.write_bytes(raw)
    remaining = cutoff - monotonic()
    if remaining <= 0:
        _event("proposal_rejected", action_id=1, source=source_name,
               diagnostic="verifier deadline passed before spawn", at=monotonic())
        return None, True
    argv = [
        *_isolated_python(Path(sys.executable), "v063_verify_worker", "main"),
        str(ctx.reference_input),
        str(candidate),
        "--variant", verifier,
        "--native-library", str(lib_path),
        "--native-library-sha256", lib_sha,
    ]
    try:
        job = run_invocation(
            argv,
            cwd=trial,
            stdout_path=token_path,
            stderr_path=trial / "verifier.stderr",
            wall_seconds=remaining,
            job_memory_limit_bytes=memory_bytes,
        )
    except OSError as exc:
        _event("proposal_rejected", action_id=1, source=source_name, diagnostic=str(exc), at=monotonic())
        return None, False
    _json(trial / "invocation.json", {**asdict(job), "deadline_met": job.deadline_met})
    if not job.cleanup_confirmed:
        _event("proposal_rejected", action_id=1, source=source_name,
               diagnostic="hybrid verifier cleanup unconfirmed", at=monotonic())
        return None, False
    if not job.deadline_met or job.status != "exited" or job.returncode != 0 or job.errors:
        _event("proposal_rejected", action_id=1, source=source_name,
               diagnostic=f"hybrid verifier failed: status={job.status} rc={job.returncode}", at=monotonic())
        return None, True
    try:
        token = _read_token(token_path)
    except (OSError, ContractError) as exc:
        _event("proposal_rejected", action_id=1, source=source_name, diagnostic=str(exc), at=monotonic())
        return None, True
    return token, True


def search(
    problem_path,
    *,
    backend_path,
    work_dir,
    seed,
    deadline,
    threads=1,
    memory_bytes=MEMORY_BYTES,
    gls_mode="legacy",
    swap_mode="random",
    move_mode="legacy",
    seed_raw=None,
    max_k=None,
    verifier="reference",
    native_library=None,
) -> SearchResult:
    """Use the checked Windows Job supervisor for search and independent final verification."""
    lib_path, lib_sha = _resolve_verifier(verifier, native_library)
    empty = SearchResult(empty_output(), 0, None, True)
    ctx = _invoke_native(
        problem_path, backend_path=backend_path, work_dir=work_dir, seed=seed, deadline=deadline,
        threads=threads, memory_bytes=memory_bytes, gls_mode=gls_mode, swap_mode=swap_mode,
        move_mode=move_mode, seed_raw=seed_raw, max_k=max_k, emit_events=True, verifier=verifier,
    )
    if ctx.outcome is not None:
        return SearchResult(empty.raw, 0, None, ctx.cleanup_confirmed)

    verify_until = deadline - ctx.emit_reserve
    verify = IsolatedVerifier(ctx.reference_input, ctx.work, memory_bytes) if verifier == "reference" else None
    attempt = 1
    for candidate in (ctx.stdout, ctx.fallback):
        if not candidate.is_file() or verify_until - monotonic() <= 0.1:
            continue
        try:
            n, raw = _load_serialized_candidate(ctx.problem, candidate, seed_n=ctx.seed_n)
        except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError) as exc:
            _event("proposal_rejected", action_id=1, source=candidate.name, diagnostic=str(exc), at=monotonic())
            continue
        if raw is None:
            continue
        cutoff = verify_until
        remaining = cutoff - monotonic()
        if candidate == ctx.stdout and ctx.fallback.is_file() and remaining > 2.5:
            cutoff -= min(0.8, remaining * 0.20)
        if verify is not None:
            attempt = verify._next
            try:
                token = verify(ctx.problem, raw, MAX_OUTPUT_BYTES, cutoff)
            except (OSError, ContractError) as exc:
                receipt = ctx.work / f"verify-{attempt:04d}" / "invocation.json"
                try:
                    clean = json.loads(read_bounded_file(receipt, 1 << 16))["cleanup_confirmed"] is True
                except (OSError, ValueError, KeyError):
                    clean = False
                _event("proposal_rejected", action_id=1, source=candidate.name, diagnostic=str(exc), at=monotonic())
                if not clean:
                    return SearchResult(empty.raw, 0, None, False)
                continue
        else:
            token, clean = _verify_hybrid(
                ctx, candidate.name, raw, attempt=attempt, cutoff=cutoff, memory_bytes=memory_bytes,
                verifier=verifier, lib_path=lib_path, lib_sha=lib_sha,
            )
            attempt += 1
            if not clean:
                return SearchResult(empty.raw, 0, None, False)
            if token is None:
                continue
        verified_at = monotonic()
        if (token.problem_digest == ctx.problem.problem_digest and token.verdict == "VALID"
                and token.n == n and token.n > ctx.seed_n
                and token.byte_sha256 == sha256(raw).hexdigest() and verified_at < cutoff):
            _event("action_outcome", action_id=1, engine=ENGINE, outcome="verified", gain=n, at=verified_at)
            return SearchResult(raw, n, verified_at, True)
        _event("proposal_rejected", action_id=1, source=candidate.name, verdict=token.verdict, at=verified_at)
    _event("action_outcome", action_id=1, engine=ENGINE, outcome="no_proposal", gain=0, at=monotonic())
    return empty


def main(argv=None):
    started = monotonic()
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("--backend-path", required=True, type=Path)
    cli.add_argument("--work-dir", required=True, type=Path)
    cli.add_argument("--seconds", type=float, required=True)
    cli.add_argument("--seed", type=int, required=True)
    cli.add_argument("--threads", type=int, choices=range(1, 65), default=1, metavar="1..64")
    cli.add_argument("--anytime", action="store_true")
    cli.add_argument("--engine", choices=(ENGINE,))
    cli.add_argument("--gls-mode", choices=GLS_MODES, default="legacy")
    cli.add_argument("--swap-mode", choices=SWAP_MODES, default="random")
    cli.add_argument("--move-mode", choices=MOVE_MODES, default="legacy")
    cli.add_argument("--seed-output", type=Path, default=None)
    cli.add_argument("--max-k", type=int, default=None)
    cli.add_argument("--verifier", choices=VERIFIERS, default="reference")
    cli.add_argument("--native-library", type=Path, default=None)
    args = cli.parse_args(argv)
    if not math.isfinite(args.seconds) or args.seconds <= 0 or args.anytime != bool(args.engine):
        cli.error("positive finite seconds and paired --anytime/--engine are required")
    if args.verifier != "reference" and args.native_library is None:
        cli.error("--verifier hybrid/hybrid-fit requires --native-library")
    try:
        seed_raw = read_bounded_file(args.seed_output, MAX_OUTPUT_BYTES) if args.seed_output is not None else None
        result = search(
            args.input, backend_path=args.backend_path, work_dir=args.work_dir, seed=args.seed,
            deadline=started + args.seconds, threads=args.threads, gls_mode=args.gls_mode,
            swap_mode=args.swap_mode, move_mode=args.move_mode, seed_raw=seed_raw, max_k=args.max_k,
            verifier=args.verifier, native_library=args.native_library,
        )
    except (OSError, ValueError) as exc:
        cli.error(str(exc))
    digest = sha256(result.raw).hexdigest()
    if result.n:
        _event("verification", action_id=1, outcome="committed", b_before=0, b_after=result.n,
               at=result.verified_at, elapsed_seconds=result.verified_at - started, header={"byte_sha256": digest})
    sys.stdout.buffer.write(result.raw)
    sys.stdout.buffer.flush()
    _event("final", engine=ENGINE, n=result.n, byte_sha256=digest, cleanup_confirmed=result.cleanup_confirmed,
           engine_outcome="committed" if result.n else "no_proposal", at=monotonic())
    return 0 if result.cleanup_confirmed else 2


if __name__ == "__main__":
    raise SystemExit(main())
