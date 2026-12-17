"""Run bounded Windows profile checks, including replay of the I2–I4 D2 certificate."""

import argparse
from dataclasses import asdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from time import monotonic

from adagraph_nest.r07 import native_engines as native, packing_direct
from adagraph_nest.r07.problem import parse, serialize
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.search_geometry import SearchGeometry
from adagraph_nest.r07.verifier import verify_bytes


EXACT = b'''{"L":6000,"W":1500,"pieces":[{"id":"R","quantity":1,
    "vertices":[[0,0],[2999.5,0],[2999.5,1500],[0,1500]]}]}'''


def inspect_poses(problem, poses):
    geometry = SearchGeometry(problem, native._sheet_policy(problem))
    shapes = tuple(map(geometry.transformed, poses))
    boxes = [shape.bbox for shape in shapes]
    left = min(box[0] for box in boxes)
    bottom = min(box[1] for box in boxes)
    right = max(box[2] for box in boxes)
    top = max(box[3] for box in boxes)
    return {
        "original_span_mm": [float(right - left), float(top - bottom)],
        "sheet_span_excess_mm": [float(right - left - problem.L), float(top - bottom - problem.W)],
        "wall_witnesses": [
            [pose.uid, verdict, list(map(float, shape.bbox))]
            for pose, shape in zip(poses, shapes, strict=True)
            if (verdict := geometry.wall(shape)) != "COMPATIBLE"
        ],
        "pair_witnesses": [
            [poses[i].uid, poses[j].uid, verdict]
            for i, j in combinations(range(len(shapes)), 2)
            if (verdict := geometry.relation(shapes[i], shapes[j])) != "COMPATIBLE"
        ],
    }


def verification(problem, poses):
    return asdict(verify_bytes(problem, serialize(problem, poses))) if poses else None


def run_job(python, args, folder):
    invocation = run_invocation(
        [str(python), "-I", *args], cwd=folder, stdout_path=folder / "stdout.log",
        stderr_path=folder / "stderr.log", wall_seconds=5, job_memory_limit_bytes=native.JOB_MEMORY_BYTES,
    )
    return {**asdict(invocation), "deadline_met": invocation.deadline_met}


def d3_exact_probe(python, evidence):
    problem = parse(EXACT)
    src = Path(native.__file__).resolve().parents[2]
    entry = (
        "import sys; sys.path.insert(0, sys.argv[1]); "
        "from adagraph_nest.r07.native_engines import _spyrrow_child; _spyrrow_child()"
    )
    results = {}
    for name, gap, height in (
        ("strict-nominal", 1, 1502),
        ("strict-height-plus-0.125", 1, 1502.125),
        ("legacy-nominal", 1.0625, 1502.125),
        ("slack-nominal", 1.0625, 1502),
    ):
        folder = evidence / f"d3-{name}"
        folder.mkdir()
        data = native._d3_input(problem, 2, 42, 1, gap_mm=gap, wall_mm=0)
        data["height_mm"] = height
        data["items"][0]["allowed_orientations"] = [0]
        data["config"]["max_evaluations"] = 100
        native._json_file(folder / "instance.json", data)
        invocation = run_job(python, ["-c", entry, str(src)], folder)
        row = {"height_mm": height, "gap_mm": gap, "invocation": invocation}
        if invocation["returncode"] == 0 and invocation["deadline_met"]:
            raw = (folder / "backend-result.json").read_bytes()
            strip = native._d3_candidate(problem, 2, raw)
            row["original_strip"] = inspect_poses(problem, strip)
            row["raw_native_width_mm"] = json.loads(raw)["native_width_mm"]
            row["strict_crop"] = verification(problem, native.crop_d3(problem, strip, deadline=monotonic() + 2))
        results[name] = row
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--d2", type=Path, required=True)
    parser.add_argument("--d3-python", type=Path, required=True)
    parser.add_argument("--historical-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    folder = args.output.resolve()
    folder.mkdir(parents=True)
    problem = parse((args.historical_run / "input.json").read_bytes())
    (path,) = args.historical_run.rglob("backend-result.json")
    certificate = path.read_bytes()
    historical = packing_direct.complete_candidate(problem, 2, certificate)
    normalized = native._zero_angle_half_turns(problem, historical)
    report = {
        "d2_replay": {
            "input_sha256": problem.source_sha256,
            "certificate_sha256": sha256(certificate).hexdigest(),
            "original_certificate": inspect_poses(problem, historical),
            "normalized_certificate": inspect_poses(problem, normalized),
            "strict_centering_accepted": bool(native._fit_window(problem, normalized, monotonic() + 2, crop=False)),
            "raw_certificate_byte_verification": verification(problem, historical),
        },
        "d2_profiles": {},
    }
    for profile in ("strict", "slack"):
        sandbox = folder / f"d2-set_000000-{profile}"
        poses = native.run_d2(
            problem, target_k=2, deadline=monotonic() + 6, seed=13,
            sandbox=sandbox, backend_path=args.d2, profile=profile,
        )
        (receipt,) = sandbox.glob("*/receipt.json")
        report["d2_profiles"][profile] = {
            "receipt": receipt.relative_to(folder).as_posix(),
            "outcome": json.loads(receipt.read_bytes())["outcome"],
            "byte_verification": verification(problem, poses),
        }
    python = args.d3_python.resolve(strict=True)
    report["d3_exact_fit_fixed_orientation"] = d3_exact_probe(python, folder)
    warm = folder / "d3-typed-warm"
    warm.mkdir()
    script = Path(__file__).with_name("probe_spyrrow_windows.py").resolve()
    report["d3_typed_warm"] = run_job(python, [str(script), "--worker", "warm_start"], warm)
    if report["d3_typed_warm"]["returncode"] == 0 and report["d3_typed_warm"]["deadline_met"]:
        report["d3_typed_warm"]["observation"] = json.loads((warm / "stdout.log").read_bytes())
    (folder / "summary.json").write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
