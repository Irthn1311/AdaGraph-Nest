"""Standalone pinned native comparators for the R0.7 outer harness.

The fixed PackingSolver arm requests one exact quota. The knapsack and strip
arms give one native solve the useful search budget and project the returned
incumbent onto complete sheet kits. Native merit and projected merit live in
separate receipt fields. No integrated solver engine is dispatched.
"""

import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from tempfile import mkdtemp
from threading import Event, Thread
from time import monotonic

from . import native_engines, packing_direct
from .bounds import judge_model_bounds
from .framing import read_bounded_file
from .isolated_verify import _read_token
from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, Pose, Problem, empty_output, parse, serialize
from .runner import run_invocation
from .v05_native_certificate import (
    balanced_subset, counts, packing_knapsack_instance, packing_knapsack_poses, strip_subset,
)
from .verifier import VerifyResult

MODES = ("packing-fixed", "packing-knapsack", "spyrrow-strip")
_SOURCE_ROOT = str(Path(__file__).resolve().parents[2])
_SPARROW_REVISION = "b8ef03312b7a195895f6c5332c6674dd78420ede"


@dataclass(frozen=True, slots=True)
class ExternalResult:
    output: bytes
    n: int
    receipt_path: Path
    outcome: str
    started_at: float
    native_started_at: float | None
    verified_at: float | None


def _isolated_python(executable: Path, module: str, entry: str) -> list[str]:
    return [str(executable), "-I", "-c", (
        "import sys; sys.path.insert(0, sys.argv.pop(1)); "
        f"from adagraph_nest.r07.{module} import {entry}; sys.exit({entry}())"
    ), _SOURCE_ROOT]


def _json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, allow_nan=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def _watch_certificate(path: Path, stop: Event, snapshot: list[bytes]) -> None:
    """Capture the last complete native JSON object across in-place overwrites."""
    signature = None
    while not stop.wait(0.35):
        try:
            before = path.stat()
            current = before.st_size, before.st_mtime_ns
            if current == signature or not 0 < before.st_size <= packing_direct.MAX_CERTIFICATE_BYTES:
                continue
            raw = read_bounded_file(path, packing_direct.MAX_CERTIFICATE_BYTES)
            after = path.stat()
            if current != (after.st_size, after.st_mtime_ns) or not raw.rstrip().endswith(b"\n}"):
                continue
            if type(json.loads(raw).get("bins")) is list:
                snapshot[:] = [raw]
                signature = current
        except (OSError, ValueError, AttributeError, RecursionError):
            continue


def _verify(input_path: Path, folder: Path, raw: bytes, problem: Problem, deadline: float) -> VerifyResult:
    candidate = folder / "candidate.json"
    token_path = folder / "token.json"
    candidate.write_bytes(raw)
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError("projection exhausted the verification budget")
    argv = _isolated_python(Path(sys.executable), "isolated_verify", "main")
    result = run_invocation(
        [*argv, str(input_path), str(candidate)], cwd=folder,
        stdout_path=token_path, stderr_path=folder / "verifier.stderr", wall_seconds=remaining,
    )
    _json(folder / "verify-invocation.json", {**asdict(result), "deadline_met": result.deadline_met})
    if result.status == "timed_out" or not result.deadline_met:
        raise TimeoutError("reference verification exceeded the solver budget")
    if result.status != "exited" or result.returncode != 0 or result.errors:
        raise ContractError("reference verifier process failed")
    token = _read_token(token_path)
    if token.problem_digest != problem.problem_digest or token.byte_sha256 != sha256(raw).hexdigest():
        raise ContractError("reference token does not match the projected bytes")
    return token


