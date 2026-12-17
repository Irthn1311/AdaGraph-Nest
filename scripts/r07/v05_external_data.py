"""Build V05 external development and sealed holdout registers from geometry only."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from math import ceil, cos, pi, radians, sin, sqrt
from pathlib import Path
from xml.etree import ElementTree

from shapely import Polygon

from adagraph_nest.r07.problem import parse
from prepare_i7_real_data import normalize, shape_key
from prepare_v04_data import checked, convert
from v04_fabrication_geometry import (
    _flat, _lwpoints, dxf_entities, expand_arcs, polygon_contour,
)
from v04_outline_audit import Outline, OutlineIndex, audit_description, baseline, input_outlines, screen
from v05_official_eda import case_metrics, encode

# These are independent jobs only after provenance review and both contour screens.
MIN_HOLDOUT_TYPES = 2
SPARROW_PIN = "v0.3.0"
MESH_MM = 1000


@dataclass(frozen=True)
class Cut:
    identity: str
    contour: object
    quantity: int = 1


def digest(raw):
    return sha256(raw).hexdigest()


def esicup_cuts(raw):
    sections = {}
    depth = 0
    for event, element in ElementTree.iterparse(BytesIO(raw), events=("start", "end")):
        if event == "start":
            depth += 1
            continue
        tag = element.tag.split("}")[-1]
        if depth == 2 and tag in {"problem", "polygons"}:
            sections[tag] = element
            if len(sections) == 2:
                break  # Stop before NFPs, IFPs or published solution elements.
        depth -= 1
    lot = sections["problem"].find("{*}lot")
    polygons = {p.attrib["id"]: p for p in sections["polygons"].findall("{*}polygon")}
    for piece in lot.findall("{*}piece"):
        (component,) = piece.findall("{*}component")
        poly = polygons[component.attrib["idPolygon"]]
        segments = poly.findall("{*}lines/{*}segment")
        if len(segments) != int(poly.attrib["nVertices"]):
            raise ValueError("historical outline must be a single linear polygon")
        points = [(Decimal(seg.get("x0").strip()), Decimal(seg.get("y0").strip())) for seg in segments]
        ends = [(Decimal(seg.get("x1").strip()), Decimal(seg.get("y1").strip())) for seg in segments]
        if ends != points[1:] + points[:1]:
            raise ValueError("disconnected historical outline")
        identity = piece.attrib["id"]
        yield Cut(identity, polygon_contour(identity, points), int(piece.attrib["quantity"]))


def _arc_points(attributes):
    cx, cy, radius = (float(attributes[key]) for key in ("10", "20", "40"))
    start, stop = (float(attributes[key]) for key in ("50", "51"))
    span = radians((stop - start) % 360)
    steps = ceil(span / min(pi / 36, sqrt(0.4 / radius)))
    if steps == 0:
        raise ValueError("zero span DXF arc")
    return [(cx + radius * cos(radians(start) + span * i / steps),
             cy + radius * sin(radians(start) + span * i / steps)) for i in range(steps + 1)]


def _connected_loops(edges):
    """Recover closed rings from semantically selected arcs and segments."""
    nodes = defaultdict(list)
    for handle, curve in edges.items():
        for point in (curve[0], curve[-1]):
            nodes[point].append(handle)
    pending = set(edges)
    unresolved = []
    loops = []
    while pending:
        start = min(pending)
        handles = [start]
        pending.remove(start)
        points = list(edges[start])
        while points[-1] != points[0]:
            at = points[-1]
            candidates = [handle for handle in nodes[at] if handle in pending]
            if len(nodes[at]) != 2 or len(candidates) != 1:
                break
            (handle,) = candidates
            curve = edges[handle]
            points.extend((curve if curve[0] == at else curve[::-1])[1:])
            handles.append(handle)
            pending.remove(handle)
        if points[0] == points[-1] and all(len(nodes[point]) == 2 for point in
                                          (end for h in handles for end in (edges[h][0], edges[h][-1]))):
            loops.append((min(handles), [(x / MESH_MM, y / MESH_MM) for x, y in points[:-1]]))
        else:
            unresolved.extend(handles)
    return loops, sorted(unresolved)


def dxf_cuts(raw, job):
    rings, flags, edges = [], [], {}
    for entity, tags in dxf_entities(raw):
        attrs = dict(tags)
        if job["reader"] == "dxf-closed-layer":
            if attrs.get("8") != job["layer"]:
                continue
            identity = attrs["5"]
            if entity != "LWPOLYLINE" or int(attrs.get("70", 0)) != 1:
                flags.append({"source_outline": identity, "reason": "not_a_closed_cut_polyline"})
                continue
            _flat(attrs)
            rings.append((identity, expand_arcs(_lwpoints(tags, 1))))
        elif entity in {"LINE", "ARC"}:
            _flat(attrs)
            identity = attrs["5"]
            points = (_arc_points(attrs) if entity == "ARC" else
                      [(float(attrs[x]), float(attrs[y])) for x, y in (("10", "20"), ("11", "21"))])
            edges[identity] = tuple((round(x * MESH_MM), round(y * MESH_MM)) for x, y in points)
        elif entity not in {"MTEXT", "CIRCLE"}:
            raise ValueError(f"unrecognized rack DXF entity: {entity}")
    if edges:
        rings, unresolved = _connected_loops(edges)
        flags.extend({"source_outline": handle, "reason": "unresolved_line_or_arc"} for handle in unresolved)
    polygons = [(identity, points, Polygon(points)) for identity, points in rings]
    cuts = []
    for identity, points, poly in polygons:
        if not poly.is_valid:
            flags.append({"source_outline": identity, "reason": "invalid_source_ring"})
        elif any(shell.is_valid and shell.area > poly.area and shell.covers(poly)
                 for _, _, shell in polygons):
            flags.append({"source_outline": identity, "reason": "interior_contour"})
        else:
            cuts.append(Cut(identity, polygon_contour(identity, points)))
    return cuts, flags


def svg_rectangle(raw, identity):
    root = ElementTree.fromstring(raw)
    (rect,) = [e for e in root.findall(".//{*}rect") if e.get("id") == identity]
    if "transform" in rect.attrib or any(float(rect.get(k, "0")) for k in ("rx", "ry")):
        raise ValueError("expected a square-corner SVG panel")
    vw, vh = map(float, root.get("viewBox").split()[2:])
    if not all(root.get(k).endswith("mm") for k in ("width", "height")):
        raise ValueError("expected explicit SVG millimetres")
    w, h = [float(root.get(key).removesuffix("mm")) * float(rect.get(key)) / span
            for key, span in (("width", vw), ("height", vh))]
    return Cut(identity, polygon_contour(identity, [(0, 0), (w, 0), (w, h), (0, h)]))


def holdout_inputs(raw_dir, job):
    cuts, rejected = [], []
    checked(raw_dir, job["evidence"])
    if "documentation" in job:
        checked(raw_dir, job["documentation"])
    for index, receipt in enumerate(job["inputs"]):
        raw = checked(raw_dir, receipt)
        if job["reader"] == "svg-rect":
            part, flags = [svg_rectangle(raw, job["exterior_ids"][index])], []
        else:
            part, flags = dxf_cuts(raw, job)
        cuts.extend(replace(cut, identity=f"{receipt['file']}#{cut.identity}") for cut in part)
        rejected.extend({**flag, "input": receipt["file"]} for flag in flags)
    return cuts, rejected


def register_outlines(root):
    groups, receipts, families = {}, {}, set()
    for split in ("development", "heldout"):
        register = (root / f"{split}-cases.json").read_bytes()
        records = json.loads(register)
        if not records:
            raise ValueError(f"empty reference register: {root.name}/{split}")
        groups[split] = []
        receipts[split] = {"register_sha256": digest(register), "input_sha256": {}}
        for row in records:
            path = (root / row["input"]).resolve()
            if not path.is_relative_to(root.resolve()) or row["split"] != split:
                raise ValueError("invalid reference geometry path or split")
            raw = path.read_bytes()
            if digest(raw) != row["sha256"]:
                raise ValueError("reference input checksum drift")
            groups[split].extend(input_outlines(row["id"], raw))
            receipts[split]["input_sha256"][row["id"]] = row["sha256"]
            families.add(row["family"])
    return groups, receipts, families


def sparrow_outlines(root):
    groups, receipts = [], {}
    files = sorted(root.glob("*.json"))
    if len(files) < 20:
        raise ValueError("expected the complete Sparrow input-only reference directory")
    for path in files:
        raw = path.read_bytes()
        for item in json.loads(raw, parse_float=Decimal)["items"]:
            shape = item["shape"]
            shape_kind = shape["type"]
            if shape_kind not in {"simple_polygon", "polygon"}:
                raise ValueError(f"unsupported Sparrow reference shape: {shape_kind}")
            data = shape["data"] if shape_kind == "simple_polygon" else shape["data"]["outer"]
            groups.append(Outline(f"{path.stem}/{item['id']}", normalize(data)))
        receipts[path.name] = digest(raw)
    return groups, receipts


def cut_outline(cut):
    points = normalize([(round(x * MESH_MM), round(y * MESH_MM)) for x, y in cut.contour.vertices])
    return Outline(cut.identity, points)


def batches(cuts):
    batch = []
    capacity = 40
    for cut in cuts:
        remaining = cut.quantity
        while remaining:
            take = min(remaining, capacity)
            batch.append(replace(cut, quantity=take))
            capacity -= take
            remaining -= take
            if not capacity or len(batch) == 30:
                yield batch
                batch, capacity = [], 40
    if batch:
        yield batch


def filter_cuts(cuts, indexes):
    accepted, rows = [], []
    for cut in cuts:
        blocked, nearest = screen(cut_outline(cut), indexes)
        if not blocked:
            accepted.append(cut)
        rows.append({"source_outline": cut.identity, "quantity": cut.quantity, "source_admitted": not blocked,
                     "nearest": nearest, "simplification_mm": cut.contour.simplify_mm})
    return accepted, rows


def convert_job(cuts, job, split, indexes):
    rows, emitted, receipt = [], [], []
    for batch_no, batch in enumerate(batches(cuts), 1):
        identity = f"{job['id']}-kit{batch_no:02}"
        while batch:
            raw, scale = convert([(cut.contour, [cut.identity] * cut.quantity) for cut in batch], split)
            outlines = list(input_outlines(identity, raw))
            results = [screen(outline, indexes) for outline in outlines]
            receipt.extend({"id": cut.identity, "case": identity, "rejected": blocked, "nearest": nearest}
                           for cut, (blocked, nearest) in zip(batch, results))
            if not any(blocked for blocked, _ in results):
                break
            batch = [cut for cut, (blocked, _) in zip(batch, results) if not blocked]
        if not batch:
            continue
        problem = parse(raw)
        path = f"{'external-development' if split == 'development' else 'heldout'}/{identity}.json"
        row = {"id": identity, "input": path, "sha256": problem.source_sha256, "split": split,
               "family": job["family"], "metadata": {**case_metrics(problem), "source_job": job["id"],
               "spdx": job["spdx"], "common_scale": scale,
               "derived_from": [{"outline": c.identity, "quantity": c.quantity} for c in batch]}}
        emitted.extend(outlines)
        rows.append((row, raw))
    return rows, emitted, receipt


def write_files(output, files):
    for relative, raw in files.items():
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(path.name + ".tmp")
        temp.write_bytes(raw)
        temp.replace(path)


def build(catalog, raw_dir, contest_dir, i7_data, v04_data, sparrow_inputs, output):
    spec = json.loads(catalog.read_bytes())
    groups, snapshot = baseline(contest_dir, i7_data)
    v04, v04_receipts, previous_families = register_outlines(v04_data)
    groups.update({f"v04-{split}": group for split, group in v04.items()})
    snapshot["v04"] = v04_receipts
    checked(raw_dir, spec["handbook"]["esicup_license"])
    classics = {}
    for source in spec["handbook"]["esicup_inputs"]:
        name = Path(source["file"]).stem
        classics[name] = [Outline(f"{name}/{cut.identity}", cut_outline(cut).vertices)
                          for cut in esicup_cuts(checked(raw_dir, source))]
    sparrow, snapshot[f"sparrow-{SPARROW_PIN}-inputs"] = sparrow_outlines(sparrow_inputs)
    groups["handbook-esicup-inputs"] = [outline for outlines in classics.values() for outline in outlines]
    groups["sparrow-inputs"] = sparrow
    indexes = {key: OutlineIndex(group) for key, group in groups.items()}
    dev_indexes = {key: value for key, value in indexes.items()
                   if key not in {"handbook-esicup-inputs", "sparrow-inputs"}}
    evidence = {"description": audit_description(), "reference_receipts": snapshot,
                "reference_outline_counts": {group: len(outlines) for group, outlines in groups.items()},
                "historical_jobs": {}, "heldout_jobs": {}}
    dev, heldout, admitted_development, admitted_holdout = [], [], [], []
    for job in spec["historical"]:
        checked(raw_dir, job["source"])
        cuts = list(esicup_cuts(checked(raw_dir, job["input"])))
        accepted, source_results = filter_cuts(cuts, dev_indexes)
        rows, geometry, wire = convert_job(accepted, job, "development", dev_indexes)
        dev.extend(rows)
        admitted_development.extend(geometry)
        other_classics = OutlineIndex(outline for name, refs in classics.items()
                                      if "esicup-" + name != job["id"] for outline in refs)
        evidence["historical_jobs"][job["id"]] = {
            "source": source_results, "wire": wire, "cases": [row["id"] for row, _ in rows],
            "handbook_membership": "familiar historical source, development-only",
            "classical_nearest": [
                {"source_outline": cut.identity,
                 "nearest": screen(cut_outline(cut), {"other_classics": other_classics})[1]}
                for cut in cuts
            ],
        }
    indexes["v05-historical-development"] = OutlineIndex(admitted_development)
    _, _, i7_families = register_outlines(i7_data)
    for job in spec["holdout"]:
        family = job["family"]
        if family in (previous_families | i7_families | {j["family"] for j in spec["historical"]}):
            raise ValueError("heldout family was already used")
        cuts, parse_flags = holdout_inputs(raw_dir, job)
        job_indexes = dict(indexes, already_admitted_new_holdout=OutlineIndex(admitted_holdout))
        accepted, source_results = filter_cuts(cuts, job_indexes)
        rows, geometry, wire = convert_job(accepted, job, "heldout", job_indexes)
        unique_count = len({shape_key(outline.vertices) for outline in geometry})
        if unique_count >= MIN_HOLDOUT_TYPES:
            heldout.extend(rows)
            admitted_holdout.extend(geometry)
        else:
            rows = []
        evidence["heldout_jobs"][job["id"]] = {
            "family": family, "extraction_exclusions": parse_flags, "source": source_results, "wire": wire,
            "distinct_wire_types": unique_count, "cases": [row["id"] for row, _ in rows],
            "decision": "admitted" if rows else "too_few_distinct_screened_outlines",
        }

    dev_rows = [row for row, _ in dev]
    hold_rows = [row for row, _ in heldout]
    provenance = {
        "format": "agn.v05.external-data.v1",
        "source_catalog_sha256": digest(catalog.read_bytes()),
        "source_catalog": spec,
        "conversion": "Outer contours and retained source quantities only. Closed cuts are grouped into R0.7 kits of at most 40 pieces and 30 types. Each kit uses a common geometry scale, micron rounding, and fixed 6000 by 1500 mm sheet. Original stock sizes, kerf, cutouts, and orientation restrictions are outside R0.7 adaptation.",
        "screen": "Holdout provenance review and exact-invariant or sampled normalized contour screening before and after wire conversion, including prior development, prior holdout, classical geometry, and new development and holdout. Both near and exact matches are excluded.",
        "historical": "Known literature instances are added only to broad garment development. Geometry matched to prior data is excluded. Classic source memberships and near-neighbor relationships stay visible in the private audit.",
        "holdout": "Geometry-only eligibility. Freeze code, configuration and seed list before measuring outcomes. Cluster by family and underlying job.",
        "rights": "Local conversion. Preserve attribution and license obligations for derivatives before any future distribution.",
    }
    summary = {
        "scope": "Geometry-only R0.7 data preparation",
        "historical_development_cases": len(dev_rows),
        "historical_development_jobs": len({row["metadata"]["source_job"] for row in dev_rows}),
        "historical_development_families": len({row["family"] for row in dev_rows}),
        "heldout_cases": len(hold_rows),
        "heldout_jobs": len({row["metadata"]["source_job"] for row in hold_rows}),
        "heldout_families": len({row["family"] for row in hold_rows}),
        "heldout_designs": [{key: job[key] for key in ("credit", "project", "spdx")}
                            for job in spec["holdout"] if evidence["heldout_jobs"][job["id"]]["cases"]],
        "outcome_scope": "No solver trials, placements, or performance outcomes were used for eligibility.",
    }
    files = {row["input"]: raw for row, raw in dev + heldout}
    files.update({
        "external-development.json": encode(dev_rows),
        "external-provenance.json": encode(provenance),
        "external-outline-audit-private.json": encode(evidence),
        "external-summary-public.json": encode(summary),
        "heldout-cases.json": encode(hold_rows),
    })
    checksums = "".join(f"{digest(raw)}  {path}\n" for path, raw in sorted(files.items()))
    files["external-SHA256SUMS.txt"] = checksums.encode("ascii")
    write_files(output, files)
    print("historical development:", Counter(row["metadata"]["source_job"] for row in dev_rows))
    print("heldout:", Counter(row["family"] for row in hold_rows))
    print("holdout eligibility:", {k: (v["decision"], v["distinct_wire_types"])
                                  for k, v in evidence["heldout_jobs"].items()})


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("catalog", "raw-dir", "contest-dir", "i7-data", "v04-data", "sparrow-inputs", "output"):
        cli.add_argument(f"--{name}", required=True, type=Path)
    build(**vars(cli.parse_args()))


if __name__ == "__main__":
    main()
