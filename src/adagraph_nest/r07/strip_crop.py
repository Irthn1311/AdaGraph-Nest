"""Closed-window quota sweep for fixed strip poses that share a feasible y shift."""

from dataclasses import dataclass
from fractions import Fraction

from .problem import ContractError


@dataclass(frozen=True, slots=True)
class StripInterval:
    type_index: int
    left_mm: Fraction
    right_mm: Fraction


@dataclass(frozen=True, slots=True)
class StripWindow:
    start_mm: Fraction
    kit_count: int
    selected_indices: tuple[int, ...]


def best_window(
    extents: tuple[StripInterval, ...], quotas: tuple[int, ...], width_mm: Fraction,
) -> StripWindow:
    """Maximize kits within one fixed-width horizontal window over these extents.

    Extents must enclose the original shapes. Geometry and the shared vertical
    translation require separate checks. Returned indices include surplus.
    """
    if type(width_mm) not in (int, Fraction) or width_mm <= 0 or not quotas:
        raise ContractError("invalid strip window width or quotas")
    if any(type(q) is not int or q <= 0 for q in quotas):
        raise ContractError("strip quotas must be positive integers")
    events: dict[Fraction, tuple[list[int], list[int]]] = {}
    for extent in extents:
        i = extent.type_index
        if type(i) is not int or not 0 <= i < len(quotas):
            raise ContractError("invalid strip type index")
        left, right = extent.left_mm, extent.right_mm
        if type(left) not in (int, Fraction) or type(right) not in (int, Fraction) or left > right:
            raise ContractError("invalid strip extent")
        start = Fraction(right - width_mm)
        if start > left:
            continue
        events.setdefault(start, ([], []))[0].append(i)
        events.setdefault(Fraction(left), ([], []))[1].append(i)
    if not events:
        return StripWindow(Fraction(), 0, ())

    counts = [0] * len(quotas)
    best_k = -1
    best_start = min(events)
    for endpoint, (starts, ends) in sorted(events.items()):
        for i in starts:
            counts[i] += 1
        k = min(count // quota for count, quota in zip(counts, quotas))
        if k > best_k:
            best_start, best_k = endpoint, k
        for i in ends:
            counts[i] -= 1
    selected = tuple(
        i for i, extent in enumerate(extents)
        if best_start <= extent.left_mm and extent.right_mm <= best_start + width_mm
    )
    return StripWindow(best_start, best_k, selected)