def _native_argv(mode: str, backend: Path, folder: Path, problem: Problem, k: int, seed: int,
                 gap_mm: float, strip_height_pad_mm: float, native_deadline: float, receipt: dict) -> list[str]:
    instance = folder / "instance.json"
    if mode == "spyrrow-strip":
        seed %= 1 << 64
        # The API uses whole seconds and native startup/teardown is additional.
        # Jagua instance construction and the final solution copy also consume
        # supervised wall time, outside Spyrrow's search timer.
        seconds = math.floor(native_deadline - monotonic() - 2.1)
        if seconds < 1:
            raise TimeoutError("insufficient budget for one Spyrrow solve")
        data = native_engines._d3_input(problem, k, seed, seconds, gap_mm=gap_mm, wall_mm=0)
        data["height_mm"] += strip_height_pad_mm
        data["config"]["early_termination"] = False
        _json(instance, data)
        receipt["strip_height_mm"] = data["height_mm"]
        receipt["backend"] = {
            "name": "Spyrrow", "version": native_engines.SPYRROW_VERSION,
            "expected_extension_sha256": native_engines.SPYRROW_BINARY_SHA256,
            "sparrow_revision": _SPARROW_REVISION,
        }
        argv = _isolated_python(backend, "native_engines", "_spyrrow_child")
    else:
        seed %= 1 << 31
        binary_sha = native_engines._digest(backend)
        receipt["backend"] = {"name": "PackingSolver", "commit": packing_direct.RELEASE_COMMIT,
                              "sha256": binary_sha}
        if binary_sha != packing_direct.WINDOWS_BINARY_SHA256:
            raise ContractError("PackingSolver executable does not match the pin")
        if mode == "packing-fixed":
            data = packing_direct.fixed_sheet_instance(problem, k, gap_mm=gap_mm)
        else:
            data = packing_knapsack_instance(problem, k, gap_mm)
        instance.write_bytes(data)
        seconds = native_deadline - monotonic() - 0.4
        if seconds <= 0:
            raise TimeoutError("insufficient budget for one PackingSolver solve")
        argv = [
            str(backend), "--input", str(instance), "--certificate", str(folder / "backend-result.json"),
            "--time-limit", f"{seconds:.6f}", "--seed", str(seed), "--optimization-mode", "anytime",
            "--verbosity-level", "1",
        ]
        if mode == "packing-knapsack":
            argv += ["--use-tree-search", "true", "--use-local-search-direct-trigonometry", "true"]
    receipt.update(backend_seed=seed, native_search_seconds=seconds,
                   native_input_sha256=native_engines._digest(instance))
    return argv


def _read_native(mode: str, problem: Problem, k: int, raw: bytes, receipt: dict) -> tuple[Pose, ...]:
    if mode == "spyrrow-strip":
        data = json.loads(raw)
        width = data["native_width_mm"]
        if (data["spyrrow_version"] != native_engines.SPYRROW_VERSION
                or data["extension_sha256"] != native_engines.SPYRROW_BINARY_SHA256
                or type(width) not in (int, float) or not math.isfinite(width) or width <= 0):
            raise ContractError("invalid Spyrrow artifact identity or native strip width")
        poses = native_engines._d3_candidate(problem, k, raw)
        receipt["native"]["strip_width_mm"] = width
        receipt["backend"]["extension_sha256"] = data["extension_sha256"]
    elif mode == "packing-fixed":
        if json.loads(raw)["bins"] == []:
            receipt["native"].update(complete_target_certificate=False, counts_by_type=counts(problem, ()))
            return ()
        poses = packing_direct.complete_candidate(problem, k, raw)
        receipt["native"]["complete_target_certificate"] = True
    else:
        poses = packing_knapsack_poses(problem, k, raw)
        # Default native profit equals area. Reconstruct it from the original
        # shapes represented in the untrimmed certificate, before projection.
        areas = []
        for piece in problem.pieces:
            if piece.vertices is None:
                areas.append(math.pi * piece.radius ** 2)
            else:
                xy = piece.vertices
                twice_area = sum(x * v - y * u for (x, y), (u, v) in zip(xy, xy[1:] + xy[:1], strict=True))
                areas.append(float(abs(twice_area) / 2))
        receipt["native"]["certificate_area_profit_estimate"] = math.fsum(areas[p.type_index] for p in poses)
    receipt["native"]["counts_by_type"] = counts(problem, poses)
    return native_engines._zero_angle_half_turns(problem, poses)


