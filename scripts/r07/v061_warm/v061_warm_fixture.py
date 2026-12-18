"""Build the synthetic interface fixture or independently check a native result."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from adagraph_nest.r07.packing_direct import (
    MAX_CERTIFICATE_BYTES,
    complete_candidate,
    fixed_sheet_instance,
)
from adagraph_nest.r07.problem import parse, serialize
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.v06_parallel import _exclusive
from adagraph_nest.r07.verifier import verify_bytes

WIDTH = 2600
HEIGHT = 1000
ORIGIN_X = 17
ORIGIN_Y = -23
SEED_X = 1700
SEED_Y = 250
SEARCH_MARGIN = 5


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def native_certificate(*left_positions: int) -> dict:
    return {
        "bins": [{
            "id": 0,
            "copies": 1,
            "items": [
                {"id": 0, "x": left - ORIGIN_X, "y": SEED_Y - ORIGIN_Y,
                 "angle": 0, "mirror": False}
                for left in left_positions
            ],
        }],
    }


def verify_certificate(directory: Path, certificate: str, *, kits: int) -> tuple:
    problem = parse((directory / "problem.json").read_bytes())
    with (directory / certificate).open("rb") as stream:
        raw = stream.read(MAX_CERTIFICATE_BYTES + 1)
    poses = complete_candidate(problem, kits, raw)
    candidate = serialize(problem, poses)
    (directory / f"{certificate}.r07.json").write_bytes(candidate)
    result = verify_bytes(problem, candidate)
    if (result.verdict, result.n) != ("VALID", kits):
        raise ValueError(f"expected independently VALID n={kits}, got {result}")
    return poses


def prepare(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=False)
    problem_path = directory / "problem.json"
    write_json(problem_path, {
        "L": 6000, "W": 1500,
        "pieces": [{
            "id": "rect", "quantity": 1,
            "vertices": [
                [ORIGIN_X, ORIGIN_Y],
                [ORIGIN_X + WIDTH, ORIGIN_Y],
                [ORIGIN_X + WIDTH, ORIGIN_Y + HEIGHT],
                [ORIGIN_X, ORIGIN_Y + HEIGHT],
            ],
        }],
    })
    problem = parse(problem_path.read_bytes())
    target = json.loads(fixed_sheet_instance(
        problem, 2, gap_mm=SEARCH_MARGIN, wall_mm=SEARCH_MARGIN,
    ))
    target["item_types"][0]["allowed_rotations"] = [
        {"start": 0, "end": 0, "mirror": False},
    ]
    write_json(directory / "target.json", target)
    write_json(directory / "seed.json", native_certificate(SEED_X))
    write_json(directory / "witness.json", native_certificate(100, 3300))
    verify_certificate(directory, "seed.json", kits=1)
    verify_certificate(directory, "witness.json", kits=2)

    # Vertical separation is impossible with this fixed orientation. Each
    # side channel is too short for the missing copy, even without margins.
    if 2 * HEIGHT <= problem.W or max(
        SEED_X, problem.L - SEED_X - WIDTH,
    ) >= WIDTH:
        raise ValueError("fixture does not distinguish fixed and movable seeds")
    print("seed VALID n=1, movable witness VALID n=2, hard lock rules out n=2")


def check(directory: Path) -> None:
    poses = verify_certificate(directory, "result.json", kits=2)
    initial_path = directory / "result.json.initial.json"
    if initial_path.exists():
        problem = parse((directory / "problem.json").read_bytes())
        initial = complete_candidate(problem, 2, initial_path.read_bytes())
        incumbent = initial[0]
        if (incumbent.theta_rad != 0
                or abs(incumbent.anchor_x_mm - SEED_X) > 1e-3
                or abs(incumbent.anchor_y_mm - SEED_Y) > 1e-3):
            raise ValueError("initialization did not retain the incumbent in its first slot")
        initial_result = verify_bytes(problem, serialize(problem, initial))
        if (initial_result.verdict != "INVALID"
                or "solid gap below tolerance" not in initial_result.diagnostic):
            raise ValueError(f"expected an overlapping initialization, got {initial_result}")
        print("initialization retained the incumbent and inserted a second, overlapping copy")
    for pose in poses:
        if pose.theta_rad != 0 or abs(pose.anchor_x_mm - SEED_X) < 1e-3:
            raise ValueError("native result conflicts with the fixture's movement proof")
    print("native result VALID n=2, no rectangle remains at the original seed x")


def run(directory: Path, probe: Path, slot_lock: Path, affinity: int) -> None:
    probe = probe.resolve(strict=True)
    if probe.name.lower() != "v061_warm_probe.exe":
        raise ValueError("expected the separately built v061_warm_probe.exe")
    if affinity <= 0 or affinity.bit_count() > 2:
        raise ValueError("select a coordinated mask of at most two logical CPUs")
    directory = directory.resolve()
    if (directory / "invocation.json").exists() or (directory / "result.json").exists():
        raise ValueError("prepare a fresh fixture directory for a correctness run")
    with _exclusive(slot_lock.resolve(strict=True)):
        outcome = run_invocation(
            [str(probe), "target.json", "seed.json", "result.json"],
            cwd=directory,
            stdout_path=directory / "native.stdout",
            stderr_path=directory / "native.stderr",
            wall_seconds=5,
            job_affinity_mask=affinity,
            job_memory_limit_bytes=512 << 20,
        )
    write_json(directory / "invocation.json", asdict(outcome))
    if outcome.status != "exited" or outcome.returncode != 0 or not outcome.deadline_met:
        raise ValueError(f"native probe did not finish cleanly: {outcome}")
    if not (directory / "result.json.initial.json").is_file():
        raise ValueError("initialization diagnostic missing")
    check(directory)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "check", "run"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--probe", type=Path)
    parser.add_argument("--slot-lock", type=Path)
    parser.add_argument("--affinity", type=lambda value: int(value, 0))
    args = parser.parse_args()
    if args.operation == "prepare":
        prepare(args.directory)
    elif args.operation == "check":
        check(args.directory)
    else:
        if args.probe is None or args.slot_lock is None or args.affinity is None:
            parser.error("run requires --probe, --slot-lock and --affinity")
        run(args.directory, args.probe, args.slot_lock, args.affinity)


if __name__ == "__main__":
    main()
