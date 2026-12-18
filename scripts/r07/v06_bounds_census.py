"""Private S14 audit against the preserved V05 official EDA register.

Run from the S14 checkout with its src directory on PYTHONPATH. The output
directory must be new and outside the repository. Omit --limit only in a
coordinated census slot. The SHA-bound summary is written after the ledger.
"""

import argparse
from collections import Counter
from dataclasses import asdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import platform
import re
from statistics import median
import subprocess
from time import perf_counter_ns

from adagraph_nest.r07 import v06_bounds
from adagraph_nest.r07.problem import CONTRACT_VERSION, parse
from adagraph_nest.r07.v06_bounds import CERTIFICATE_VERSION, certified_bounds
from adagraph_nest.r07.verifier import MODEL_ID

FORMAT = "agn.v06.bounds-census.v1"
COUNT = 1000
REPO = Path(__file__).resolve().parents[2]


def _encode(data):
    def fallback(value):
        if isinstance(value, Fraction):
            return str(value)
        raise TypeError(f"cannot encode {type(value)}")

    return json.dumps(data, default=fallback, sort_keys=True, allow_nan=False).encode("utf-8") + b"\n"


def _register(eda_dir, contest_dir):
    register = (eda_dir / "official-all-ranked.json").read_bytes()
    provenance_bytes = (eda_dir / "official-provenance-private.json").read_bytes()
    provenance = json.loads(provenance_bytes)
    rows = json.loads(register)
    expected = [f"set_{idx:06}" for idx in range(COUNT)]
    if (not isinstance(rows, list) or sorted(row["id"] for row in rows) != expected
            or sorted(path.stem for path in contest_dir.glob("set_*.json")) != expected
            or provenance["format"] != "agn.v05.official-eda.v1"
            or provenance["parser_contract"] != CONTRACT_VERSION
            or provenance["case_count"] != COUNT):
        raise ValueError("expected the complete V05 official EDA and matching training release")
    for row in rows:
        if (row["family"] != "contest-training" or row["split"] != "development"
                or re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is None):
            raise ValueError("invalid EDA record identity")
    ordered = sorted(rows, key=lambda row: row["metadata"]["development_rank"])
    if [row["metadata"]["development_rank"] for row in ordered] != list(range(1, COUNT + 1)):
        raise ValueError("expected contiguous V05 development ranks")
    manifest = "".join(f"{row['sha256']}  {row['id']}.json\n"
                       for row in sorted(rows, key=lambda row: row["id"]))
    manifest_sha = sha256(manifest.encode("ascii")).hexdigest()
    if manifest_sha != provenance["source_manifest_sha256"]:
        raise ValueError("EDA source manifest digest mismatch")
    return ordered, {
        "eda_register_sha256": sha256(register).hexdigest(),
        "eda_provenance_sha256": sha256(provenance_bytes).hexdigest(),
        "source_manifest_sha256": manifest_sha,
    }


def _audit_case(row, contest_dir):
    start = perf_counter_ns()
    path = (contest_dir / f"{row['id']}.json").resolve()
    if not path.is_relative_to(contest_dir):
        raise ValueError("training file escapes authorized source directory")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError(f"source bytes changed for {row['id']}")
    problem = parse(raw)
    metadata = row["metadata"]
    if problem.problem_digest != metadata["problem_digest"]:
        raise ValueError(f"canonical problem changed for {row['id']}")
    parse_elapsed_ns = perf_counter_ns() - start

    start = perf_counter_ns()
    result = certified_bounds(problem)
    elapsed_ns = perf_counter_ns() - start
    by_method = {}
    for cert in result.certificates:
        by_method[cert.method] = min(cert.upper, by_method.get(cert.method, cert.upper))
    if (by_method["area"] != metadata["model_area_bound"]
            or by_method["expanded_gap"] != metadata["judge_model_gap_expanded_upper_bound"]):
        raise ValueError(f"baseline arithmetic changed for {row['id']}")
    return {
        "id": row["id"],
        "development_rank": metadata["development_rank"],
        "stratum": metadata["stratum"],
        "source_sha256": problem.source_sha256,
        "problem_digest": problem.problem_digest,
        "model_id": result.policy_id,
        "certificate_version": result.certificate_version,
        "baseline_upper": result.baseline_upper,
        "upper": result.upper,
        "bounds_by_method": by_method,
        "certificates": [asdict(cert) for cert in result.certificates],
        "piece_audit": [asdict(audit) for audit in result.piece_audit],
        "parse_elapsed_ns": parse_elapsed_ns,
        "elapsed_ns": elapsed_ns,
        "elapsed_by_method_ns": dict(result.elapsed_by_method_ns),
    }


