"""Build the local V06 heldout register from pinned cuts and prior input geometry."""

import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import re

from adagraph_nest.r07.problem import parse
from prepare_i7_real_data import digest, encode, normalize, shape_key
from prepare_v04_data import checked, convert, geometry_features
from v04_fabrication_geometry import polygon_contour
from v04_outline_audit import Outline, OutlineIndex, audit_description, input_outlines, screen
from v05_external_data import esicup_cuts, cut_outline, sparrow_outlines
from v06_holdout_dxf import exterior_cuts
from v06_holdout_illustrator import illustrator_cuts

REFERENCE_REGISTERS = {
    "official": ("V05/data/official-all-ranked.json",),
    "i7": (
        "I6-I7-R07/data/development-cases.json", "I6-I7-R07/data/heldout-cases.json",
        "I6-I7-R07/data/pre-screen-audit/heldout-cases.json",
    ),
    "v04": (
        "V04/data/development-cases.json", "V04/data/heldout-cases.json",
        "V04/data-staging-oversize-contour/development-cases.json",
    ),
    "v05": (
        "V05/data/external-development.json", "V05/data/heldout-cases.json",
        "V05/data/candidate-audit/external-development.json", "V05/data/candidate-audit/heldout-cases.json",
    ),
}
REFERENCE_MANIFESTS = (
    "I4-I5-R07/native-boundary-results/manifest.json",
    "V05/action-collection-results/manifest.json",
    "V06/calibration-p2/manifest.json",
)
FORMAT = "agn.v06.holdout.v1"
SAFE_ID = re.compile(r"[a-z0-9][a-z0-9-]*")


def prior_registers(workspace, registers, *, official=False, manifest=False):
    outlines, hashes, families = [], {}, set()
    files = set()
    for name in registers:
        register = workspace / "experiments" / name
        raw_register = register.read_bytes()
        hashes[f"register:{name}"] = digest(raw_register)
        document = json.loads(raw_register)
        rows = document["cases"] if manifest else document
        if not rows:
            raise ValueError(f"empty reference register {name}")
        for row in rows:
            path = (register.parent / row["input"]).resolve()
            if not path.is_relative_to(workspace):
                raise ValueError(f"reference leaves workspace: {path}")
            raw = path.read_bytes()
            if digest(raw) != row["sha256"]:
                raise ValueError(f"reference checksum drift: {path}")
            hashes[path.relative_to(workspace).as_posix()] = row["sha256"]
            families.add(row["family"])
            if path not in files:
                outlines.extend(input_outlines(row["id"], raw))
            files.add(path)
    if official:
        train = workspace / "datasets/ITHackathon/train"
        expected = {train / f"set_{number:06}.json" for number in range(1000)}
        if files != expected or set(train.glob("set_*.json")) != expected:
            raise ValueError("reference requires the complete official 1000-case inventory")
    return outlines, hashes, families


def references(workspace, source_spec):
    groups, receipts, families = {}, {}, set()
    for name, registers in REFERENCE_REGISTERS.items():
        groups[name], receipts[name], seen = prior_registers(workspace, registers, official=name == "official")
        families.update(seen)
    groups["campaign-inputs"], receipts["campaign-inputs"], seen = prior_registers(
        workspace, REFERENCE_MANIFESTS, manifest=True,
    )
    families.update(seen)
    gardeyn = workspace / "datasets/esicup-gardeyn-154a8f0"
    groups["gardeyn-original"], receipts["gardeyn-original"] = [], {}
    for index in range(10):
        path = gardeyn / f"gardeyn{index}.json"
        raw = path.read_bytes()
        receipts["gardeyn-original"][path.name] = digest(raw)
        for item in json.loads(raw, parse_float=Decimal)["items"]:
            if item["shape"]["type"] != "simple_polygon":
                raise ValueError("unexpected original Gardeyn shape")
            ring = normalize(item["shape"]["data"])
            groups["gardeyn-original"].append(Outline(f"{path.stem}/{item['id']}", ring))
    groups["sparrow"], receipts["sparrow"] = sparrow_outlines(workspace / "backends/sparrow-v0.3.0/data/input")
    classic_root = workspace / "experiments/V05/data/raw-external"
    groups["esicup-classic"], receipts["esicup-classic"] = [], {}
    for record in source_spec["handbook"]["esicup_inputs"]:
        raw = checked(classic_root, record)
        receipts["esicup-classic"][record["file"]] = record["sha256"]
        for cut in esicup_cuts(raw):
            outline = cut_outline(cut)
            groups["esicup-classic"].append(Outline(f"{record['file']}#{outline.identity}", outline.vertices))
    census = {
        name: {"outline_count": len(group), "files_sha256": digest(encode(receipts[name])),
               "snapshot": receipts[name]}
        for name, group in groups.items()
    }
    return {name: OutlineIndex(group) for name, group in groups.items()}, census, families


