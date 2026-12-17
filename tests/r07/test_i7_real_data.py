from fractions import Fraction
import importlib
import json
from pathlib import Path

import numpy as np
import pytest

from scripts.r07 import prepare_i7_real_data as prep


def test_cleanup_and_similarity_key_preserve_concavity():
    vertices = [(0, 0), (4, 0), (4, 4), (1, 1), (0, 4)]
    raw = [vertices[0], (2, 0), *vertices[1:], vertices[-1], vertices[0]]
    assert prep.normalize(raw) == tuple(vertices)
    rotated = [(-3 * y + 7, 3 * x - 20) for x, y in vertices]
    reflected = [(-x, y) for x, y in vertices]
    expected = prep.shape_key(prep.normalize(vertices))
    assert prep.shape_key(prep.normalize(rotated[2:] + rotated[:2])) == expected
    assert prep.shape_key(prep.normalize(reflected)) == expected
    assert prep.shape_key(prep.normalize(vertices[:-2] + vertices[-1:])) != expected


def test_conversion_caps_and_removes_collapsed_grid_edges():
    first = prep.Outline(3, 90, prep.normalize([(0, 0), ("0.00000005", "0.00000001"), (3, 0), (0, 5)]))
    second = prep.Outline(8, 3, prep.normalize([(0, 0), (1, 0), (1, 2), (0, 2)]))
    raw, problem, scale = prep.convert([first, second], Fraction(1500))
    assert scale == 1
    assert (problem.L, problem.W) == (6000, 1500)
    assert [p.quantity for p in problem.pieces] == [38, 2]
    assert len(problem.pieces[0].vertices) == 3
    assert json.loads(raw)["pieces"][0]["id"] == "p3"
    assert [len(kit) for kit in prep.split_kits([first] * 61)] == [20, 20, 21]


def test_outline_screen_recovers_alignment_and_flags_different_outline(monkeypatch):
    monkeypatch.syspath_prepend(Path(prep.__file__).parent)
    audit = importlib.import_module("audit_i7_outline_overlap")
    polygon = [(0, 0), (4, 0), (4, 4), (1, 1), (0, 4)]
    other = [(0, 0), (4, 0), (4, 4), (0, 4)]
    mirrored = [(y * 2 - 5, x * 2 + 9) for x, y in polygon[2:] + polygon[:2]]
    reference = audit.contour_spectrum(prep.normalize(polygon))
    candidates = np.stack([audit.contour_spectrum(prep.normalize(poly))[0] for poly in (mirrored, other)])
    same, different = audit.outline_distance(reference, candidates)
    assert same < audit.THRESHOLD < different


def test_offline_register_is_idempotent_and_refuses_mutated_bytes(tmp_path, monkeypatch):
    def job(name, vertices):
        return {
            "name": name, "strip_height": 1500,
            "items": [{"id": 0, "demand": 1, "shape": {"type": "simple_polygon", "data": vertices}}],
        }

    raw = {
        "gardeyn0.json": prep.encode(job("gardeyn0", [[0, 0], [4, 0], [4, 4], [0, 4]])),
        "gardeyn9.json": prep.encode(job("gardeyn9", [[0, 0], [4, 0], [0, 4]])),
    }
    monkeypatch.setattr(prep, "SOURCES", {name: prep.digest(r) for name, r in raw.items()})
    monkeypatch.setattr(prep, "FAMILIES", (([0], "development", "garment"), ([9], "heldout", "printing")))
    source, output = tmp_path / "source", tmp_path / "output"
    source.mkdir()
    for name, payload in raw.items():
        (source / name).write_bytes(payload)
    cases = prep.prepare(source, output)
    assert cases == prep.prepare(source, output)
    for split, rows in cases.items():
        assert json.loads((output / f"{split}-cases.json").read_bytes()) == rows
        row, = rows
        assert row["sha256"] == prep.digest((output / row["input"]).read_bytes())
    altered = output / cases["heldout"][0]["input"]
    altered.write_bytes(b"altered")
    with pytest.raises(ValueError, match="frozen artifact differs"):
        prep.prepare(source, output)
    assert altered.read_bytes() == b"altered"
    (source / "gardeyn0.json").write_bytes(b"untrusted")
    with pytest.raises(ValueError, match="does not match upstream pin"):
        prep.prepare(source, output)
