"""Experimental movable PackingSolver exact-quota action and replay interface."""

from argparse import ArgumentParser
from bisect import bisect_left
from collections import defaultdict
from dataclasses import asdict, dataclass
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import sys
from tempfile import mkdtemp
from time import monotonic

from .bounds import judge_model_bounds
from .framing import read_bounded_file
from .isolated_verify import _read_token
from .native_engines import _digest
from .packing_direct import MAX_CERTIFICATE_BYTES, RELEASE_COMMIT, complete_candidate, fixed_sheet_instance
from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, empty_output, parse, parse_output, serialize
from .runner import run_invocation
from .v05_external import _event, _isolated_python
from .v06_packing import _Schedule
from .v062_warm_insert import fill_seed

ENGINE = "packing-warm-v062"
CONDITIONED_VARIANTS = ("cold", "full", "selective", "perturbed", "destroy")
INSERTION_VARIANTS = ("random-insert", "geometry-insert")
VARIANTS = CONDITIONED_VARIANTS + INSERTION_VARIANTS
DEFAULT_MEMORY_LIMIT = 512 << 20
MAX_TARGET_PIECES = 4000
PAIR_BYTES_PER_ENTRY_ALLOWANCE = 48
ROUNDTRIP_LIMIT_MM = Fraction(1, 100_000_000)
_NATIVE_STOP_MARGIN_SECONDS = 0.35
_MIN_NATIVE_SECONDS = 0.05


@dataclass(frozen=True, slots=True)
class WarmActionResult:
    output: bytes | None
    n: int
    verified_at: float | None
    outcome: str
    receipt_path: Path
    native_started_at: float | None
    cleanup_confirmed: bool


def _json_bytes(value):
    return (json.dumps(value, allow_nan=False, separators=(",", ":")) + "\n").encode("ascii")


def _certificate(rows):
    items = [{key: row[key] for key in ("id", "x", "y", "angle", "mirror")} for row in rows]
    return _json_bytes({"bins": [{"id": 0, "copies": 1, "items": items}]})


