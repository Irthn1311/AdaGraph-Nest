"""Read-only A0–A1 development replay, with fresh and bounded Windows processes."""

import argparse
import ctypes
from ctypes import wintypes
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter

from adagraph_nest.r07 import verifier as oracle
from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.v062_native_verifier import NativeProfile, NativeVerifier


def digest(raw):
    return sha256(raw).hexdigest()


def encode_result(result):
    row = asdict(result)
    if result.wa_interval is not None:
        row["wa_interval"] = [str(bound) for bound in result.wa_interval]
    return row


class MemoryCounters(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("page_faults", wintypes.DWORD),
        ("peak_working_set", ctypes.c_size_t), ("working_set", ctypes.c_size_t),
        ("peak_paged_pool", ctypes.c_size_t), ("paged_pool", ctypes.c_size_t),
        ("peak_nonpaged_pool", ctypes.c_size_t), ("nonpaged_pool", ctypes.c_size_t),
        ("pagefile", ctypes.c_size_t), ("peak_pagefile", ctypes.c_size_t),
    ]


def process_stats(mask):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    current = kernel.GetCurrentProcess
    current.restype = wintypes.HANDLE
    proc = current()
    get_affinity = kernel.GetProcessAffinityMask
    get_affinity.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
    actual, system = ctypes.c_size_t(), ctypes.c_size_t()
    if not get_affinity(proc, ctypes.byref(actual), ctypes.byref(system)):
        raise ctypes.WinError(ctypes.get_last_error())
    if actual.value != mask:
        raise RuntimeError(f"process inherited affinity {actual.value:#x}, wanted {mask:#x}")
    memory = MemoryCounters()
    memory.size = ctypes.sizeof(memory)
    get_memory = kernel.K32GetProcessMemoryInfo
    get_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD]
    if not get_memory(proc, ctypes.byref(memory), memory.size):
        raise ctypes.WinError(ctypes.get_last_error())
    return {
        "actual_affinity": hex(actual.value), "system_affinity": hex(system.value),
        "peak_working_set_bytes": memory.peak_working_set,
        "peak_pagefile_usage_bytes": memory.peak_pagefile,
    }


def worker(args):
    process_stats(args.mask)
    start = perf_counter()
    backend = None
    if args.worker == "hybrid":
        backend = NativeVerifier(args.library, expected_sha256=args.library_sha256)
        if not backend.available:
            raise RuntimeError(backend.unavailable_reason)
    loaded = perf_counter()
    source, candidate = (path.read_bytes() for path in args.paths)
    read = perf_counter()
    problem = parse(source)
    parsed = perf_counter()
    if backend is None:
        profile = oracle.VerificationProfile()
        result = oracle.verify_bytes(problem, candidate, profile=profile)
    else:
        profile = NativeProfile()
        result = backend.verify_bytes(problem, candidate, profile=profile)
    checked = perf_counter()
    return {
        "mode": args.worker, "load_seconds": loaded - start, "read_seconds": read - loaded,
        "input_parse_seconds": parsed - read, "candidate_seconds": checked - parsed,
        "in_process_seconds": checked - start, "input_sha256": digest(source),
        "candidate_bytes": len(candidate), "profile": asdict(profile), "result": encode_result(result),
        **process_stats(args.mask),
    }


