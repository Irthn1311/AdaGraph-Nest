import sys
from pathlib import Path

import pytest


@pytest.fixture()
def importer(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts/r07"))
    import prepare_v04_data

    return prepare_v04_data


def test_scaled_fabrication_input_keeps_quota_and_geometry_kind(importer):
    from v04_fabrication_geometry import Contour

    polygon = Contour("outline", ((0, 0), (200, 0), (200, 100), (0, 100)))
    disk = Contour("outer", radius=90)
    rows = importer.canonical((("part-a", polygon), ("part-b", polygon), ("plate", disk)))

    raw, scale = importer.convert(rows, "development")
    assert scale > 0
    assert importer.geometry_features(raw)["kit_pieces"] == 3
    assert importer.geometry_features(raw)["circle_fraction"] == pytest.approx(1 / 3)
    assert [piece.quantity for piece in importer.parse(raw).pieces] == [2, 1]


def test_fusion_svg_uses_declared_transform_and_scale(importer):
    from v04_fabrication_geometry import svg_enclosure

    svg = b"""<svg xmlns="http://www.w3.org/2000/svg" width="10cm" height="4cm" viewBox="0 0 10 4">
        <path d="M0,0 L10,0 10,4 0,4z" transform="matrix(1,0,0,-1,0,4)"/>
        </svg>"""
    (outline,) = svg_enclosure(svg)
    assert max(x for x, _ in outline.vertices) == 100
    assert max(y for _, y in outline.vertices) == 40


def test_circle_overlap_is_scale_invariant(importer):
    from v04_outline_audit import Outline, OutlineIndex, screen

    blocked, nearest = screen(Outline("new/circle", None),
                              {"reference": OutlineIndex([Outline("old/circle", None)])})
    assert blocked and nearest[0]["exact_similarity"]
