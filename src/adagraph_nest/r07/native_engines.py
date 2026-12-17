"""Cold adapters for the pinned Windows D2 and D3 backends.

The PackingSolver CLI exposes no initial-certificate input. Spyrrow accepts
a same-target solution object produced by its solver, but rejects partial
demand and exposes no constructor for importing an external pose layout.
By default both profiles check returned poses on the original 1 mm,
zero-inset sheet. D2 can explicitly fall back to the unchanged local byte
verifier after a strict-pose rejection.

Each call preserves its input, available native result, logs, and receipt in
a new subdirectory of the caller sandbox. An empty result conveys no
feasibility proof.
"""

from dataclasses import asdict, replace
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
from tempfile import mkdtemp
from time import monotonic

from . import packing_direct
from .problem import ContractError, Pose, Problem, serialize
from .runner import run_invocation
from .search_geometry import SearchGeometry
from .state import GeometryPolicy, snapshot
from .strip_crop import StripInterval, best_window
from .verifier import verify_bytes

JOB_MEMORY_BYTES = 512 << 20
SPYRROW_VERSION = "0.10.0"
SPYRROW_BINARY_SHA256 = "6073b900ba17a4f5daeb6b3adf5998a62158750ef9533af99378f7c530c69229"
# Exact binary fractions keep the proposal settings auditable in both backends.
_PROFILES_MM = {"strict": (1.0, 0.0), "slack": (1.0625, 0.0625)}


class _Expired(Exception):
    pass


def _check_deadline(deadline: float) -> None:
    if monotonic() >= deadline:
        raise _Expired


