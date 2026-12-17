"""Launch a pinned source checkout without mixing it with the harness checkout."""

import argparse
import os
from pathlib import Path
import runpy
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("commit")
    parser.add_argument("solver_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    repo = args.checkout.resolve()
    actual = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    if actual != args.commit:
        parser.error("pinned baseline checkout changed")
    src = str(repo / "src")
    prior = os.environ.get("PYTHONPATH", "")
    os.environ["PYTHONPATH"] = src + (os.pathsep + prior if prior else "")
    sys.path.insert(0, src)
    sys.argv = ["adagraph_nest.r07.solve", *args.solver_args]
    runpy.run_module("adagraph_nest.r07.solve", run_name="__main__")


if __name__ == "__main__":
    main()