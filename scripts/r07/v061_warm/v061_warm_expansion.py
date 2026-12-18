"""Expand A1.4 on synthetic fixtures and a private, completed development ledger."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from dataclasses import asdict
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.isolated_verify import _read_token
from adagraph_nest.r07.packing_direct import (
    MAX_CERTIFICATE_BYTES,
    complete_candidate,
    fixed_sheet_instance,
)
from adagraph_nest.r07.problem import (
    MAX_INPUT_BYTES,
    MAX_OUTPUT_BYTES,
    ContractError,
    Pose,
    parse,
    parse_output,
    serialize,
)
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.v06_parallel import _exclusive
from adagraph_nest.r07.verifier import verify_bytes

PROBE_SHA256 = "44484f9cb27304c6e6c05fd546abbf9d8f2761038552a6d2a93db6fc433240e7"
WIRE_RESIDUAL_LIMIT = Fraction(1, 100_000_000)
MEMORY_LIMIT = 512 << 20


def json_bytes(value):
    return (json.dumps(value, indent=2, allow_nan=False) + "\n").encode("ascii")


def write_json(path, value):
    path.write_bytes(json_bytes(value))


def digest(raw):
    return sha256(raw).hexdigest()


def check_wire(problem, raw, kits):
    result = verify_bytes(problem, raw)
    if (result.verdict, result.n) != ("VALID", kits):
        raise ValueError(f"expected VALID n={kits}: {result.verdict}: {result.diagnostic}")
    return result


def problem_with(*pieces):
    return json_bytes({"L": 6000, "W": 1500, "pieces": pieces})


def rectangle(width, height, quantity=1):
    return {"id": "rect", "quantity": quantity, "vertices": [
        [17, -23], [17 + width, -23], [17 + width, -23 + height], [17, -23 + height],
    ]}


def disk(radius, quantity=1):
    return {"id": "disk", "quantity": quantity, "radius": radius}


def synthetic_cases():
    concave = {"id": "elbow", "quantity": 1, "vertices": [
        [17, -23], [417, -23], [417, 77], [117, 77], [117, 277], [17, 277],
    ]}
    # Records are (type_index, first vertex or disk center x/y, degrees).
    yield "nonconvex", problem_with(concave), 1, (
        (0, 1000, 550, 90), (0, 3000, 550, 90),
    ), 5, 5
    yield "decimal-translation", problem_with(rectangle(280, 150)), 1, (
        (0, 123.123456, 81.765432, 0), (0, 700.375, 198.0625, 0),
    ), 5, 5
    yield "circle", problem_with(disk(250)), 1, (
        (0, 540.25, 720.125, 0), (0, 1140.25, 720.125, 0),
    ), 5, 5
    yield "exact-gap", problem_with(rectangle(2999.5, 1000)), 1, (
        (0, 0, 200, 0), (0, 3000.5, 200, 0),
    ), 1, 0
    yield "exact-wall-and-gap", problem_with(rectangle(2999.5, 1500)), 1, (
        (0, 0, 0, 0), (0, 3000.5, 0, 0),
    ), 1, 0
    yield "mixed-quota", problem_with(rectangle(450, 100, 2), disk(110)), 2, (
        (0, 100, 150, 0), (0, 650, 150, 0),
        (0, 1200, 150, 0), (0, 1750, 150, 0),
        (0, 2300, 150, 0), (0, 2850, 150, 0),
        (1, 460, 650, 0), (1, 1300, 650, 0), (1, 2100, 650, 0),
    ), 5, 5


def to_wire(problem, records):
    poses = (
        Pose(str(index), i, x, y, math.radians(degrees), "warm-fixture")
        for index, (i, x, y, degrees) in enumerate(records)
    )
    return serialize(problem, poses)


def seed_rows(problem, wire):
    """Recover a rigid, non-mirrored transform in the original vertex frame."""
    rows = []
    for placement in parse_output(problem, wire):
        i = placement.type_index
        source = problem.pieces[i].vertices
        if source is None:
            x, y = map(float, placement.center)
            degrees = 0.0
        else:
            placed = placement.vertices
            # Exact centered covariances give the ordered least-squares angle.
            count = len(source)
            cx = sum(x for x, _ in source) / count
            cy = sum(y for _, y in source) / count
            u = sum((x - cx) * sx + (y - cy) * sy for (x, y), (sx, sy) in zip(source, placed))
            v = sum((x - cx) * sy - (y - cy) * sx for (x, y), (sx, sy) in zip(source, placed))
            if u == v == 0:
                raise ValueError("no unique rigid rotation")
            degrees = math.degrees(math.atan2(v, u)) % 360
            if degrees == 360:
                degrees = 0.0  # Equivalent endpoint under the native angle convention.
            radians = math.radians(degrees)
            cosine, sine = math.cos(radians), math.sin(radians)
            x, y = map(float, placed[0])
            ax, ay = map(float, source[0])
            x, y = x - (cosine * ax - sine * ay), y - (sine * ax + cosine * ay)
        rows.append({"id": i, "x": x, "y": y, "angle": degrees, "mirror": False})
    return rows


def certificate(rows):
    return json_bytes({"bins": [{"id": 0, "copies": 1, "items": rows}]})


def roundtrip(problem, source_wire, seed, k):
    converted = serialize(problem, complete_candidate(problem, k, seed))
    original, regenerated = (
        sorted(parse_output(problem, wire), key=lambda placement: placement.type_index)
        for wire in (source_wire, converted)
    )
    max_residual = Fraction(0)
    for original_pose, regenerated_pose in zip(original, regenerated, strict=True):
        if original_pose.type_index != regenerated_pose.type_index:
            raise ValueError("piece ordering changed in round trip")
        a = original_pose.vertices or (original_pose.center,)
        b = regenerated_pose.vertices or (regenerated_pose.center,)
        max_residual = max(max_residual, *(
            abs(i - j) for pa, pb in zip(a, b, strict=True) for i, j in zip(pa, pb, strict=True)
        ))
    if max_residual > WIRE_RESIDUAL_LIMIT:
        raise ValueError("rigid native round-trip displacement above 1e-8 mm")
    check_wire(problem, converted, k)
    return converted, float(max_residual)


def stage(directory, raw_problem, source, k, gap, wall):
    problem = parse(raw_problem)
    check_wire(problem, source, k)
    rows = seed_rows(problem, source)
    native_seed = certificate(rows)
    recovered, residual = roundtrip(problem, source, native_seed, k)
    target = json.loads(fixed_sheet_instance(problem, k + 1, gap_mm=gap, wall_mm=wall))
    angles = defaultdict(set)
    for row in rows:
        angles[row["id"]].add(row["angle"])
    for index, (piece, item) in enumerate(zip(problem.pieces, target["item_types"], strict=True)):
        if piece.vertices is not None:
            item["allowed_rotations"] = [
                {"start": angle, "end": angle, "mirror": False}
                for angle in sorted(angles[index])
            ]
    directory.mkdir()
    (directory / "problem.json").write_bytes(raw_problem)
    (directory / "source.r07.json").write_bytes(source)
    (directory / "seed.json").write_bytes(native_seed)
    (directory / "reconstructed.r07.json").write_bytes(recovered)
    write_json(directory / "target.json", target)
    return problem, rows, residual


def load_archive(row):
    if row["split"] != "development" or row["status"] != "valid" or not row["verified_n"]:
        raise ValueError("ledger row is not a positive verified development result")
    input_path = Path(row["input_path"])
    raw = read_bounded_file(input_path, MAX_INPUT_BYTES)
    if digest(raw) != row["input_sha256"] or digest(raw) != row["input_sha256_after"]:
        raise ValueError("input bytes changed against archive")
    verify_dir = input_path.parent / "verify-0001"
    for name, length in (("candidate.json", MAX_OUTPUT_BYTES), ("token.json", 4096),
                         ("invocation.json", 32768)):
        if digest(read_bounded_file(verify_dir / name, length)) != row["external_recheck_evidence"][name]:
            raise ValueError("independent recheck evidence digest mismatch")
    invocation = json.loads((verify_dir / "invocation.json").read_bytes())
    if (invocation["status"], invocation["returncode"], invocation["cleanup_confirmed"],
            invocation["deadline_met"]) != ("exited", 0, True, True):
        raise ValueError("archived verifier invocation failed")
    wire = read_bounded_file(verify_dir / "candidate.json", MAX_OUTPUT_BYTES)
    token = _read_token(verify_dir / "token.json")
    k = row["verified_n"]
    problem = parse(raw)
    if (token.verdict, token.n, token.byte_sha256, token.problem_digest) != (
            "VALID", k, digest(wire), problem.problem_digest):
        raise ValueError("archived verifier token does not bind candidate and problem")
    if row["output_sha256"] != token.byte_sha256 or row["problem_digest"] != token.problem_digest:
        raise ValueError("archive result does not bind this verifier token")
    if token != check_wire(problem, wire, k):
        raise ValueError("current independent result differs from archived token")
    return raw, wire, k


def initialization(directory, seed, target_count):
    path = directory / "result.json.initial.json"
    if not path.exists():
        return {"initialization": "certificate_absent"}

    data = json.loads(read_bounded_file(path, MAX_CERTIFICATE_BYTES))
    rows = [item for bin_row in data["bins"] for item in bin_row["items"]]
    by_type = defaultdict(list)
    for row in rows:
        by_type[row["id"]].append(row)

    # Missing orientations can compress slot order, so match the pose multiset
    # rather than index. Consume a match so no initialized pose is counted twice.
    retained = 0
    for record in seed:
        same_type = by_type[record["id"]]
        matched = next((
            index for index, other in enumerate(same_type)
            if max(abs(record[axis] - other[axis]) for axis in ("x", "y")) <= 1e-7
            and abs(math.remainder(record["angle"] - other["angle"], 360)) <= 1e-8
            and record["mirror"] == other["mirror"]
        ), None)
        if matched is not None:
            same_type.pop(matched)
            retained += 1
    return {
        "initialization": "diagnostic_only",
        "seed_poses": len(seed),
        "seed_poses_retained": retained,
        "initialized_poses": len(rows),
        "target_poses": target_count,
    }


def invoke(argv, directory, name, affinity):
    result = run_invocation(
        argv, cwd=directory,
        stdout_path=directory / f"{name}.stdout",
        stderr_path=directory / f"{name}.stderr",
        wall_seconds=5, job_affinity_mask=affinity, job_memory_limit_bytes=MEMORY_LIMIT,
    )
    write_json(directory / f"{name}-invocation.json",
               asdict(result) | {"deadline_met": result.deadline_met})
    return result


def replay(directory, args, problem, seed, k, residual):
    target = k + 1
    result = invoke([str(args.probe), "target.json", "seed.json", "result.json"], directory, "native", args.affinity)
    row = {
        "seed_k": k, "target_k": target, "max_seed_wire_coordinate_delta_mm": residual,
        "native_status": result.status, "native_exit": result.returncode, "cleanup_confirmed": result.cleanup_confirmed,
        **initialization(directory, seed, target * sum(piece.quantity for piece in problem.pieces)),
    }
    if (result.status, result.returncode, result.deadline_met) != ("exited", 0, True):
        row["outcome"] = "native_no_proposal"
        return row

    try:
        native = read_bounded_file(directory / "result.json", MAX_CERTIFICATE_BYTES)
        wire = serialize(problem, complete_candidate(problem, target, native))
    except (ContractError, OSError) as exc:
        row.update(outcome="native_conversion_rejected", conversion_reason=str(exc))
        return row
    (directory / "result.r07.json").write_bytes(wire)
    verified = invoke([str(Path(sys.executable).resolve()), "-m", "adagraph_nest.r07.isolated_verify",
                       "problem.json", "result.r07.json"], directory, "verifier", args.affinity)
    if (verified.status, verified.returncode, verified.deadline_met) != ("exited", 0, True):
        row["outcome"] = "verifier_job_failed"
        return row
    token = _read_token(directory / "verifier.stdout")
    if (token.byte_sha256, token.problem_digest) != (digest(wire), problem.problem_digest):
        raise ValueError("result token does not bind this result and problem")
    row.update(
        outcome="verified_target" if (token.verdict, token.n) == ("VALID", target) else "rejected_target",
        verifier_verdict=token.verdict, verified_n=token.n, verifier_reason=token.diagnostic,
    )
    return row


def exact_boundary(directory, problem, *, full_height):
    wire = read_bounded_file(directory / "result.r07.json", MAX_OUTPUT_BYTES)
    left, right = sorted(
        (pose.vertices for pose in parse_output(problem, wire)),
        key=lambda vertices: min(x for x, _ in vertices),
    )
    gap = min(x for x, _ in right) - max(x for x, _ in left)
    if gap != 1:
        raise ValueError(f"expected exact 1 mm output gap, got {gap}")
    if full_height and any(
        min(y for _, y in vertices) != 0 or max(y for _, y in vertices) != problem.W
        for vertices in (left, right)
    ):
        raise ValueError("full-height fixture did not touch both sheet walls")
    return {"exact_gap_mm": 1, "both_shapes_touch_both_sheet_walls": full_height}


def run_suite(args, aggregate):
    for name, raw, k, records, gap, wall in synthetic_cases():
        directory = args.output / name
        problem = parse(raw)
        seed_counts = {i: k * piece.quantity for i, piece in enumerate(problem.pieces)}
        seed = []
        for record in records:
            i = record[0]
            if seed_counts[i]:
                seed.append(record)
                seed_counts[i] -= 1
        witness = to_wire(problem, records)
        check_wire(problem, witness, k + 1)
        problem, rows, delta = stage(directory, raw, to_wire(problem, seed), k, gap, wall)
        (directory / "witness.r07.json").write_bytes(witness)
        result = replay(directory, args, problem, rows, k, delta)
        if result["outcome"] == "verified_target" and name.startswith("exact-"):
            result.update(exact_boundary(directory, problem, full_height=name == "exact-wall-and-gap"))
        aggregate["synthetic"][name] = result
        write_json(args.output / "aggregate.json", aggregate)

    ledger = args.ledger.read_text(encoding="utf-8").splitlines()
    eligible = [
        row for row in map(json.loads, ledger)
        if row["split"] == "development" and row["status"] == "valid" and row["verified_n"]
    ]
    # Select for interface simplicity and quota headroom, without inspecting
    # native outcomes. Diversity is by official problem digest.
    eligible.sort(key=lambda row: (
        row["case_metadata"]["piece_types"],
        row["verified_n"] * row["case_metadata"]["kit_pieces"],
        row["case_metadata"]["vertices_total"], row["run"],
    ))
    attempted = set()
    selected = []
    rejected = Counter()
    for row in eligible:
        if len(selected) == 2:
            break
        if row["problem_digest"] in attempted:
            continue
        if row["verified_n"] >= row["case_metadata"]["judge_model_combined_upper_bound"]:
            rejected["already_at_archived_bound"] += 1
            continue
        directory = args.output / f"official-{len(selected) + 1}"
        try:
            raw, wire, k = load_archive(row)
            problem, rows, delta = stage(directory, raw, wire, k, 1, 0)
        except (ContractError, ValueError, OSError) as exc:
            rejected[str(exc)] += 1
            continue
        attempted.add(row["problem_digest"])
        selected.append((directory, problem, rows, k, delta))
        write_json(directory / "archive-binding-private.json", {
            "run": row["run"], "case_id": row["case_id"], "input_sha256": row["input_sha256"],
            "candidate_sha256": row["output_sha256"], "evidence": row["external_recheck_evidence"],
        })
    write_json(args.output / "archive-rejections-private.json", dict(rejected))
    aggregate["official_selection"] = {
        "eligible_positive_rows": len(eligible), "selected_unique_inputs": len(selected),
        "skipped_rows": sum(rejected.values()),
    }
    for directory, problem, rows, k, delta in selected:
        row = replay(directory, args, problem, rows, k, delta)
        # Keep detailed verifier diagnostics, counts and mappings local.
        write_json(directory / "result-summary-private.json", row)
        aggregate["official"].append({
            "outcome": row["outcome"], "native_status": row["native_status"],
            "native_exit": row["native_exit"], "cleanup_confirmed": row["cleanup_confirmed"],
            "all_seed_poses_retained": row.get("seed_poses_retained") == len(rows),
            "mapping_within_1e-8_mm": True,
        })
        write_json(args.output / "aggregate.json", aggregate)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--probe", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path, help="completed official development ledger")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--slot-lock", required=True, type=Path)
    parser.add_argument("--affinity", choices=("0x3000", "0xC000"), default="0x3000")
    args = parser.parse_args()
    args.probe = args.probe.resolve(strict=True)
    args.output = args.output.resolve()
    args.affinity = int(args.affinity, 0)
    if digest(args.probe.read_bytes()) != PROBE_SHA256:
        raise ValueError("expected the already built A1.4 probe binary")
    summary = json.loads((args.ledger.parent / "summary.json").read_bytes())
    if summary.get("status") != "complete":
        raise ValueError("expected the completed development archive")
    aggregate = {"native_probe_sha256": PROBE_SHA256, "affinity": hex(args.affinity),
                 "synthetic": {}, "official": []}
    with _exclusive(args.slot_lock.resolve(strict=True)):
        args.output.mkdir()
        run_suite(args, aggregate)
        write_json(args.output / "aggregate.json", aggregate)


if __name__ == "__main__":
    main()