def archive_samples(stage, cohort):
    if cohort == "timeout":
        index = stage / "bottleneck-diagnostic/diagnostic-summary-private.json"
        raw = index.read_bytes()
        records = []
        for entry in json.loads(raw):
            if entry["kind"] != "worker_verifier_timeout":
                continue
            source, candidate = Path(entry["input"]), Path(entry["candidate"])
            if (not source.is_relative_to(stage.parent.parent / "V06/finalist-development-120")
                or not candidate.is_relative_to(source.parent)):
                raise ValueError("unexpected timeout study source")
            records.append((source, candidate, entry["input_sha256"], entry["token"]))
        return records, digest(raw)

    index = stage / "private/headroom-final/headroom-private.json"
    raw = index.read_bytes()
    content = json.loads(raw)
    records, used_artifacts = [], set()
    for tier in ("le120", "long"):
        eligible = []
        for case in content["cases"].values():
            if not case["in_measured_cohort"]:
                continue
            for key in sorted(case["tiers"][tier]["ties"]):
                ref = content["references_by_sha256"][key]
                candidate = Path(ref["candidate_path"])
                phase = candidate.parents[3]
                allowed = ("horizon120", "horizon120-ladder") if tier == "le120" else ("horizon300", "horizon300-ladder")
                if phase.parent != stage / "private" or phase.name not in allowed:
                    continue
                if ref["artifact_sha256"] in used_artifacts:
                    continue
                eligible.append((ref["n"], key, candidate, ref))
                break
        # Two distinct case/layout references at the extremes of verified kit count.
        eligible.sort()
        for _, _, candidate, ref in (eligible[0], eligible[-1]):
            token_raw = candidate.with_name("token.json").read_bytes()
            token = json.loads(token_raw)
            if (
                digest(token_raw) != ref["receipt_sha256"]["token.json"]
                or token["byte_sha256"] != ref["artifact_sha256"]
                or token["n"] != ref["n"]
                or token["problem_digest"] != ref["problem_digest"]
                or token["verdict"] != "VALID"
            ):
                raise ValueError("archived BKS token disagrees with its reference")
            used_artifacts.add(ref["artifact_sha256"])
            records.append((candidate.parents[1] / "input.json", candidate, ref["input_sha256"], token))
    return records, digest(raw)


def replay(args):
    if args.stage is None or args.output is None:
        raise ValueError("replay requires --stage and --output")
    if args.first < 0 or args.count < 1 or args.repeat < 1 or not 0 < args.cap <= 50:
        raise ValueError("invalid slice/repeat or wall cap")
    stop = perf_counter() + args.cap
    process_stats(args.mask)
    samples, index_sha = archive_samples(args.stage.resolve(), args.cohort)
    run_rows = []
    selected = samples[args.first:args.first + args.count]
    if len(selected) != args.count:
        raise ValueError("requested slice is outside the archived sample")
    for index, (source, candidate, source_sha, token) in enumerate(selected, args.first):
        if digest(source.read_bytes()) != source_sha or digest(candidate.read_bytes()) != token["byte_sha256"]:
            raise ValueError("archive bytes disagree with archived hashes")
        for trial in range(args.repeat):
            pair = {}
            for mode in (("exact", "hybrid") if (index + trial) % 2 == 0 else ("hybrid", "exact")):
                command = [
                    sys.executable, __file__, "--worker", mode, "--library", str(args.library),
                    "--library-sha256", args.library_sha256, "--mask", hex(args.mask),
                    "--paths", str(source), str(candidate),
                ]
                started = perf_counter()
                remaining = stop - started
                if remaining <= 0:
                    raise TimeoutError("batch wall cap exhausted")
                proc = subprocess.run(command, capture_output=True, check=True, timeout=remaining)
                end = perf_counter()
                row = json.loads(proc.stdout)
                if row["input_sha256"] != source_sha:
                    raise ValueError("input changed after sample selection")
                pair[mode] = {"process_wall_seconds": end - started, **row}
            oracle_result = pair["exact"]["result"]
            hybrid_result = pair["hybrid"]["result"]
            agreement = oracle_result == hybrid_result == token
            run_rows.append({
                "index": index, "trial": trial, "source": str(source), "candidate": str(candidate),
                "agreement": agreement, "exact": pair["exact"], "hybrid": pair["hybrid"],
                "archive_result": token,
            })
    out = {
        "cohort": args.cohort, "archive_index_sha256": index_sha, "library_sha256": args.library_sha256,
        "python": sys.version, "platform": platform.platform(), "rows": run_rows,
    }
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(out, output, indent=2)
    print(f"{args.cohort}: {sum(row['agreement'] for row in run_rows)}/{len(run_rows)} paired agreements")
    if not all(row["agreement"] for row in run_rows):
        raise SystemExit("archive replay mismatch; inspect the private receipt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--library-sha256", help="optional pinned binary digest")
    parser.add_argument("--mask", type=lambda v: int(v, 0), default=0x80000)
    parser.add_argument("--stage", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cohort", choices=("bks", "timeout"), default="bks")
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--cap", type=float, default=50)
    parser.add_argument("--worker", choices=("exact", "hybrid"), help=argparse.SUPPRESS)
    parser.add_argument("--paths", type=Path, nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.library_sha256 is None:
        args.library_sha256 = sha256(args.library.read_bytes()).hexdigest()
    if args.worker:
        print(json.dumps(worker(args)))
    else:
        replay(args)


if __name__ == "__main__":
    main()
