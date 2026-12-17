"""Prepare pinned real-outline R0.7 case registers offline. Run with --help."""

import argparse
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from adagraph_nest.r07.problem import COORDINATE_SCALE, ContractError, parse


PIN = "154a8f006a8e72f65d734f2d1e36777f678f31f8"
UPSTREAM = f"https://github.com/ESICUP/datasets/blob/{PIN}/"
PAPER = "https://arxiv.org/html/2509.13329v2#S12"
SOURCES = {
    "gardeyn0.json": "dfb398b84a9f678a700c28dc493aa4e750f828bdc74e98caab4a94ba8b4fd964",
    "gardeyn1.json": "b91e181b2209b61aca0fb741ad13bf9b34747d28cea7e6b03cfa2c2a96203b04",
    "gardeyn2.json": "5a5f5f4cc449d9122a46d8036143f225e73a19160d1954971a3a410cc8e3ba5d",
    "gardeyn3.json": "2468b9de017d30a495ab907e910ace7e701d0dc57b5060b45e2a6b82e87ffec2",
    "gardeyn4.json": "b693e8a4d65f28ae95719bd37b8f17fc87fb6629fd56ed1d40b4e92b10fab934",
    "gardeyn5.json": "f16682e347993a0529f67dce6d647608fd186770a50f6b7d54ff7aca442ed2e7",
    "gardeyn6.json": "f84c602e7534baf47ea3144a33cc8c724b0f6a0700e064fcb451e5db7e17521b",
    "gardeyn7.json": "82c3b1b4d1ee8e118b0b3481072622fdf8a363c21cdf40f2dd63b89068b20a35",
    "gardeyn8.json": "53dddd8aaa7cf8da996a5d4821dc9eecb4bf608f2ab8703d7fb4cb51d7ea0de3",
    "gardeyn9.json": "432aa8365a38e919bad177e0380f0643059829f512f389d56d68998fb8ae7dea",
    "LICENSE": "a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499",
    "README_GARDEYN.md": "161c153114639074299ad5b561753af3001f8413fa9a6053fe9a73aedc7d3e9a",
}
FAMILIES = (
    (range(4), "development", "garment"),
    (range(4, 9), "development", "almacam-metalworking-shipbuilding"),
    (range(9, 10), "heldout", "tetrinest-direct-to-film-printing"),
)
# Frozen before solver runs. Reproduce the geometry-only exclusion with
# audit_i7_outline_overlap.py on the same pinned source files.
HOLDOUT_EXCLUSIONS = frozenset({6, 17, 26, 35, 46})
LENGTH, WIDTH = 6000, 1500
MAX_KIT_AREA = Fraction(45, 100) * LENGTH * WIDTH


@dataclass(frozen=True)
class Outline:
    source_id: int
    demand: int
    vertices: tuple[tuple[Fraction, Fraction], ...]


def digest(raw):
    return sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def twice_area(vertices):
    return sum(ax * by - ay * bx for (ax, ay), (bx, by) in zip(vertices, vertices[1:] + vertices[:1]))


def between(a, b, c):
    x1, y1 = b[0] - a[0], b[1] - a[1]
    x2, y2 = c[0] - b[0], c[1] - b[1]
    return x1 * y2 == y1 * x2 and x1 * x2 + y1 * y2 >= 0


def normalize(points):
    vertices = []
    for point in points:
        pair = tuple(map(Fraction, point))
        if not vertices or pair != vertices[-1]:
            while len(vertices) >= 2 and between(vertices[-2], vertices[-1], pair):
                vertices.pop()
            vertices.append(pair)
    if len(vertices) > 1 and vertices[0] == vertices[-1]:
        vertices.pop()
    while len(vertices) >= 3 and between(vertices[-1], vertices[0], vertices[1]):
        vertices.pop(0)
    while len(vertices) >= 3 and between(vertices[-2], vertices[-1], vertices[0]):
        vertices.pop()
    if len(vertices) < 3 or not twice_area(vertices):
        raise ValueError("degenerate source contour")
    if twice_area(vertices) < 0:
        vertices.reverse()
    xmin = min(x for x, _ in vertices)
    ymin = min(y for _, y in vertices)
    return tuple((x - xmin, y - ymin) for x, y in vertices)


