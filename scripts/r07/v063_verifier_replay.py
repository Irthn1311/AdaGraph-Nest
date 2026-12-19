"""Replay one previously verified development layout in bounded verifier Jobs."""

import argparse
import cProfile
import ctypes
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import platform
import pstats
import random
import sys
from time import monotonic

from adagraph_nest.r07 import verifier as oracle
from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.isolated_verify import _read_token
from adagraph_nest.r07.problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, parse, parse_output
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.v05_external import _isolated_python
from adagraph_nest.r07.v063_fit_wall import fit_and_check_walls
from adagraph_nest.r07.v063_native_verifier import AdmissionPairFilter, verify_hybrid

_VARIANTS = ("reference", "hybrid", "hybrid-fit")
_CAP_BYTES = 768 << 20
_CHECKOUT = Path(__file__).resolve().parents[2]


def _write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, default=str, allow_nan=False)


def _result(token):
    return json.loads(json.dumps(asdict(token), default=str))


def _affinity(expected):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.GetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t),
                                               ctypes.POINTER(ctypes.c_size_t)]
    mask, system = ctypes.c_size_t(), ctypes.c_size_t()
    if not kernel.GetProcessAffinityMask(kernel.GetCurrentProcess(), ctypes.byref(mask), ctypes.byref(system)):
        raise ctypes.WinError(ctypes.get_last_error())
    if mask.value != expected:
        raise ValueError(f"pin the replay launcher to {expected:#x}; kernel reports {mask.value:#x}")
    return {"mask": hex(mask.value), "system_mask": hex(system.value)}


def _archive(workspace, cohort, index):
    if cohort == "bks" and 0 <= index <= 3:
        a1 = workspace / "experiments/V061/A0-A1/private"
        allowed = [a1 / phase for phase in ("horizon120", "horizon120-ladder", "horizon300", "horizon300-ladder")]
        name = f"bks-{index}.json"
    elif cohort == "timeout" and 0 <= index <= 5:
        allowed = [workspace / "experiments/V06/finalist-development-120"]
        name = "timeout-0-2.json" if index <= 2 else "timeout-3-5.json"
    else:
        raise ValueError("cohort index is outside the A2 replay sample")
    receipt = workspace / "artifacts/v062-verifier" / name
    receipt_bytes = receipt.read_bytes()
    evidence = json.loads(receipt_bytes)
    row, = (row for row in evidence["rows"] if row["index"] == index and row["trial"] == 0)
    source, candidate = (Path(row[key]).resolve(strict=True) for key in ("source", "candidate"))
    if not any(source.is_relative_to(root) and candidate.is_relative_to(root) for root in allowed):
        raise ValueError("paths are outside the selected development cohort")
    token = row["archive_result"]
    if evidence["cohort"] != cohort or not row["agreement"] or token["verdict"] != "VALID":
        raise ValueError("input requires a complete verified A2 replay receipt")
    return {
        "source": source, "candidate": candidate, "input_sha256": row["exact"]["input_sha256"],
        "a2_receipt": receipt, "a2_receipt_sha256": sha256(receipt_bytes).hexdigest(),
        "a2_archive_index_sha256": evidence["archive_index_sha256"], "expected_result": token,
    }


def _archived_bytes(sample):
    source = read_bounded_file(sample["source"], MAX_INPUT_BYTES)
    candidate = read_bounded_file(sample["candidate"], MAX_OUTPUT_BYTES)
    if (sha256(source).hexdigest() != sample["input_sha256"]
            or sha256(candidate).hexdigest() != sample["expected_result"]["byte_sha256"]):
        raise ValueError("archived input or candidate disagrees with the pinned receipt")
    return source, candidate


def _job(trial, sample, *, variant, library, pin, mask, profile, cap):
    module = "isolated_verify" if variant == "reference" else "v063_verify_worker"
    command = _isolated_python(Path(sys.executable), module, "main")
    command += [str(sample["source"]), str(sample["candidate"])]
    if profile:
        command.append("--phase-profile")
    if variant != "reference":
        command += ["--variant", variant, "--native-library", str(library), "--native-library-sha256", pin]
    trial.mkdir()
    token_path = trial / "token.json"
    job = run_invocation(command, cwd=trial, stdout_path=token_path, stderr_path=trial / "verifier.stderr",
                         wall_seconds=cap, job_memory_limit_bytes=_CAP_BYTES, job_affinity_mask=mask)
    invocation = {**asdict(job), "deadline_met": job.deadline_met, "wall_seconds": job.elapsed_seconds}
    _write(trial / "invocation.json", invocation)
    if (job.status != "exited" or job.returncode != 0 or job.errors
            or not job.cleanup_confirmed or not job.deadline_met):
        raise RuntimeError(f"{variant} verifier Job did not finish cleanly ({job.status})")
    result = _result(_read_token(token_path))
    if result != sample["expected_result"]:
        raise ValueError(f"{variant} full verification result differs from the archived Python token")
    metrics = {"invocation": invocation, "result": result}
    if profile:
        for name in ("phases", "geometry"):
            metrics[name] = json.loads((trial / f"verifier-{name}.json").read_bytes())
    if variant != "reference":
        receipt = json.loads((trial / "verifier-native.json").read_bytes())
        if (receipt["effective_variant"] != variant or receipt["requested_variant"] != variant
                or receipt["library_sha256"] != pin or receipt["fallback_reason"] is not None):
            raise ValueError(f"{variant} did not actually run with the selected library")
        metrics["native"] = receipt
    return metrics


