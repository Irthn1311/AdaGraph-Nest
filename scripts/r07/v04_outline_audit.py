"""Geometry-only overlap screening for the V04 fabrication registers."""

from dataclasses import dataclass
from decimal import Decimal
import json

import numpy as np

from audit_i7_outline_overlap import SAMPLES, contour_spectrum, outline_distance
from prepare_i7_real_data import digest, encode, normalize, shape_key

THRESHOLD = 0.04


@dataclass(frozen=True)
class Outline:
    identity: str
    vertices: tuple | None


def baseline(contest, i7):
    """Load local prior inputs only. Never read benchmark reports or outcomes."""
    groups = {"contest-development": [], "i7-development": [], "i7-heldout": []}
    hashes = {group: {} for group in groups}
    files = sorted(contest.glob("set_*.json"))
    if [path.name for path in files] != [f"set_{index:06}.json" for index in range(1000)]:
        raise ValueError("expected the full 1000-file contest development set")
    for path in files:
        raw = path.read_bytes()
        hashes["contest-development"][path.name] = digest(raw)
        groups["contest-development"].extend(input_outlines(path.stem, raw))
    for split in ("development", "heldout"):
        group = f"i7-{split}"
        register = (i7 / f"{split}-cases.json").read_bytes()
        hashes[group]["register"] = digest(register)
        rows = json.loads(register)
        if not rows:
            raise ValueError(f"empty prior register: {split}")
        for row in rows:
            path = (i7 / row["input"]).resolve()
            if row["split"] != split or not path.is_relative_to(i7.resolve()):
                raise ValueError(f"unexpected prior input: {row['id']}")
            raw = path.read_bytes()
            if digest(raw) != row["sha256"]:
                raise ValueError(f"prior input changed: {row['id']}")
            hashes[group][row["input"]] = row["sha256"]
            groups[group].extend(input_outlines(row["id"], raw))
    snapshots = {
        name: {"file_count": len(items), "sha256": digest(encode(items)), "outline_count": len(groups[name])}
        for name, items in hashes.items()
    }
    return groups, snapshots


def input_outlines(case, raw):
    for piece in json.loads(raw, parse_float=Decimal)["pieces"]:
        vertices = normalize(piece["vertices"]) if "vertices" in piece else None
        yield Outline(f"{case}/{piece['id']}", vertices)


class OutlineIndex:
    def __init__(self, contours):
        self.exact = {}
        self.disk = None
        keys = []
        spectra = []
        for contour in contours:
            if contour.vertices is None:
                self.disk = self.disk or contour.identity
                continue
            key = shape_key(contour.vertices)
            if key not in self.exact:
                self.exact[key] = contour.identity
                keys.append(contour.identity)
                spectra.append(contour_spectrum(contour.vertices)[0])
        self.keys = keys
        self.spectra = np.asarray(spectra)

    def nearest(self, contour):
        if contour.vertices is None:
            return (self.disk, 0.0, True) if self.disk else None
        exact = self.exact.get(shape_key(contour.vertices))
        if exact:
            return exact, 0.0, True
        if not self.keys:
            return None
        distances = outline_distance(contour_spectrum(contour.vertices), self.spectra)
        nearest = int(np.argmin(distances))
        return self.keys[nearest], float(distances[nearest]), False


def screen(contour, indexes):
    nearest = []
    blocked = False
    for group, index in indexes.items():
        hit = index.nearest(contour)
        if hit is not None:
            identity, distance, exact = hit
            flag = distance <= THRESHOLD
            nearest.append({
                "reference_group": group, "reference_outline": identity, "rms": round(distance, 8),
                "exact_similarity": exact, "flagged": flag,
            })
            blocked |= flag
    return blocked, nearest


def audit_description():
    return {
        "polygon_metric": "Exact edge-ratio similarity plus normalized periodic perimeter RMS over sampled phase, rotation, scale and mirror.",
        "second_pass": "Repeat the screen on emitted wire coordinates to catch rounding-induced collisions.",
        "samples": SAMPLES,
        "rms_threshold": THRESHOLD,
        "circle_rule": "All true circles are equivalent under scale. Circle and polygon are separate shape kinds.",
        "policy": (
            "Screen new development against the prior I7 holdout. Screen fresh holdout against admitted "
            "new development and both prior registers and the full contest development set. "
            "Exclude flagged outlines before case generation. Families and jobs are retained as groups."
        ),
        "limits": (
            "The check compares only supported outer contours from the listed inputs. "
            "This finite screen cannot establish complete absence of design lineage or subshape similarity."
        ),
    }
