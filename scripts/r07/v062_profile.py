"""Read A1 development receipts or replay exact archived pairs in serial Windows Jobs."""

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from hashlib import sha256
import json
import math
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys

from adagraph_nest.r07.isolated_verify import _read_token
from adagraph_nest.r07.problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, parse
from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.v06_host import topology
from adagraph_nest.r07.v06_parallel import _exclusive


MIB = 2**20
MEMORY = 768 * MIB
DEFAULT_MASK = 0x80000
BASE = "a43d901feaa2644ccdb67d7897aa9290bb06266a"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(raw):
    return sha256(raw).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def stats(values):
    ordered = sorted(value for value in values if value is not None)
    if not ordered:
        return {"n": 0, "median": None, "p95": None, "max": None}
    return {"n": len(ordered), "median": median(ordered),
            "p95": ordered[math.ceil(0.95 * len(ordered)) - 1], "max": ordered[-1]}


def summarize(rows):
    keys = sorted({key for row in rows for key, value in row.items()
                   if type(value) in (int, float)})
    return {key: stats(row.get(key) for row in rows) for key in keys}


def job_metrics(job):
    rss = job.get("sampled_peak_tree_working_set_bytes")
    commit = job.get("reported_peak_job_memory_bytes")
    return {"job_wall_s": job["finished_at"] - job["started_at"],
            "job_cpu_s": job.get("cpu_seconds"),
            "sampled_peak_tree_rss_mib": None if rss is None else rss / MIB,
            "job_peak_commit_mib": None if commit is None else commit / MIB,
            "rss_samples": job.get("working_set_samples"),
            "after_cutoff_s": max(0, job["finished_at"] - job["execution_cutoff"])}


def complete_job(job):
    return (job.get("status") == "exited" and job.get("returncode") == 0
            and job.get("deadline_met") is True and job.get("cleanup_confirmed") is True
            and not job.get("errors"))


def development_rows(phase):
    manifest = read_json(phase / "manifest.json")
    summary = read_json(phase / "summary.json")
    cases = {case["id"]: case for case in manifest["cases"]}
    if not cases or any(case.get("split") != "development" for case in cases.values()):
        raise ValueError("only development manifests can be profiled")
    with (phase / "runs.jsonl").open(encoding="utf-8-sig") as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    expected = {(case, seed, arm["id"]) for case in cases for seed in manifest["seeds"]
                for arm in manifest["arms"]}
    observed = {(row["case_id"], row["seed"], row["arm_id"]) for row in rows}
    if (summary["status"] != "complete" or len(rows) != len(expected)
            or summary["completed_runs"] != len(expected) or observed != expected):
        raise ValueError("terminal ledger is incomplete or has repeated rows")
    for row in rows:
        if (row.get("split") != "development"
                or row["input_sha256"] != cases[row["case_id"]]["sha256"]
                or row["input_sha256_after"] != row["input_sha256"]):
            raise ValueError("terminal row disagrees with its development input")
    return manifest, rows


def in_phase(path, phase):
    path = Path(path).resolve()
    if not path.is_relative_to(phase.resolve()):
        raise ValueError("artifact path escapes the supplied development phase")
    return path


def checked(path, expected, limit=MAX_OUTPUT_BYTES):
    raw = read_bounded_file(path, limit)
    if digest(raw) != expected:
        raise ValueError(f"artifact digest mismatch for {path.name}")
    return raw


def replay_pair(phase, row):
    input_path = in_phase(row["input_path"], phase)
    problem = parse(checked(input_path, row["input_sha256"], MAX_INPUT_BYTES))
    candidate_path = in_phase(row["stdout_path"], phase)
    raw = checked(candidate_path, row["output_sha256"])
    evidence = row["external_recheck_evidence"]
    external = in_phase(candidate_path.parent / "verify-0001", phase)
    for name in ("candidate.json", "token.json", "invocation.json"):
        checked(in_phase(external / name, phase), evidence[name])
    token = _read_token(external / "token.json")
    if (evidence["candidate.json"] != row["output_sha256"] or token.verdict != "VALID"
            or token.byte_sha256 != row["output_sha256"] or token.n != row["verified_n"]
            or problem.problem_digest != row["problem_digest"] or token.problem_digest != problem.problem_digest
            or not complete_job(read_json(external / "invocation.json"))):
        raise ValueError("archived independent recheck did not bind to the replay pair")
    return input_path, candidate_path, problem, raw, token


