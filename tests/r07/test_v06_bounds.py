from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
import importlib.util
import json
from math import cos, pi, sin
from pathlib import Path

import pytest

from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.v06_bounds import certified_bounds
from adagraph_nest.r07.verifier import verify_bytes


def _input(*pieces):
    return json.dumps({"L": 6000, "W": 1500, "pieces": pieces}).encode()


def _disk(id_, radius, quantity=1):
    return {"id": id_, "quantity": quantity, "radius": radius}


def _polygon(vertices):
    return {"id": "P", "quantity": 1, "vertices": vertices}


def _certificate(report, method):
    return next(cert for cert in report.certificates if cert.method == method)


def test_mixed_radius_weighted_cut_replays_with_independent_decimal_arithmetic():
    problem = parse(_input(_disk("A", 730), _disk("B", 510)))
    report = certified_bounds(problem)
    cert = _certificate(report, "mixed_disk_projection")
    proof = dict(cert.parameters)
    assert proof["projection_axis"] == "x" and proof["bands"] == "1"
    assert cert.piece_ids == ("A", "B")
    assert cert.upper == report.upper == 2 < report.baseline_upper == 3

    with localcontext() as context:
        context.prec = 70
        length = Decimal("6000.000002")
        transverse_span = Decimal("1500.000002") - 2 * 510
        gap = Decimal("0.999999")
        d = 2 * 510 + gap
        h = (d*d - transverse_span*transverse_span).sqrt()
        signed = Fraction(proof["separation_lower_mm"])
        directed_h = Decimal(signed.numerator) / signed.denominator
        assert Decimal(0) <= h - directed_h < Decimal("0.000000000001")
        assert int((length - 2 * 510) / h + 1) // 2 == int(proof["count_upper"]) == 3
        loss = d - h
        weight = 2 * (730 + 510) + 2 * (gap - loss)
        capacity = int((length + gap - loss) / weight)
        assert capacity == int(proof["weighted_upper"]) == 2

    poses = tuple(Pose(str(i), i % 2, x, 750, 0, "test")
                  for i, x in enumerate((730, 1971, 3212, 4453)))
    verified = verify_bytes(problem, serialize(problem, poses))
    assert verified.verdict == "VALID" and verified.n == report.upper


def test_polygon_disk_witness_is_edge_certified_and_rotated_solution_attains_bound():
    vertices = [(750, 0), (531, 531), (0, 750), (-531, 531),
                (-750, 0), (-531, -531), (0, -750), (531, -531)]
    problem = parse(_input(_polygon(vertices)))
    report = certified_bounds(problem)
    witness = report.piece_audit[0].witness
    assert witness.center == (0, 0)
    for (ax, ay), (bx, by) in zip(vertices, vertices[1:] + vertices[:1], strict=True):
        # Signed line formula, independent of the implementation's point/segment cases.
        twice_triangle = ax*by - ay*bx
        segment_sq = (ax - bx)**2 + (ay - by)**2
        assert twice_triangle > 0
        assert witness.radius_mm**2 * segment_sq <= twice_triangle**2
        assert (witness.radius_mm + Fraction(1, 10**6))**2 * segment_sq > twice_triangle**2
    assert _certificate(report, "inscribed_disk_projection").upper == report.upper == 4
    assert report.baseline_upper == 5
    theta = pi / 8
    poses = tuple(Pose(str(i), 0, x + 750 * cos(theta), 750 + 750 * sin(theta), theta, "test")
                  for i, x in enumerate((700, 2200, 3700, 5200)))
    verified = verify_bytes(problem, serialize(problem, poses))
    assert verified.verdict == "VALID" and verified.n == report.upper


def test_concave_notch_cannot_admit_a_hull_center_as_an_inball():
    problem = parse(_input(_polygon([(0, 0), (100, 0), (100, 10), (10, 10), (10, 100), (0, 100)])))
    report = certified_bounds(problem)
    assert report.piece_audit[0].witness is None
    assert report.upper == report.baseline_upper


def test_quantity_counts_include_equal_radius_ids_and_keep_large_type():
    report = certified_bounds(parse(_input(_disk("A", 730), _disk("B", 510, 2), _disk("C", 510))))
    cert = _certificate(report, "mixed_disk_projection")
    assert set(cert.piece_ids) == {"A", "B", "C"}
    assert dict(cert.parameters)["disks_per_kit"] == "4"
    assert dict(cert.parameters)["radii_sum_per_kit_mm"] == "2260"


def test_census_binds_eda_rank_and_source_hash_and_fails_before_publishing_mismatched_ledger(tmp_path, monkeypatch):
    script = Path(__file__).resolve().parents[2] / "scripts/r07/v06_bounds_census.py"
    spec = importlib.util.spec_from_file_location("v06_bounds_census", script)
    census = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(census)
    monkeypatch.setattr(census, "COUNT", 2)
    eda, source = tmp_path / "eda", tmp_path / "source"
    eda.mkdir()
    source.mkdir()
    rows = []
    source_manifest = []
    for i, radius in enumerate((730, 700)):
        case_id = f"set_{i:06}"
        raw = _input(_disk("A", radius), _disk("B", 510))
        (source / f"{case_id}.json").write_bytes(raw)
        digest = sha256(raw).hexdigest()
        source_manifest.append(f"{digest}  {case_id}.json\n")
        rows.append({"id": case_id, "sha256": digest, "family": "contest-training", "split": "development",
                     "metadata": {"development_rank": 2-i, "problem_digest": parse(raw).problem_digest,
                                  "model_area_bound": 3, "judge_model_gap_expanded_upper_bound": 3,
                                  "stratum": "synthetic"}})
    (eda / "official-all-ranked.json").write_text(json.dumps(rows), encoding="utf-8")
    (eda / "official-provenance-private.json").write_text(json.dumps({
        "format": "agn.v05.official-eda.v1", "parser_contract": "agn.r07.v1", "case_count": 2,
        "source_manifest_sha256": sha256("".join(source_manifest).encode("ascii")).hexdigest(),
    }), encoding="utf-8")

    summary = census.build(eda, source, tmp_path / "pilot", limit=1)
    ledger = (tmp_path / "pilot" / summary["ledger_file"]).read_bytes()
    assert summary["complete"] is False and summary["audited_cases"] == 1
    assert sha256(ledger).hexdigest() == summary["ledger_sha256"]
    assert json.loads(ledger)["id"] == "set_000001"
    assert census.build(eda, source, tmp_path / "full")["complete"] is True

    (source / "set_000000.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="source bytes changed"):
        census.build(eda, source, tmp_path / "mismatch")
    assert not (tmp_path / "mismatch").exists()