def run_external(input_path: Path, *, mode: str, seconds: float, seed: int, work_dir: Path,
                 backend_path: Path, target_k: int | None = None, gap_mm: float | None = None,
                 strip_height_pad_mm: float = 0.125) -> ExternalResult:
    """Execute one native arm and return only reference-verified output bytes."""
    started = monotonic()
    if mode not in MODES or not math.isfinite(seconds) or seconds <= 0 or type(seed) is not int:
        raise ContractError("invalid external mode, budget or seed")
    if target_k is not None and (type(target_k) is not int or target_k <= 0 or mode != "packing-fixed"):
        raise ContractError("target_k must be positive and is only supported for packing-fixed")
    if mode == "packing-fixed" and target_k is None:
        raise ContractError("packing-fixed requires target_k")
    if gap_mm is None:
        gap_mm = 1.0625 if mode == "spyrrow-strip" else 1.0
    if (not math.isfinite(gap_mm) or gap_mm < 1 or not math.isfinite(strip_height_pad_mm)
            or strip_height_pad_mm < 0):
        raise ContractError("invalid native gap or strip height pad")
    input_path = Path(input_path).resolve(strict=True)
    problem = parse(read_bounded_file(input_path, MAX_INPUT_BYTES))
    work_dir = Path(work_dir).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix=f"{mode}-", dir=work_dir))
    receipt_path = folder / "receipt.json"
    deadline = started + seconds
    reserve = min(6.0, max(0.65, seconds * 0.12), seconds * 0.5)
    native_deadline = deadline - reserve
    native_objective, projection = {
        "packing-fixed": ("exact_quota_feasibility", "identity_exact_counts"),
        "packing-knapsack": ("maximize_item_area_profit", "drop_surplus_by_certificate_order"),
        "spyrrow-strip": ("minimize_strip_length", "crop_one_sheet_and_drop_surplus"),
    }[mode]
    receipt = {
        "version": 1, "mode": mode, "input_sha256": problem.source_sha256,
        "problem_digest": problem.problem_digest, "seed": seed, "solver_budget_seconds": seconds,
        "native": {"objective": native_objective}, "projection": {"method": projection},
        "search_gap_mm": gap_mm, "search_wall_mm": 0,
        "nominal_sheet_mm": [problem.L, problem.W], "verification_reserve_seconds": reserve,
        "polygon_angle_domain_degrees": [0, 360], "reflection_enabled": False,
        "circle_representation": "circumscribed_16_gon" if mode == "spyrrow-strip" else "native_disk",
    }
    if mode == "spyrrow-strip":
        receipt["strip_height_pad_mm"] = strip_height_pad_mm
    output = empty_output()
    n = 0
    native_started = verified_at = None
    outcome = "no_proposal"
    try:
        backend = Path(backend_path).resolve(strict=True)
        k = target_k if target_k is not None else judge_model_bounds(problem).upper
        receipt["native"]["supply_kits"] = k
        if k > 0:
            argv = _native_argv(mode, backend, folder, problem, k, seed, gap_mm,
                                strip_height_pad_mm, native_deadline, receipt)
            receipt["adapter_prepare_seconds"] = monotonic() - started
            remaining = native_deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError("native deadline passed before spawn")
            certificate = folder / "backend-result.json"
            snapshot: list[bytes] = []
            stop = Event()
            watcher = None
            if mode.startswith("packing-"):
                watcher = Thread(target=_watch_certificate, args=(certificate, stop, snapshot), daemon=True)
                watcher.start()
            try:
                result = run_invocation(
                    argv, cwd=folder, stdout_path=folder / "native.stdout", stderr_path=folder / "native.stderr",
                    wall_seconds=remaining,
                )
            finally:
                if watcher is not None:
                    stop.set()
                    watcher.join()
            native_started = result.started_at
            receipt["native"]["invocation"] = {**asdict(result), "deadline_met": result.deadline_met}
            # PackingSolver emits incumbents before returning. A fully reaped
            # timeout can still leave a complete, independently checkable file.
            timed_out_certificate = (mode != "spyrrow-strip" and result.status == "timed_out"
                                     and result.cleanup_confirmed and not result.errors)
            clean_exit = (result.status == "exited" and result.returncode == 0
                          and result.deadline_met and not result.errors)
            if (clean_exit or timed_out_certificate) and (certificate.is_file() or snapshot):
                raw = read_bounded_file(certificate, packing_direct.MAX_CERTIFICATE_BYTES) if certificate.is_file() else b""
                receipt["native"]["final_certificate_sha256"] = sha256(raw).hexdigest()
                if timed_out_certificate and not raw.rstrip().endswith(b"\n}"):
                    if snapshot:
                        raw = snapshot[0]
                        (folder / "recovered-certificate.json").write_bytes(raw)
                        receipt["native"]["recovered_pre_timeout_snapshot"] = True
                    else:
                        outcome = "backend_timeout"
                        receipt["native"]["certificate_interrupted"] = True
                        raw = b""
                receipt["native"]["certificate_sha256"] = sha256(raw).hexdigest()
                receipt["native"]["certificate_after_timeout"] = timed_out_certificate
                poses = _read_native(mode, problem, k, raw, receipt) if raw else ()
                if mode == "spyrrow-strip":
                    # Keep time for the common verifier even if many padded y windows differ.
                    now = monotonic()
                    poses = strip_subset(problem, poses, now + max(0, deadline - now) * 0.35)
                elif mode == "packing-knapsack":
                    poses = balanced_subset(problem, poses)
                projected_n = len(poses) // sum(piece.quantity for piece in problem.pieces)
                receipt["projection"]["proposed_kits"] = projected_n
                if projected_n:
                    candidate = serialize(problem, poses)
                    if len(candidate) > MAX_OUTPUT_BYTES:
                        raise ContractError("projection exceeds reference output byte limit")
                    receipt["projection"]["seconds"] = monotonic() - result.finished_at
                    verification_started = monotonic()
                    token = _verify(input_path, folder, candidate, problem, deadline - 0.05)
                    receipt["projection"]["verification_seconds"] = monotonic() - verification_started
                    receipt["projection"]["verification"] = asdict(token)
                    if token.wa_interval is not None:
                        receipt["projection"]["verification"]["wa_interval"] = list(map(str, token.wa_interval))
                    if token.verdict == "VALID" and token.n == projected_n and monotonic() < deadline:
                        output, n = candidate, projected_n
                        verified_at = monotonic()
                        outcome = "committed"
                    else:
                        outcome = "projection_rejected"
            elif not clean_exit:
                outcome = "backend_timeout" if result.status == "timed_out" else "backend_failure"
    except TimeoutError as exc:
        outcome = "solver_timeout"
        receipt["diagnostic"] = str(exc)
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
        outcome = "adapter_failure"
        receipt["diagnostic"] = str(exc)
    receipt.update(outcome=outcome, output_n=n, output_sha256=sha256(output).hexdigest())
    _json(receipt_path, receipt)
    return ExternalResult(output, n, receipt_path, outcome, started, native_started, verified_at)


