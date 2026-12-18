"""Export readable official development input names and results from existing ledgers.

No data files are copied, no historical files are changed, and no hash values are
required or exported. Run on the machine that has the original campaign files.
"""
import argparse
import csv
import json
from pathlib import Path, PureWindowsPath
import re

from adagraph_nest.r07.benchmark import TEAM_RESULT_FIELDS, readable_result

OFFICIAL = re.compile(r"set_[0-9]{6}\.json")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def official_name(record):
    if record.get("split") != "development":
        return None
    name = PureWindowsPath(record["input"]).name
    return name if OFFICIAL.fullmatch(name) else None


def export(stage, output):
    stage = stage.resolve(strict=True)
    output = output.resolve()
    if output.exists():
        raise ValueError("choose a new output directory")
    catalog, supplemental, results, phases = {}, {}, [], []
    registry = stage / "private" / "CASE_MANIFEST.json"
    if registry.is_file():
        for case in read(registry)["cases"]:
            name = official_name(case)
            if name:
                metadata = case.get("metadata", {})
                catalog[name] = {"id": Path(name).stem, "input": name,
                                 **{key: metadata.get(key) for key in ("stratum", "role", "long_horizon")}}
    for ledger in sorted(stage.rglob("runs.jsonl")):
        root = ledger.parent
        manifest, summary = root / "manifest.json", root / "summary.json"
        if not manifest.is_file() or not summary.is_file():
            continue
        plan, state = read(manifest), read(summary)
        if state.get("status") != "complete":
            continue
        members = {case["id"]: case for case in plan["cases"]}
        if len(members) != len(plan["cases"]):
            raise ValueError(f"duplicate case IDs in {root.name}")
        phase = root.relative_to(stage).as_posix()
        observed = set()
        for line in ledger.read_text(encoding="utf-8-sig").splitlines():
            row = json.loads(line)
            case = members[row["case_id"]]
            if row["split"] != case["split"]:
                raise ValueError(f"split disagrees with manifest in {phase}")
            key = row["case_id"], row["arm_id"], row["seed"]
            if key in observed:
                raise ValueError(f"duplicate run in {phase}: {key}")
            observed.add(key)
            name = official_name(case)
            if not name:
                continue
            metadata = case.get("metadata", {})
            if name not in catalog:
                destination = supplemental if registry.is_file() else catalog
                destination.setdefault(name, {"id": Path(name).stem, "input": name,
                                              **{k: metadata.get(k) for k in ("stratum", "role", "long_horizon")}})
            results.append({"phase": phase, **readable_result(row, name, plan["wall_seconds"])})
        expected = {(case_id, arm["id"], seed) for case_id in members
                    for arm in plan["arms"] for seed in plan["seeds"]}
        if observed != expected:
            raise ValueError(f"closed phase {phase} does not match its manifest")
        phases.append(phase)
    if not catalog:
        raise ValueError("no official development input names found; use the original campaign directory")
    output.mkdir(parents=True)
    register = {"split": "development", "cases": [catalog[k] for k in sorted(catalog)]}
    if supplemental:
        register["supplemental_cases"] = [supplemental[k] for k in sorted(supplemental)]
    (output / "CASE_REGISTRY_READABLE.json").write_text(
        json.dumps(register, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    with (output / "BENCHMARK_RESULTS.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=("phase", *TEAM_RESULT_FIELDS), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    print(f"Exported {len(catalog)} registered and {len(supplemental)} supplemental official inputs, "
          f"with {len(results)} rows from {len(phases)} closed phases.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        export(args.stage, args.output)
    except (KeyError, ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
