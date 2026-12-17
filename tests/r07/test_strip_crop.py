from fractions import Fraction
from itertools import product

from adagraph_nest.r07.strip_crop import StripInterval, best_window


def test_T06_closed_intersection_counts_both_types():
    extents = (
        StripInterval(0, Fraction(2), Fraction(4)),
        StripInterval(1, Fraction(4), Fraction(6)),
        StripInterval(0, Fraction(0), Fraction(10)),
    )
    result = best_window(extents, (1, 1), Fraction(4))
    assert result.start_mm == 2
    assert result.kit_count == 1
    assert result.selected_indices == (0, 1)


def test_exact_width_retains_point_interval_and_quota():
    result = best_window((StripInterval(0, Fraction(-4), Fraction(2)),), (2,), Fraction(6))
    assert result.start_mm == -4
    assert result.kit_count == 0
    assert result.selected_indices == (0,)


def test_closed_sweep_matches_exhaustive_dyadic_window_oracle():
    # All membership changes occur on the grid. Testing the grid points also
    # exercises zero-length membership intervals and tied start/end events.
    intervals = [(-2, -2), (-2, 0), (-1, 1), (0, 1), (0, 2), (1, 4)]
    for spans in product(intervals, repeat=3):
        extents = tuple(
            StripInterval(i % 2, Fraction(left, 16), Fraction(right, 16))
            for i, (left, right) in enumerate(spans)
        )
        for width, quotas in product((1, 2, 3), ((1, 1), (2, 1))):
            best = None
            for start in range(-5, 5):
                selected = tuple(i for i, (left, right) in enumerate(spans)
                                 if start <= left and right <= start + width)
                if not selected:
                    continue
                count = min(sum(i % 2 == t for i in selected) // quota for t, quota in enumerate(quotas))
                if best is None or count > best[1]:
                    best = Fraction(start, 16), count, selected
            result = best_window(extents, quotas, Fraction(width, 16))
            assert (result.start_mm, result.kit_count, result.selected_indices) == (best or (0, 0, ()))