def _git(*args):
    return subprocess.check_output(["git", "-C", str(REPO), *args], text=True).strip()


def build(eda_dir, contest_dir, output, limit=None):
    if limit is not None and not 1 <= limit < COUNT:
        raise ValueError("pilot limit must be smaller than the official case count")
    output, contest_dir = output.resolve(), contest_dir.resolve()
    if output.is_relative_to(REPO) or output.is_relative_to(contest_dir):
        raise ValueError("private output must be outside the checkout and dataset")
    if output.exists():
        raise FileExistsError(output)
    start = perf_counter_ns()
    rows, provenance = _register(eda_dir, contest_dir)
    code_commit = _git("rev-parse", "HEAD")
    dirty = bool(_git("status", "--porcelain", "--untracked-files=normal"))
    if Path(v06_bounds.__file__).resolve() != REPO / "src/adagraph_nest/r07/v06_bounds.py":
        raise ValueError("PYTHONPATH must select the matching checkout for the bounds module")
    records = [_audit_case(row, contest_dir) for row in rows[:limit]]
    ledger = b"".join(_encode(record) for record in records)
    elapsed = [record["elapsed_ns"] for record in records]
    elapsed_by_method = {}
    method_coverage = Counter()
    improving_by_method = Counter()
    for record in records:
        for key, elapsed_ns in record["elapsed_by_method_ns"].items():
            elapsed_by_method.setdefault(key, []).append(elapsed_ns)
        method_coverage.update(record["bounds_by_method"].keys())
        improving_by_method.update(method for method, upper in record["bounds_by_method"].items()
                                   if upper < record["baseline_upper"])
    summary = {
        "format": FORMAT,
        "complete": len(records) == COUNT,
        "expected_cases": COUNT,
        "audited_cases": len(records),
        "selection": "all" if limit is None else "first_v05_development_ranks",
        "code_commit": code_commit,
        "checkout_dirty": dirty,
        "bounds_module_sha256": sha256(Path(v06_bounds.__file__).read_bytes()).hexdigest(),
        "census_script_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "python_version": platform.python_version(),
        "model_id": MODEL_ID,
        "certificate_version": CERTIFICATE_VERSION,
        **provenance,
        "ledger_file": "bounds-cases-private.jsonl",
        "ledger_sha256": sha256(ledger).hexdigest(),
        "method_coverage": dict(method_coverage),
        "improving_by_method": dict(improving_by_method),
        "strictly_tighter_cases": sum(row["upper"] < row["baseline_upper"] for row in records),
        "baseline_sum": sum(row["baseline_upper"] for row in records),
        "v06_sum": sum(row["upper"] for row in records),
        "timing_ns": {"total_before_write": perf_counter_ns() - start,
                      "case_bound_median": median(elapsed), "case_bound_max": max(elapsed),
                      "median_by_method": {key: median(values) for key, values in elapsed_by_method.items()}},
    }
    output.mkdir(parents=True, exist_ok=False)
    (output / summary["ledger_file"]).write_bytes(ledger)
    temp = output / "bounds-summary-private.json.tmp"
    temp.write_bytes(_encode(summary))
    temp.replace(output / "bounds-summary-private.json")
    return summary


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--eda-dir", type=Path, required=True)
    cli.add_argument("--contest-dir", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--limit", type=int)
    args = cli.parse_args()
    summary = build(args.eda_dir, args.contest_dir, args.output, args.limit)
    print(f"Audited {summary['audited_cases']}/{COUNT}; private results saved to {args.output}")


if __name__ == "__main__":
    main()
