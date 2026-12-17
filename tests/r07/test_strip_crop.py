from fractions import Fraction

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