def selection(rows):
    by_case = {}
    for row in rows:
        if row.get("status") != "valid" or not row.get("verified_n"):
            continue
        key = (row["arm_id"], row["case_id"])
        if key not in by_case or row["verified_n"] > by_case[key]["verified_n"]:
            by_case[key] = row
    groups = defaultdict(list)
    for row in by_case.values():
        groups[row["arm_id"]].append(row)
    for arm in sorted(groups):
        ordered = sorted(groups[arm], key=lambda row: (deployed_vertices(row), row["case_id"]))
        if len(ordered) < 3:
            raise ValueError("replay arm requires three distinct positive development cases")
        for label, index in (("low", 0), ("middle", len(ordered) // 2), ("high", -1)):
            yield label, ordered[index]


def deployed_vertices(row):
    return row["case_metadata"]["vertices_with_multiplicity"] * row["verified_n"]


def shape_metrics(problem, n, raw):
    counts = Counter()
    for piece in problem.pieces:
        counts["kit_pieces"] += piece.quantity
        if piece.vertices is None:
            counts["kit_disks"] += piece.quantity
        else:
            vertices = len(piece.vertices)
            counts["kit_vertices"] += piece.quantity * vertices
            counts["max_polygon_vertices"] = max(counts["max_polygon_vertices"], vertices)
            points = piece.vertices
            turns = []
            for a, b, c in zip(points[-1:] + points[:-1], points, points[1:] + points[:1]):
                turns.append((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]))
            if min(turns) < 0 < max(turns):
                counts["kit_concave_polygons"] += piece.quantity
    return {"piece_types": len(problem.pieces), "kit_pieces": counts["kit_pieces"],
            "kit_disks": counts["kit_disks"], "kit_concave_polygons": counts["kit_concave_polygons"],
            "max_polygon_vertices": counts["max_polygon_vertices"], "placements": counts["kit_pieces"] * n,
            "placed_vertices": counts["kit_vertices"] * n, "output_bytes": len(raw)}


def check_affinity(mask):
    cores = topology()
    containing = [core for core in cores if core.group == 0 and core.mask & mask == mask]
    efficiency_classes = {core.efficiency_class for core in cores}
    if (mask.bit_count() != 1 or len(containing) != 1 or len(efficiency_classes) < 2
            or containing[0].efficiency_class != min(efficiency_classes)):
        raise ValueError("mask must select one available Windows E logical CPU")


def provenance():
    repo = Path(__file__).resolve().parents[2]
    def git(*argv):
        return subprocess.check_output(("git", *argv), cwd=repo, text=True).strip()
    current = git("rev-parse", "HEAD")
    # The scripts can be committed or dirty. The profiled source must match the baseline.
    if git("diff", BASE, "--", "src/adagraph_nest"):
        raise ValueError("profile against the unchanged a43d901 package source")
    return {"baseline": BASE, "checkout": current, "python": platform.python_version(),
            "platform": platform.platform()}


def invoke(argv, folder, seconds, mask, stdout="stdout.bin", stderr="stderr.bin"):
    job = run_invocation(argv, cwd=folder, stdout_path=folder / stdout, stderr_path=folder / stderr,
                         wall_seconds=seconds, job_memory_limit_bytes=MEMORY, job_affinity_mask=mask,
                         sample_working_set=True)
    receipt = {**asdict(job), "deadline_met": job.deadline_met}
    write_json(folder / "invocation.json", receipt)
    return receipt


def verify_replay(input_path, candidate_path, folder, mask, seconds, *, profile):
    folder.mkdir()
    argv = [sys.executable, "-m", "adagraph_nest.r07.isolated_verify", str(input_path), str(candidate_path)]
    if profile:
        argv.append("--phase-profile")
    job = invoke(argv, folder, seconds, mask, "token.json", "verifier.stderr")
    metrics = job_metrics(job)
    if not complete_job(job):
        return None, metrics, job["status"]
    token = _read_token(folder / "token.json")
    if profile:
        phase = read_json(folder / "verifier-phases.json")
        geometry = read_json(folder / "verifier-geometry.json")
        metrics.update({f"{key}_s": row["wall_ns"] / 1e9 for key, row in phase.items()})
        metrics["reference_cpu_s"] = phase["reference_verify"]["process_cpu_ns"] / 1e9
        metrics["parent_and_uninstrumented_s"] = (
            metrics["job_wall_s"] - sum(row["wall_ns"] for row in phase.values()) / 1e9
        )
        metrics.update({key.replace("_ns", "_s"): value / 1e9 if key.endswith("_ns") else value
                        for key, value in geometry.items()})
        metrics["broadphase_exclusive_s"] = (
            geometry["sweep_and_gap_ns"] - geometry["narrowphase_ns"]) / 1e9
    return token, metrics, job["status"]


def replay(phase, output, mask, seconds, arm_filter):
    manifest, rows = development_rows(phase)
    picked = list(selection([row for row in rows if row["arm_id"] in arm_filter]))
    if {row["arm_id"] for _, row in picked} != set(arm_filter):
        raise ValueError("replay arm is missing")
    result = []
    for index, (stratum, row) in enumerate(picked, 1):
        input_path, candidate_path, problem, raw, archived = replay_pair(phase, row)
        cohort = f"{row['arm_id']}/{stratum}"
        for profile in (index % 2 == 1, index % 2 == 0):
            mode = "profile" if profile else "plain"
            folder = output / f"{index:02d}-{mode}"
            token, measures, status = verify_replay(input_path, candidate_path, folder, mask, seconds,
                                                     profile=profile)
            if token is not None and token != archived:
                raise ValueError("exact replay changes the archived verifier token")
            result.append({"cohort": cohort, "mode": mode, "status": status,
                           "matches_archived": token == archived, **measures,
                           **shape_metrics(problem, archived.n, raw)})
        write_json(output / "replay-private.json", {"rows": result})
    return {"phase": phase.name, "archived_wall_budget_s": manifest["wall_seconds"],
            "replay_job_cap_s": seconds, "rows": result}


def action_receipts(cwd, phase):
    for path in cwd.rglob("receipt.json"):
        receipt = read_json(in_phase(path, phase))
        native = receipt.get("native_invocation") or (receipt.get("native") or {}).get("invocation")
        if not native:
            continue
        metrics = job_metrics(native)
        metrics["adapter_pre_native_s"] = receipt.get("adapter_prepare_seconds")
        if "started_at" in receipt and "native_started_at" in receipt:
            metrics["adapter_pre_native_s"] = native["started_at"] - receipt["started_at"]
        verifier_paths = sorted(path.parent.glob("verify-*/invocation.json"))
        if (path.parent / "verify-invocation.json").is_file():
            verifier_paths.append(path.parent / "verify-invocation.json")
        workers = [read_json(in_phase(worker, phase)) for worker in verifier_paths]
        workers.sort(key=lambda worker: worker["started_at"])
        verified_jobs = []
        for index, worker in enumerate(workers):
            measured = job_metrics(worker)
            if index == 0 and worker["started_at"] >= native["finished_at"]:
                measured["native_return_to_first_verify_s"] = worker["started_at"] - native["finished_at"]
            verified_jobs.append((worker["status"], measured))
        yield native["status"], metrics, verified_jobs


def archive(phase):
    manifest, rows = development_rows(phase)
    arms = {}
    for arm in manifest["arms"]:
        wall, recheck, native, worker_verify = [], [], [], []
        statuses, native_statuses, worker_statuses = Counter(), Counter(), Counter()
        scope = [row for row in rows if row["arm_id"] == arm["id"]]
        for row in scope:
            statuses[row["status"]] += 1
            wall.append({**job_metrics(row), "output_bytes": row["output_bytes"],
                         "placements": row["verified_n"] * row["case_metadata"]["kit_pieces"]
                         if row["verified_n"] is not None else None,
                         "placed_vertices": deployed_vertices(row) if row["verified_n"] is not None else None})
            attempt_dir = in_phase(row["stdout_path"], phase).parent
            if row.get("external_recheck_evidence"):
                path = in_phase(attempt_dir / "verify-0001" / "invocation.json", phase)
                raw = checked(path, row["external_recheck_evidence"]["invocation.json"])
                recheck.append(job_metrics(json.loads(raw)))
            for status, metrics, workers in action_receipts(attempt_dir, phase):
                native.append(metrics)
                native_statuses[status] += 1
                for worker_status, measured in workers:
                    worker_verify.append(measured)
                    worker_statuses[worker_status] += 1
        arms[arm["id"]] = {"terminal_statuses": statuses, "native_statuses": native_statuses,
                           "worker_verifier_statuses": worker_statuses,
                           "solver_job": summarize(wall), "external_recheck_job": summarize(recheck),
                           "native_job": summarize(native), "worker_verifier_job": summarize(worker_verify)}
    return {"phase": phase.name, "recorded_commit": manifest["code_commit"],
            "wall_budget_s": manifest["wall_seconds"], "solver_budget_s": manifest["solver_seconds"],
            "efficiency_classes": sorted({row["efficiency_class"] for row in rows}),
            "arms": arms}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    historical = modes.add_parser("archive")
    historical.add_argument("--phase", type=Path, action="append", required=True)
    historical.add_argument("--output", type=Path, required=True)
    live = modes.add_parser("replay")
    live.add_argument("--phase", type=Path, required=True)
    live.add_argument("--output", type=Path, required=True)
    live.add_argument("--arm", action="append", required=True)
    live.add_argument("--host-lock", type=Path, required=True)
    live.add_argument("--affinity-mask", type=lambda value: int(value, 0), default=DEFAULT_MASK)
    live.add_argument("--seconds", type=float, default=20.0)
    args = parser.parse_args()
    if args.mode == "archive":
        if any(args.output.resolve().is_relative_to(phase.resolve()) for phase in args.phase):
            parser.error("write the archive summary outside its source phases")
        results = {"scope": "archived A1 terminal development", "phases": [archive(p) for p in args.phase]}
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(results, stream, indent=2, allow_nan=False)
        return 0
    check_affinity(args.affinity_mask)
    if not math.isfinite(args.seconds) or not 0.5 <= args.seconds <= 30:
        parser.error("replay seconds must be between 0.5 and 30")
    if args.output.resolve().is_relative_to(args.phase.resolve()):
        parser.error("write replay receipts outside the archived source phase")
    context = provenance()
    with _exclusive(args.host_lock):
        args.output.mkdir()
        results = replay(args.phase.resolve(), args.output.resolve(), args.affinity_mask, args.seconds, args.arm)
        results.update(scope="live archived-byte development replay", affinity_mask=args.affinity_mask,
                       memory_limit_bytes=MEMORY, provenance=context)
        write_json(args.output / "replay-private.json", results)
    return int(not all(row["matches_archived"] for row in results["rows"]))


if __name__ == "__main__":
    raise SystemExit(main())