def _json_file(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def _digest(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sheet_policy(problem: Problem) -> GeometryPolicy:
    return GeometryPolicy("sheet", (0, 0, problem.L, problem.W), gap_mm=1, wall_mm=0)


def _strict_sheet(problem: Problem, poses: tuple[Pose, ...], deadline: float) -> bool:
    geometry = SearchGeometry(problem, _sheet_policy(problem))
    shapes = []
    for pose in poses:
        _check_deadline(deadline)
        shape = geometry.transformed(pose)
        if geometry.wall(shape) != "COMPATIBLE":
            return False
        shapes.append(shape)
    # Closed gap equality is allowed. Outward boxes can safely exclude distant pairs.
    active = []
    for shape in sorted(shapes, key=lambda shape: shape.bbox[0]):
        active = [other for other in active if other.bbox[2] + 1 > shape.bbox[0]]
        for other in active:
            _check_deadline(deadline)
            if geometry.relation(other, shape) != "COMPATIBLE":
                return False
        active.append(shape)
    _check_deadline(deadline)
    return True


def _fit_window(
    problem: Problem, poses: tuple[Pose, ...], deadline: float, *,
    crop: bool, wall_mm: Fraction = Fraction(), retained_y_only: bool = False,
) -> tuple[Pose, ...]:
    if not poses:
        return ()
    geometry = SearchGeometry(problem, _sheet_policy(problem))
    boxes = []
    for pose in poses:
        _check_deadline(deadline)
        boxes.append(geometry.transformed(pose).bbox)
    if not retained_y_only:
        bottom = min(box[1] for box in boxes)
        top = max(box[3] for box in boxes)
        if top - bottom > problem.W - 2 * wall_mm:
            return ()
    if crop:
        quotas = tuple(piece.quantity for piece in problem.pieces)
        intervals = tuple(
            StripInterval(pose.type_index, box[0], box[2])
            for pose, box in zip(poses, boxes, strict=True)
        )
        window = best_window(intervals, quotas, Fraction(problem.L) - 2 * wall_mm)
        _check_deadline(deadline)
        if not window.kit_count:
            return ()
        remaining = [window.kit_count * quota for quota in quotas]
        indices = []
        for index in window.selected_indices:
            i = poses[index].type_index
            if remaining[i]:
                indices.append(index)
                remaining[i] -= 1
    else:
        indices = range(len(poses))
    if retained_y_only:
        bottom = min(boxes[index][1] for index in indices)
        top = max(boxes[index][3] for index in indices)
        if top - bottom > problem.W - 2 * wall_mm:
            return ()
    left = min(boxes[index][0] for index in indices)
    right = max(boxes[index][2] for index in indices)
    if right - left > problem.L:
        return ()
    # Place the retained extents midway within the available translation intervals.
    dx = (problem.L - right - left) / 2
    dy = (problem.W - top - bottom) / 2
    shifted = []
    for index in indices:
        _check_deadline(deadline)
        pose = poses[index]
        shifted.append(replace(
            pose,
            anchor_x_mm=float(Fraction(pose.anchor_x_mm) + dx),
            anchor_y_mm=float(Fraction(pose.anchor_y_mm) + dy),
        ))
    candidate = tuple(shifted)
    return candidate if _strict_sheet(problem, candidate, deadline) else ()


def crop_d3(
    problem: Problem, strip_poses: tuple[Pose, ...], *, deadline: float,
    retained_y_only: bool = False,
) -> tuple[Pose, ...]:
    """Try the best closed x window for the original strip extents.

    By default all input poses must share a feasible y shift. With
    retained_y_only, only the quota-trimmed subset must share that shift.
    Returned poses always pass the strict sheet policy. The sweep ranks
    windows by counts on enclosing extents and tries one window.
    """
    if not math.isfinite(deadline):
        return ()
    try:
        _check_deadline(deadline)
        strip_poses = snapshot(
            problem, _sheet_policy(problem), strip_poses, target_k=0, action_id="d3-crop",
        ).poses
        return _fit_window(problem, strip_poses, deadline, crop=True, retained_y_only=retained_y_only)
    except (ContractError, _Expired):
        return ()


def _zero_angle_half_turns(problem: Problem, poses: tuple[Pose, ...]) -> tuple[Pose, ...]:
    # A native half-turn maps a centrally symmetric polygon onto a translated
    # copy of itself. Zero radians preserves exact contacts in the canonical
    # binary64 pose on these shapes.
    offsets = {}
    for i in {pose.type_index for pose in poses if pose.theta_rad == math.pi}:
        vertices = problem.pieces[i].vertices
        if vertices is None or len(vertices) % 2:
            continue
        half = len(vertices) // 2
        ax, ay = vertices[0]
        bx, by = vertices[half]
        if all(x + u == ax + bx and y + v == ay + by
               for (x, y), (u, v) in zip(vertices[:half], vertices[half:], strict=True)):
            offsets[i] = bx - ax, by - ay
    normalized = []
    for pose in poses:
        if pose.theta_rad == math.pi and pose.type_index in offsets:
            dx, dy = offsets[pose.type_index]
            pose = replace(
                pose, theta_rad=0.0,
                anchor_x_mm=float(Fraction(pose.anchor_x_mm) - dx),
                anchor_y_mm=float(Fraction(pose.anchor_y_mm) - dy),
            )
        normalized.append(pose)
    return tuple(normalized)


def _circle_proxy(radius: int) -> list[tuple[float, float]]:
    """Return a convex, circumscribed proxy even after binary32 ingestion."""
    sides = 16
    outer_radius = 1.00001 * radius / math.cos(math.pi / sides)
    vertices = [
        struct.unpack("<ff", struct.pack("<ff", outer_radius * math.cos(angle), outer_radius * math.sin(angle)))
        for angle in (math.tau * i / sides for i in range(sides))
    ]
    points = [(Fraction(x), Fraction(y)) for x, y in vertices]
    for a, b in zip(points, points[1:] + points[:1], strict=True):
        dx, dy = b[0] - a[0], b[1] - a[1]
        det = a[0] * b[1] - a[1] * b[0]
        if det <= 0 or det**2 < radius**2 * (dx**2 + dy**2):
            raise ContractError("D3 proxy side fails disk containment")
        if any(dx * (y - a[1]) - dy * (x - a[0]) < 0 for x, y in points):
            raise ContractError("D3 proxy is not convex")
    return vertices


def _d3_input(
    problem: Problem, k: int, seed: int, seconds: int, *, gap_mm: float, wall_mm: float,
) -> dict:
    items = []
    for i, piece in enumerate(problem.pieces):
        if piece.vertices is None:
            shape = _circle_proxy(piece.radius)
            orientations = [0]
        else:
            ax, ay = piece.vertices[0]
            shape = [(float(x - ax), float(y - ay)) for x, y in piece.vertices]
            orientations = None
        items.append({
            "id": str(i), "shape": shape, "demand": k * piece.quantity,
            "allowed_orientations": orientations, "reflection_axis": None,
        })
    return {
        # The pinned backend couples the container offset to the separation.
        # Apply the nominal compensation, then check actual extents in the crop.
        "height_mm": problem.W + 2 * (gap_mm - wall_mm),
        "items": items,
        "config": {
            "min_items_separation": gap_mm,
            "num_workers": 1,
            "poly_simpl_tolerance": None,
            "seed": seed,
            "total_computation_time": seconds,
        },
    }


def _spyrrow_child() -> None:
    """Run from the backend interpreter inside the measured Windows job."""
    from importlib import metadata

    distribution = metadata.distribution("spyrrow")
    extension = Path(distribution.locate_file("spyrrow/spyrrow.cp313-win_amd64.pyd")).resolve()
    if distribution.version != SPYRROW_VERSION or _digest(extension) != SPYRROW_BINARY_SHA256:
        raise RuntimeError("D3 Spyrrow artifact does not match the pin")
    import spyrrow

    if Path(spyrrow.spyrrow.__file__).resolve() != extension:
        raise RuntimeError("D3 loaded a different Spyrrow extension")
    data = json.loads(Path("instance.json").read_bytes())
    items = []
    for item in data["items"]:
        item["shape"] = [tuple(point) for point in item["shape"]]
        items.append(spyrrow.Item(**item))
    instance = spyrrow.StripPackingInstance("r07-d3", data["height_mm"], items)
    solution = instance.solve(spyrrow.StripPackingConfig(**data["config"]))
    _json_file(Path("backend-result.json"), {
        "spyrrow_version": SPYRROW_VERSION,
        "extension_sha256": SPYRROW_BINARY_SHA256,
        "native_width_mm": solution.width,
        "placements": [
            {
                "id": item.id, "translation": item.translation, "rotation": item.rotation,
                "reflected": item.reflected,
            }
            for item in solution.placed_items
        ],
    })


def _d3_candidate(problem: Problem, target_k: int, raw: bytes) -> tuple[Pose, ...]:
    data = json.loads(raw)
    placements = data["placements"]
    ids = {str(i): i for i in range(len(problem.pieces))}
    expected = [target_k * piece.quantity for piece in problem.pieces]
    if type(placements) is not list or len(placements) != sum(expected):
        raise ContractError("D3 returned incomplete target counts")
    poses = []
    for j, record in enumerate(placements):
        i = ids[record["id"]]
        if record["reflected"] is not False or expected[i] <= 0:
            raise ContractError("D3 returned a reflected placement or excess copies")
        x, y = record["translation"]
        degrees = record["rotation"]
        if any(type(value) not in (int, float) or not math.isfinite(value) for value in (x, y, degrees)):
            raise ContractError("invalid D3 pose")
        theta = math.radians(degrees % 360) % math.tau if problem.pieces[i].vertices is not None else 0.0
        poses.append(Pose(f"d3-{j}", i, float(x), float(y), theta, f"Spyrrow@{SPYRROW_VERSION}"))
        expected[i] -= 1
    return tuple(poses)


def _run_native(
    problem: Problem, *, engine: str, target_k: int, deadline: float, seed: int,
    source: tuple[Pose, ...], sandbox: Path, backend_path: Path, profile: str,
    allow_verifier_fallback: bool = False, retained_y_only: bool = False,
) -> tuple[Pose, ...]:
    sandbox = Path(sandbox).resolve()
    sandbox.mkdir(parents=True, exist_ok=True)
    attempt = Path(mkdtemp(prefix=f"{engine}-", dir=sandbox))
    receipt = {
        "engine": engine, "mode": "cold", "profile": profile, "target_k": target_k,
        "deadline": deadline if math.isfinite(deadline) else None, "seed": seed,
        "source_pose_count": len(source), "returned_k": 0, "problem_digest": problem.problem_digest,
    }
    if engine == "d3":
        receipt["continuation"] = {
            "typed_same_target": "supported_inside_backend_process",
            "external_poses": "unsupported_by_adapter",
            "checkpoint_resume": "unsupported_by_adapter",
            "used": False,
        }
    try:
        if not isinstance(profile, str) or profile not in _PROFILES_MM:
            receipt["outcome"] = "unsupported_profile"
            return ()
        gap_mm, wall_mm = _PROFILES_MM[profile]
        receipt["search_policy"] = {"gap_mm": gap_mm, "wall_mm": wall_mm}
        receipt["acceptance_policy"] = {
            "gap_mm": 1, "wall_mm": 0, "geometry_policy_digest": _sheet_policy(problem).digest,
            "scope": "original_sheet_poses",
        }
        if allow_verifier_fallback:
            receipt["acceptance_policy"]["local_byte_verifier_fallback"] = True
        if type(target_k) is not int or target_k <= 0 or not math.isfinite(deadline):
            raise ContractError("invalid native target or deadline")
        if source:
            receipt["outcome"] = "unsupported_pose_seed"
            return ()
        _check_deadline(deadline)
        if backend_path is None:
            raise ContractError("missing backend executable path")
        backend = Path(backend_path).resolve(strict=True)
        instance = attempt / "instance.json"
        output = attempt / "backend-result.json"
        seconds = deadline - monotonic()
        # Leave part of the absolute budget for parsing and strict geometry after the native job.
        reserve = min(1.0, seconds / 5)
        native_deadline = deadline - reserve
        if engine == "d2":
            binary_sha = _digest(backend)
            receipt["backend_sha256"] = binary_sha
            if binary_sha != packing_direct.WINDOWS_BINARY_SHA256:
                raise ContractError("D2 PackingSolver executable does not match the pin")
            instance.write_bytes(packing_direct.fixed_sheet_instance(
                problem, target_k, gap_mm=gap_mm, wall_mm=wall_mm,
            ))
            seed = seed % (1 << 31)
            seconds = max(0.001, native_deadline - monotonic() - 0.25)
            argv = [
                str(backend), "--input", str(instance), "--certificate", str(output),
                "--time-limit", f"{seconds:.6f}", "--seed", str(seed), "--verbosity-level", "1",
            ]
        else:
            seed = seed % (1 << 64)
            seconds = math.floor(native_deadline - monotonic() - 0.35)
            if seconds < 1:
                # Spyrrow accepts only whole seconds. An undersized final lease
                # cannot fund one search second plus startup and child cleanup.
                receipt["outcome"] = "insufficient_backend_budget"
                return ()
            data = _d3_input(problem, target_k, seed, seconds, gap_mm=gap_mm, wall_mm=wall_mm)
            _json_file(instance, data)
            receipt["backend_version"] = SPYRROW_VERSION
            receipt["expected_backend_sha256"] = SPYRROW_BINARY_SHA256
            receipt["strip_mapping"] = {
                "backend_config": data["config"], "native_height_mm": data["height_mm"],
                "nominal_backend_wall_offset_mm": gap_mm,
                "original_crop_width_mm": problem.L - 2 * wall_mm,
                "original_crop_height_mm": problem.W - 2 * wall_mm,
            }
            if retained_y_only:
                receipt["strip_mapping"]["vertical_fit_scope"] = "retained_poses"
            package_root = Path(__file__).resolve().parents[2]
            argv = [
                str(backend), "-I", "-c",
                "import sys; sys.path.insert(0, sys.argv[1]); "
                "from adagraph_nest.r07.native_engines import _spyrrow_child; _spyrrow_child()",
                str(package_root),
            ]
        receipt["backend_seed"] = seed
        receipt["backend_input_sha256"] = _digest(instance)
        remaining = native_deadline - monotonic()
        if remaining <= 0:
            raise _Expired
        result = run_invocation(
            argv, cwd=attempt, stdout_path=attempt / "stdout.log", stderr_path=attempt / "stderr.log",
            wall_seconds=remaining, job_memory_limit_bytes=JOB_MEMORY_BYTES,
        )
        receipt["invocation"] = {**asdict(result), "deadline_met": result.deadline_met}
        if result.status == "timed_out":
            receipt["outcome"] = "backend_timeout"
            return ()
        if result.status != "exited" or result.returncode != 0 or not result.deadline_met:
            receipt["outcome"] = "backend_failure"
            return ()
        _check_deadline(deadline)
        with output.open("rb") as stream:
            raw = stream.read(packing_direct.MAX_CERTIFICATE_BYTES + 1)
        if len(raw) > packing_direct.MAX_CERTIFICATE_BYTES:
            raise ContractError("native output exceeds the certificate byte cap")
        if engine == "d2":
            original = packing_direct.complete_candidate(problem, target_k, raw)
            poses = _zero_angle_half_turns(problem, original)
            if not _strict_sheet(problem, poses, deadline):
                poses = _fit_window(problem, poses, deadline, crop=False)
            if not poses and allow_verifier_fallback:
                _check_deadline(deadline)
                verified = verify_bytes(problem, serialize(problem, original))
                _check_deadline(deadline)
                receipt["local_byte_verification"] = asdict(verified)
                if verified.wa_interval is not None:
                    receipt["local_byte_verification"]["wa_interval"] = list(map(str, verified.wa_interval))
                if verified.verdict == "VALID" and verified.n == target_k:
                    poses = original
                    receipt["candidate_acceptance"] = "local_byte_verifier"
        else:
            strip = _d3_candidate(problem, target_k, raw)
            receipt["backend_sha256"] = SPYRROW_BINARY_SHA256
            poses = _fit_window(problem, strip, deadline, crop=True, wall_mm=Fraction(wall_mm),
                                retained_y_only=retained_y_only)
        if not poses:
            receipt["outcome"] = "no_strict_sheet_candidate"
            return ()
        _json_file(attempt / "candidate.json", [asdict(pose) for pose in poses])
        _check_deadline(deadline)
        receipt["returned_k"] = len(poses) // sum(piece.quantity for piece in problem.pieces)
        receipt["outcome"] = "candidate"
    except _Expired:
        receipt["outcome"] = "deadline_expired"
        return ()
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError) as exc:
        receipt["outcome"] = "adapter_failure"
        receipt["diagnostic"] = str(exc)
        return ()
    finally:
        _json_file(attempt / "receipt.json", receipt)
    if monotonic() >= deadline:
        receipt.update(outcome="deadline_expired", returned_k=0)
        _json_file(attempt / "receipt.json", receipt)
        return ()
    return poses


def run_d2(
    problem: Problem, *, target_k: int, deadline: float, seed: int,
    source: tuple[Pose, ...] = (), sandbox: Path, backend_path: Path, profile: str = "strict",
    allow_verifier_fallback: bool = False,
) -> tuple[Pose, ...]:
    """Return a complete native proposal or (). Opt in to local-byte fallback."""
    return _run_native(
        problem, engine="d2", target_k=target_k, deadline=deadline, seed=seed,
        source=source, sandbox=sandbox, backend_path=backend_path, profile=profile,
        allow_verifier_fallback=allow_verifier_fallback,
    )


def run_d3(
    problem: Problem, *, target_k: int, deadline: float, seed: int,
    source: tuple[Pose, ...] = (), sandbox: Path, backend_path: Path, profile: str = "strict",
    retained_y_only: bool = False,
) -> tuple[Pose, ...]:
    """Run pinned Spyrrow cold and return complete sheet kits up to target_k or ()."""
    return _run_native(
        problem, engine="d3", target_k=target_k, deadline=deadline, seed=seed,
        source=source, sandbox=sandbox, backend_path=backend_path, profile=profile,
        retained_y_only=retained_y_only,
    )
