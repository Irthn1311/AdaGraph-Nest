"""Time fixed AABB queries on one hash-checked A1 layout, with parity first."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import median
import sys
from time import monotonic, perf_counter_ns

from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.v06_parallel import _exclusive

from v062_kernel_build import checked_affinity
from v062_repair_audit import PHASES, archived_run


def worker(input_path, source_path, library):
    from adagraph_nest.r07.continuous import _footprint
    from adagraph_nest.r07.v062_kernel import Broadphase
    from adagraph_nest.r07.v062_repair import recover_source

    problem = parse(input_path.read_bytes())
    poses = recover_source(problem, source_path.read_bytes())
    boxes = []
    for pose in poses:
        piece = problem.pieces[pose.type_index]
        offsets = ()
        if piece.vertices is not None:
            a, b = piece.vertices[0]
            offsets = tuple((float(x - a), float(y - b)) for x, y in piece.vertices)
        boxes.append(_footprint(pose, offsets, piece.radius or 0).bounds)
    if not boxes:
        raise ValueError("cannot measure an empty snapshot")
    python = Broadphase(len(boxes))
    native = Broadphase(len(boxes), library)
    if native.engine != "native":
        raise ValueError("requested native library did not load")
    for box in boxes:
        python.append(box)
        native.append(box)
    rng = Random(6202)
    workload = []
    for _ in range(256):
        i = rng.randrange(len(boxes))
        a, b, c, d = boxes[i]
        x, y = rng.uniform(-40, 40), rng.uniform(-40, 40)
        workload.append((i, (a + x, b + y, c + x, d + y)))
    deadline = monotonic() + 12

    def query(index):
        return [index.hits(box, skip=i, deadline=deadline) for i, box in workload]

    expected = query(python)
    if query(native) != expected:
        raise ValueError("native broad phase disagrees with reference")
    times = {"python": [], "native": []}
    for replicate in range(7):
        versions = ((python, "python"), (native, "native"))
        for index, label in versions if replicate % 2 == 0 else reversed(versions):
            start = perf_counter_ns()
            results = query(index)
            times[label].append(perf_counter_ns() - start)
            if results != expected:
                raise ValueError("timed result differs from reference")
    print(json.dumps({
        "boxes": len(boxes), "queries": len(workload), "candidate_pairs": sum(map(len, expected)),
        "pairwise_results_sha256": sha256(json.dumps(expected).encode()).hexdigest(),
        "input_sha256": sha256(input_path.read_bytes()).hexdigest(),
        "snapshot_sha256": sha256(source_path.read_bytes()).hexdigest(),
        "library_sha256": sha256(library.read_bytes()).hexdigest(),
        "round_ns": times, "median_ns": {k: median(v) for k, v in times.items()},
    }, indent=2))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--phase", choices=PHASES, default="horizon300")
    cli.add_argument("--run", type=int, required=True)
    cli.add_argument("--library", type=lambda p: Path(p).resolve(strict=True), required=True)
    cli.add_argument("--affinity", type=lambda s: int(s, 0), required=True)
    cli.add_argument("--host-lock", type=Path, required=True)
    cli.add_argument("--output", type=lambda p: Path(p).resolve(), required=True)
    args = cli.parse_args()
    affinity = checked_affinity(args.affinity)
    phase = args.archive.resolve() / args.phase
    for line in (phase / "runs.jsonl").read_bytes().splitlines():
        row = json.loads(line)
        if row["run"] == args.run:
            source, _ = archived_run(phase, row)
            break
    else:
        cli.error("run absent from phase")
    with _exclusive(args.host_lock.resolve(strict=True)):
        args.output.mkdir(parents=True)
        command = [sys.executable, str(Path(__file__).resolve()), "worker", str(source / "input.json"),
                   str(source / "stdout.bin"), str(args.library)]
        result = run_invocation(command, cwd=args.output,
                                stdout_path=args.output / "times.json", stderr_path=args.output / "stderr.txt",
                                wall_seconds=15, job_affinity_mask=affinity)
        (args.output / "invocation.json").write_text(
            json.dumps({**asdict(result), "deadline_met": result.deadline_met}, indent=2), encoding="utf-8",
        )
    return 0 if result.returncode == 0 and result.cleanup_confirmed and result.deadline_met else 2


if __name__ == "__main__":
    if sys.argv[1:2] == ["worker"]:
        worker(*map(Path, sys.argv[2:]))
    else:
        raise SystemExit(main())