def shape_key(vertices):
    """Similarity fingerprint invariant to translation, rotation, scale and mirror."""
    # Keep the real and imaginary components exact using rational coordinate pairs.
    edges = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(vertices, vertices[1:] + vertices[:1])]
    ratios = []
    for (ax, ay), (bx, by) in zip(edges, edges[1:] + edges[:1]):
        denominator = ax * ax + ay * ay
        ratios.append(((ax * bx + ay * by) / denominator, (ax * by - ay * bx) / denominator))
    # Reflecting and reversing preserves CCW and reverses/conjugates/inverts the ratios.
    mirrored = []
    for real, imag in reversed(ratios):
        denominator = real * real + imag * imag
        mirrored.append((real / denominator, imag / denominator))
    canonical = []
    for seq in (ratios, mirrored):
        smallest = min(seq)
        canonical.append(min(seq[i:] + seq[:i] for i, ratio in enumerate(seq) if ratio == smallest))
    return digest(encode([[str(real), str(imag)] for real, imag in min(canonical)]))


def split_kits(outlines):
    """Balance source-ID ordered groups within the official maximum of 30 types."""
    n_groups = (len(outlines) + 29) // 30
    if not n_groups:
        raise ValueError("source job has no representable contours")
    for index in range(n_groups):
        yield outlines[index * len(outlines) // n_groups:(index + 1) * len(outlines) // n_groups]


def quotas(outlines):
    demand = [outline.demand for outline in outlines]
    if sum(demand) <= 40:
        return demand
    # Reserve one copy per type and apportion the remaining target copies by
    # demand beyond the first. Largest remainders break ties in source-ID order.
    extra_demand = sum(demand) - len(demand)
    available = 40 - len(demand)
    shares = [divmod((quantity - 1) * available, extra_demand) for quantity in demand]
    remaining = available - sum(floor for floor, _ in shares)
    priority = sorted(range(len(demand)), key=lambda i: (-shares[i][1], i))
    result = [1 + floor for floor, _ in shares]
    for i in priority[:remaining]:
        result[i] += 1
    return result


def convert(kit, strip_height):
    quantities = quotas(kit)
    width = max(x for outline in kit for x, _ in outline.vertices)
    height = max(y for outline in kit for _, y in outline.vertices)
    scale = min(Fraction(WIDTH) / strip_height, Fraction(LENGTH - 10) / width, Fraction(WIDTH - 10) / height)
    area = sum(quantity * twice_area(outline.vertices) / 2 for outline, quantity in zip(kit, quantities))
    while area * scale**2 > MAX_KIT_AREA:
        scale *= Fraction(7, 8)
    pieces = []
    for outline, quantity in zip(kit, quantities):
        rounded = [tuple(round(value * scale * COORDINATE_SCALE) for value in point) for point in outline.vertices]
        vertices = [[float(value / COORDINATE_SCALE) for value in point] for point in normalize(rounded)]
        pieces.append({"id": f"p{outline.source_id}", "quantity": quantity, "vertices": vertices})
    raw = encode({"L": LENGTH, "W": WIDTH, "pieces": pieces})
    return raw, parse(raw), scale


def load_job(raw, name):
    job = json.loads(raw, parse_float=Decimal)
    if job["name"] != name or job["strip_height"] <= 0:
        raise ValueError(f"unexpected name or strip height in {name}")
    outlines = []
    exclusions = []
    shapes = {}
    seen = set()
    for item in sorted(job["items"], key=lambda item: item["id"]):
        source_id, demand = item["id"], item["demand"]
        if type(source_id) is not int or source_id in seen or type(demand) is not int or demand < 1:
            raise ValueError(f"invalid ID or demand in {name}")
        seen.add(source_id)
        if item["shape"]["type"] != "simple_polygon":
            raise ValueError(f"unsupported geometry in {name}/{source_id}")
        vertices = normalize(item["shape"]["data"])
        shapes[source_id] = shape_key(vertices)
        if len(vertices) > 256:
            exclusions.append({"source_id": source_id, "reason": "over_256_vertices", "vertices": len(vertices),
                               "demand": demand})
        else:
            outlines.append(Outline(source_id, demand, vertices))
    return outlines, exclusions, shapes, Fraction(job["strip_height"])


def checked_sources(root):
    data = {}
    for name, expected in SOURCES.items():
        raw = (root / name).read_bytes()
        if digest(raw) != expected:
            raise ValueError(f"{name} does not match upstream pin {PIN}")
        data[name] = raw
    return data


def prepare(source_dir, output_dir):
    data = checked_sources(source_dir)
    releases = {}
    cases = {"development": [], "heldout": []}
    jobs = {}
    shape_index = {}
    for numbers, split, family in FAMILIES:
        for number in numbers:
            name = f"gardeyn{number}"
            filename = f"{name}.json"
            outlines, exclusions, shapes, strip_height = load_job(data[filename], name)
            if split == "heldout":
                exclusions.extend(
                    {"source_id": piece.source_id, "reason": "cross_split_outline_similarity",
                     "demand": piece.demand, "vertices": len(piece.vertices)}
                    for piece in outlines if piece.source_id in HOLDOUT_EXCLUSIONS
                )
                outlines = [piece for piece in outlines if piece.source_id not in HOLDOUT_EXCLUSIONS]
            upstream = UPSTREAM + "2d_irregular/gardeyn/" + filename
            jobs[name] = {
                "family": family, "split": split, "source_url": upstream,
                "strip_height_source_units": str(strip_height), "excluded": exclusions,
                "source_shape_keys": shapes,
            }
            for source_id, key in shapes.items():
                previous = shape_index.setdefault(key, (split, name, source_id))
                if previous[0] != split:
                    raise ValueError(f"source contour repeated across splits: {previous} and {name}/{source_id}")
            for index, kit in enumerate(split_kits(outlines), start=1):
                case_id = f"{name}-kit{index:02}"
                path = f"{split}/{case_id}.json"
                try:
                    raw, problem, scale = convert(kit, strip_height)
                except ContractError as exc:
                    raise ValueError(f"{case_id} cannot satisfy the R0.7 geometry contract: {exc}") from exc
                releases[path] = raw
                cases[split].append({
                    "id": case_id, "input": path, "sha256": digest(raw), "split": split, "family": family,
                    "metadata": {
                        "source_job": name, "source_sha256": SOURCES[filename], "source_url": upstream,
                        "problem_digest": problem.problem_digest,
                        "mm_per_source_unit": str(scale), "kit_area_mm2": str(problem.a_kit_interval[0]),
                        "source_demands": {f"p{o.source_id}": o.demand for o in kit},
                        "quotas": {piece.id: piece.quantity for piece in problem.pieces},
                    },
                })
    for split, records in cases.items():
        releases[f"{split}-cases.json"] = encode(records)
    releases["provenance.json"] = encode({
        "dataset": "ESICUP GARDEYN", "revision": PIN, "paper": PAPER, "spdx": "CC0-1.0",
        "license_url": UPSTREAM + "LICENSE", "dataset_readme_url": UPSTREAM + "2d_irregular/gardeyn/README.md",
        "raw_sha256": SOURCES, "jobs": jobs,
        "grouping": "Paper section 12 contributor and application; official garment remains development.",
        "rotation_constraint": "Inherited R0.7 continuous rotations, no reflections; source rotation lists omitted.",
        "adaptation": (
            "Real simple polygons only. Remove exact repeated closing/consecutive and redundant collinear points. "
            "Exclude contours beyond 256 vertices after this cleanup. Translate each bbox origin to (0,0), "
            "orient CCW, partition source-ID order evenly into groups of at most 30 types, cap each kit at 40 "
            "copies with largest remainders. Uniform scale per kit from 1500 / source strip height, capped to "
            "5990 x 1490 mm per part at zero rotation, then multiply by 7/8 until pre-rounding kit area is at "
            "most 45% of the sheet. Quantize to 1e-6 mm ties-to-even, remove redundant grid points, "
            "and check with the R0.7 input parser."
        ),
        "holdout_scope": (
            "One prospective external family and one source job. Multiple kits share that job. "
            "Exclude the five heldout source IDs flagged by outline-overlap-audit.json before solver exposure. "
            "Keep heldout solver results sealed through configuration freeze. Public inputs are identifiable."
        ),
    })
    releases["SHA256SUMS"] = "".join(f"{digest(raw)}  {name}\n" for name, raw in sorted(releases.items())).encode("ascii")
    for name, raw in releases.items():
        path = output_dir / name
        if path.exists() and path.read_bytes() != raw:
            raise ValueError(f"frozen artifact differs: {path}")
    for name, raw in releases.items():
        path = output_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("xb") as handle:
                handle.write(raw)
        except FileExistsError:
            if path.read_bytes() != raw:
                raise ValueError(f"frozen artifact differs: {path}") from None
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True, help=f"directory containing pinned ESICUP {PIN} data")
    parser.add_argument("--output", type=Path, required=True, help="directory for write-once cases and registers")
    args = parser.parse_args()
    cases = prepare(args.sources, args.output)
    print(", ".join(f"{split}={len(rows)}" for split, rows in cases.items()))


if __name__ == "__main__":
    main()
