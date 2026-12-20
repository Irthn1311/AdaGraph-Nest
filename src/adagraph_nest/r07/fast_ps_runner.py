"""Minimal, standalone PackingSolver + native hybrid verifier runner (no v061-v063 overhead)."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
from time import monotonic

from .bounds import judge_model_bounds
from .packing_direct import complete_candidate
from .problem import MAX_OUTPUT_BYTES, ContractError, empty_output, parse, serialize
from .v06_packing import MIN_ACTION_SECONDS, _SCAN_DRAIN_SECONDS, _Schedule, _instance
from .v063_native_verifier import AdmissionPairFilter, verify_hybrid
from .verifier import verify_bytes

ENGINE_FLAGS: dict[str, tuple[str, ...]] = {
    "direct": ("--use-local-search-direct-trigonometry", "true"),
    "direct-mult": (
        "--use-local-search-direct-trigonometry", "true",
        "--local-search-weighting-scheme", "multiplicative",
    ),
    "direct-add": (
        "--use-local-search-direct-trigonometry", "true",
        "--local-search-weighting-scheme", "additive",
    ),
    "direct-periodic": (
        "--use-local-search-direct-trigonometry", "true",
        "--use-tree-search-periodic-packing", "true",
    ),
    "auto": (),
}


@dataclass(frozen=True, slots=True)
class RunResult:
    n: int
    wa_upper_m2: float
    raw: bytes
    actions: int
    verified_by: str
    elapsed_seconds: float
    sha256: str


def build_ps_command(
    ps_exe: Path,
    instance_path: Path,
    certificate_path: Path,
    *,
    time_limit: float,
    seed: int,
    engine_mode: str,
) -> list[str]:
    if engine_mode not in ENGINE_FLAGS:
        raise ValueError(f"unknown engine_mode: {engine_mode!r}")
    return [
        str(ps_exe),
        "--verbosity-level", "0",
        "--input", str(instance_path),
        "--certificate", str(certificate_path),
        "--time-limit", f"{max(0.25, time_limit):.3f}",
        "--seed", str(seed),
        *ENGINE_FLAGS[engine_mode],
    ]


def _make_verifier(native_library: Path | None):
    if native_library is None or not native_library.is_file():
        return None
    digest = sha256(native_library.read_bytes()).hexdigest()
    backend = AdmissionPairFilter(native_library, expected_sha256=digest)
    return backend if backend.available else None


def verify_candidate(problem, candidate: bytes, backend: AdmissionPairFilter | None):
    if backend is not None:
        return verify_hybrid(problem, candidate, backend, max_bytes=MAX_OUTPUT_BYTES), "hybrid"
    return verify_bytes(problem, candidate, max_bytes=MAX_OUTPUT_BYTES), "reference"


def solve_case(
    input_path: Path,
    *,
    ps_exe: Path,
    seconds: float = 30.0,
    seed: int = 306321,
    native_library: Path | None = None,
    engine_mode: str = "direct-mult",
    rotation: str = "cardinal",
    growth: str = "bound",
    action_cap: float | None = None,
) -> RunResult:
    if rotation not in ("cardinal", "continuous"):
        raise ValueError(f"unknown rotation: {rotation!r}")
    if growth not in ("linear", "adaptive", "exponential", "bound"):
        raise ValueError(f"unknown growth: {growth!r}")
    if seconds <= 0:
        raise ValueError("seconds must be positive")
    variant = "orthogonal" if rotation == "cardinal" else "auto"

    started = monotonic()
    deadline = started + seconds
    raw_problem = Path(input_path).read_bytes()
    problem = parse(raw_problem)
    upper = judge_model_bounds(problem).upper
    backend = _make_verifier(native_library)
    schedule = _Schedule(upper, min(2, upper), variant="auto", growth=growth, first_kernel="auto")

    best_raw = empty_output()
    best_n = 0
    best_wa = float(problem.L * problem.W) / 1e6
    verified_by = "none"
    action_id = 0

    with tempfile.TemporaryDirectory(prefix="agn-fast-ps-") as td_str:
        td = Path(td_str)
        while schedule.target > schedule.best:
            dispatched = monotonic()
            remaining = deadline - dispatched - _SCAN_DRAIN_SECONDS
            if remaining < MIN_ACTION_SECONDS:
                break
            allowance = min(remaining, schedule.allowance())
            if action_cap is not None and action_cap > 0:
                allowance = min(allowance, action_cap)
            reserve = min(2.0, max(0.35, allowance * 0.12))
            ps_time = allowance - reserve
            if ps_time < 0.25:
                break
            action_id += 1
            inst_path = td / f"inst-{action_id}.json"
            cert_path = td / f"cert-{action_id}.json"
            inst_path.write_bytes(_instance(problem, schedule.target, variant))
            cmd = build_ps_command(
                ps_exe, inst_path, cert_path,
                time_limit=ps_time, seed=seed + action_id - 1, engine_mode=engine_mode,
            )
            ok = False
            try:
                proc = subprocess.run(cmd, capture_output=True, timeout=ps_time + 4.0)
            except subprocess.TimeoutExpired:
                proc = None
            if proc is not None and proc.returncode == 0 and cert_path.is_file():
                try:
                    poses = complete_candidate(problem, schedule.target, cert_path.read_bytes())
                    candidate = serialize(problem, poses)
                    token, vkind = verify_candidate(problem, candidate, backend)
                    if token.verdict == "VALID" and token.n == schedule.target and token.n > best_n:
                        best_raw = candidate
                        best_n = token.n
                        best_wa = float(token.wa_interval[1]) / 1e6
                        verified_by = vkind
                        ok = True
                except (OSError, ValueError, TypeError, KeyError, ContractError):
                    ok = False
            schedule.record(ok)

    return RunResult(
        n=best_n,
        wa_upper_m2=best_wa,
        raw=best_raw,
        actions=action_id,
        verified_by=verified_by,
        elapsed_seconds=monotonic() - started,
        sha256=sha256(best_raw).hexdigest(),
    )


def solve_portfolio(
    input_path: Path,
    *,
    ps_exe: Path,
    seconds: float = 30.0,
    seed: int = 306321,
    native_library: Path | None = None,
    engine_mode: str = "direct-mult",
    growth: str = "bound",
    action_cap: float | None = None,
) -> RunResult:
    """Run cardinal and continuous rotations in parallel within one wall-clock budget."""
    def _run(rot: str, lane_seed: int) -> RunResult:
        return solve_case(
            input_path, ps_exe=ps_exe, seconds=seconds, seed=lane_seed,
            native_library=native_library, engine_mode=engine_mode,
            rotation=rot, growth=growth, action_cap=action_cap,
        )

    with ThreadPoolExecutor(max_workers=2) as ex:
        f_card = ex.submit(_run, "cardinal", seed)
        f_cont = ex.submit(_run, "continuous", seed + 1009)
        r_card = f_card.result()
        r_cont = f_cont.result()
    return max((r_card, r_cont), key=lambda r: (r.n, -r.wa_upper_m2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--ps-exe", type=Path, required=True)
    parser.add_argument("--native-library", type=Path)
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--seed", type=int, default=306321)
    parser.add_argument("--engine-mode", choices=tuple(ENGINE_FLAGS), default="direct-mult")
    parser.add_argument("--rotation", choices=("cardinal", "continuous"), default="cardinal")
    parser.add_argument("--portfolio", action="store_true",
                        help="run cardinal and continuous lanes concurrently and keep the best verified layout")
    parser.add_argument("--growth", choices=("linear", "adaptive", "exponential", "bound"), default="bound")
    parser.add_argument("--action-cap", type=float)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    if args.portfolio:
        result = solve_portfolio(
            args.input,
            ps_exe=args.ps_exe,
            seconds=args.seconds,
            seed=args.seed,
            native_library=args.native_library,
            engine_mode=args.engine_mode,
            growth=args.growth,
            action_cap=args.action_cap,
        )
    else:
        result = solve_case(
            args.input,
            ps_exe=args.ps_exe,
            seconds=args.seconds,
            seed=args.seed,
            native_library=args.native_library,
            engine_mode=args.engine_mode,
            rotation=args.rotation,
            growth=args.growth,
            action_cap=args.action_cap,
        )
    if args.output is not None:
        args.output.write_bytes(result.raw)
    print(json.dumps({
        "n": result.n,
        "wa_upper_m2": round(result.wa_upper_m2, 6),
        "actions": result.actions,
        "verified_by": result.verified_by,
        "elapsed_seconds": round(result.elapsed_seconds, 3),
        "sha256": result.sha256,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
