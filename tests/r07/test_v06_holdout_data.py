from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/r07"))

from adagraph_nest.r07.problem import parse
from prepare_i7_real_data import encode, normalize
from v04_outline_audit import Outline, OutlineIndex
from v06_holdout_data import build_case, extract, prior_registers
from v06_holdout_dxf import exterior_cuts
from v06_holdout_illustrator import illustrator_cuts, join_strokes


BAR = [(0, 0), (300, 0), (300, 20), (0, 20)]
L_SHAPE = [(0, 0), (100, 0), (100, 80), (65, 80), (65, 25), (0, 25)]
TRIANGLE = [(0, 0), (200, 40), (80, 240)]


def fixture_dxf(*, annotate):
    ezdxf = pytest.importorskip("ezdxf")
    document = ezdxf.new(units=4)
    space = document.modelspace()
    outer = space.add_lwpolyline(L_SHAPE, close=True).dxf.handle
    hole = space.add_circle((80, 45), radius=2).dxf.handle
    note = space.add_text("engrave here").dxf.handle if annotate else None
    stream = StringIO()
    document.write(stream)
    return stream.getvalue().encode("ascii"), outer, hole, note


def test_dxf_requires_reviewed_exterior_excludes_interior_hole():
    raw, outer, hole, _ = fixture_dxf(annotate=False)
    cuts, excluded = exterior_cuts(raw, units=4, handles=None, expected_ids=[outer])
    assert excluded == [hole]
    assert len(cuts) == 1
    assert len(cuts[0][0].vertices) == 6


def test_dxf_unselected_annotation_is_ignored_only_with_explicit_handles():
    raw, outer, hole, _ = fixture_dxf(annotate=True)
    with pytest.raises(ValueError, match="unexpected selected entity TEXT"):
        exterior_cuts(raw, units=4, handles=None, expected_ids=[outer])
    cuts, _ = exterior_cuts(raw, units=4, handles=[outer, hole], expected_ids=[outer])
    assert len(cuts) == 1
    with pytest.raises(ValueError, match="units differ"):
        exterior_cuts(raw, units=1, handles=[outer, hole], expected_ids=[outer])
    with pytest.raises(ValueError, match="missing reviewed DXF handles"):
        exterior_cuts(raw, units=4, handles=[outer, hole, "ABC"], expected_ids=[outer])


def make_job(directory, items):
    source = directory / "cuts.json"
    quantities = {identity: qty for identity, _, qty in items}
    raw = encode({"units": "mm", "cuts": [{"id": identity, "quantity": qty, "vertices": vertices}
                                         for identity, vertices, qty in items]})
    source.write_bytes(raw)
    return {
        "id": "job", "family": "family", "scope": "reviewed subset",
        "drawings": [{"file": source.name, "sha256": sha256(raw).hexdigest(), "kind": "cut-path-export",
                      "exteriors": list(quantities), "quantities": quantities}],
    }


def test_case_rejects_rotated_scaled_ref_and_keeps_authored_multiplicity(tmp_path):
    job = make_job(tmp_path, [("overlap", BAR, 1), ("l", L_SHAPE, 2), ("triangle", TRIANGLE, 4)])
    reference = Outline("prior/bar", normalize([(400 - 2*y, -100 + 2*x) for x, y in BAR]))
    case, audit = build_case(job, {"spdx": "MIT"}, tmp_path, {"prior": OutlineIndex([reference])})
    row, raw, _ = case
    assert row["sha256"] == sha256(raw).hexdigest()
    assert row["metadata"]["omitted_by_overlap"] == 1
    assert [piece.quantity for piece in parse(raw).pieces] == [2, 4]
    assert audit["source"][0]["flattened_matches"][0]["exact_similarity"]
    assert audit["wire"][0][0]["rejected"] is False


def test_single_distinct_cut_cannot_be_a_case(tmp_path):
    job = make_job(tmp_path, [("triangle", TRIANGLE, 3)])
    case, audit = build_case(job, {"spdx": "MIT"}, tmp_path, {})
    assert case is None
    assert audit["distinct_wire_shapes"] == 1


def test_source_mirror_yields_distinct_handed_wire_pieces(tmp_path):
    job = make_job(tmp_path, [("l", L_SHAPE, 2), ("triangle", TRIANGLE, 1)])
    drawing = job["drawings"][0]
    drawing["mirrored"] = ["l"]
    pieces = list(extract((tmp_path / drawing["file"]).read_bytes(), drawing))
    assert [piece[3] for piece in pieces] == [1, 1, 1]
    assert pieces[0][2] != pieces[1][2]
    assert pieces[1][0].endswith("/mirrored")
    case, _ = build_case(job, {"spdx": "MIT"}, tmp_path, {})
    assert case[0]["metadata"]["piece_types"] == 3


def test_cut_chain_rejects_an_unreviewed_open_path():
    with pytest.raises(ValueError, match="cut chain is open"):
        join_strokes([[(0, 0), (10, 0)], [(10, 0), (10, 10)]])


def test_illustrator_requires_all_authored_strokes_in_review():
    pymupdf = pytest.importorskip("pymupdf")
    with pymupdf.open() as doc:
        page = doc.new_page(width=2232, height=1440)
        strokes = [((100, 100), (200, 100)), ((100, 100), (100, 200)), ((200, 100), (100, 200))]
        for first, last in strokes:
            page.draw_line(first, last)
        raw = doc.tobytes()
    cuts = illustrator_cuts(raw, {"panel": [0, 1, 2]})
    assert len(cuts[0][0].vertices) == 3
    with pytest.raises(ValueError, match="does not cover"):
        illustrator_cuts(raw, {"panel": [0, 1]})


def test_prior_hash_drift_is_fatal(tmp_path):
    root = tmp_path / "experiments"
    root.mkdir()
    register = root / "register.json"
    register.write_text(json.dumps([{"input": "input.json", "sha256": "0"*64,
                                    "id": "ref", "family": "prior"}]), encoding="utf-8")
    (root / "input.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="checksum drift"):
        prior_registers(tmp_path, ["register.json"])
