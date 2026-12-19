"""Comprehensive 24-set experiment harness (12 official dev + 12 unseen holdout)
for NestCore C++ v0.6.1.

Verifies EVERY output with BOTH:
  1. AdaGraph-Nest exact Fraction verifier (verifier.py)
  2. Official contest web checker engine (verify_web_checker.mjs via Node.js)

Writes a clean CSV ledger to experiments/v061_24sets_30s.csv and prints full statistics.
"""

import argparse
import csv
import io
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
from time import perf_counter

import os

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / ("nest_solver.exe" if sys.platform == "win32" else "nest_solver")
WEB_CHECKER = ROOT / "tests" / "verify_web_checker.mjs"
ADAGRAPH_REPO = ROOT.parent if (ROOT.parent / "src" / "adagraph_nest").is_dir() else (ROOT.parent / "AdaGraph-Nest")
DATA_DIR = Path(os.environ.get("ITHACKATHON_DATA_DIR", str(ADAGRAPH_REPO.parent / "ITHackathon_data" / "train")))
sys.path.insert(0, str(ADAGRAPH_REPO / "src"))

from adagraph_nest.r07.problem import parse as parse_ref
from adagraph_nest.r07.verifier import verify_bytes as verify_ref


def load_dev_baselines() -> tuple[dict[str, tuple[int, float]], dict[str, tuple[int, float]]]:
    raw = subprocess.check_output(
        [
            "git", "-C", str(ADAGRAPH_REPO), "show",
            "origin/research/v062-deep-native-optimization:experiments/V061/A0-A1/team-readable/BENCHMARK_RESULTS.csv",
        ],
        text=True,
    )
    rows = list(csv.DictReader(io.StringIO(raw)))
    v06 = {
        r["input"]: (int(r["kits"]), float(r["wa_lower_m2"]))
        for r in rows if r["phase"] == "private/ablation30" and r["arm"] == "v06-frozen-bound-cardinal"
    }
    v061 = {
        r["input"]: (int(r["kits"]), float(r["wa_lower_m2"]))
        for r in rows if r["phase"] == "private/ablation30" and r["arm"] == "cardinal-direct"
    }
    return v06, v061


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--time", type=float, default=30.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--holdout", type=int, default=12)
    ap.add_argument("--csv", type=Path, default=ROOT / "experiments" / "v061_24sets_30s.csv")
    args = ap.parse_args()

    v06, v061 = load_dev_baselines()
    dev_inputs = sorted(v061.keys())
    dev_set = set(dev_inputs)

    pool = sorted(p.name for p in DATA_DIR.glob("set_*.json") if p.name not in dev_set)
    step = max(1, len(pool) // args.holdout)
    holdout_inputs = [pool[i * step] for i in range(args.holdout)]

    cohort = [("dev", name) for name in dev_inputs] + [("holdout", name) for name in holdout_inputs]
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    svg_dir = ROOT / "previews" / "v061_24sets"
    svg_dir.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "split", "input", "types", "pieces_per_kit", "max_verts",
        "kits", "wa_m2", "util_pct", "elapsed_s", "deadline_ok",
        "ref_verdict", "web_valid", "web_errors",
        "v06_kits", "v06_wa_m2", "v061_kits", "v061_wa_m2",
    ]
    results = []

    print(f"=== NestCore v0.6.1 Experiment: {len(cohort)} sets ({len(dev_inputs)} dev + {len(holdout_inputs)} holdout), time={args.time:.0f}s ===")
    print(f"{'Split':7s} | {'Input':15s} | {'Pcs':3s} | {'Kits':4s} | {'WA(m2)':6s} | {'Util':6s} | {'Time':6s} | {'Ref':5s} | {'Web':5s} | {'vs v0.6.1'}")
    print("-" * 102)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for split, inp in cohort:
            in_path = DATA_DIR / inp
            d = json.loads(in_path.read_text(encoding="utf-8"))
            types = len(d["pieces"])
            pcs = sum(p["quantity"] for p in d["pieces"])
            maxv = max((len(p.get("vertices", [])) for p in d["pieces"]), default=0)

            out_path = tmp / f"{inp}.out.json"
            web_path = tmp / f"{inp}.web.json"
            svg_path = svg_dir / f"{inp}.svg"

            t0 = perf_counter()
            proc = subprocess.run(
                [str(EXE), str(in_path), "--time", str(args.time), "--seed", str(args.seed),
                 "--out", str(out_path), "--web-out", str(web_path), "--svg", str(svg_path)],
                capture_output=True, text=True,
            )
            wall = perf_counter() - t0
            assert proc.returncode == 0, f"Crash on {inp}: {proc.stderr}"

            ref_prob = parse_ref(in_path.read_bytes())
            ref_res = verify_ref(ref_prob, out_path.read_bytes())
            ref_ok = (ref_res.verdict == "VALID")

            web_proc = subprocess.run(
                ["node", str(WEB_CHECKER), str(in_path), str(web_path)],
                capture_output=True, text=True,
            )
            web_ok = False
            web_err = -1
            if web_proc.stdout.strip():
                try:
                    wobj = json.loads(web_proc.stdout.strip().splitlines()[-1])
                    web_ok = bool(wobj.get("valid"))
                    web_err = int(wobj.get("errorCount", -1))
                except Exception:
                    pass

            nc_n = ref_res.n if ref_ok else 0
            nc_wa = float(ref_res.wa_interval[0]) / 1e6 if ref_ok else 9.0
            util = 100.0 * (1.0 - nc_wa / 9.0)
            deadline_ok = (wall <= args.time + 0.5)

            k0, w0 = v06.get(inp, ("", ""))
            k1, w1 = v061.get(inp, ("", ""))
            diff_str = f"{nc_n - k1:+d} ({nc_wa - w1:+.2f}m2)" if split == "dev" else "unseen"

            row = {
                "split": split, "input": inp, "types": types, "pieces_per_kit": pcs, "max_verts": maxv,
                "kits": nc_n, "wa_m2": round(nc_wa, 6), "util_pct": round(util, 2),
                "elapsed_s": round(wall, 2), "deadline_ok": deadline_ok,
                "ref_verdict": ref_res.verdict, "web_valid": web_ok, "web_errors": web_err,
                "v06_kits": k0, "v06_wa_m2": w0, "v061_kits": k1, "v061_wa_m2": w1,
            }
            results.append(row)
            print(
                f"{split:7s} | {inp:15s} | {pcs:3d} | {nc_n:4d} | {nc_wa:6.2f} | {util:5.1f}% | "
                f"{wall:5.2f}s | {ref_res.verdict:5s} | {'PASS' if web_ok else f'ERR{web_err}':5s} | {diff_str}"
            )

    with args.csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(results)

    print("-" * 102)
    for label, sub in [
        ("DEV (12 sets)", [r for r in results if r["split"] == "dev"]),
        ("HOLDOUT (12 sets)", [r for r in results if r["split"] == "holdout"]),
        ("ALL (24 sets)", results),
    ]:
        utils = [r["util_pct"] for r in sub]
        tot_n = sum(r["kits"] for r in sub)
        tot_wa = sum(r["wa_m2"] for r in sub)
        ref_pass = sum(1 for r in sub if r["ref_verdict"] == "VALID")
        web_pass = sum(1 for r in sub if r["web_valid"])
        dl_pass = sum(1 for r in sub if r["deadline_ok"])
        print(
            f"{label:18s} | kits={tot_n:3d} | WA={tot_wa:6.2f}m2 | "
            f"util: mean={statistics.mean(utils):.1f}% med={statistics.median(utils):.1f}% "
            f"min={min(utils):.1f}% max={max(utils):.1f}% | "
            f"Ref={ref_pass}/{len(sub)} Web={web_pass}/{len(sub)} DL={dl_pass}/{len(sub)}"
        )

    dev_rows = [r for r in results if r["split"] == "dev"]
    v061_n = sum(r["v061_kits"] for r in dev_rows)
    v061_wa = sum(r["v061_wa_m2"] for r in dev_rows)
    nc_dev_n = sum(r["kits"] for r in dev_rows)
    nc_dev_wa = sum(r["wa_m2"] for r in dev_rows)
    wins = sum(1 for r in dev_rows if r["kits"] > r["v061_kits"])
    ties = sum(1 for r in dev_rows if r["kits"] == r["v061_kits"])
    losses = sum(1 for r in dev_rows if r["kits"] < r["v061_kits"])
    print(
        f"\nDEV vs AdaGraph v0.6.1 (30s): NestCore {nc_dev_n} kits ({nc_dev_wa:.2f}m2) vs "
        f"v0.6.1 {v061_n} kits ({v061_wa:.2f}m2) | W/T/L = {wins}/{ties}/{losses} | "
        f"WA delta = {(nc_dev_wa - v061_wa) / v061_wa * 100:+.2f}%"
    )
    print(f"CSV saved to: {args.csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
