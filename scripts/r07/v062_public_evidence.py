"""Prepare the A2 team ledger and selected diagnostic summaries for publication."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re

from adagraph_nest.r07.benchmark import TEAM_RESULT_FIELDS, readable_result

from v061_measure import read, sha
from v062_evidence import read_phase


PHASES = ("b1-paired-admission", "b1-team-reserve", "b1-team-orientation", "b2-team",
          "focused-warm", "focused-controlled", "focused-witness")


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=True, indent=2) + "\n", encoding="utf-8", newline="\n")


def named_conditioned(private):
    workspace = private.parents[3]
    design = read(workspace / "experiments/V062/a2-warm-conditioned/design-private.json")
    phase = workspace / "experiments/V061/A0-A1/private/factorial12/runs.jsonl"
    donors = {row["run"]: row for row in map(json.loads, phase.read_bytes().splitlines())}
    names = {}
    for case in design["inputs"]:
        if case["archive_run"] is None:
            names[case["case"]] = case["case"]
            continue
        source = donors[case["archive_run"]]
        name = Path(source["source_input_path"]).name
        if source["input_sha256"] != case["input_sha256"] or not re.fullmatch(r"set_[0-9]{6}\.json", name):
            raise ValueError("conditioned source does not match its official input")
        names[case["case"]] = name
    result = json.loads((private / "warm-conditioned-reconciled.json").read_text(encoding="utf-8-sig"))
    for field in ("persistence", "preprocessing", "source_preparation_seconds"):
        result[field] = {names[key]: data for key, data in result[field].items()}
    return result


def prepare(private, output):
    summary_path = private / "evidence-final/grouped-aggregate.json"
    if not summary_path.is_file():
        raise ValueError("the independent evidence audit must finish first")
    result_files = {}
    phase_pins = {}
    expected = {}
    for name in PHASES:
        directory = private / name
        if name == "focused-witness":
            # Synthetic input stays out of the official development CSV.
            collected = read(directory / "summary.json")
            if collected["status"] != "complete":
                raise ValueError("synthetic orientation witness is incomplete")
            result_files["orientation-witness.json"] = read(private / f"{name}-aggregate.json")
            continue
        phase = read_phase(directory)
        cases = {key: Path(row["input"]).name for key, row in phase.cases.items()}
        if any(not re.fullmatch(r"set_[0-9]{6}\.json", value) for value in cases.values()):
            raise ValueError("an A2 case did not retain its official input filename")
        expected[name] = {}
        for row in phase.rows:
            input_name = cases[row["case_id"]]
            score = readable_result(row, input_name, phase.manifest["wall_seconds"])
            expected[name][input_name, row["arm_id"], row["seed"]] = {
                key: str(value) if value is not None else "" for key, value in score.items()
            }
        phase_pins[name] = {"rows": len(phase.rows), "arm_count": len(phase.arms),
                            "runtime": phase.provenance["runtime_profile"]["profile"],
                            "core_class": phase.provenance["runtime_profile"]["core_class"],
                            "solver_checkout": phase.provenance["code_commit"], "hashes": phase.hashes}

    export = private / "team-readable-final/BENCHMARK_RESULTS.csv"
    with export.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    observed = {}
    for row in rows:
        phase = Path(row["phase"]).name
        if phase not in expected:
            raise ValueError("unexpected phase in team result export")
        key = (row["input"], row["arm"], int(row["seed"]))
        if key in observed.setdefault(phase, {}):
            raise ValueError("duplicate team result row")
        observed[phase][key] = {name: row[name] for name in TEAM_RESULT_FIELDS}
        row["phase"] = phase
    if observed != expected:
        raise ValueError("team result export does not match the audited terminal receipts")

    result_files["grouped-results.json"] = read(summary_path)
    result_files["b2-selection.json"] = read(private / "b2-selection.json")
    result_files["instance-encoding.json"] = read(private / "instance-encoding.json")
    result_files["parent-cutoff-diagnostic.json"] = read(private / "cutoff-posthoc/summary.json")
    for base, name in (("focused-warm-insertion", "warm-insertion-first.json"),
                       ("focused-warm-insertion-partial", "warm-insertion-revised.json")):
        result_files[name] = read(private / base / "summary.json")
    result_files["warm-conditioned.json"] = named_conditioned(private)
    trim = read(private / "focused-repair-strict-seed/results.json")
    if len(trim) != 12:
        raise ValueError("strict-seed repair did not finish all replay actions")
    result_files["repair-strict-seed.json"] = [
        {**{key: row[key] for key in ("input", "arm", "seed", "target_k", "outer_seconds", "verified_proposal_n",
                                     "elapsed_seconds", "correctness_probe_verdict")},
         "diagnostic": row["search"]["repair"] if row["search"] else None}
        for row in trim
    ]
    result_files["evidence-index.json"] = {
        "version": 1, "scored_official_rows": len(rows), "phase_sources": phase_pins,
        "terminal_statuses": Counter(row["status"] for row in rows),
        "independent_grouped_sha256": sha(summary_path),
        "private_bks_sha256": sha(private / "evidence-final/bks-overlay-private.json"),
        "notes": "Synthetic orientation fixture and conditioned diagnostics belong to separate evidence scopes.",
    }
    for obj in result_files.values():
        content = json.dumps(obj, ensure_ascii=True)
        if re.search(r"[A-Z]:[/\\]+(?:DuAn|Users)[/\\]+|agn-[0-9a-f]{12,}", content, re.I):
            raise ValueError("private path or legacy input alias detected in the publication data")
    output.mkdir(parents=True)
    for name, data in result_files.items():
        write_json(output / name, data)
    with (output / "results.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("phase", *TEAM_RESULT_FIELDS), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Reconciled {len(rows)} official result rows and {len(result_files)} supporting files.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.private.resolve(strict=True), args.output)


if __name__ == "__main__":
    main()