def extract(raw, drawing):
    if drawing["kind"] == "dxf":
        contours, excluded = exterior_cuts(
            raw, units=drawing["units"], handles=drawing.get("handles"), expected_ids=drawing["exteriors"],
        )
    elif drawing["kind"] == "illustrator-cut-sheet":
        contours = illustrator_cuts(raw, drawing["chains"])
        excluded = []
    elif drawing["kind"] == "cut-path-export":
        exported = json.loads(raw)
        if exported["units"] != "mm":
            raise ValueError("expected millimetres in drafted cut export")
        pieces = exported["cuts"]
        if [piece["id"] for piece in pieces] != drawing["exteriors"]:
            raise ValueError("drafted cuts differ from the reviewed cut IDs")
        if any(piece["quantity"] != drawing["quantities"][piece["id"]] for piece in pieces):
            raise ValueError("drafted quantities differ from the reviewed cut list")
        contours = [(polygon_contour(piece["id"], piece["vertices"]), piece["vertices"]) for piece in pieces]
        excluded = []
    else:
        raise ValueError("unrecognized cut format")
    split_mirrored = set(drawing.get("mirrored", []))
    if split_mirrored - set(drawing["exteriors"]):
        raise ValueError("mirrored cut ID absent from drawing")
    for contour, points in contours:
        identity = f"{drawing['file']}#{contour.id}"
        source_outline = normalize([(round(x * 1000), round(y * 1000)) for x, y in points])
        quantity = drawing.get("quantities", {}).get(contour.id, 1)
        if contour.id in split_mirrored:
            if type(quantity) is not int or quantity < 2 or quantity % 2:
                raise ValueError(f"expected pairs in mirrored cut quantity: {identity}")
            reflected_points = [(-x, y) for x, y in points]
            reflected = polygon_contour(contour.id, reflected_points)
            reflected_outline = normalize([(-x, y) for x, y in source_outline])
            yield identity, contour, source_outline, quantity // 2, excluded
            yield f"{identity}/mirrored", reflected, reflected_outline, quantity // 2, excluded
        else:
            yield identity, contour, source_outline, quantity, excluded


def build_case(job, family, raw_dir, indexes):
    accepted, audit = [], {"source": [], "wire": [], "drawings": {}}
    for drawing in job["drawings"]:
        raw = checked(raw_dir, drawing)
        for identity, contour, points, quantity, inner in extract(raw, drawing):
            if type(quantity) is not int or quantity < 1:
                raise ValueError(f"invalid source quantity {identity}")
            blocked_source, nearest_source = screen(Outline(identity, points), indexes)
            reduced = normalize([(round(x * 1000), round(y * 1000)) for x, y in contour.vertices])
            blocked_reduced, nearest_reduced = screen(Outline(identity, reduced), indexes)
            if not blocked_source and not blocked_reduced:
                accepted.append((contour, [identity] * quantity))
            audit["source"].append({
                "outline": identity, "quantity": quantity, "flattened_matches": nearest_source,
                "reduced_matches": nearest_reduced, "simplify_mm": contour.simplify_mm,
                "screen_passed": not (blocked_source or blocked_reduced),
            })
            audit["drawings"][drawing["file"]] = {"dropped_inner_loops_or_drill_holes": inner}
    while accepted:
        raw, scale = convert(accepted, "heldout")
        outlines = list(input_outlines(job["id"], raw))
        matched = [screen(outline, indexes) for outline in outlines]
        audit["wire"].append([{"sources": sources, "matches": matches, "rejected": flag}
                              for (_, sources), (flag, matches) in zip(accepted, matched, strict=True)])
        if not any(flag for flag, _ in matched):
            break
        accepted = [entry for entry, (flag, _) in zip(accepted, matched, strict=True) if not flag]
    distinct = len({shape_key(outline.vertices) for outline in outlines}) if accepted else 0
    audit["distinct_wire_shapes"] = distinct
    if distinct < 2:
        audit["decision"] = "too_few_distinct_screened_outlines"
        return None, audit
    parse(raw)
    audit["decision"] = "admitted"
    row = {
        "id": job["id"], "input": f"heldout/{job['id']}.json", "sha256": digest(raw),
        "family": job["family"], "split": "heldout",
        "metadata": {
            **geometry_features(raw), "source_job": job.get("source_job", job["id"]), "spdx": family["spdx"],
            "source_scope": job["scope"], "common_scale": scale,
            "pieces_from": [sources for _, sources in accepted],
            "omitted_by_overlap": sum(entry["quantity"] for entry in audit["source"])
            - sum(len(sources) for _, sources in accepted),
        },
    }
    return (row, raw, outlines), audit


