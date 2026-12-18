"""Replay the A1.1 synthetic capability probes, serially on one Windows E-core."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic

from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.isolated_verify import IsolatedVerifier
from adagraph_nest.r07.packing_direct import (
    MAX_CERTIFICATE_BYTES, RELEASE_COMMIT, WINDOWS_BINARY_SHA256, complete_candidate,
    fixed_sheet_instance,
)
from adagraph_nest.r07.problem import MAX_OUTPUT_BYTES, ContractError, parse, serialize
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.v06_host import inventory
from adagraph_nest.r07.v06_parallel import _exclusive


TREE = "--use-tree-search"
TRIG = "--use-local-search-direct-trigonometry"
MEMORY = 768 << 20


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, default=str) + "\n", encoding="utf-8")


def invoke(argv, folder, affinity):
    result = run_invocation(
        argv, cwd=folder, stdout_path=folder / "native.stdout",
        stderr_path=folder / "native.stderr", wall_seconds=4,
        job_memory_limit_bytes=MEMORY, job_affinity_mask=affinity,
    )
    write_json(folder / "invocation.json", {
        **asdict(result), "deadline_met": result.deadline_met,
    })
    if not result.cleanup_confirmed:
        raise RuntimeError("native job cleanup unconfirmed")
    return result.status, result.returncode


def probe(backend, folder, affinity, length, angles, flags, *, exact=False, dense=False):
    folder.mkdir()
    source = folder / "problem.json"
    top = 1393 if dense else 33
    vertices = [[13, -7], [13 + length, -7], [13 + length, top], [13, top]]
    pieces = [{"id": "bar", "quantity": 2 if dense else 1, "vertices": vertices}]
    if not dense:
        pieces.append({"id": "disk", "quantity": 1, "radius": 30})
    write_json(source, {"L": 6000, "W": 1500, "pieces": pieces})
    problem = parse(source.read_bytes())
    instance = json.loads(fixed_sheet_instance(problem, 1, gap_mm=1.001))
    instance["item_types"][0]["allowed_rotations"] = [
        {"start": a, "end": b, "mirror": False} for a, b in angles
    ]
    write_json(folder / "instance.json", instance)
    status, code = invoke([
        str(backend), "--input", "instance.json", "--certificate", "certificate.json",
        "--output", "native.json", "--time-limit", "0.45", "--seed", "17",
        "--optimization-mode", "exact" if exact else "anytime", "--verbosity-level", "1",
        "--reduce", "false", *flags,
    ], folder, affinity)
    row = {"case": folder.name, "status": status, "returncode": code}
    native_json = folder / "native.json"
    if native_json.is_file():
        native_output = json.loads(native_json.read_bytes())["Output"]
        row["native_label"] = native_output["SolutionLabel"]
        row["native_proven_infeasible"] = native_output["IsProvenInfeasible"]
        row["native_proof_label"] = native_output["IsProvenInfeasibleLabel"]
    cert = folder / "certificate.json"
    if status == "exited" and code == 0 and cert.is_file():
        raw = read_bounded_file(cert, MAX_CERTIFICATE_BYTES)
        row["certificate_sha256"] = sha256(raw).hexdigest()
        try:
            poses = complete_candidate(problem, 1, raw)
        except ContractError as exc:
            row["import_error"] = str(exc)
        else:
            row["native_items"] = json.loads(raw)["bins"][0]["items"]
            output = serialize(problem, poses)
            verifier = IsolatedVerifier(source, folder, MEMORY, affinity_mask=affinity)
            token = verifier(problem, output, MAX_OUTPUT_BYTES, monotonic() + 3)
            if token.byte_sha256 != sha256(output).hexdigest():
                raise RuntimeError("verifier token is detached from candidate bytes")
            row["verdict"] = token.verdict
            row["n"] = token.n
            row["diagnostic"] = token.diagnostic
    write_json(folder / "result.json", row)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backend", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--affinity", type=lambda value: int(value, 0), required=True)
    parser.add_argument("--host-lock", type=Path, required=True)
    args = parser.parse_args()
    backend = args.backend.resolve(strict=True)
    if sha256(backend.read_bytes()).hexdigest() != WINDOWS_BINARY_SHA256:
        parser.error("backend differs from the reviewed Windows executable")
    host = inventory()
    e_class = min(core["efficiency_class"] for core in host["cores"])
    if len({core["efficiency_class"] for core in host["cores"]}) < 2 or not any(
        core["mask"] == args.affinity and core["efficiency_class"] == e_class
        and core["group"] == 0 for core in host["cores"]
    ):
        parser.error("affinity must identify one group-0 E-core on a hybrid host")
    with _exclusive(args.host_lock.resolve(strict=True)):
        run_probes(backend, args.output.resolve(), args.affinity, host)


def run_probes(backend, output, affinity, host):
    output.mkdir(parents=True)
    write_json(output / "host.json", host)
    write_json(output / "pin.json", {
        "release_commit": RELEASE_COMMIT, "executable_sha256": WINDOWS_BINARY_SHA256,
        "job_affinity_mask": affinity,
    })
    results = []
    for name, option in (("help-long", "--help"), ("help-short", "-h")):
        folder = output / name
        folder.mkdir()
        status, code = invoke([str(backend), option], folder, affinity)
        results.append({"case": name, "status": status, "returncode": code})
    cardinal = [(a, a) for a in (0, 90, 180, 270)]
    full = [(0, 360)]
    for name, length, angles, flags, exact in (
        ("tree-cardinal", 520, cardinal, [TREE, "true", TRIG, "false"], False),
        ("trig-cardinal", 520, cardinal, [TREE, "false", TRIG, "true"], False),
        ("tree-fixed-noncardinal", 6060, [(10, 10)], [TREE, "true", TRIG, "false"], False),
        ("tree-full-range", 6060, full, [TREE, "true", TRIG, "false"], False),
        ("trig-full-range", 6060, full, [TREE, "false", TRIG, "true"], False),
        ("trig-range-override", 6060, cardinal, [TRIG, "true", "--continuous-rotations"], False),
        ("auto-all-false", 520, cardinal, [TREE, "false", TRIG, "false"], False),
        ("relative-cardinal", 6060, cardinal, ["--use-tree-search-relative-positions", "true"], True),
        ("relative-full-range", 6060, full, ["--use-tree-search-relative-positions", "true"], True),
        ("lp-highs", 520, cardinal, ["--use-local-search-linear-programming", "true",
                                     "--linear-programming-solver", "highs"], False),
        ("nlp-knitro", 520, full, ["--use-local-search-nonlinear-programming", "true"], False),
        ("black-box-knitro", 520, full, ["--use-local-search-black-box-optimization", "true"], False),
        ("global-scip", 520, full, ["--use-global-nonlinear-programming", "true"], True),
    ):
        results.append(probe(backend, output / name, affinity, length, angles, flags, exact=exact))
    for name, length, flags, exact in (
        ("relative-dense-cardinal", 3100, ["--use-tree-search-relative-positions", "true"], True),
        ("nlp-dense", 2700, ["--use-local-search-nonlinear-programming", "true"], False),
        ("black-box-dense", 2700, ["--use-local-search-black-box-optimization", "true"], False),
        ("lp-dense", 2700, ["--use-local-search-linear-programming", "true",
                            "--linear-programming-solver", "highs"], False),
    ):
        results.append(probe(backend, output / name, affinity, length, cardinal, flags,
                             exact=exact, dense=True))
    write_json(output / "summary.json", results)
    for row in results:
        print(row["case"], row.get("verdict", "-"), row.get("n", "-"), row["returncode"])


if __name__ == "__main__":
    main()
