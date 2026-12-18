"""Archive and independently recheck research BKS evidence from R0.7 ledgers.

Use add to create an immutable capsule, verify to replay it offline, and best
to query a problem and tier. Tier labels use the outer budget in the harness
manifest. Proven optimal means equality with a certified local-model upper
bound. The registry is external to solver and dispatcher state.
"""

import argparse
from dataclasses import asdict
from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from .framing import read_bounded_file
from .problem import CONTRACT_VERSION, MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, _unique_object, parse
from .v05_bounds import certified_bounds
from .verifier import MODEL_ID, VERIFIER_VERSION, verify_bytes

TIERS = ("120s", "long", "proven_optimal", "historic")
_SCHEMA = "agn.r07.bks.v1"
_SHA256 = re.compile(r"[0-9a-f]{64}")
_GIT_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
_METADATA_BYTES = 8 << 20
_LIMITS = {
    "runs.jsonl": 64 << 20,
    "provenance.json": _METADATA_BYTES,
    "manifest.json": _METADATA_BYTES,
    "schedule.json": _METADATA_BYTES,
    "input.json": MAX_INPUT_BYTES,
    "candidate.json": MAX_OUTPUT_BYTES,
    "token.json": 4096,
    "verifier.stderr": _METADATA_BYTES,
    "invocation.json": _METADATA_BYTES,
}
_EXTERNAL_FILES = ("candidate.json", "token.json", "verifier.stderr", "invocation.json")


def _digest(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def _json(raw: bytes):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)


def _canonical(value) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False, default=str,
    ).encode("ascii") + b"\n"


def _sha(value, field: str) -> str:
    if type(value) is not str or not _SHA256.fullmatch(value):
        raise ContractError(f"{field} must be a full lowercase SHA-256")
    return value


def _matches(raw: bytes, expected, field: str) -> None:
    if _digest(raw) != _sha(expected, field):
        raise ContractError(f"{field} does not match the archived bytes")


def _run_row(raw: bytes, run_id: int) -> dict:
    if type(run_id) is not int or run_id < 1:
        raise ContractError("run ID must be a positive integer")
    matches = []
    for line in raw.splitlines():
        if line.strip():
            row = _json(line)
            if type(row) is not dict or type(row.get("run")) is not int:
                raise ContractError("invalid harness ledger row")
            if row["run"] == run_id:
                matches.append(row)
    if len(matches) != 1:
        raise ContractError("ledger must contain exactly one row for the requested run")
    return matches[0]


def _numbers_agree(first, second) -> bool:
    return (
        type(first) in (int, float) and type(second) in (int, float)
        and first == second and 0 < first and isfinite(first)
    )


def _check_harness(files: dict[str, bytes], row: dict, tier: str) -> dict:
    provenance = _json(files["provenance.json"])
    manifest = _json(files["manifest.json"])
    _matches(files["manifest.json"], provenance.get("manifest_sha256"), "manifest SHA-256")
    _matches(files["schedule.json"], provenance.get("schedule_sha256"), "schedule SHA-256")
    schedule = _json(files["schedule.json"])
    if (
        provenance.get("version") != 1 or manifest.get("version") != 1
        or provenance.get("contract") != CONTRACT_VERSION
        or provenance.get("model_id") != MODEL_ID
        or provenance.get("dataset") != manifest.get("dataset")
    ):
        raise ContractError("incompatible harness provenance")

    commit = provenance.get("code_commit")
    declared = manifest.get("code_commit", commit)
    if (
        type(commit) is not str or not _GIT_SHA.fullmatch(commit)
        or provenance.get("observed_git_head") != commit
        or type(declared) is not str or declared.lower() != commit
        or type(provenance.get("r07_source_dirty")) is not bool
    ):
        raise ContractError("harness provenance requires a matching full observed Git SHA")
    if tier != "historic" and provenance["r07_source_dirty"]:
        raise ContractError("this tier requires clean harness R0.7 sources")

    for name in ("problem.py", "verifier.py"):
        _sha(provenance["source_sha256"].get(name), f"original source {name}")

    budget = provenance["budget"].get("wall_seconds")
    solver_seconds = provenance.get("solver_seconds")
    if (
        not _numbers_agree(budget, manifest.get("wall_seconds"))
        or not _numbers_agree(solver_seconds, manifest.get("solver_seconds"))
        or solver_seconds >= budget
    ):
        raise ContractError("harness budget does not match the original manifest")
    if (tier == "120s" and budget != 120) or (tier == "long" and budget <= 120):
        raise ContractError("tier does not match the recorded outer wall budget")

    order = [(block["case_id"], block["seed"], arm) for block in schedule for arm in block["arm_ids"]]
    run_id = row["run"]
    case_id, seed, arm_id = row["case_id"], row["seed"], row["arm_id"]
    if (
        run_id > len(order) or order[run_id - 1] != (case_id, seed, arm_id)
        or type(seed) is not int or seed not in manifest["seeds"]
        or not any(arm["id"] == arm_id for arm in manifest["arms"])
    ):
        raise ContractError("ledger run does not match the archived harness schedule")
    cases = [case for case in manifest["cases"] if case["id"] == case_id]
    if len(cases) != 1:
        raise ContractError("ledger case is missing or ambiguous in the manifest")
    case = cases[0]
    if any(case.get(field) != row.get(field) for field in ("family", "split")):
        raise ContractError("case family or split differs from the manifest")
    expected = case.get("sha256") if "sha256" in case else provenance.get("input_sha256_by_case", {}).get(case_id)
    _matches(files["input.json"], expected, "manifest input SHA-256")

    elapsed = row.get("wall_seconds")
    if (
        row.get("status") != "valid" or row.get("verdict") != "VALID"
        or row.get("deadline_met") is not True or row.get("cleanup_confirmed") is not True
        or row.get("external_recheck_cleanup_confirmed") is not True
        or type(elapsed) not in (int, float) or not 0 <= elapsed <= budget
        or row.get("runner_status") != "exited" or type(row.get("returncode")) is not int
        or row["returncode"] != 0 or row.get("errors") != []
    ):
        raise ContractError("ledger run lacks a completed, independently valid outcome")
    return {
        "dataset": provenance["dataset"], "case_id": case_id, "seed": seed, "arm_id": arm_id,
        "family": row.get("family"), "split": row.get("split"), "run": run_id,
        "code_commit": commit, "r07_source_dirty": provenance["r07_source_dirty"],
        "wall_budget_seconds": budget, "solver_budget_seconds": solver_seconds,
        "wall_seconds": elapsed, "original_verifier_version": provenance["verifier_version"],
    }


