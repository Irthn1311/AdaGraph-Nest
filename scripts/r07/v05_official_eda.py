"""Inventory the private contest training release using R0.7 input geometry only."""

import argparse
from collections import Counter
from fractions import Fraction
import json
import os
from pathlib import Path
from statistics import fmean

from adagraph_nest.r07.bounds import EPS_MM, _hull, judge_model_bounds
from adagraph_nest.r07.problem import PI_LOWER, parse

FAMILY = "contest-training"
COUNT = 1000
AREA_GROUPS = 5
PUBLIC_MIN_COUNT = 20
CONCAVITY_SUMMARY_SCALE = 10**12


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
            + "\n").encode("utf-8")


def exact(value):
    value = Fraction(value)
    return {"numerator": value.numerator, "denominator": value.denominator}


def ratio(value):
    return Fraction(value["numerator"], value["denominator"])


def floor_bracket(sheet_area, kit_interval):
    lower, upper = kit_interval
    return [sheet_area // upper, sheet_area // lower]


def polygon_area(vertices):
    return abs(sum(x * v - y * u for (x, y), (u, v) in zip(vertices, (*vertices[1:], vertices[0]), strict=True))) / 2


def kit_concavity(problem):
    """Quantity-weighted hull area lost to concavities, normalized by polygon hull area."""
    hull_area = Fraction()
    missing_area = Fraction()
    for piece in problem.pieces:
        if piece.vertices is None:
            continue
        hull = polygon_area(_hull(piece.vertices))
        hull_area += piece.quantity * hull
        missing_area += piece.quantity * (hull - polygon_area(piece.vertices))
    return missing_area / hull_area if hull_area else Fraction()


def case_metrics(problem):
    sheet_area = problem.L * problem.W
    disk_pieces = sum(p.quantity for p in problem.pieces if p.radius is not None)
    kit_pieces = sum(p.quantity for p in problem.pieces)
    lo, hi = problem.a_kit_interval
    disk_coefficient = sum(p.quantity * p.radius**2 for p in problem.pieces if p.radius is not None)
    bounds = judge_model_bounds(problem)
    model_area = floor_bracket((problem.L + 2 * EPS_MM) * (problem.W + 2 * EPS_MM), (lo, hi))
    assert bounds.area == model_area[1]
    nominal_area = floor_bracket(sheet_area, (lo, hi))
    return {
        "source_job": "contest-training-release",
        "problem_digest": problem.problem_digest,
        "piece_types": len(problem.pieces),
        "kit_pieces": kit_pieces,
        "disk_types": sum(p.radius is not None for p in problem.pieces),
        "disk_pieces": disk_pieces,
        "circle_fraction": float(Fraction(disk_pieces, kit_pieces)),
        "disk_piece_fraction_exact": exact(Fraction(disk_pieces, kit_pieces)),
        "vertices_total": sum(len(p.vertices or ()) for p in problem.pieces),
        "vertices_with_multiplicity": sum(p.quantity * len(p.vertices or ()) for p in problem.pieces),
        "polygon_concavity": exact(kit_concavity(problem)),
        "kit_area_exact": {"polygon_mm2": exact(lo - disk_coefficient * PI_LOWER),
                           "disk_pi_coefficient_mm2": disk_coefficient},
        "kit_area_interval_mm2": [exact(lo), exact(hi)],
        "kit_area_fraction_lower": float(lo / sheet_area),
        "nominal_area_floor_bracket": nominal_area,
        "nominal_area_upper_bound": nominal_area[1],
        "judge_model_area_floor_bracket": model_area,
        "model_area_bound": model_area[1],
        "judge_model_gap_expanded_upper_bound": bounds.expanded_gap,
        "judge_model_disk_fit_upper_bound": bounds.disk_fit,
        "judge_model_combined_upper_bound": bounds.upper,
    }


def tied_ranks(rows, key):
    """Use twice the zero-based midrank so all comparisons remain integers."""
    ranked = sorted(rows, key=lambda row: (key(row), row["id"]))
    ranks = {}
    start = 0
    while start < len(ranked):
        end = start + 1
        while end < len(ranked) and key(ranked[end]) == key(ranked[start]):
            end += 1
        ranks.update((row["id"], start + end - 1) for row in ranked[start:end])
        start = end
    return ranks


def stratify(rows):
    """Rank a nested geometry-only sample with one representative per area/complexity cell."""
    if len(rows) < 2 * AREA_GROUPS:
        raise ValueError("too few cases to populate the fixed strata")
    area_sorted = sorted(rows, key=lambda row: (
        ratio(row["metadata"]["kit_area_interval_mm2"][0]), row["id"]))
    cells = []
    for area_index in range(AREA_GROUPS):
        group = area_sorted[len(rows) * area_index // AREA_GROUPS:
                            len(rows) * (area_index + 1) // AREA_GROUPS]
        keys = ("piece_types", "kit_pieces", "vertices_with_multiplicity", "disk_pieces")
        ranks = [tied_ranks(group, lambda row: row["metadata"][key]) for key in keys]
        complexity = {row["id"]: sum(rank[row["id"]] for rank in ranks) for row in group}
        group.sort(key=lambda row: (complexity[row["id"]], row["id"]))
        midpoint = len(group) // 2
        for tier, cell in (("low", group[:midpoint]), ("high", group[midpoint:])):
            middle_rank = sum(complexity[row["id"]] for row in cell) / Fraction(len(cell))
            cell.sort(key=lambda row: (abs(complexity[row["id"]] - middle_rank), row["id"]))
            for row in cell:
                row["metadata"]["stratum"] = f"area-q{area_index + 1}-complexity-{tier}"
            cells.append(cell)
    ranked = []
    for depth in range(max(map(len, cells))):
        for cell in cells:
            if depth < len(cell):
                row = cell[depth]
                row["metadata"]["development_rank"] = len(ranked) + 1
                ranked.append(row)
    return ranked


def distribution(values):
    values = sorted(map(Fraction, values))
    percentiles = {}
    for percent in (0, 10, 25, 50, 75, 90, 100):
        rank = Fraction(percent * (len(values) - 1), 100)
        index = rank.numerator // rank.denominator
        right = min(index + 1, len(values) - 1)
        percentiles[f"p{percent}"] = exact(values[index] + (rank - index) * (values[right] - values[index]))
    return {
        "sum": exact(sum(values)),
        "mean": exact(sum(values) / len(values)),
        "variance_population": exact(
            (sum(x*x for x in values) - sum(values)**2 / len(values)) / len(values)),
        "percentiles": percentiles,
    }


def private_stats(rows):
    metrics = [row["metadata"] for row in rows]
    integers = ("piece_types", "kit_pieces", "disk_types", "disk_pieces", "vertices_total",
                "vertices_with_multiplicity", "nominal_area_upper_bound", "model_area_bound",
                "judge_model_combined_upper_bound", "judge_model_gap_expanded_upper_bound")
    distributions = {key: distribution(m[key] for m in metrics) for key in integers}
    distributions["disk_piece_fraction"] = distribution(ratio(m["disk_piece_fraction_exact"]) for m in metrics)
    # The 1,000 exact per-case hull ratios can have distinct large denominators.
    # Use a shared resolution for aggregate moments and leave the register exact.
    distributions["polygon_concavity_rounded_1e-12"] = distribution(
        Fraction(round(CONCAVITY_SUMMARY_SCALE * ratio(m["polygon_concavity"])), CONCAVITY_SUMMARY_SCALE)
        for m in metrics)
    for idx, endpoint in enumerate(("lower", "upper")):
        distributions[f"kit_area_interval_{endpoint}_mm2"] = distribution(
            ratio(m["kit_area_interval_mm2"][idx]) for m in metrics)
    return {
        "cases": len(rows),
        "canonical_problem_duplicates": len(rows) - len({m["problem_digest"] for m in metrics}),
        "source_byte_duplicates": len(rows) - len({row["sha256"] for row in rows}),
        "strata": dict(Counter(m["stratum"] for m in metrics)),
        "histograms": {key: dict(Counter(m[key] for m in metrics)) for key in integers},
        "distribution": distributions,
        "any_disk_fit_zero": sum(m["judge_model_disk_fit_upper_bound"] == 0 for m in metrics),
        "nominal_floor_indeterminate": sum(len(set(m["nominal_area_floor_bracket"])) != 1 for m in metrics),
        "judge_model_floor_indeterminate": sum(len(set(m["judge_model_area_floor_bracket"])) != 1 for m in metrics),
    }


def public_summary(row_count):
    # Fixed allowlist contains no input-derived detail except successfully parsed case count.
    return {
        "scope": "Private contest training release, aggregated without case records",
        "parsed_cases": row_count,
        "release_families": 1,
        "role": "development",
        "initial_sample_rule": "Five kit-area rank strata by two complexity rank strata",
        "area_method": "Exact shoelace polygon area plus quantity-weighted squared radii times pi",
        "geometry_extension": "Quantity-weighted polygon convex-hull deficit and area-bound strata",
        "bound_scope": "Nominal sheet and R0.7 fitted-solid tolerance model",
    }


def geometry_screen(rows):
    """Choose untouched representatives across bound and concavity ranks."""
    remaining = sorted(rows[2 * AREA_GROUPS:], key=lambda row: (row["metadata"]["model_area_bound"], row["id"]))
    halves = remaining[:len(remaining) // 2], remaining[len(remaining) // 2:]
    selected = []
    for bound_band, group in zip(("lower", "upper"), halves, strict=True):
        group.sort(key=lambda row: (ratio(row["metadata"]["polygon_concavity"]), row["id"]))
        for concavity_band, position in (("lower", len(group) // 4), ("upper", 3 * len(group) // 4)):
            row = group[position]
            selected.append({**row, "metadata": {**row["metadata"],
                             "geometry_stratum": f"area-bound-{bound_band}-concavity-{concavity_band}"}})
    return selected


def build(contest_dir, output):
    names = [f"set_{i:06}.json" for i in range(COUNT)]
    if sorted(path.name for path in contest_dir.glob("set_*.json")) != names:
        raise ValueError("expected all 1000 consecutively numbered private training files")
    output = output.resolve()
    rows = []
    for name in names:
        path = (contest_dir / name).resolve()
        if not path.is_relative_to(contest_dir.resolve()):
            raise ValueError("contest input symlink leaves the designated directory")
        problem = parse(path.read_bytes())
        rows.append({
            "id": path.stem,
            "input": Path(os.path.relpath(path, output)).as_posix(),
            "sha256": problem.source_sha256,
            "split": "development",
            "family": FAMILY,
            "metadata": case_metrics(problem),
        })
    rows = stratify(rows)
    from hashlib import sha256
    checksums = "".join(f"{row['sha256']}  {row['id']}.json\n"
                         for row in sorted(rows, key=lambda row: row["id"]))
    documents = {
        "official-all-ranked.json": rows,
        "official-stats-private.json": private_stats(rows),
        "official-provenance-private.json": {
            "format": "agn.v05.official-eda.v1",
            "source": "Organizer-supplied private IT Hackathon training release",
            "case_count": COUNT,
            "family": FAMILY,
            "split": "development",
            "source_manifest_sha256": sha256(checksums.encode("ascii")).hexdigest(),
            "parser_contract": "agn.r07.v1",
            "exact_encoding": "Reduced rational numerator/denominator. Actual kit area is polygon_mm2 + disk_pi_coefficient_mm2 * pi.",
            "bounds": "Use directed pi endpoints to enclose the floor. Upper bracket endpoint is conservative. R0.7 judge-model bounds use the local fitted-solid tolerance model.",
            "rank_rule": "Sort by lower kit-area endpoint and id, split in five equal rank groups, split each by summed tied midranks of type, copy, weighted-vertex and disk counts. Order each cell by distance to its average complexity score and case id. Cycle cells by rank.",
            "statistics": "Population variance and linearly interpolated sample percentiles use rational arithmetic. Aggregate concavity uses per-case rounding to 1e-12 and the case register retains each exact ratio. Area endpoint distributions are separate.",
            "rights": "Keep input bytes, identities, per-case rows, exact detailed statistics and hashes inside the authorized workspace. Only the separate allowlisted summary is designed for potential sharing.",
        },
        "official-summary-public.json": public_summary(len(rows)),
        "official-development.json": rows[:2 * AREA_GROUPS],
        "official-geometry-screen.json": geometry_screen(rows),
    }
    output.mkdir(parents=True, exist_ok=True)
    for filename, value in documents.items():
        temp = output / (filename + ".tmp")
        temp.write_bytes(encode(value))
        temp.replace(output / filename)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--contest-dir", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    build(args.contest_dir, args.output)


if __name__ == "__main__":
    main()
