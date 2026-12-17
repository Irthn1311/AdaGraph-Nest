"""Screen admitted GARDEYN source contours for cross-split near duplicates."""

import argparse
import json
from pathlib import Path

import numpy as np

from prepare_i7_real_data import FAMILIES, HOLDOUT_EXCLUSIONS, PIN, checked_sources, load_job


SAMPLES = 128
THRESHOLD = 0.04


def contour_spectrum(vertices):
    """Sample by perimeter arclength, then center and normalize to unit RMS radius."""
    points = np.array([complex(float(x), float(y)) for x, y in vertices])
    closed = np.append(points, points[0])
    arclength = np.insert(np.cumsum(np.abs(np.diff(closed))), 0, 0)
    grid = np.linspace(0, arclength[-1], SAMPLES, endpoint=False)
    samples = np.interp(grid, arclength, closed.real) + 1j * np.interp(grid, arclength, closed.imag)
    samples -= samples.mean()
    samples /= np.sqrt(np.mean(np.abs(samples) ** 2))
    return np.fft.fft(samples), np.fft.fft(np.conjugate(samples[::-1]))


def outline_distance(reference, candidates):
    """RMS after best sampled phase, planar rotation, and either mirror convention."""
    forward, reflected = reference
    correlations = np.fft.ifft(np.stack((forward, reflected))[:, None, :] * candidates.conj(), axis=-1)
    similarity = np.max(np.abs(correlations), axis=(0, 2)) / SAMPLES
    return np.sqrt(np.maximum(0, 2 - 2 * similarity))


def audit(source_dir):
    source_data = checked_sources(source_dir)
    split_shapes = {"development": [], "heldout": []}
    for numbers, split, _ in FAMILIES:
        for number in numbers:
            name = f"gardeyn{number}"
            outlines, _, _, _ = load_job(source_data[f"{name}.json"], name)
            for outline in outlines:
                split_shapes[split].append((f"{name}/p{outline.source_id}", contour_spectrum(outline.vertices)))
    dev = split_shapes["development"]
    candidates = np.stack([contour[0] for _, contour in dev])
    closest = []
    flags = []
    for heldout_id, contour in split_shapes["heldout"]:
        distances = outline_distance(contour, candidates)
        nearest = int(np.argmin(distances))
        closest.append({
            "heldout": heldout_id, "development": dev[nearest][0], "rms": round(float(distances[nearest]), 8),
        })
        for index in np.flatnonzero(distances <= THRESHOLD):
            flags.append({
                "heldout": heldout_id, "development": dev[index][0], "rms": round(float(distances[index]), 8),
            })
    flagged = sorted({row["heldout"] for row in flags})
    expected = sorted(f"gardeyn9/p{i}" for i in HOLDOUT_EXCLUSIONS)
    if flagged != expected:
        raise ValueError(f"outline audit differs from frozen exclusions: {flagged}")
    retained = [row for row in closest if row["heldout"] not in flagged]
    return {
        "source_revision": PIN, "samples": SAMPLES, "rms_threshold": THRESHOLD,
        "scope": "External source contours under the vertex cap before rounding. Family assignment comes from provenance.",
        "development_contours": len(dev), "screened_heldout_contours": len(closest),
        "excluded": flagged, "retained_heldout_contours": len(retained),
        "closest_retained_pair": min(retained, key=lambda row: row["rms"]),
        "flagged_pairs": flags, "nearest_pairs": sorted(closest, key=lambda row: row["rms"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.sources), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