def _review(files: dict[str, bytes], row: dict, tier: str) -> dict:
    if tier not in TIERS:
        raise ContractError("unknown BKS tier")
    source = _check_harness(files, row, tier)
    _matches(files["input.json"], row.get("input_sha256"), "ledger input SHA-256")
    _matches(files["input.json"], row.get("input_sha256_after"), "post-run input SHA-256")
    _matches(files["candidate.json"], row.get("output_sha256"), "ledger output SHA-256")
    if type(row.get("output_bytes")) is not int or row["output_bytes"] != len(files["candidate.json"]):
        raise ContractError("candidate byte count differs from the ledger")
    original_evidence = row.get("external_recheck_evidence")
    if type(original_evidence) is not dict or set(original_evidence) != set(_EXTERNAL_FILES):
        raise ContractError("the full archived external recheck is required")
    for name in _EXTERNAL_FILES:
        _matches(files[name], original_evidence[name], f"external recheck {name} SHA-256")

    problem = parse(files["input.json"])
    if problem.problem_digest != _sha(row.get("problem_digest"), "ledger problem digest"):
        raise ContractError("canonical problem digest differs from the ledger")
    original = _json(files["token.json"])
    invocation = _json(files["invocation.json"])
    if (
        original.get("verdict") != "VALID" or original.get("model_id") != MODEL_ID
        or original.get("verifier_version") != source["original_verifier_version"]
        or original.get("problem_digest") != problem.problem_digest
        or original.get("byte_sha256") != row["output_sha256"]
        or invocation.get("status") != "exited" or type(invocation.get("returncode")) is not int
        or invocation["returncode"] != 0 or invocation.get("errors") != []
        or invocation.get("deadline_met") is not True or invocation.get("cleanup_confirmed") is not True
    ):
        raise ContractError("original verifier evidence does not describe this valid candidate")

    checked = verify_bytes(problem, files["candidate.json"])
    if checked.verdict != "VALID":
        raise ContractError(f"independent replay returned {checked.verdict}: {checked.diagnostic}")
    if (
        any(type(n) is not int or n != checked.n for n in (row.get("n"), row.get("verified_n"), original.get("n")))
        or tuple(Fraction(value) for value in original["wa_interval"]) != checked.wa_interval
        or (Fraction(row["wa_lower_mm2"]), Fraction(row["wa_upper_mm2"])) != checked.wa_interval
    ):
        raise ContractError("independently verified score differs from the archived score")

    proof = None
    if tier == "proven_optimal":
        bounds = certified_bounds(problem)
        if bounds.upper != checked.n:
            raise ContractError("verified score must equal the certified local-model upper bound")
        proof = {
            "scope": bounds.policy_id, "certificate_version": bounds.certificate_version,
            "upper": bounds.upper,
            "certificates": [asdict(item) for item in bounds.certificates if item.upper == bounds.upper],
        }
    return {
        "schema": _SCHEMA, "tier": tier, "source": source, "problem_digest": problem.problem_digest,
        "n": checked.n, "recheck": asdict(checked), "optimality": proof,
        "files_sha256": {name: _digest(data) for name, data in files.items()},
    }


