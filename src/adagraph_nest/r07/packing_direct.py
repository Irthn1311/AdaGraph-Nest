"""D2 instance and certificate conversion for the probed PackingSolver release."""

from collections import Counter
import json
import math

from .problem import ContractError, Pose, Problem

RELEASE_COMMIT = "43062ab1acda30b605fb406e0318a6a2eee1dbb0"
WINDOWS_BINARY_SHA256 = "1d587164dc6c10d5e673da7c1c261eb24b26952d4e96c7f705a933efa0409014"
MAX_CERTIFICATE_BYTES = 16 << 20


def fixed_sheet_instance(
    problem: Problem, k: int, *, gap_mm: float = 1, wall_mm: float = 0,
) -> bytes:
    if type(k) is not int or k <= 0:
        raise ContractError("D2 requires a positive kit target")
    if not math.isfinite(gap_mm) or gap_mm < 1 or not math.isfinite(wall_mm) or wall_mm < 0:
        raise ContractError("invalid D2 search policy")
    items = []
    for piece in problem.pieces:
        if piece.vertices is None:
            shape = {"type": "circle", "radius": piece.radius}
        else:
            shape = {
                "type": "polygon",
                "vertices": [{"x": float(x), "y": float(y)} for x, y in piece.vertices],
                "allowed_rotations": [{"start": 0, "end": 360, "mirror": False}],
            }
        items.append({"copies": k * piece.quantity, **shape})
    return json.dumps({
        "objective": "feasibility",
        "parameters": {"item_item_minimum_spacing": gap_mm},
        "bin_types": [{
            "type": "rectangle", "width": problem.L, "height": problem.W, "copies": 1,
            "item_bin_minimum_spacing": wall_mm,
        }],
        "item_types": items,
    }, allow_nan=False, separators=(",", ":")).encode("ascii")


def complete_candidate(problem: Problem, k: int, certificate: bytes) -> tuple[Pose, ...]:
    """Import complete cold-target proposals, using original shapes and explicit pose transforms."""
    if type(k) is not int or k <= 0 or len(certificate) > MAX_CERTIFICATE_BYTES:
        raise ContractError("bad D2 target or certificate size")
    try:
        data = json.loads(certificate)
        bins = data["bins"]
        if type(bins) is not list or len(bins) != 1:
            raise ContractError("D2 certificate has no single-bin candidate")
        row = bins[0]
        if row["copies"] != 1 or row["id"] != 0:
            raise ContractError("wrong D2 bin")
        items = row["items"]
        if type(items) is not list:
            raise ContractError("invalid D2 items")
        poses = []
        counts: Counter[int] = Counter()
        for j, item in enumerate(items):
            i = item["id"]
            if type(i) is not int or not 0 <= i < len(problem.pieces) or item["mirror"] is not False:
                raise ContractError("unknown or mirrored D2 placement")
            coords = (item["x"], item["y"], item["angle"])
            if any(type(value) not in (int, float) or not math.isfinite(value) for value in coords):
                raise ContractError("invalid D2 translation or angle")
            x, y, angle = coords
            theta = math.radians(angle % 360) % math.tau
            piece = problem.pieces[i]
            if piece.vertices is not None:
                ax, ay = map(float, piece.vertices[0])
                cosine, sine = math.cos(theta), math.sin(theta)
                x += cosine * ax - sine * ay
                y += sine * ax + cosine * ay
            else:
                theta = 0.0
            poses.append(Pose(f"d2-{j}", i, x, y, theta, f"PackingSolver@{RELEASE_COMMIT}"))
            counts[i] += 1
        if any(counts[i] != k * p.quantity for i, p in enumerate(problem.pieces)):
            raise ContractError("D2 returned incomplete target counts")
    except ContractError:
        raise
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
        raise ContractError("malformed D2 certificate") from exc
    return tuple(poses)