def _event(name: str, **fields) -> None:
    print(json.dumps({"event": name, **fields}, allow_nan=False, separators=(",", ":")), file=sys.stderr, flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--seconds", required=True, type=float)
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--mode", required=True, choices=MODES)
    parser.add_argument("--anytime", action="store_true", help="Declare a projection arm to the common harness")
    parser.add_argument("--engine", choices=MODES[1:], help="Repeat the projection mode for the common harness")
    parser.add_argument("--backend-path", required=True, type=Path, help="Pinned PackingSolver exe or Spyrrow Python exe")
    parser.add_argument("--target-k", type=int, help="Required exact kit target for packing-fixed")
    parser.add_argument("--gap-mm", type=float, help="Native gap, defaults to 1 for PackingSolver and 1.0625 for Spyrrow")
    parser.add_argument("--strip-height-pad-mm", type=float, default=0.125, help="Pad native Spyrrow height before sheet crop")
    args = parser.parse_args()
    if args.anytime or args.engine is not None:
        if not args.anytime or args.engine != args.mode or args.mode == "packing-fixed":
            parser.error("anytime requires a projection --mode and matching --engine")
    try:
        result = run_external(
            args.input, mode=args.mode, seconds=args.seconds, seed=args.seed, work_dir=args.work_dir,
            backend_path=args.backend_path, target_k=args.target_k, gap_mm=args.gap_mm,
            strip_height_pad_mm=args.strip_height_pad_mm,
        )
    except (OSError, ContractError) as exc:
        parser.error(str(exc))
    if result.native_started_at is not None:
        _event("dispatch", action_id=1, mode=args.mode, at=result.native_started_at,
               elapsed_seconds=result.native_started_at - result.started_at)
    digest = sha256(result.output).hexdigest()
    if result.verified_at is not None:
        _event("verification", action_id=1, outcome="committed", b_before=0, b_after=result.n,
               header={"byte_sha256": digest}, at=result.verified_at,
               elapsed_seconds=result.verified_at - result.started_at)
    sys.stdout.buffer.write(result.output)
    sys.stdout.buffer.flush()
    _event("final", mode=args.mode, n=result.n, byte_sha256=digest, engine_outcome=result.outcome,
           receipt_path=str(result.receipt_path), at=monotonic())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
