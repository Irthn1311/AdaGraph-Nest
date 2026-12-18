"""Write a synthetic noncardinal PackingSolver fixture and its strict witness."""

import argparse
from dataclasses import asdict
import json
import math
from pathlib import Path

from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.v062_orientation import OrientationConfig, select_angles
from adagraph_nest.r07.verifier import verify_bytes


def fixture_bytes() -> bytes:
    # A translated 6060 x 40 mm rectangle and two 30 mm radius disks per kit.
    return json.dumps({"L": 6000, "W": 1500, "pieces": [
        {"id": "bar", "quantity": 1, "vertices": [[17, -9], [6077, -9], [6077, 31], [17, 31]]},
        {"id": "disk", "quantity": 2, "radius": 30},
    ]}).encode("ascii")


def strict_witness() -> tuple[bytes, bytes, float]:
    source = fixture_bytes()
    problem = parse(source)
    plan = select_angles(problem, target_misses=0, config=OrientationConfig(angle_policy="adaptive"))
    points = problem.pieces[0].vertices
    x0, y0 = points[0]
    for angle in plan.domains[0] or ():
        radians = math.radians(angle)
        rotation = complex(math.cos(radians), math.sin(radians))
        outline = [complex(x - x0, y - y0) * rotation for x, y in points]
        x_min, x_max = min(p.real for p in outline), max(p.real for p in outline)
        y_min, y_max = min(p.imag for p in outline), max(p.imag for p in outline)
        if x_max - x_min >= 5998 or y_max - y_min >= 1400:
            continue
        candidate = serialize(problem, (
            Pose("bar", 0, 1 - x_min, 1 - y_min, radians, "synthetic"),
            Pose("circle-1", 1, 50, 1469, 0, "synthetic"),
            Pose("circle-2", 1, 130, 1469, 0, "synthetic"),
        ))
        token = verify_bytes(problem, candidate)
        if token.verdict == "VALID" and token.n == 1:
            return source, candidate, angle
    raise RuntimeError("adaptive discrete menu did not yield the synthetic witness")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for fixture and verifier evidence")
    args = parser.parse_args()
    source, candidate, angle = strict_witness()
    token = verify_bytes(parse(source), candidate)
    args.output.mkdir(parents=True)
    (args.output / "input.json").write_bytes(source)
    (args.output / "candidate.json").write_bytes(candidate)
    (args.output / "witness.json").write_text(
        json.dumps({"polygon_angle_degrees": angle, "token": asdict(token)}, default=str, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
