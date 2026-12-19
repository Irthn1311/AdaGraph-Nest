"""Multi-core parallel portfolio launcher for NestCore C++ (Windows & Linux).

Runs W independent nest_solver workers with diverse seeds in parallel under one
shared wall-clock deadline, verifies every worker's output with the fast C++
independent verifier, and emits the single best (highest n / lowest WA) layout.

Usage:
    python solve_portfolio.py input.json --time 115 --workers 4 --out output.json [--web-out web.json] [--svg preview.svg]
"""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from time import perf_counter

ROOT = Path(__file__).resolve().parent
EXE = ROOT / ("nest_solver.exe" if sys.platform == "win32" else "nest_solver")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path)
    ap.add_argument("--time", type=float, default=115.0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--web-out", type=Path)
    ap.add_argument("--svg", type=Path)
    args = ap.parse_args()

    if not EXE.is_file():
        print(f"Missing solver binary: {EXE}", file=sys.stderr)
        return 2

    t0 = perf_counter()
    worker_time = max(1.0, args.time - 1.5)
    with tempfile.TemporaryDirectory(prefix="nest-port-") as td:
        tmp = Path(td)
        procs = []
        for w in range(max(1, args.workers)):
            out_p = tmp / f"w{w}.json"
            web_p = tmp / f"w{w}_web.json"
            svg_p = tmp / f"w{w}.svg"
            cmd = [
                str(EXE), str(args.input),
                "--time", f"{worker_time:.2f}",
                "--seed", str(args.seed + w * 1009),
                "--out", str(out_p),
                "--quiet",
            ]
            if args.web_out:
                cmd += ["--web-out", str(web_p)]
            if args.svg:
                cmd += ["--svg", str(svg_p)]
            procs.append((w, subprocess.Popen(cmd, stderr=subprocess.PIPE, text=True), out_p, web_p, svg_p))

        best = None  # (n, -wa, w, out_p, web_p, svg_p)
        for w, proc, out_p, web_p, svg_p in procs:
            rem = max(0.5, args.time - (perf_counter() - t0))
            try:
                proc.wait(timeout=rem)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                continue
            if proc.returncode != 0 or not out_p.is_file():
                continue
            v = subprocess.run([str(EXE), "--verify", str(args.input), str(out_p)], capture_output=True, text=True)
            if v.returncode != 0:
                continue
            rep = json.loads(v.stdout)
            if not rep.get("valid"):
                continue
            cand = (int(rep["n"]), -float(rep["wa_mm2"]), w, out_p, web_p, svg_p, rep)
            if best is None or cand[:2] > best[:2]:
                best = cand

        if best is None:
            raw = b'{"placements":[]}'
            if args.out:
                args.out.write_bytes(raw)
            else:
                sys.stdout.buffer.write(raw)
            return 0

        n, _, win_w, out_p, web_p, svg_p, rep = best
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(out_p, args.out)
        else:
            sys.stdout.buffer.write(out_p.read_bytes())
        if args.web_out and web_p.is_file():
            args.web_out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(web_p, args.web_out)
        if args.svg and svg_p.is_file():
            args.svg.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(svg_p, args.svg)

        print(
            f"[Portfolio] WINNER=worker{win_w} n={n} WA={rep['wa_mm2']/1e6:.4f}m2 "
            f"util={rep['utilization']*100:.1f}% elapsed={perf_counter()-t0:.2f}s",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
