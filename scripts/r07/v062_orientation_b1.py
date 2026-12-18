"""Prepare a private B1 orientation manifest from the archived A1 120-second cohort."""

import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import subprocess

from adagraph_nest.r07.benchmark import _read_manifest


REFERENCE = "cardinal-direct"
CONTROL = "b1-cardinal-direct"
FACTORS = {
    "adaptive": ("--angle-policy", "adaptive"),
    "linear": ("--target-policy", "linear"),
    "near-bound": ("--target-policy", "near-bound"),
    "jump-backfill": ("--target-policy", "jump-backfill"),
}


def _read(path: Path):
    return json.loads(path.read_bytes())


def _archive_reference(root: Path, donor: dict) -> dict:
    cases = donor["cases"]
    if len(cases) != 12 or any(case["split"] != "development" for case in cases):
        raise ValueError("B1 requires the 12 archived development cases")
    if len({case["sha256"] for case in cases}) != 12 or donor["wall_seconds"] != 120:
        raise ValueError("B1 requires distinct inputs and the archived 120-second budget")
    summary = _read(root / "summary.json")
    expected = {(case["id"], seed, arm["id"])
                for case, seed, arm in product(cases, donor["seeds"], donor["arms"])}
    if summary["status"] != "complete" or summary["completed_runs"] != len(expected):
        raise ValueError("A1 donor archive is incomplete")
    ledger = (root / "runs.jsonl").read_bytes()
    rows = [json.loads(line) for line in ledger.splitlines()]
    if any(row["split"] != "development" for row in rows):
        raise ValueError("A1 donor ledger contains a non-development row")
    if len(rows) != len(expected) or {(r["case_id"], r["seed"], r["arm_id"]) for r in rows} != expected:
        raise ValueError("A1 donor ledger does not cover the matched case/seed/arm grid")

    expected_hash = {case["id"]: case["sha256"] for case in cases}
    reference_rows = [row for row in rows if row["arm_id"] == REFERENCE]
    for row in reference_rows:
        mask = row["requested_job_affinity_mask"]
        valid = (
            row["input_sha256"] == row["input_sha256_after"] == expected_hash[row["case_id"]]
            and row["status"] == "valid" and row["verdict"] == "VALID" and row["verified_n"] == row["n"]
            and row["cleanup_confirmed"] and row["deadline_met"] and row["external_recheck_cleanup_confirmed"]
            and row["trace_gain_chain"] == "consistent" and row["efficiency_class"] > 0
            and type(mask) is int and mask > 0 and mask.bit_count() == 1 and row["runner_job_affinity_mask"] == mask
        )
        if not valid:
            raise ValueError("A1 cardinal-direct row failed its strict archive checks")
    return {"ledger_sha256": sha256(ledger).hexdigest(), "reference_rows": len(reference_rows),
            "reference_verified_kits": sum(row["verified_n"] for row in reference_rows)}


def _replace_flag(argv: list[str], flag: str, expected: str, value: str | None) -> list[str]:
    if argv.count(flag) != 1:
        raise ValueError(f"expected one {flag} in the reference recipe")
    index = argv.index(flag) + 1
    if argv[index:index + 1] != [expected]:
        raise ValueError(f"unexpected {flag} setting in the reference recipe")
    if value is None:
        return [*argv[:index - 1], *argv[index + 1:]]
    return [*argv[:index], value, *argv[index + 1:]]


def orientation_arms(reference: dict, factors: tuple[str, ...]) -> list[dict]:
    """Return the fresh A1 reference, V0.6.2 control, and one-factor challengers."""
    if reference["id"] != REFERENCE or reference["mode"] != "anytime":
        raise ValueError("expected the archived cardinal-direct anytime arm")
    if not factors or len(set(factors)) != len(factors) or any(factor not in FACTORS for factor in factors):
        raise ValueError("expected distinct supported B1 factors")
    argv = reference["argv"]
    control = _replace_flag(argv, "-m", "adagraph_nest.r07.v061_factorial", "adagraph_nest.r07.v062_packing")
    control = _replace_flag(control, "--engine", "packing-v061-factorial", "packing-v062")
    control = _replace_flag(control, "--rotation", "cardinal", None)
    control = _replace_flag(control, "--native-engine", "direct", None)
    control += ["--reserve", "static", "--target-policy", "bound", "--angle-policy", "cardinal"]
    arms = [reference, dict(reference, id=CONTROL, argv=control)]
    for factor in factors:
        flag, value = FACTORS[factor]
        baseline = "cardinal" if flag == "--angle-policy" else "bound"
        arms.append(dict(reference, id=f"b1-{factor}", argv=_replace_flag(control, flag, baseline, value)))
    return arms


def prepare_manifest(root: Path, code_commit: str, factors: tuple[str, ...]) -> bytes:
    manifest_bytes = (root / "manifest.json").read_bytes()
    donor = json.loads(manifest_bytes)
    archive = _archive_reference(root, donor)
    reference, = (arm for arm in donor["arms"] if arm["id"] == REFERENCE)
    if any(not Path(path).is_absolute() for path in (reference["argv"][0], *reference.get("artifacts", {}))):
        raise ValueError("the archived executable and its artifacts must have absolute paths")
    cases = []
    for case in donor["cases"]:
        path = (root / case["input"]).resolve()
        if not re.fullmatch(r"set_[0-9]{6}\.json", path.name):
            raise ValueError("archived development input lacks an official filename")
        cases.append({key: value for key, value in case.items() if key not in {"id", "sha256", "input"}}
                     | {"id": path.stem, "input": str(path)})
    manifest = dict(donor, dataset="V0.6.2 B1 orientation development", code_commit=code_commit,
                    cases=cases, arms=orientation_arms(reference, factors), dataset_metadata={
                        "phase": "B1", "role": "development only", "native_engine": "direct",
                        "for_each_factor_compare_with": CONTROL,
                        "fresh_control_parity_reference": REFERENCE,
                        "a1_manifest_sha256": sha256(manifest_bytes).hexdigest(), **archive,
                    })
    raw = (json.dumps(manifest, indent=2, allow_nan=False) + "\n").encode("utf-8")
    _read_manifest(raw, root)
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True, help="completed A1 private horizon120 directory")
    parser.add_argument("--code-commit", help="optional alternative runner checkout commit")
    parser.add_argument("--factor", action="append", choices=tuple(FACTORS), help="repeat for additional contrasts")
    parser.add_argument("--output", type=Path, required=True, help="new private manifest path")
    args = parser.parse_args()
    checkout = Path(__file__).resolve().parents[2]
    commit = args.code_commit or subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"],
                                                        text=True).strip()
    raw = prepare_manifest(args.archive.resolve(), commit, tuple(args.factor or ("adaptive",)))
    with args.output.open("xb") as stream:
        stream.write(raw)
    print(f"{sha256(raw).hexdigest()}  {args.output}")


if __name__ == "__main__":
    main()