def _randomized(problem, raw, *, library, pin, trials, seed, deadline):
    backend = AdmissionPairFilter(library, expected_sha256=pin)
    if not backend.available:
        raise ValueError(backend.unavailable_reason)
    rng = random.Random(seed)
    variants = []
    for index in range(trials):
        if monotonic() >= deadline:
            raise TimeoutError("batch deadline passed during randomized comparison")
        layout = json.loads(raw)["placements"]
        ids = list(dict.fromkeys(placement["set_id"] for placement in layout))
        selected = rng.sample(ids, min(len(ids), 2))
        placements = [placement for placement in layout if placement["set_id"] in selected]
        edit = ("subset", "coordinate-jitter", "outside-wall")[index % 3]
        if edit != "subset":
            placement = rng.choice(placements)
            points = placement["vertices"] if "vertices" in placement else [placement["center"]]
            axis = rng.randrange(2)
            if edit == "coordinate-jitter":
                rng.choice(points)[axis] += rng.choice((-2e-6, -2e-7, 2e-7, 2e-6))
            else:
                for point in points:
                    point[axis] -= 7000
        payload = json.dumps({"placements": placements}, separators=(",", ":"), allow_nan=False).encode()
        exact = oracle.verify_bytes(problem, payload)
        for fit in (oracle._fit_and_check_walls, fit_and_check_walls):
            result = verify_hybrid(problem, payload, backend, max_bytes=MAX_OUTPUT_BYTES, fit_and_check_walls=fit)
            if result != exact:
                raise ValueError(f"randomized archive mismatch (seed {seed}, trial {index}, edit {edit})")
        variants.append({"trial": index, "edit": edit, "selected_sets": selected, "result": _result(exact)})
    return variants


def _reference_fit_profile(problem, placements):
    # Only for assigning baseline work to functions. cProfile adds overhead;
    # matched Job timing comes from the ordinary workers above.
    with cProfile.Profile() as profile:
        oracle._fit_and_check_walls(problem, placements, None)
    stats = pstats.Stats(profile)
    fractions = [row for (file, _, _), row in stats.stats.items() if Path(file).name == "fractions.py"]
    functions = {name: {"calls": row[1], "self_seconds": row[2], "cumulative_seconds": row[3]}
                 for (file, _, name), row in stats.stats.items() if Path(file).name == "verifier.py"}
    return {"fraction_calls": sum(row[1] for row in fractions), "fraction_self_seconds": sum(row[2] for row in fractions),
            "total_seconds": stats.total_tt, "verifier_functions": functions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--cohort", choices=("bks", "timeout"), required=True)
    parser.add_argument("--index", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeat", type=int, default=2)
    parser.add_argument("--mask", type=lambda value: int(value, 0), default=0x4000)
    parser.add_argument("--job-seconds", type=float, default=24)
    parser.add_argument("--batch-seconds", type=float, default=55)
    parser.add_argument("--no-profile", action="store_true")
    parser.add_argument("--decompose-fit", action="store_true")
    parser.add_argument("--randomized", type=int, default=0, help="edit small subsets of this replayed layout")
    parser.add_argument("--seed", type=int, default=96312)
    args = parser.parse_args()
    if not (args.repeat >= 1 and args.randomized >= 0 and 0 < args.job_seconds <= args.batch_seconds <= 60):
        parser.error("invalid repeat, randomized count or wall budget")
    deadline = monotonic() + args.batch_seconds
    workspace = args.workspace.resolve(strict=True)
    affinity = _affinity(args.mask)
    sample = _archive(workspace, args.cohort, args.index)
    source, candidate = _archived_bytes(sample)
    problem = parse(source)
    placements = parse_output(problem, candidate)
    library = workspace / "artifacts/v062-verifier/agn_v062_verifier.dll"
    build = _CHECKOUT / "experiments/V062/A2/BUILD_PROVENANCE.json"
    pin = json.loads(build.read_bytes())["native_verifier"]["dll_sha256"]
    if sha256(library.read_bytes()).hexdigest() != pin:
        raise ValueError("pin disagrees with the A2 library")
    output = args.output.resolve()
    output.mkdir(parents=True)
    rows = []
    for repeat in range(args.repeat):
        start = (args.index + (4 if args.cohort == "timeout" else 0) + repeat) % len(_VARIANTS)
        variants = _VARIANTS[start:] + _VARIANTS[:start]
        measurements = {}
        for variant in variants:
            cap = min(args.job_seconds, deadline - monotonic())
            if cap <= 0:
                raise TimeoutError("replay batch deadline passed before verifier launch")
            measurements[variant] = _job(output / f"{repeat + 1}-{variant}", sample, variant=variant, library=library,
                                         pin=pin, mask=args.mask, profile=not args.no_profile, cap=cap)
        rows.append({"trial": repeat + 1, "order": variants, "measurements": measurements})
    summary = {
        "cohort": args.cohort, "index": args.index, "library_sha256": pin, "sample": sample,
        "affinity": affinity, "job_memory_limit_bytes": _CAP_BYTES, "python": sys.version,
        "platform": platform.platform(), "phase_profile": not args.no_profile, "candidate_bytes": len(candidate),
        "placements": len(placements), "rows": rows,
    }
    if args.decompose_fit:
        summary["reference_fit_cprofile"] = _reference_fit_profile(problem, placements)
    if args.randomized:
        summary["randomized_seed"] = args.seed
        summary["randomized"] = _randomized(problem, candidate, library=library, pin=pin, trials=args.randomized,
                                            seed=args.seed, deadline=deadline)
    _archived_bytes(sample)
    _write(output / "replay.json", summary)
    print(f"{args.cohort}-{args.index}: {len(rows)} matched triplets, {args.randomized} randomized comparisons")


if __name__ == "__main__":
    main()