def build(workspace, source_catalog, raw_dir, output):
    catalog_bytes = source_catalog.read_bytes()
    catalog = json.loads(catalog_bytes)
    if catalog["format"] != FORMAT:
        raise ValueError("unsupported source catalog")
    source_spec = json.loads(Path(__file__).with_name("v05_external_sources.json").read_bytes())
    indexes, census, previous_families = references(workspace, source_spec)
    all_ids, admitted, audits = set(), [], {}
    for family, spec in catalog["families"].items():
        if not SAFE_ID.fullmatch(family) or family in previous_families:
            raise ValueError(f"invalid or previously exposed family {family}")
        for evidence in spec["evidence"]:
            checked(raw_dir, evidence)
    for exclusion in catalog.get("excluded_sources", []):
        for evidence in exclusion["evidence"]:
            checked(raw_dir, evidence)
    for job in catalog["jobs"]:
        job_id = job["id"]
        if not SAFE_ID.fullmatch(job_id) or job_id in all_ids:
            raise ValueError(f"invalid or duplicate job {job_id}")
        all_ids.add(job_id)
        family = catalog["families"][job["family"]]
        comparisons = dict(indexes, **{
            f"v06-{name}": OutlineIndex(o for row, _, outlines in admitted if row["family"] == name for o in outlines)
            for name in sorted({row["family"] for row, _, _ in admitted} - {job["family"]})
        })
        case, audits[job_id] = build_case(job, family, raw_dir, comparisons)
        if case is not None:
            admitted.append(case)
    rows = [row for row, _, _ in admitted]
    files = {row["input"]: raw for row, raw, _ in admitted}
    description = audit_description()
    description["policy"] = (
        "V06 rejects exact or normalized-near outlines against each listed reference and previously admitted "
        "V06 families, comparing flattened source geometry, reduced polygons and emitted wire polygons. "
        "Dependent designs retain a common family label. Each admitted kit requires two distinct shapes."
    )
    files.update({
        "heldout-cases.json": encode(rows),
        "outline-overlap-audit.json": encode({"description": description, "references": census, "jobs": audits}),
        "provenance.json": encode({
            "format": FORMAT, "catalog_sha256": digest(catalog_bytes), "catalog": catalog,
            "conversion": "Outer cuts only. V04 common scale per kit to 6000 x 1500 mm, capped by 2.85 m² "
            "kit area and 1410 mm source-axis span after scaling. Micron wire rounding. R0.7 uses its own "
            "spacing and pose rules. Source cutouts and other fabrication constraints are outside this model.",
            "scope": "Geometry-only suitability. Preserve creator credits and modifications for any later reuse. "
            "Freeze code, configuration, seed list, and case register before the first solver run.",
        }),
    })
    output.mkdir(parents=True, exist_ok=False)
    for path, raw in files.items():
        destination = output / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
    (output / "SHA256SUMS").write_text(
        "".join(f"{digest(raw)}  {path}\n" for path, raw in sorted(files.items())),
        encoding="ascii", newline="\n",
    )
    return Counter(row["family"] for row in rows)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("workspace", "source-catalog", "raw-dir", "output"):
        cli.add_argument(f"--{name}", required=True, type=Path)
    args = cli.parse_args()
    print(dict(build(args.workspace.resolve(), args.source_catalog, args.raw_dir, args.output)))


if __name__ == "__main__":
    main()
