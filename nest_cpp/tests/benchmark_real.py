"""Controlled benchmark of NestCore C++ vs AdaGraph-Nest v0.6 & v0.6.1 baselines
on the official ITHackathon development cohort.
"""

import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter

import os

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / ("nest_solver.exe" if sys.platform == "win32" else "nest_solver")
ADAGRAPH_REPO = ROOT.parent if (ROOT.parent / "src" / "adagraph_nest").is_dir() else (ROOT.parent / "AdaGraph-Nest")
DATA_DIR = Path(os.environ.get("ITHACKATHON_DATA_DIR", str(ADAGRAPH_REPO.parent / "ITHackathon_data" / "train")))
sys.path.insert(0, str(ADAGRAPH_REPO / "src"))

from adagraph_nest.r07.problem import parse as parse_ref
from adagraph_nest.r07.verifier import verify_bytes as verify_ref


def load_baselines(budget: int) -> tuple[dict[str, tuple[int, float]], dict[str, tuple[int, float]]]:
    raw = subprocess.check_output(
        [
            "git", "-C", str(ADAGRAPH_REPO), "show",
            "origin/research/v062-deep-native-optimization:experiments/V061/A0-A1/team-readable/BENCHMARK_RESULTS.csv",
        ],
        text=True,
    )
    rows = list(csv.DictReader(io.StringIO(raw)))
    phase = "private/ablation30" if budget == 30 else "private/horizon120"
    v06 = {
        r["input"]: (int(r["kits"]), float(r["wa_lower_m2"]))
        for r in rows if r["phase"] == phase and r["arm"] == "v06-frozen-bound-cardinal"
    }
    v061 = {
        r["input"]: (int(r["kits"]), float(r["wa_lower_m2"]))
        for r in rows if r["phase"] == phase and r["arm"] == "cardinal-direct"
    }
    return v06, v061


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--time", type=float, default=30.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--limit", type=int, default=4, help="Number of diverse cases to run (0 = all 12)")
    ap.add_argument("--inputs", type=str, default="", help="Comma-separated specific input filenames")
    ap.add_argument("--holdout", type=int, default=0, help="Run N fresh holdout files outside the 12 dev cases")
    ap.add_argument("--save-dir", type=str, default="", help="Optional dir to save input+output JSON pairs")
    args = ap.parse_args()

    budget_key = 120 if args.time >= 100 else 30
    v06, v061 = load_baselines(budget_key)
    all_inputs = sorted(v061.keys())
    dev_set = set(all_inputs)

    if args.holdout > 0:
        # Pick N evenly spaced files from the 1000-file dataset that are NOT in the 12 dev cases
        pool = sorted(p.name for p in DATA_DIR.glob("set_*.json") if p.name not in dev_set)
        step = max(1, len(pool) // args.holdout)
        chosen = [pool[i * step] for i in range(args.holdout)]
        svg_dir = ROOT / "previews" / "holdout"
        svg_dir.mkdir(parents=True, exist_ok=True)
        print(f"=== Fresh Holdout Benchmark ({len(chosen)} unseen files, time={args.time:.0f}s, seed={args.seed}) ===")
        print(f"{'Input':16s} | {'Typ':3s} | {'Pcs':3s} | {'MaxV':4s} | {'NestCore':14s} | {'Util':6s} | {'RefVer':6s} | {'Notes'}")
        print("-" * 102)
        tot_n = 0
        tot_wa = 0.0
        tot_util = 0.0
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            for inp in chosen:
                in_path = DATA_DIR / inp
                d = json.loads(in_path.read_text(encoding="utf-8"))
                types = len(d["pieces"])
                pcs = sum(p["quantity"] for p in d["pieces"])
                maxv = max((len(p.get("vertices", [])) for p in d["pieces"]), default=0)
                out_path = tmp / f"{inp}.out.json"
                svg_path = svg_dir / f"{inp}.svg"
                proc = subprocess.run(
                    [str(EXE), str(in_path), "--time", str(args.time), "--seed", str(args.seed),
                     "--out", str(out_path), "--svg", str(svg_path)],
                    capture_output=True, text=True,
                )
                assert proc.returncode == 0, f"Crash on {inp}: {proc.stderr}"
                ref_prob = parse_ref(in_path.read_bytes())
                ref_res = verify_ref(ref_prob, out_path.read_bytes())
                assert ref_res.verdict == "VALID", f"INVALID on {inp}: {ref_res.diagnostic}"
                nc_n = ref_res.n
                nc_wa = float(ref_res.wa_interval[0]) / 1e6
                util = 100.0 * (1.0 - nc_wa / 9.0)
                done_line = ""
                for line in proc.stderr.splitlines():
                    if "[NestCore] DONE" in line:
                        done_line = line.split("elapsed=")[-1]
                        break
                tot_n += nc_n
                tot_wa += nc_wa
                tot_util += util
                print(
                    f"{inp:16s} | {types:3d} | {pcs:3d} | {maxv:4d} | n={nc_n:2d} ({nc_wa:.2f}m2) | "
                    f"{util:5.1f}% | {ref_res.verdict:6s} | {done_line}"
                )
        print("-" * 102)
        print(
            f"{'TOTAL/AVG':16s} |     |     |      | n={tot_n:3d} ({tot_wa:.2f}m2) | "
            f"{tot_util / len(chosen):5.1f}% | 100%   |"
        )
        return 0

    # Sort by v0.6.1 kits so we can pick evenly across easy/medium/hard/dense cases
    meta = []
    for inp in all_inputs:
        d = json.loads((DATA_DIR / inp).read_text(encoding="utf-8"))
        types = len(d["pieces"])
        pcs = sum(p["quantity"] for p in d["pieces"])
        maxv = max((len(p.get("vertices", [])) for p in d["pieces"]), default=0)
        k0, w0 = v06[inp]
        k1, w1 = v061[inp]
        meta.append((k1, inp, types, pcs, maxv, k0, w0, k1, w1))
    meta.sort()

    print(f"=== Official 12-case Development Cohort (baseline budget={budget_key}s) ===")
    print(f"{'Input':16s} | {'Typ':3s} | {'Pcs':3s} | {'MaxV':4s} | {'v0.6':14s} | {'v0.6.1':14s}")
    print("-" * 70)
    for _, inp, types, pcs, maxv, k0, w0, k1, w1 in meta:
        print(f"{inp:16s} | {types:3d} | {pcs:3d} | {maxv:4d} | n={k0:2d} ({w0:.2f}m2) | n={k1:2d} ({w1:.2f}m2)")

    if args.inputs:
        wanted = set(x.strip() for x in args.inputs.split(",") if x.strip())
        selected = [m for m in meta if m[1] in wanted]
    elif args.limit > 0 and args.limit < len(meta):
        indices = [round(i * (len(meta) - 1) / (args.limit - 1)) for i in range(args.limit)]
        selected = [meta[i] for i in indices]
    else:
        selected = meta

    save_dir = Path(args.save_dir) if args.save_dir else None
    if save_dir is not None:
        save_dir.mkdir(parents=True, exist_ok=True)

    svg_dir = ROOT / "previews" / "real"
    svg_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n=== Running NestCore C++ (time={args.time:.0f}s, seed={args.seed}, {len(selected)} cases) ===")
    print(f"{'Input':16s} | {'NestCore':14s} | {'v0.6':14s} | {'v0.6.1':14s} | {'RefVer':6s} | {'Notes'}")
    print("-" * 98)

    tot_nc_n = tot_v06_n = tot_v061_n = 0
    tot_nc_wa = tot_v06_wa = tot_v061_wa = 0.0

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for _, inp, types, pcs, maxv, k0, w0, k1, w1 in selected:
            in_path = DATA_DIR / inp
            out_path = tmp / f"{inp}.out.json"
            svg_path = svg_dir / f"{inp}.svg"

            t0 = perf_counter()
            proc = subprocess.run(
                [str(EXE), str(in_path), "--time", str(args.time), "--seed", str(args.seed),
                 "--out", str(out_path), "--svg", str(svg_path)],
                capture_output=True, text=True,
            )
            elapsed = perf_counter() - t0
            assert proc.returncode == 0, f"Crash on {inp}: {proc.stderr}"

            raw_in = in_path.read_bytes()
            raw_out = out_path.read_bytes()
            if save_dir is not None:
                (save_dir / inp).write_bytes(raw_in)
                (save_dir / f"{Path(inp).stem}_output.json").write_bytes(raw_out)
            ref_prob = parse_ref(raw_in)
            ref_res = verify_ref(ref_prob, raw_out)
            assert ref_res.verdict == "VALID", f"INVALID on {inp}: {ref_res.diagnostic}"

            nc_n = ref_res.n
            nc_wa = float(ref_res.wa_interval[0]) / 1e6

            # Extract DONE line from stderr for diagnostics
            done_line = ""
            for line in proc.stderr.splitlines():
                if "[NestCore] DONE" in line:
                    done_line = line.split("elapsed=")[-1]
                    break

            tot_nc_n += nc_n
            tot_v06_n += k0
            tot_v061_n += k1
            tot_nc_wa += nc_wa
            tot_v06_wa += w0
            tot_v061_wa += w1

            print(
                f"{inp:16s} | n={nc_n:2d} ({nc_wa:.2f}m2) | n={k0:2d} ({w0:.2f}m2) | "
                f"n={k1:2d} ({w1:.2f}m2) | {ref_res.verdict:6s} | {done_line}"
            )

    print("-" * 98)
    print(
        f"{'TOTAL':16s} | n={tot_nc_n:2d} ({tot_nc_wa:.2f}m2) | n={tot_v06_n:2d} ({tot_v06_wa:.2f}m2) | "
        f"n={tot_v061_n:2d} ({tot_v061_wa:.2f}m2) | 100%   |"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
