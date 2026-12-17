'''Convert pinned fabrication outlines to R0.7 and freeze auditable split indexes.'''

import argparse
from collections import Counter
from math import floor, pi, sqrt
from pathlib import Path
import json

from shapely import Polygon

from adagraph_nest.r07.problem import parse
from prepare_i7_real_data import digest, encode, normalize, shape_key
from v04_fabrication_geometry import dxf_outlines, svg_enclosure
from v04_outline_audit import Outline, OutlineIndex, audit_description, baseline, input_outlines, screen

SHEET_L, SHEET_W = 6000, 1500
WORKLOAD_AREA = {"development": 2_850_000, "heldout": 2_850_000}


def checked(root, receipt):
    path = (root / receipt["file"]).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("raw path leaves source directory")
    data = path.read_bytes()
    if digest(data) != receipt["sha256"]:
        raise ValueError(f"source checksum drift: {receipt['file']}")
    return data


def outlines(job, raw_dir, flags):
    for receipt in job["inputs"]:
        data = checked(raw_dir, receipt)
        kind = job["format"]
        if kind == "svg-fusion":
            rows = svg_enclosure(data)
        else:
            entity = {"dxf-panel": "LWPOLYLINE", "dxf-cnc": "POLYLINE", "dxf-circle": "CIRCLE"}[kind]
            excluded = []
            rows = dxf_outlines(data, kind=entity, mm=job.get("mm_per_unit", 1), layer=job.get("layer"), excluded=excluded)
            flags.extend({**row, "outline": f"{receipt['file']}#{row['outline']}"} for row in excluded)
        for contour in rows:
            yield f"{receipt['file']}#{contour.id}", contour


def canonical(contours):
    ordered = {}
    for identity, contour in contours:
        if contour.radius is not None:
            key = ("disk", round(contour.radius, 3))
        else:
            # Merge identical cut outlines only when source dimensions also agree.
            vertices = normalize([(round(x * 1000), round(y * 1000)) for x, y in contour.vertices])
            area2 = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(vertices, vertices[1:] + vertices[:1]))
            key = (shape_key(vertices), abs(area2))
        if key not in ordered:
            ordered[key] = [contour, []]
        ordered[key][1].append(identity)
    return list(ordered.values())


def convert(contours, split):
    area = 0.0
    longest = 0.0
    for contour, sources in contours:
        if contour.radius is None:
            polygon = Polygon(contour.vertices)
            area += polygon.area * len(sources)
            longest = max(longest, *(polygon.bounds[i+2] - polygon.bounds[i] for i in range(2)))
        else:
            area += pi * contour.radius**2 * len(sources)
            longest = max(longest, contour.radius * 2)
    scale = min(sqrt(WORKLOAD_AREA[split] / area), 0.94 * SHEET_W / longest)
    pieces = []
    for i, (contour, sources) in enumerate(contours):
        piece = {"id": f"p{i+1:02}", "quantity": len(sources)}
        if contour.radius is not None:
            radius = floor(scale * contour.radius)
            if radius <= 0:
                raise ValueError("scaled disk vanished")
            piece["radius"] = radius
        else:
            ring = normalize([(round(x*scale*1000), round(y*scale*1000)) for x, y in contour.vertices])
            piece["vertices"] = [[float(x / 1000), float(y / 1000)] for x, y in ring]
        pieces.append(piece)
    raw = encode({"L": SHEET_L, "W": SHEET_W, "pieces": pieces})
    return raw, scale


def geometry_features(raw):
    problem = parse(raw)
    polygons = [Polygon(p.vertices) for p in problem.pieces if p.vertices is not None]
    kit_pieces = sum(p.quantity for p in problem.pieces)
    return {
        "piece_types": len(problem.pieces), "kit_pieces": kit_pieces,
        "circle_fraction": sum(p.quantity for p in problem.pieces if p.radius is not None) / kit_pieces,
        "vertices_total": sum(len(p.vertices or ()) for p in problem.pieces),
        "minimum_polygon_solidity": min((p.area / p.convex_hull.area for p in polygons), default=None),
        "kit_area_fraction_lower": float(problem.a_kit_interval[0] / (problem.L*problem.W)),
        "model_area_bound": int((problem.L*problem.W) / problem.a_kit_interval[0]),
        "problem_digest": problem.problem_digest,
    }