def add_from_ledger(
    registry: Path, ledger: Path, *, run_id: int, tier: str, expected_ledger_sha256: str | None = None,
) -> Path:
    """Read the harness tree by relative layout, verify it and atomically publish a capsule."""
    root = ledger.parent
    ledger_raw = read_bounded_file(ledger, _LIMITS["runs.jsonl"])
    if expected_ledger_sha256 is not None:
        _matches(ledger_raw, expected_ledger_sha256, "pinned ledger SHA-256")
    row = _run_row(ledger_raw, run_id)
    run_dir = root / "runs" / f"{run_id:06d}"
    paths = {
        "provenance.json": root / "provenance.json",
        "manifest.json": root / "manifest.json",
        "schedule.json": root / "schedule.json",
        "input.json": run_dir / "input.json",
        **{name: run_dir / "verify-0001" / name for name in _EXTERNAL_FILES},
    }
    files = {"runs.jsonl": ledger_raw}
    files.update({name: read_bounded_file(path, _LIMITS[name]) for name, path in paths.items()})
    record_data = _review(files, row, tier)
    record = _canonical(record_data)
    directory = registry / record_data["problem_digest"] / tier
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / f"{_digest(record)}.zip"
    with NamedTemporaryFile(dir=directory, suffix=".tmp", delete=False) as temporary:
        pending = Path(temporary.name)
    try:
        with ZipFile(pending, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("entry.json", record)
            for name, raw in sorted(files.items()):
                archive.writestr(name, raw)
        try:
            os.link(pending, destination)
        except FileExistsError:
            # A concurrent or repeated import may already have published it.
            if _canonical(verify_entry(destination)) != record:
                raise ContractError("existing capsule does not match the import")
    finally:
        pending.unlink()
    return destination


def verify_entry(capsule: Path) -> dict:
    """Check archive integrity and rerun the local verifier and any optimality proof."""
    limits = {**_LIMITS, "entry.json": _METADATA_BYTES}
    with ZipFile(capsule) as archive:
        names = archive.namelist()
        if len(names) != len(limits) or set(names) != set(limits):
            raise ContractError("BKS capsule has an unexpected member set")
        if any(archive.getinfo(name).file_size > limits[name] for name in names):
            raise ContractError("BKS capsule member exceeds its byte limit")
        files = {name: archive.read(name) for name in names}

    raw_record = files.pop("entry.json")
    _matches(raw_record, capsule.stem, "capsule identity SHA-256")
    record = _json(raw_record)
    if record.get("schema") != _SCHEMA or record.get("recheck", {}).get("verifier_version") != VERIFIER_VERSION:
        raise ContractError("capsule schema or replay verifier version is unsupported")
    hashes = record.get("files_sha256")
    if type(hashes) is not dict or set(hashes) != set(files):
        raise ContractError("capsule lacks complete evidence hash coverage")
    for name, raw in files.items():
        _matches(raw, hashes[name], f"capsule {name} SHA-256")

    row = _run_row(files["runs.jsonl"], record["source"]["run"])
    replay = _review(files, row, record["tier"])
    if _canonical(replay) != raw_record:
        raise ContractError("capsule provenance or independent replay differs")
    return record


def best_entry(registry: Path, problem_digest: str, tier: str) -> tuple[Path, dict] | None:
    """Find the highest rechecked score within one canonical problem and evidence tier."""
    _sha(problem_digest, "problem digest")
    if tier not in TIERS:
        raise ContractError("unknown BKS tier")
    best = None
    for path in sorted((registry / problem_digest / tier).glob("*.zip")):
        record = verify_entry(path)
        if record["problem_digest"] != problem_digest or record["tier"] != tier:
            raise ContractError("capsule stored under the wrong problem or tier")
        if best is None or record["n"] > best[1]["n"]:
            best = path, record
    return best


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="independently check one harness run and archive its evidence")
    add.add_argument("--registry", type=Path, required=True)
    add.add_argument("--ledger", type=Path, required=True)
    add.add_argument("--run-id", type=int, required=True)
    add.add_argument("--tier", choices=TIERS, required=True)
    add.add_argument("--ledger-sha256")
    verify = commands.add_parser("verify", help="replay one archive and print its evidence record")
    verify.add_argument("capsule", type=Path)
    best = commands.add_parser("best", help="find the highest verified score for one problem and tier")
    best.add_argument("--registry", type=Path, required=True)
    best.add_argument("--problem-digest", required=True)
    best.add_argument("--tier", choices=TIERS, required=True)
    args = parser.parse_args()
    try:
        if args.command == "add":
            result = str(add_from_ledger(
                args.registry, args.ledger, run_id=args.run_id, tier=args.tier,
                expected_ledger_sha256=args.ledger_sha256,
            ))
        elif args.command == "verify":
            result = verify_entry(args.capsule)
        else:
            selected = best_entry(args.registry, args.problem_digest, args.tier)
            result = {"capsule": str(selected[0]), "record": selected[1]} if selected else None
        print(json.dumps(result, ensure_ascii=True))
        return 0
    except (ArithmeticError, BadZipFile, KeyError, OSError, TypeError, ValueError, AttributeError) as exc:
        print(f"BKS evidence rejected: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