def pair_allowance(pieces):
    if type(pieces) is not int or not 0 < pieces <= MAX_TARGET_PIECES:
        raise ContractError("target exceeds the native piece cap")
    return PAIR_BYTES_PER_ENTRY_ALLOWANCE * (pieces * (pieces + 1) // 2)


def _source_rows(problem, wire, n):
    """Recover proper poses in original item frames and check wire displacement."""
    placements = parse_output(problem, wire)
    rows = []
    for placement in placements:
        i = placement.type_index
        original = problem.pieces[i].vertices
        degrees = 0.0
        if original is None:
            x, y = map(float, placement.center)
            center_x = x
        else:
            placed = placement.vertices
            center_x = float((min(x for x, _ in placed) + max(x for x, _ in placed)) / 2)
            cx = sum(x for x, _ in original) / len(original)
            cy = sum(y for _, y in original) / len(original)
            dot = sum((x - cx) * sx + (y - cy) * sy for (x, y), (sx, sy) in zip(original, placed, strict=True))
            cross = sum((x - cx) * sy - (y - cy) * sx for (x, y), (sx, sy) in zip(original, placed, strict=True))
            if dot == cross == 0:
                raise ContractError("source has no recoverable ordered rotation")
            degrees = math.degrees(math.atan2(cross, dot)) % 360
            if degrees == 360:
                degrees = 0.0
            theta = math.radians(degrees)
            ax, ay = map(float, original[0])
            x, y = map(float, placed[0])
            cosine, sine = math.cos(theta), math.sin(theta)
            x -= cosine * ax - sine * ay
            y -= sine * ax + cosine * ay
        rows.append({"id": i, "x": x, "y": y, "angle": degrees, "mirror": False, "center_x": center_x})

    regenerated = parse_output(problem, serialize(problem, complete_candidate(problem, n, _certificate(rows))))
    original_order = sorted(placements, key=lambda placement: placement.type_index)
    residual = Fraction(0)
    for a, b in zip(original_order, regenerated, strict=True):
        if a.type_index != b.type_index:
            raise ContractError("source piece identity changed in native round trip")
        for original, rebuilt in zip(a.vertices or (a.center,), b.vertices or (b.center,), strict=True):
            residual = max(residual, *(abs(x - y) for x, y in zip(original, rebuilt, strict=True)))
    if residual > ROUNDTRIP_LIMIT_MM:
        raise ContractError("source round trip exceeded 1e-8 mm")
    return rows, float(residual)


def _template(problem, source_rows, gap_mm, wall_mm, *, include_cardinal=False):
    template = json.loads(fixed_sheet_instance(problem, 1, gap_mm=gap_mm, wall_mm=wall_mm))
    by_type = defaultdict(set)
    for row in source_rows:
        by_type[row["id"]].add(row["angle"])
    for i, item in enumerate(template["item_types"]):
        if item["type"] == "polygon":
            angles = by_type[i]
            if include_cardinal or not angles:
                angles.update((0.0, 90.0, 180.0, 270.0))
            item["allowed_rotations"] = [
                {"start": angle, "end": angle, "mirror": False} for angle in sorted(angles)
            ]
    return _json_bytes(template)


def _initial_seed(rows, variant, seed, width, length):
    if variant == "cold":
        return []
    if variant == "full":
        return rows
    if variant == "perturbed":
        rng = random.Random(seed)
        dx, dy = max(1, length * 0.005), max(1, width * 0.005)
        return [dict(row, x=row["x"] + rng.uniform(-dx, dx), y=row["y"] + rng.uniform(-dy, dy)) for row in rows]
    if variant == "selective":
        by_type = defaultdict(list)
        for row in rows:
            by_type[row["id"]].append(row)
        return [
            row for group in by_type.values()
            for row in sorted(group, key=lambda p: p["center_x"])[:(len(group) + 1) // 2]
        ]
    if variant != "destroy":
        raise ContractError("unknown warm seed reduction strategy")
    # Drop the poses closest to a common randomly selected vertical cut.
    cut = random.Random(seed).uniform(0, length)
    destroyed_count = min(len(rows) - 1, max(1, (len(rows) + 3) // 4))
    discarded = set(sorted(range(len(rows)), key=lambda i: abs(rows[i]["center_x"] - cut))[:destroyed_count])
    return [row for i, row in enumerate(rows) if i not in discarded]


def _pose_rows(path):
    return json.loads(read_bounded_file(path, MAX_CERTIFICATE_BYTES))["bins"][0]["items"]


def _retained(submitted, actual):
    # Count each initialized pose at most once, preserving type and orientation.
    by_type = defaultdict(list)
    for row in actual:
        by_type[row["id"]].append(row)
    for group in by_type.values():
        group.sort(key=lambda row: row["x"])
    xs = {i: [row["x"] for row in group] for i, group in by_type.items()}
    consumed = set()
    for row in submitted:
        i = row["id"]
        index = bisect_left(xs.get(i, ()), row["x"] - 1e-7)
        group = by_type[i]
        while index < len(group) and group[index]["x"] <= row["x"] + 1e-7:
            other = group[index]
            key = i, index
            if (key not in consumed and row["mirror"] == other["mirror"]
                    and abs(row["y"] - other["y"]) <= 1e-7
                    and abs(math.remainder(row["angle"] - other["angle"], 360)) <= 1e-8):
                consumed.add(key)
                break
            index += 1
    return len(consumed)


class WarmPackingSolver:
    """The caller owns incumbent state. Sources condition the angles even in cold mode."""

    def __init__(self, input_path, *, backend_path, work_dir, backend_sha256=None,
                 job_affinity_mask=None, memory_limit_bytes=DEFAULT_MEMORY_LIMIT, gap_mm=1, wall_mm=0):
        if ((job_affinity_mask is not None and (type(job_affinity_mask) is not int or job_affinity_mask <= 0))
                or type(memory_limit_bytes) is not int or memory_limit_bytes <= 0):
            raise ContractError("positive Job affinity mask and memory limit required")
        self.backend_path = Path(backend_path).resolve(strict=True)
        actual = _digest(self.backend_path)
        if backend_sha256 is not None and actual != backend_sha256:
            raise ContractError("warm PackingSolver executable digest mismatch")
        self.backend_sha256 = actual
        self.memory_limit_bytes = memory_limit_bytes
        self.job_affinity_mask = job_affinity_mask
        self.gap_mm = gap_mm
        self.wall_mm = wall_mm
        raw = read_bounded_file(Path(input_path), MAX_INPUT_BYTES)
        self.problem = parse(raw)
        self.quantities = tuple(piece.quantity for piece in self.problem.pieces)
        self.upper = judge_model_bounds(self.problem).upper
        root = Path(work_dir).resolve()
        root.mkdir(parents=True, exist_ok=True)
        self.work_dir = Path(mkdtemp(prefix="packing-warm-", dir=root))
        self.input_path = self.work_dir / "problem.json"
        self.input_path.write_bytes(raw)
        self._prepared_source = None

    def _invoke(self, argv, folder, name, deadline, receipt):
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError("child deadline reached before launch")
        result = run_invocation(
            argv, cwd=folder, stdout_path=folder / f"{name}.stdout",
            stderr_path=folder / f"{name}.stderr", wall_seconds=remaining,
            job_memory_limit_bytes=self.memory_limit_bytes, job_affinity_mask=self.job_affinity_mask,
            sample_working_set=True,
        )
        receipt[f"{name}_invocation"] = asdict(result) | {"deadline_met": result.deadline_met}
        receipt["cleanup_confirmed"] &= result.cleanup_confirmed
        return result

    def _verify(self, folder, name, raw, deadline, receipt, *, target=None):
        path = folder / f"{name}.r07.json"
        path.write_bytes(raw)
        argv = _isolated_python(Path(sys.executable), "isolated_verify", "main")
        result = self._invoke([*argv, str(self.input_path), str(path)], folder, name, deadline, receipt)
        if not _exited(result, 0):
            return None
        token = _read_token(folder / f"{name}.stdout")
        if token.byte_sha256 != sha256(raw).hexdigest() or token.problem_digest != self.problem.problem_digest:
            raise ContractError("isolated verifier token digest mismatch")
        if token.verdict != "VALID" or (target is not None and token.n != target):
            return None
        return token

    def prepare_source(self, source: bytes, *, deadline: float) -> Path:
        """Independently verify one exact source before a block of conditioned actions."""
        if type(source) is not bytes or not 0 < len(source) <= MAX_OUTPUT_BYTES or not math.isfinite(deadline):
            raise ContractError("invalid source or source verification deadline")
        folder = Path(mkdtemp(prefix="source-", dir=self.work_dir))
        started = monotonic()
        source_digest = sha256(source).hexdigest()
        receipt = {
            "problem_digest": self.problem.problem_digest, "source_sha256": source_digest,
            "started_at": started, "deadline": deadline, "cleanup_confirmed": True,
        }
        token = self._verify(folder, "source", source, deadline, receipt)
        approved = token is not None and token.n > 0 and monotonic() < deadline
        receipt.update(ended_at=monotonic(), source_n=token.n if approved else None)
        path = folder / "receipt.json"
        raw_receipt = _json_bytes(receipt)
        path.write_bytes(raw_receipt)
        if not approved:
            raise ContractError(f"exact source verification did not complete with a positive VALID quota: {path}")
        self._prepared_source = (source_digest, token.n, str(path), sha256(raw_receipt).hexdigest())
        return path

    def run_action(self, *, target_k, seed, deadline, variant="cold", source=None,
                   slices=1, persistent=False, native_seconds=None, remember_output=False):
        """Dispatch one bounded attempt or a same-target sliced batch in a Job."""
        started = monotonic()
        if (type(target_k) is not int or not 0 < target_k <= self.upper or type(seed) is not int
                or not math.isfinite(deadline) or variant not in VARIANTS
                or type(slices) is not int or not 1 <= slices <= 64
                or type(persistent) is not bool or type(remember_output) is not bool
                or (native_seconds is not None and not 0 < native_seconds <= 3600)):
            raise ContractError("invalid warm PackingSolver action")
        folder = Path(mkdtemp(prefix="action-", dir=self.work_dir))
        receipt = {
            "version": 1, "engine": ENGINE, "variant": variant, "target_k": target_k,
            "problem_digest": self.problem.problem_digest, "input_sha256": self.problem.source_sha256,
            "native_source_commit": RELEASE_COMMIT, "backend_sha256": self.backend_sha256,
            "seed": seed, "deadline": deadline, "started_at": started, "cleanup_confirmed": True,
            "requested_slices": slices, "persistent": persistent, "requested_native_seconds": native_seconds,
            "memory_limit_bytes": self.memory_limit_bytes, "job_affinity_mask": self.job_affinity_mask,
        }
        output = None
        verified_at = None
        try:
            current = _Action(self, folder, receipt, deadline, target_k, seed)
            output, outcome = current.run(variant, source, slices, persistent, native_seconds)
            if output is not None:
                verified_at = monotonic()
                if verified_at >= deadline:
                    output, outcome, verified_at = None, "action_timeout", None
        except TimeoutError as exc:
            outcome = "action_timeout"
            receipt["diagnostic"] = str(exc)
        except (ContractError, OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError) as exc:
            outcome = "adapter_failure"
            receipt["diagnostic"] = str(exc)
        n = target_k if output is not None else 0
        receipt.update(n=n, outcome=outcome, verified_at=verified_at, ended_at=monotonic(),
                       output_sha256=sha256(output).hexdigest() if output is not None else None)
        path = folder / "receipt.json"
        receipt_bytes = _json_bytes(receipt)
        path.write_bytes(receipt_bytes)
        if remember_output and output is not None and receipt["cleanup_confirmed"]:
            self._prepared_source = (receipt["output_sha256"], n, str(path), sha256(receipt_bytes).hexdigest())
        return WarmActionResult(output, n, verified_at, outcome, path,
                                receipt.get("native_invocation", {}).get("started_at"),
                                receipt["cleanup_confirmed"])


def _exited(result, code):
    return (result.status == "exited" and result.returncode == code and result.deadline_met
            and result.cleanup_confirmed and not result.errors)


class _Action:
    def __init__(self, solver, folder, receipt, deadline, target, seed):
        self.solver = solver
        self.folder = folder
        self.receipt = receipt
        self.deadline = deadline
        self.target = target
        self.seed = seed

    def run(self, variant, source, slices, persistent, native_seconds):
        final_reserve = min(6.0, max(0.65, (self.deadline - self.receipt["started_at"]) * 0.15))
        output, outcome = self.search(variant, source, slices, persistent, native_seconds,
                                      native_end=self.deadline - final_reserve)
        if output is None:
            return None, outcome
        token = self.solver._verify(self.folder, "candidate", output, self.deadline, self.receipt, target=self.target)
        if token is None:
            return None, "candidate_rejected"
        return output, "verified_target"

    def _prepare_source(self, source, native_end):
        if source is None:
            return []
        if type(source) is not bytes or len(source) > MAX_OUTPUT_BYTES:
            return None
        solver, receipt = self.solver, self.receipt
        receipt["source_sha256"] = sha256(source).hexdigest()
        prepared = solver._prepared_source
        if prepared is not None and prepared[0] == receipt["source_sha256"]:
            _, source_n, path, receipt_digest = prepared
            receipt.update(prepared_source_receipt=path, prepared_source_receipt_sha256=receipt_digest)
        else:
            token = solver._verify(self.folder, "source", source, native_end, receipt)
            source_n = token.n if token is not None else 0
        if not 0 < source_n < self.target:
            return None
        start = monotonic()
        rows, residual = _source_rows(solver.problem, source, source_n)
        receipt.update(source_n=source_n, source_poses=len(rows), source_roundtrip_max_mm=residual,
                       source_conversion_seconds=monotonic() - start)
        return rows

    def _action_template(self, rows):
        solver = self.solver
        return _template(solver.problem, rows, solver.gap_mm, solver.wall_mm)

    def _action_seed(self, rows, variant, native_end):
        solver = self.solver
        if variant not in INSERTION_VARIANTS:
            return _initial_seed(rows, variant, self.seed, solver.problem.W, solver.problem.L)
        insertion_end = min(monotonic() + 0.2, native_end - 0.45)
        submitted = fill_seed(solver.problem, rows, target_k=self.target, variant=variant, seed=self.seed,
                              deadline=insertion_end, gap=solver.gap_mm, wall=solver.wall_mm)
        self.receipt["preinserted_poses"] = len(submitted) - len(rows)
        return submitted

    def search(self, variant, source, slices, persistent, native_seconds, *, native_end):
        """Return a quota-exact wire projection after the native Job has drained."""
        solver, folder, receipt = self.solver, self.folder, self.receipt
        pieces = self.target * sum(solver.quantities)
        pair_limit = solver.memory_limit_bytes // 2
        receipt["pieces"] = pieces
        if pieces > MAX_TARGET_PIECES or pair_allowance(pieces) > pair_limit:
            return None, "pair_memory_guard"
        receipt["pair_allowance_bytes"] = pair_allowance(pieces)
        if variant != "cold" and source is None:
            return None, "source_required"
        rows = self._prepare_source(source, native_end)
        if rows is None:
            return None, "source_invalid"
        start = monotonic()
        template = self._action_template(rows)
        (folder / "template.json").write_bytes(template)
        receipt["template_sha256"] = sha256(template).hexdigest()
        submitted = self._action_seed(rows, variant, native_end)
        receipt["requested_seed_poses"] = len(submitted)
        if submitted:
            native_seed = _certificate(submitted)
            (folder / "seed.json").write_bytes(native_seed)
            receipt["native_seed_sha256"] = sha256(native_seed).hexdigest()
        receipt["template_and_seed_staging_seconds"] = monotonic() - start
        budget = native_end - monotonic() - _NATIVE_STOP_MARGIN_SECONDS
        if native_seconds is not None:
            if budget < native_seconds:
                return None, "insufficient_native_time"
            budget = native_seconds
        if budget < _MIN_NATIVE_SECONDS:
            return None, "insufficient_native_time"
        request = {
            "operation": "search", "quantities": solver.quantities, "target_k": self.target,
            "pair_limit": pair_limit, "slices": slices, "persistent": persistent,
            "seconds": min(budget, 3600), "seed": self.seed % (1 << 64), "import": bool(submitted),
        }
        receipt["native_budget_seconds"] = request["seconds"]
        (folder / "request.json").write_bytes(_json_bytes(request))
        result = solver._invoke([str(solver.backend_path)], folder, "native", native_end, receipt)
        if not _exited(result, 0):
            return None, "native_job_failed"
        start = monotonic()
        profile = json.loads(read_bounded_file(folder / "native.stdout", 1 << 20))
        receipt["native_profile"] = profile
        if profile["submitted_seed_poses"] != len(submitted) or profile["pieces"] != pieces:
            raise ContractError("native quota or seed count disagrees with request")
        if submitted:
            initial = _pose_rows(folder / "initial.json")
            receipt.update(initial_poses=len(initial), submitted_poses_retained=_retained(submitted, initial),
                           original_poses_retained_initial=_retained(rows, initial))
        receipt["native_profile_readback_seconds"] = monotonic() - start
        if not profile["candidate"]:
            return None, "no_proposal"
        start = monotonic()
        certificate = folder / "certificate.json"
        native_raw = read_bounded_file(certificate, MAX_CERTIFICATE_BYTES)
        receipt["native_certificate_sha256"] = sha256(native_raw).hexdigest()
        if submitted:
            receipt["original_poses_retained_final"] = _retained(rows, json.loads(native_raw)["bins"][0]["items"])
        output = serialize(solver.problem, complete_candidate(solver.problem, self.target, native_raw))
        receipt["proposal_projection_seconds"] = monotonic() - start
        return output, "projected"


def scan(solver, *, seed, deadline, started, variant, slices, persistent):
    schedule = _Schedule(solver.upper, min(2, solver.upper), variant="auto", first_kernel="auto", growth="bound")
    current = None
    action_id = 0
    while schedule.target > schedule.best:
        dispatched = monotonic()
        allowance = min(schedule.allowance(), deadline - dispatched - 0.35)
        if allowance < 1.9:
            break
        action_id += 1
        chosen = "cold" if current is None else variant
        target = schedule.target
        cutoff = dispatched + allowance
        _event("dispatch", engine=ENGINE, action_id=action_id, target_k=target, variant=chosen, at=dispatched,
               allocation_seconds=allowance, source_present=current is not None, seed=seed + action_id - 1)
        action = solver.run_action(target_k=target, seed=seed + action_id - 1, deadline=cutoff, variant=chosen,
                                   source=current, slices=slices, persistent=persistent, remember_output=True)
        accepted = (
            action.output is not None and action.cleanup_confirmed and action.n == target
            and action.verified_at is not None and dispatched <= action.verified_at < cutoff
            and monotonic() < deadline - 0.35
        )
        if accepted:
            current = action.output
            _event("verification", action_id=action_id, outcome="committed", b_before=schedule.best,
                   b_after=action.n, at=action.verified_at, elapsed_seconds=action.verified_at - started,
                   header={"byte_sha256": sha256(current).hexdigest()})
        now = monotonic()
        _event("action_outcome", engine=ENGINE, action_id=action_id, outcome=action.outcome,
               gain=target - schedule.best if accepted else 0, cleanup_confirmed=action.cleanup_confirmed,
               receipt_path=str(action.receipt_path), seconds=now - dispatched, at=now)
        if not action.cleanup_confirmed:
            return current or empty_output(), schedule.best, False
        schedule.record(accepted)
    return current or empty_output(), schedule.best, True


def main(argv=None):
    started = monotonic()
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--backend-path", type=Path, required=True)
    parser.add_argument("--backend-sha256", help="optional pinned binary digest")
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--job-affinity-mask", type=lambda value: int(value, 0))
    parser.add_argument("--memory-limit-bytes", type=int, default=DEFAULT_MEMORY_LIMIT)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--target-k", type=int)
    mode.add_argument("--anytime", action="store_true")
    parser.add_argument("--engine", choices=(ENGINE,))
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--variant", choices=VARIANTS, default="cold")
    parser.add_argument("--source", type=Path)
    parser.add_argument("--slices", type=int, default=1)
    parser.add_argument("--persistent", action="store_true")
    args = parser.parse_args(argv)
    if not math.isfinite(args.seconds) or args.seconds <= 0 or args.anytime != bool(args.engine):
        parser.error("a positive finite budget is required, and --engine is paired with --anytime")
    if args.anytime and args.source is not None:
        parser.error("anytime builds its own incumbent within the measured budget")
    deadline = started + args.seconds
    solver = WarmPackingSolver(
        args.input, backend_path=args.backend_path, backend_sha256=args.backend_sha256,
        work_dir=args.work_dir, job_affinity_mask=args.job_affinity_mask,
        memory_limit_bytes=args.memory_limit_bytes,
    )
    if args.anytime:
        raw, n, cleanup = scan(solver, seed=args.seed, deadline=deadline, started=started, variant=args.variant,
                               slices=args.slices, persistent=args.persistent)
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
        _event("final", engine=ENGINE, n=n, byte_sha256=sha256(raw).hexdigest(), cleanup_confirmed=cleanup,
               engine_outcome="committed" if n else "no_proposal", at=monotonic())
        return 0 if cleanup else 2
    source = read_bounded_file(args.source, MAX_OUTPUT_BYTES) if args.source else None
    result = solver.run_action(target_k=args.target_k, seed=args.seed, deadline=deadline, variant=args.variant,
                               source=source, slices=args.slices, persistent=args.persistent)
    print(json.dumps({"event": "warm_action", "outcome": result.outcome, "n": result.n,
                      "receipt": str(result.receipt_path), "at": result.verified_at}), file=sys.stderr)
    sys.stdout.buffer.write(result.output if result.output is not None else empty_output())
    return 0 if result.cleanup_confirmed else 1


if __name__ == "__main__":
    raise SystemExit(main())
