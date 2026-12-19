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
from .isolated_verify import IsolatedVerifier
from .problem import (
    COORDINATE_SCALE, MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, Pose, empty_output, parse, serialize,
)
from .runner import run_invocation
from .v05_external import _event, _json

SOURCE = Path(__file__).with_name("cpp") / "sota_solver.cpp"
ENGINE = "team-native"
MEMORY_BYTES = 768 << 20


@dataclass(frozen=True, slots=True)
class SearchResult:
    raw: bytes
    n: int
    verified_at: float | None
    cleanup_confirmed: bool


class _HybridVerifier(IsolatedVerifier):
    def __init__(self, problem_path: Path, sandbox: Path, memory_bytes: int, *, library: Path):
        super().__init__(problem_path, sandbox, memory_bytes)
        self.library = library
        digest = sha256()
        with library.open("rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                digest.update(block)
        self.pin = digest.hexdigest()

    def _worker_command(self) -> tuple[str, ...]:
        return ("adagraph_nest.r07.v063_verify_worker", "--variant", "hybrid-fit", "--native-library",
                str(self.library), "--native-library-sha256", self.pin)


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


def search(problem_path, *, backend_path, work_dir, seed, deadline, threads=1, memory_bytes=MEMORY_BYTES,
           native_library=None):
    """Use the checked Windows Job supervisor for search and independent final verification."""
    if (not math.isfinite(deadline) or type(threads) is not int or not 1 <= threads <= 64
            or type(memory_bytes) is not int or memory_bytes <= 0):
        raise ValueError("invalid team native deadline, threads or memory")
    backend = Path(backend_path).resolve(strict=True)
    if not backend.is_file():
        raise ValueError("expected a prebuilt team solver executable")
    library = Path(native_library).resolve(strict=True) if native_library is not None else None
    if library is not None and not library.is_file():
        raise ValueError("expected a prebuilt native verifier library")
    original = read_bounded_file(Path(problem_path), MAX_INPUT_BYTES)
    problem = parse(original)
    empty = SearchResult(empty_output(), 0, None, True)
    root = Path(work_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(prefix="team-native-", dir=root))
    native_input, reference_input = work / "native.json", work / "problem.json"
    native_input.write_bytes(_stage_problem(problem))
    reference_input.write_bytes(original)
    started = monotonic()
    total = deadline - started
    if total < 0.5:
        return empty
    emit_reserve = min(0.1, 0.04 * total)
    reserve_cap = 16.0 if total >= 40.0 else 8.0
    reserve = min(reserve_cap, max(1.5, 0.40 * total), 0.60 * total)
    native_cutoff = deadline - reserve - emit_reserve
    lease = native_cutoff - monotonic()
    cleanup_reserve = min(0.35, lease * 0.20)
    native_seconds = lease - cleanup_reserve - min(0.15, lease * 0.30)
    if native_seconds <= 0.02:
        return empty
    stdout, fallback = work / "native.stdout", work / "previous.json"
    argv = [str(backend), native_input.name, "--seconds", f"{native_seconds:.9f}", "--seed", str(seed % (1 << 64)),
            "--threads", str(threads), "--checkpoint", fallback.name]
    _event("dispatch", engine=ENGINE, action_id=1, seed=seed, threads=threads, at=started, allocation_seconds=lease,
           verifier="hybrid-fit" if library is not None else "reference")
    job = run_invocation(argv, cwd=work, stdout_path=stdout, stderr_path=work / "native.stderr", wall_seconds=lease,
                         job_memory_limit_bytes=memory_bytes, cleanup_reserve_seconds=cleanup_reserve)
    _json(work / "native-invocation.json", {**asdict(job), "deadline_met": job.deadline_met})
    if not job.cleanup_confirmed:
        _event("action_outcome", action_id=1, engine=ENGINE, outcome="native_cleanup_unconfirmed", at=monotonic())
        return SearchResult(empty.raw, 0, None, False)
    if not job.deadline_met or job.errors or job.status != "exited" or job.returncode != 0:
        _event("action_outcome", action_id=1, engine=ENGINE, outcome="native_job_failed", at=monotonic())
        return empty

    verify_until = deadline - emit_reserve
    verify = (IsolatedVerifier(reference_input, work, memory_bytes) if library is None
              else _HybridVerifier(reference_input, work, memory_bytes, library=library))
    for candidate in (stdout, fallback):
        if not candidate.is_file() or verify_until - monotonic() <= 0.1:
            continue
        try:
            n, poses = _read_candidate(candidate)
            raw = serialize(problem, poses) if n else None
        except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError) as exc:
            _event("proposal_rejected", action_id=1, source=candidate.name, diagnostic=str(exc), at=monotonic())
            continue
        if raw is None or len(raw) > MAX_OUTPUT_BYTES:
            continue
        cutoff = verify_until
        remaining = cutoff - monotonic()
        if candidate == stdout and fallback.is_file() and remaining > 2.5:
            cutoff -= min(0.8, remaining * 0.20)
        attempt = verify._next
        try:
            token = verify(problem, raw, MAX_OUTPUT_BYTES, cutoff)
        except (OSError, ContractError) as exc:
            receipt = work / f"verify-{attempt:04d}" / "invocation.json"
            try:
                clean = json.loads(read_bounded_file(receipt, 1 << 16))["cleanup_confirmed"] is True
            except (OSError, ValueError, KeyError):
                clean = False
            _event("proposal_rejected", action_id=1, source=candidate.name, diagnostic=str(exc), at=monotonic())
            if not clean:
                return SearchResult(empty.raw, 0, None, False)
            continue
        exact_match = token.verdict == "VALID" and token.n == n and token.byte_sha256 == sha256(raw).hexdigest()
        verified_at = monotonic()
        if exact_match and verified_at < cutoff:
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
    cli.add_argument("--native-library", type=Path, help="enable isolated hybrid-fit admission with this library")
    cli.add_argument("--anytime", action="store_true")
    cli.add_argument("--engine", choices=(ENGINE,))
    args = cli.parse_args(argv)
    if not math.isfinite(args.seconds) or args.seconds <= 0 or args.anytime != bool(args.engine):
        cli.error("positive finite seconds and paired --anytime/--engine are required")
    try:
        result = search(args.input, backend_path=args.backend_path, work_dir=args.work_dir, seed=args.seed,
                        deadline=started + args.seconds, threads=args.threads, native_library=args.native_library)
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