def build(catalog, raw_dir, contest_dir, previous, output, contest_register):
    spec = json.loads(catalog.read_bytes())
    jobs = tuple(spec["jobs"])
    if len({job["id"] for job in jobs}) != len(jobs):
        raise ValueError("duplicate source job")
    groups, snapshot = baseline(contest_dir, previous)
    previous_indexes = {key: OutlineIndex(value) for key, value in groups.items()}
    output.mkdir(parents=True, exist_ok=False)
    audit = {"spec": audit_description(), "previous_geometry_snapshots": snapshot, "jobs": {}}
    dev_outlines = []
    for split in ("development", "heldout"):
        rows = []
        (output / split).mkdir()
        indexes = (dict(previous_indexes, new_development=OutlineIndex(dev_outlines))
                   if split == "heldout" else {"i7-heldout": previous_indexes["i7-heldout"]})
        for job in jobs:
            family = spec["families"][job["family"]]
            if family["split"] != split:
                continue
            if "rights_evidence" in family:
                checked(raw_dir, family["rights_evidence"])
            admitted = []
            flags = []
            for identity, contour in outlines(job, raw_dir, flags):
                ring = None if contour.vertices is None else normalize(
                    [(round(x*1000), round(y*1000)) for x, y in contour.vertices]
                )
                blocked, nearest = screen(Outline(identity, ring), indexes)
                flags.append({"outline": identity, "admitted": not blocked, "nearest": nearest})
                if not blocked:
                    admitted.append((identity, contour))
            audit["jobs"][job["id"]] = {"outlines": flags, "cases": []}
            reduced = canonical(admitted)
            for offset in range(0, len(reduced), 24):
                items = reduced[offset:offset+24]
                while items:
                    raw, scale = convert(items, split)
                    ident = f"{job['id']}-kit{offset//24+1:02}"
                    new_outlines = list(input_outlines(ident, raw))
                    permitted = [not screen(outline, indexes)[0] for outline in new_outlines]
                    if all(permitted):
                        break
                    flags.extend({"outline": sources, "admitted": False, "reason": "wire_overlap"}
                                 for allowed, (_, sources) in zip(permitted, items) if not allowed)
                    items = [item for allowed, item in zip(permitted, items) if allowed]
                if not items:
                    continue
                path = Path(split) / f"{ident}.json"
                meta = {
                    "source_job": job["id"], "spdx": family["spdx"],
                    "scale": scale, "pieces_from": [sources for _, sources in items],
                    **geometry_features(raw),
                }
                (output / path).write_bytes(raw)
                rows.append({"id": ident, "input": path.as_posix(), "sha256": digest(raw),
                             "family": job["family"], "split": split, "metadata": meta})
                audit["jobs"][job["id"]]["cases"].append(ident)
                if split == "development":
                    dev_outlines.extend(new_outlines)
        (output / f"{split}-cases.json").write_bytes(encode(rows))
        print(split, Counter(row["family"] for row in rows))
    # Contest geometry remains local. Stratify deterministically by observed file features.
    candidates = []
    for path in sorted(contest_dir.glob("set_*.json")):
        raw = path.read_bytes()
        features = geometry_features(raw)
        candidates.append((path, digest(raw), features))
    ordered = sorted(candidates, key=lambda row: row[2]["kit_area_fraction_lower"])
    segments = [ordered[50:250], ordered[375:625], ordered[-250:-50]]
    feature_key = ("piece_types", "vertices_total", "kit_pieces")
    selected = [sorted(group, key=lambda row: row[2][key])[len(group)//2]
                for group, key in zip(segments, feature_key)]
    contest_rows = [{"id": path.stem, "input": str(path.resolve()), "sha256": sha,
                     "family": "contest-training", "split": "development",
                     "metadata": {"source_job": "contest-training-release", **features}}
                    for path, sha, features in selected]
    contest_register.write_bytes(encode(contest_rows))
    (output / "outline-overlap-audit.json").write_bytes(encode(audit))
    (output / "provenance.json").write_bytes(encode({
        "format": "agn.v04.fabrication.v1", "source_catalog_sha256": digest(catalog.read_bytes()),
        "families": spec["families"], "outputs": {"L": SHEET_L, "W": SHEET_W},
        "conversion": "Outer contours only. Arcs flattened; cutouts discarded. Common scale per kit with bounded longest axis and area. Repeated outlines preserve multiplicity. Drawings are not official judge cases.",
        "contest": "Local training subset; publication does not include its geometry.",
    }))
    hashes = [f"{digest(path.read_bytes())}  {path.relative_to(output).as_posix()}" for path in sorted(output.rglob("*"))
              if path.is_file()]
    (output / "SHA256SUMS.txt").write_text("\n".join(hashes) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("catalog", "raw-dir", "contest-dir", "previous", "output", "contest-register"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    build(**vars(args))


if __name__ == "__main__":
    main()
