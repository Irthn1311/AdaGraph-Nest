"""Build the optional AABB DLL under the campaign lock on one Windows E-core."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import shutil

from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.v06_host import inventory
from adagraph_nest.r07.v06_parallel import _exclusive


def checked_affinity(mask):
    cores = inventory()["cores"]
    classes = {core["efficiency_class"] for core in cores}
    if len(classes) < 2 or not any(
        core["group"] == 0 and core["mask"] == mask and core["efficiency_class"] == min(classes)
        for core in cores
    ) or mask.bit_count() != 1:
        raise ValueError("supply one group-0 E-core mask")
    return mask


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--cc", default="gcc")
    cli.add_argument("--affinity", type=lambda s: int(s, 0), required=True)
    cli.add_argument("--host-lock", type=Path, required=True)
    args = cli.parse_args()
    affinity = checked_affinity(args.affinity)
    output = args.output.resolve()
    source = Path(__file__).resolve().with_name("v062_kernel_aabb.c")
    dll = output / "v062_aabb.dll"
    cc = shutil.which(args.cc)
    if cc is None:
        cli.error("GCC-compatible compiler not found")
    with _exclusive(args.host_lock.resolve(strict=True)):
        output.mkdir(parents=True)
        argv = [str(Path(cc).resolve()), "-O3", "-std=c11", "-shared", "-fno-fast-math",
                "-ffp-contract=off", "-Wall", "-Wextra", "-Werror", str(source), "-o", str(dll)]
        run = run_invocation(argv, cwd=output, stdout_path=output / "build.stdout",
                             stderr_path=output / "build.stderr", wall_seconds=10,
                             job_affinity_mask=affinity)
        evidence = {**asdict(run), "deadline_met": run.deadline_met,
                    "source_sha256": sha256(source.read_bytes()).hexdigest(),
                    "dll_sha256": sha256(dll.read_bytes()).hexdigest() if dll.exists() else None}
        (output / "build.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    return 0 if run.returncode == 0 and run.cleanup_confirmed and run.deadline_met and dll.is_file() else 2


if __name__ == "__main__":
    raise SystemExit(main())
