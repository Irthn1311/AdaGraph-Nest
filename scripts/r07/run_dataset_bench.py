"""Run a paired development benchmark on the R0.7 training dataset."""

from argparse import ArgumentParser
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from xml.etree.ElementTree import Element, SubElement, tostring

from adagraph_nest.r07 import problem, verifier
from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.isolated_verify import IsolatedVerifier
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.sota_native import build_solver

ROOT = Path(__file__).resolve().parents[2]


def select_cases(directory, requested):
    paths = sorted(directory.glob("*.json"))
    try:
        count = int(requested)
    except ValueError:
        names = [name if name.endswith(".json") else name + ".json" for name in requested.split(",")]
        if len(set(names)) != len(names) or any(Path(name).name != name for name in names):
            raise ValueError("explicit cases must be distinct filenames")
        return [(directory / name, "explicit") for name in names]
    if not 1 <= count <= len(paths):
        raise ValueError(f"select 1 to {len(paths)} cases")

    def complexity(path):
        pieces = json.loads(read_bounded_file(path, problem.MAX_INPUT_BYTES))["pieces"]
        return sum(piece["quantity"] for piece in pieces), len(pieces), path.name

    ranked = sorted(paths, key=complexity)
    selected = []
    labels = ("small", "medium", "large") if count >= 3 else ("lower", "upper")[:count]
    for index, label in enumerate(labels):
        group = ranked[index * len(ranked) // len(labels):(index + 1) * len(ranked) // len(labels)]
        quota = (index + 1) * count // len(labels) - index * count // len(labels)
        selected.extend((group[(2 * j + 1) * len(group) // (2 * quota)], label) for j in range(quota))
    return selected


def svg(instance, raw):
    width, height = instance.L, instance.W
    root = Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox=f"0 0 {width} {height}",
                   width=str(width), height=str(height))
    SubElement(root, "rect", width=str(width), height=str(height), fill="#f3f4f6")
    for placement in problem.parse_output(instance, raw):
        fill = f"hsl({(placement.set_id * 137.508) % 360:.2f},65%,58%)"
        shape = {"fill": fill, "stroke": "#243047", "stroke-width": "0.45"}
        if placement.vertices is None:
            x, y = placement.center
            SubElement(root, "circle", cx=f"{float(x):.6f}", cy=f"{height-float(y):.6f}",
                       r=str(instance.pieces[placement.type_index].radius), **shape)
        else:
            points = " ".join(f"{float(x):.6f},{height-float(y):.6f}" for x, y in placement.vertices)
            SubElement(root, "polygon", points=points, **shape)
    return tostring(root, encoding="utf-8", xml_declaration=True)


def run_arm(path, instance, arm, budget, threads, seed, mask, sandbox):
    sandbox.mkdir()
    capture, trace = sandbox / "stdout.json", sandbox / "stderr.jsonl"
    cleanup = min(0.20, budget * 0.07)
    allowance = budget - cleanup - min(0.25, budget * 0.10)
    action_seconds = max(0.85, allowance * 0.70)
    flags = (["--engine", "D0", "--anytime", "--action-seconds", str(action_seconds)]
             if arm == "D0" else ["--threads", str(threads)])
    module = "solve" if arm == "D0" else "sota_native"
    started = monotonic()
    invocation = run_invocation(
        [sys.executable, "-m", f"adagraph_nest.r07.{module}", str(path),
         "--seconds", str(allowance), "--seed", str(seed), *flags],
        cwd=sandbox, stdout_path=capture, stderr_path=trace, wall_seconds=budget,
        cleanup_reserve_seconds=cleanup, job_affinity_mask=mask,
    )
    elapsed = monotonic() - started
    row = {
        "wall_s": elapsed, "solver_seconds": allowance, "status": invocation.status,
        "returncode": invocation.returncode, "deadline_met": invocation.deadline_met and elapsed <= budget,
        "action_seconds": action_seconds if arm == "D0" else None,
        "reference_verdict": "UNAVAILABLE", "isolated_verdict": "UNAVAILABLE", "verdict": "FAILED",
        "errors": list(invocation.errors), "n": 0,
        "WA_m2": instance.L * instance.W / 1_000_000,
        "native_receipts": [],
    }
    if arm == "sota_native" and trace.is_file():
        for line in trace.read_text(errors="replace").splitlines():
            try:
                event = json.loads(line)
                if event["event"] in ("native_admitted", "native_rejected", "native_failure"):
                    row["native_receipts"].append(event)
            except (ValueError, KeyError, TypeError):
                continue
    try:
        raw = read_bounded_file(capture, problem.MAX_OUTPUT_BYTES)
        row["output_sha256"] = sha256(raw).hexdigest()
        token = verifier.verify_bytes(instance, raw)
        row["reference_verdict"] = token.verdict
        isolate = IsolatedVerifier(path, sandbox, 512 << 20, affinity_mask=mask)
        isolated = isolate(instance, raw, problem.MAX_OUTPUT_BYTES, monotonic() + max(15, budget))
        row["isolated_verdict"] = isolated.verdict
        if token != isolated:
            row["errors"].append("reference and isolated tokens differ")
        elif token.verdict != "VALID":
            row["verdict"] = token.verdict
            row["errors"].append(token.diagnostic)
        elif row["deadline_met"] and invocation.status == "exited" and invocation.returncode == 0 and not invocation.errors:
            row.update(verdict="VALID", n=token.n, WA_m2=float(sum(token.wa_interval) / 2 / 1_000_000))
            return row, raw
    except (OSError, ValueError) as exc:
        row["errors"].append(str(exc))
    return row, None


def report(summary):
    rows = summary["cases"]
    compared = summary["compare_d0"]
    sota_total = sum(row["n_sota"] for row in rows)
    d0_total = sum(row["n_d0"] for row in rows) if compared else None
    sota_wa = sum(row["WA_m2"] for row in rows)
    d0_wa = sum(row["D0"]["WA_m2"] for row in rows) if compared else None
    runs = [row[arm] for row in rows for arm in (("sota_native", "D0") if compared else ("sota_native",))]
    valid = sum(run["verdict"] == "VALID" for run in runs)
    adm = sum(any(r["event"] == "native_admitted" for r in row["sota_native"]["native_receipts"]) for row in rows)
    lines = [
        "# Linux SOTA training benchmark", "",
        f"Development evidence on {len(rows)} training cases. Seed `{summary['seed']}`, "
        f"outer deadline {summary['seconds']:g} s per arm, {summary['threads']} native search threads.",
        f"Both arms ran serially with the same CPU selection `{summary['cpus']}` and outer deadline. "
        "The native binary was prebuilt. Both external verification passes ran after the measured solver wall time.",
        "D0 ran in anytime mode with an action cap of 70% of its solver allowance, floored at 0.85 s.",
        "",
        f"**{valid}/{len(runs)} attempts passed both exact-byte reference checks and met the outer deadline.** "
        f"The native wrapper admitted nonempty incumbents on {adm}/{len(rows)} cases.",
        f"SOTA produced **{sota_total} kits** with **{sota_wa:.6f} m²** total WA.",
    ]
    if compared:
        wins = sum(row["n_sota"] > row["n_d0"] for row in rows)
        ties = sum(row["n_sota"] == row["n_d0"] for row in rows)
        lines.extend([
            f"D0 produced **{d0_total} kits** with **{d0_wa:.6f} m²** total WA. "
            f"SOTA won/tied/lost {wins}/{ties}/{len(rows)-wins-ties} by kit count.",
            f"Total WA reduction versus D0 was **{100*(d0_wa-sota_wa)/d0_wa:.2f}%**." if d0_wa else "",
        ])
    lines.extend([
        "",
        "| Case | Stratum | Types | Pieces/kit | U area | D0 kits | SOTA kits | Utilization | SOTA WA m² | SOTA wall s | D0 wall s | Verdict |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ])
    for row in rows:
        d0 = row.get("D0")
        d0_wall = f"{d0['wall_s']:.3f}" if d0 else "—"
        verdict = row["verdict"] if not d0 else f"{row['verdict']} / {d0['verdict']}"
        lines.append(
            f"| {row['case']} | {row['stratum']} | {row['num_types']} | {row['pieces_per_kit']} | "
            f"{row['U_area']} | {row['n_d0'] if d0 else '—'} | {row['n_sota']} | "
            f"{row['utilization_%']:.2f}% | {row['WA_m2']:.6f} | {row['wall_s']:.3f} | {d0_wall} | {verdict} |"
        )
    lines.extend([
        "", "## Reproduction", "", "```sh", summary["command"], "```", "",
        f"Base commit `{summary['git_head']}`. Source, binary, Python and input digests, "
        "per-arm receipts and WA penalties are in [summary.json](summary.json).",
        "Kit counts are heuristic results on a single seed and training cohort. The area bound alone provides no packing certificate.",
        "",
    ])
    return "\n".join(lines)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--dataset-dir", type=Path, default=Path("../dataset/train"))
    cli.add_argument("--cases", default="12", help="count or comma-separated filenames")
    cli.add_argument("--seconds", type=float, default=10)
    cli.add_argument("--threads", type=int, default=4)
    cli.add_argument("--seed", type=int, default=13)
    cli.add_argument("--compare-d0", action="store_true")
    cli.add_argument("--out-dir", type=Path, default=Path("results/linux_sota_bench"))
    args = cli.parse_args()
    if not math.isfinite(args.seconds) or args.seconds < 1 or not 1 <= args.threads <= 64:
        cli.error("use at least 1 second and 1 to 64 threads")
    directory = args.dataset_dir.resolve(strict=True)
    cases = select_cases(directory, args.cases)
    binary = build_solver(deadline=monotonic() + 90)
    cpus = sorted(os.sched_getaffinity(0))[:args.threads] if hasattr(os, "sched_getaffinity") else []
    if cpus and len(cpus) < args.threads:
        cli.error("thread count exceeds available CPUs")
    mask = sum(1 << cpu for cpu in cpus) or None
    out = args.out_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    def digest(path):
        return sha256(path.read_bytes()).hexdigest()

    files = [
        *sorted((ROOT / "src/adagraph_nest/r07").glob("*.py")),
        ROOT / "src/adagraph_nest/r07/cpp/sota_solver.cpp",
        Path(__file__).resolve(),
    ]
    summary = {
        "dataset": str(args.dataset_dir), "split": "development", "cases_requested": args.cases,
        "sampling": "Rank by pieces per kit, number of types, filename; sample evenly within rank strata",
        "compare_d0": args.compare_d0, "seconds": args.seconds, "threads": args.threads,
        "seed": args.seed, "cpus": cpus, "platform": platform.platform(), "python": sys.version,
        "compiler": subprocess.check_output(["g++", "--version"], text=True).splitlines()[0],
        "python_sha256": digest(Path(sys.executable)), "binary_sha256": digest(binary),
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "source_sha256": {str(path.relative_to(ROOT)): digest(path) for path in files},
        "verifier": verifier.VERIFIER_VERSION, "model": verifier.MODEL_ID,
        "command": shlex.join([".venv/bin/python", *sys.argv]), "cases": [],
    }
    for index, (path, stratum) in enumerate(cases):
        instance = problem.parse(read_bounded_file(path, problem.MAX_INPUT_BYTES))
        area = sum(instance.a_kit_interval) / 2
        row = {
            "case": path.stem, "stratum": stratum, "input_sha256": instance.source_sha256,
            "num_types": len(instance.pieces), "pieces_per_kit": sum(p.quantity for p in instance.pieces),
            "A_kit_mm2": float(area), "U_area": instance.L*instance.W // instance.a_kit_interval[0],
        }
        arms = ["D0", "sota_native"] if args.compare_d0 else ["sota_native"]
        if index % 2:
            arms.reverse()
        row["arm_order"] = arms
        with TemporaryDirectory(prefix="agn-dataset-") as scratch:
            for arm in arms:
                row[arm], raw = run_arm(path, instance, arm, args.seconds, args.threads,
                                        args.seed, mask, Path(scratch) / arm)
                if raw is not None:
                    (out / f"{path.stem}-{arm}.svg").write_bytes(svg(instance, raw))
        sota = row["sota_native"]
        row.update(n_d0=row.get("D0", {}).get("n"), n_sota=sota["n"],
                   WA_m2=sota["WA_m2"], wall_s=sota["wall_s"], verdict=sota["verdict"])
        row["utilization_%"] = float(100 * sota["n"] * area / (instance.L * instance.W))
        summary["cases"].append(row)
        (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        (out / "REPORT.md").write_text(report(summary), encoding="utf-8")
        print(f"{path.stem} {stratum}: D0={row['n_d0']} SOTA={row['n_sota']} {row['verdict']}", flush=True)
    return int(any(row[arm]["verdict"] != "VALID" for row in summary["cases"] for arm in row["arm_order"]))


if __name__ == "__main__":
    raise SystemExit(main())
