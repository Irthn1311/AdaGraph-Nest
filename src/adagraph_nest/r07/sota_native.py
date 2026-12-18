"""Run the C++20 multi-kit search and admit independently verified R0.7 bytes."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory, gettempdir
from time import monotonic, sleep

from .framing import read_bounded_file
from .isolated_verify import IsolatedVerifier
from .problem import (
    COORDINATE_SCALE,
    MAX_INPUT_BYTES,
    MAX_OUTPUT_BYTES,
    ContractError,
    Pose,
    Problem,
    empty_output,
    parse,
    serialize,
)
from .runner import run_invocation
from .verifier import verify_bytes

SOURCE = Path(__file__).with_name("cpp") / "sota_solver.cpp"
FLAGS = ("-O3", "-std=c++20", "-pthread")
MAX_NATIVE_BYTES = 8 << 20


def build_solver(*, deadline: float) -> Path:
    """Build under a deadline-aware cache lock and publish by atomic rename."""
    import fcntl

    driver = shutil.which("g++")
    if driver is None:
        raise OSError("g++ was not found")
    compiler = Path(driver).resolve()
    source = SOURCE.read_bytes()
    identity = compiler.stat()
    fingerprint = sha256(source + repr((str(compiler), identity.st_size,
                                       identity.st_mtime_ns, FLAGS)).encode()).hexdigest()
    cache = Path(gettempdir()) / f"adagraph_sota_{os.getuid()}"
    cache.mkdir(mode=0o700, exist_ok=True)
    info = cache.lstat()
    if not cache.is_dir() or cache.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise OSError("native cache must be a private directory owned by the current user")
    binary = cache / fingerprint
    if binary.is_file() and os.access(binary, os.X_OK):
        return binary
    with (cache / f"{fingerprint}.lock").open("a+b") as lock:
        while True:
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError("native build lock exceeded the deadline")
                sleep(min(0.05, remaining))
        if binary.is_file() and os.access(binary, os.X_OK):
            return binary
        with TemporaryDirectory(dir=cache) as tmp:
            work = Path(tmp)
            (work / SOURCE.name).write_bytes(source)
            remaining = deadline - monotonic()
            if remaining <= 0.1:
                raise TimeoutError("no time for a native build")
            result = run_invocation(
                [driver, *FLAGS, SOURCE.name, "-o", "solver"], cwd=work,
                stdout_path=work / "build.stdout", stderr_path=work / "build.stderr",
                wall_seconds=remaining,
            )
            if not result.deadline_met or result.status == "timed_out":
                raise TimeoutError("native compilation exceeded the deadline")
            if result.status != "exited" or result.returncode != 0:
                diagnostic = (work / "build.stderr").read_bytes()[-4096:].decode(errors="replace")
                raise OSError(f"native compilation failed: {diagnostic or result.errors}")
            (work / "solver").replace(binary)
    return binary


def _decimal(value):
    scaled = int(value * COORDINATE_SCALE)
    whole, fraction = divmod(abs(scaled), COORDINATE_SCALE)
    return f"{'-' if scaled < 0 else ''}{whole}.{fraction:06d}"


def _stage_problem(problem: Problem, *, relative: bool) -> bytes:
    """Preserve canonical decimals and shift polygon vertices before double conversion."""
    pieces = []
    for piece in problem.pieces:
        header = f'{{"id":{json.dumps(piece.id)},"quantity":{piece.quantity}'
        if piece.vertices is None:
            pieces.append(f'{header},"radius":{piece.radius}}}')
            continue
        ox, oy = piece.vertices[0] if relative else (0, 0)
        vertices = ",".join(f"[{_decimal(x-ox)},{_decimal(y-oy)}]" for x, y in piece.vertices)
        pieces.append(f'{header},"vertices":[{vertices}]}}')
    return f'{{"L":{problem.L},"W":{problem.W},"pieces":[{",".join(pieces)}]}}'.encode("ascii")


def _read_candidate(path: Path) -> tuple[int, tuple[Pose, ...]]:
    candidate = json.loads(read_bounded_file(path, MAX_NATIVE_BYTES))
    kits = candidate["n"]
    if type(kits) is not int or kits <= 0:
        return 0, ()
    poses = tuple(
        Pose(f"sota:{i}", p["type_index"], float(p["x"]), float(p["y"]), float(p["theta"]), "sota_native")
        for i, p in enumerate(candidate["poses"])
    )
    return kits, poses


def _log(event: str, **details):
    print(json.dumps({"event": event, **details}), file=sys.stderr, flush=True)


def _search(problem, *, deadline, seed, threads, original=None):
    if os.name != "posix":
        raise OSError("sota_native requires a POSIX g++ toolchain")
    if threads is None:
        available = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count()
        threads = min(8, available or 1)
    if type(threads) is not int or not 1 <= threads <= 64:
        raise ValueError("threads must be between 1 and 64")
    start = monotonic()
    total = deadline - start
    # Keep time for rational admission and for delivering the admitted bytes.
    reserve_cap = 16.0 if total >= 40.0 else 8.0
    reserve = min(reserve_cap, max(1.5, 0.40 * total), 0.6 * total)
    emit_reserve = min(0.10, 0.04 * total)
    search_until = deadline - reserve - emit_reserve
    if search_until <= start + 0.12:
        return None
    try:
        binary = build_solver(deadline=search_until)
        with TemporaryDirectory(prefix="agn-sota-") as temp:
            work = Path(temp)
            native_input = work / "native.json"
            problem_input = work / "problem.json"
            fallback = work / "previous.json"
            native_input.write_bytes(_stage_problem(problem, relative=True))
            problem_input.write_bytes(original if original is not None else _stage_problem(problem, relative=False))
            remaining = search_until - monotonic()
            cleanup = min(0.13, remaining * 0.25)
            native_seconds = remaining - cleanup - min(0.15, remaining * 0.30)
            if native_seconds <= 0.02:
                return None
            command = [
                str(binary), str(native_input), "--seconds", f"{native_seconds:.9f}",
                "--seed", str(seed % (1 << 64)), "--threads", str(threads), "--checkpoint", str(fallback),
            ]
            output, trace = work / "native.stdout", work / "native.stderr"
            result = run_invocation(command, cwd=work, stdout_path=output, stderr_path=trace,
                                    wall_seconds=remaining, cleanup_reserve_seconds=cleanup)
            if trace.exists():
                for line in trace.read_text(errors="replace").splitlines():
                    _log("native_progress", message=line)
            if result.status != "exited" or result.returncode != 0 or not result.deadline_met:
                _log("native_failure", status=result.status, returncode=result.returncode, errors=result.errors)
                return None

            # The isolated entry point calls verifier.verify_bytes on the exact
            # serialized bytes, with a hard cutoff for expensive candidates.
            isolate = IsolatedVerifier(problem_input, work, 512 << 20)
            verify_until = deadline - emit_reserve
            for candidate in (output, fallback):
                if not candidate.is_file():
                    continue
                remaining = verify_until - monotonic()
                if remaining <= 0.10:
                    break
                try:
                    kits, poses = _read_candidate(candidate)
                    if not kits:
                        continue
                    raw = serialize(problem, poses)
                    cutoff = verify_until
                    if candidate == output and fallback.is_file() and remaining > 2.5:
                        cutoff -= min(0.8, remaining * 0.20)
                    token = isolate(problem, raw, MAX_OUTPUT_BYTES, cutoff)
                    if (token.verdict == "VALID" and token.n == kits and token.byte_sha256 == sha256(raw).hexdigest()
                            and monotonic() < verify_until):
                        _log("native_admitted", n=token.n, sha256=token.byte_sha256)
                        return raw
                    _log("native_rejected", verdict=token.verdict, diagnostic=token.diagnostic)
                except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError) as exc:
                    _log("native_rejected", diagnostic=str(exc))
    except (OSError, ValueError, ImportError) as exc:
        _log("native_failure", diagnostic=str(exc))
    return None


def run_sota(problem: Problem, *, deadline: float, seed: int = 0, threads: int | None = None) -> bytes:
    """Return exact verified contest bytes using an absolute monotonic deadline."""
    if not math.isfinite(deadline):
        raise ValueError("deadline must be finite")
    result = _search(problem, deadline=deadline, seed=seed, threads=threads)
    return result if result is not None else _empty(problem)


def _empty(problem: Problem) -> bytes:
    raw = empty_output()
    if verify_bytes(problem, raw).verdict != "VALID":
        raise ContractError("reference verifier rejected the empty incumbent")
    return raw


def main() -> int:
    started = monotonic()
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("--seconds", type=float, required=True)
    cli.add_argument("--seed", type=int, default=0)
    cli.add_argument("--threads", type=int, choices=range(1, 65), metavar="1..64")
    args = cli.parse_args()
    if not math.isfinite(args.seconds) or not 0 < args.seconds <= 86400:
        cli.error("--seconds must be finite and between 0 and 86400")
    try:
        original = read_bounded_file(args.input, MAX_INPUT_BYTES)
        problem = parse(original)
        result = _search(problem, deadline=started + args.seconds,
                         seed=args.seed, threads=args.threads, original=original)
        sys.stdout.buffer.write(result if result is not None else _empty(problem))
        sys.stdout.buffer.flush()
        return 0
    except (OSError, ContractError) as exc:
        _log("input_failure", diagnostic=str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
