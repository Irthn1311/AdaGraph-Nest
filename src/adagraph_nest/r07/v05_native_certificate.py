"""Certificate conversion and deletion-only quota projection for V0.5 comparators."""

from dataclasses import replace
from fractions import Fraction
import json
import math
from time import monotonic

from . import packing_direct
from .problem import ContractError, Pose, Problem
from .strip_crop import StripInterval, best_window

# Smaller than the reference verifier's wall tolerance. All proposed bytes are
# still checked under that verifier, including the geometry after translation.
_CROP_EPS_MM = Fraction(1, 10**7)


def packing_knapsack_instance(problem: Problem, supply_k: int, gap_mm: float) -> bytes:
    data = json.loads(packing_direct.fixed_sheet_instance(problem, supply_k, gap_mm=gap_mm))
    data["objective"] = "knapsack"
    # Native default profit is item area. Make the distinct native objective
    # explicit in the receipt and leave the release's profit calculation intact.
    return json.dumps(data, allow_nan=False, separators=(",", ":")).encode("ascii")


def packing_knapsack_poses(problem: Problem, supply_k: int, raw: bytes) -> tuple[Pose, ...]:
    """Read the single-bin native incumbent, including surplus/incomplete kits."""
    if len(raw) > packing_direct.MAX_CERTIFICATE_BYTES:
        raise ContractError("PackingSolver certificate exceeds its byte limit")
    try:
        bins = json.loads(raw)["bins"]
        if bins == []:
            return ()
        if type(bins) is not list or len(bins) != 1:
            raise ContractError("expected one native knapsack bin")
        bin_ = bins[0]
        if type(bin_["copies"]) is not int or bin_["copies"] != 1 or type(bin_["id"]) is not int or bin_["id"] != 0:
            raise ContractError("unexpected native knapsack bin")
        items = bin_["items"]
        if type(items) is not list:
            raise ContractError("invalid native knapsack item list")
        remaining = [supply_k * piece.quantity for piece in problem.pieces]
        poses = []
        for j, item in enumerate(items):
            i = item["id"]
            if type(i) is not int or not 0 <= i < len(remaining) or item["mirror"] is not False or not remaining[i]:
                raise ContractError("knapsack placement violates native type, mirror, or supply constraints")
            xyz = (item["x"], item["y"], item["angle"])
            if any(type(value) not in (float, int) or not math.isfinite(value) for value in xyz):
                raise ContractError("invalid knapsack pose")
            x, y, degrees = xyz
            theta = math.radians(degrees % 360) % math.tau
            vertices = problem.pieces[i].vertices
            if vertices is None:
                theta = 0.0
            else:
                ax, ay = map(float, vertices[0])
                cosine, sine = math.cos(theta), math.sin(theta)
                x += cosine * ax - sine * ay
                y += sine * ax + cosine * ay
            remaining[i] -= 1
            poses.append(Pose(f"ps-{j}", i, x, y, theta, f"PackingSolver@{packing_direct.RELEASE_COMMIT}"))
    except ContractError:
        raise
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
        raise ContractError("malformed knapsack certificate") from exc
    return tuple(poses)


def counts(problem: Problem, poses: tuple[Pose, ...]) -> list[int]:
    result = [0] * len(problem.pieces)
    for pose in poses:
        result[pose.type_index] += 1
    return result


def balanced_subset(problem: Problem, poses: tuple[Pose, ...]) -> tuple[Pose, ...]:
    available = counts(problem, poses)
    kits = min(count // piece.quantity for count, piece in zip(available, problem.pieces, strict=True))
    if kits == 0:
        return ()
    remaining = [kits * piece.quantity for piece in problem.pieces]
    selected = []
    for pose in poses:
        if remaining[pose.type_index]:
            remaining[pose.type_index] -= 1
            selected.append(pose)
    return tuple(selected)


def _bbox(problem: Problem, pose: Pose) -> tuple[float, float, float, float]:
    piece = problem.pieces[pose.type_index]
    x, y = pose.anchor_x_mm, pose.anchor_y_mm
    if piece.vertices is None:
        r = piece.radius
        return x - r, y - r, x + r, y + r
    ax, ay = piece.vertices[0]
    cosine, sine = math.cos(pose.theta_rad), math.sin(pose.theta_rad)
    offsets = [(float(vx - ax), float(vy - ay)) for vx, vy in piece.vertices]
    xs = [x + cosine * dx - sine * dy for dx, dy in offsets]
    ys = [y + sine * dx + cosine * dy for dx, dy in offsets]
    return min(xs), min(ys), max(xs), max(ys)


def strip_subset(problem: Problem, poses: tuple[Pose, ...], deadline: float) -> tuple[Pose, ...]:
    """Slide a sheet over native poses and retain only whole kits in one window.

    If the strip is vertically oversized, a retained pose must fit the same y
    window as every other retained pose. A y-window can move to the lowest
    retained bottom edge, so those edges cover the possible quota counts.
    Finish with one rigid translation of the retained subset.
    """
    if not poses:
        return ()
    quotas = tuple(piece.quantity for piece in problem.pieces)
    width = Fraction(problem.L) + _CROP_EPS_MM
    height = Fraction(problem.W) + _CROP_EPS_MM
    intervals = []
    for pose in poses:
        if monotonic() >= deadline:
            return ()
        left, bottom, right, top = map(Fraction, _bbox(problem, pose))
        if top - bottom <= height and right - left <= width:
            intervals.append((pose, StripInterval(pose.type_index, left, right), bottom, top))
    if not intervals:
        return ()

    x_only = best_window(tuple(entry[1] for entry in intervals), quotas, width)
    if not x_only.kit_count:
        return ()
    floor = min(entry[2] for entry in intervals)
    ceiling = max(entry[3] for entry in intervals)
    if ceiling - floor <= height:
        selected = tuple(intervals[i] for i in x_only.selected_indices)
    else:
        # Check the center and extremes first, then any remaining lower edges.
        # Stop once a vertical window matches the x-only quota upper bound.
        priority = (floor, ceiling - height, (floor + ceiling - height) / 2)
        lower_edges = sorted({entry[2] for entry in intervals if entry[2] <= ceiling - height})
        best_k = 0
        selected = ()
        for low in dict.fromkeys((*priority, *lower_edges)):
            if monotonic() >= deadline:
                break
            eligible = tuple(entry for entry in intervals if low <= entry[2] and entry[3] <= low + height)
            window = best_window(tuple(entry[1] for entry in eligible), quotas, width)
            if window.kit_count > best_k:
                selected = tuple(eligible[i] for i in window.selected_indices)
                best_k = window.kit_count
                if best_k == x_only.kit_count:
                    break
    kept = balanced_subset(problem, tuple(entry[0] for entry in selected))
    if not kept:
        return ()
    kept_ids = {pose.uid for pose in kept}
    boxes = [(x, bottom, top) for pose, x, bottom, top in selected if pose.uid in kept_ids]
    dx = (problem.L - min(x.left_mm for x, _, _ in boxes) - max(x.right_mm for x, _, _ in boxes)) / 2
    dy = (problem.W - min(bottom for _, bottom, _ in boxes) - max(top for _, _, top in boxes)) / 2
    return tuple(replace(pose, anchor_x_mm=float(Fraction(pose.anchor_x_mm) + dx),
                         anchor_y_mm=float(Fraction(pose.anchor_y_mm) + dy)) for pose in kept)
