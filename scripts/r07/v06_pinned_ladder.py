"""Execute the byte-pinned v0.5 external ladder against its own source checkout."""

import os
from pathlib import Path
import runpy
import subprocess
import sys


def main():
    checkout, expected, script, *argv = sys.argv[1:]
    actual = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
    if actual != expected:
        raise ValueError("pinned v0.5 solver checkout changed")
    src = str(Path(checkout).resolve() / "src")
    sys.path.insert(0, src)
    os.environ["PYTHONPATH"] = src
    sys.argv = [script, *argv]
    runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    main()
