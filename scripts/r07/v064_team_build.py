"""Build the attributed V064 team solver in a fresh private Windows directory."""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
import math
from pathlib import Path
import shutil
import subprocess

from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.v05_external import _json


REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "src" / "adagraph_nest" / "r07" / "cpp" / "v064_sota_solver.cpp"
FLAGS = ("-O3", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-pthread", "-static")
ARTIFACT = "v064_team_khoa_v4.exe"
PINNED_UPSTREAM = "50c7c0ff95f9b6023bbba9d335c9624dae92ed65"
ORIGINAL_TEAM_COMMIT = "780cc68dcac6e5a1c6560562c5b6e6a44742e7a4"


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--workspace", type=Path, required=True)
    cli.add_argument("--output", type=Path, help="new child directory under experiments/V064/A5/private")
    cli.add_argument("--cxx", default="g++")
    cli.add_argument("--seconds", type=float, default=45)
    cli.add_argument("--job-affinity-mask", type=lambda value: int(value, 0), required=True)
    args = cli.parse_args(argv)
    if not math.isfinite(args.seconds) or args.seconds <= 0:
        cli.error("expected positive finite build seconds")
    compiler = shutil.which(args.cxx)
    if compiler is None:
        cli.error("GCC-compatible C++ compiler not found")
    compiler = Path(compiler).resolve(strict=True)
    workspace = args.workspace.resolve(strict=True)
    private = (workspace / "experiments" / "V064" / "A5" / "private").resolve()
    output = (args.output or private / "team-native-build-v064").resolve()
    if not private.is_relative_to(workspace) or not output.is_relative_to(private) or output == private:
        cli.error("output must be a new child directory under this workspace's experiments/V064/A5/private")
    output.mkdir(parents=True)
    artifact = output / ARTIFACT
    checkout = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    source = SOURCE.read_bytes()
    compiler_version = subprocess.check_output([compiler, "--version"], text=True, timeout=5).splitlines()[0]
    command = [str(compiler), *FLAGS, str(SOURCE), "-o", str(artifact)]
    started = datetime.now(timezone.utc).isoformat()
    job = run_invocation(command, cwd=output, stdout_path=output / "build.stdout", stderr_path=output / "build.stderr",
                         wall_seconds=args.seconds, job_affinity_mask=args.job_affinity_mask)
    ok = (job.deadline_met and job.status == "exited" and job.returncode == 0 and not job.errors
          and artifact.is_file() and source == SOURCE.read_bytes())
    receipt = {
        "status": "built" if ok else "failed", "started_utc": started, "checkout_commit": checkout,
        "original_team_commit": ORIGINAL_TEAM_COMMIT, "khoa_native_commit": PINNED_UPSTREAM,
        "source": str(SOURCE), "source_sha256": sha256(source).hexdigest(), "compiler": str(compiler),
        "compiler_version": compiler_version, "compiler_sha256": sha256(compiler.read_bytes()).hexdigest(),
        "artifact": str(artifact), "artifact_sha256": sha256(artifact.read_bytes()).hexdigest() if ok else None,
        "artifact_bytes": artifact.stat().st_size if ok else None,
        "job": {**asdict(job), "deadline_met": job.deadline_met, "elapsed_seconds": job.elapsed_seconds},
    }
    _json(output / "build.json", receipt)
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
