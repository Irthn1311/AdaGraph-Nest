"""Condition insertion policy on two different verified incumbents at the same quota."""

import argparse
from collections import defaultdict
from itertools import combinations
import json
from pathlib import Path
from time import monotonic

from adagraph_nest.r07.v06_host import topology
from adagraph_nest.r07.v06_parallel import _exclusive
from adagraph_nest.r07.v062_warm import WarmPackingSolver
from study import archive, record


def pair(root):
    groups = defaultdict(list)
    for folder in (root / "horizon120", root / "horizon120-ladder"):
        summary = json.loads((folder / "summary.json").read_bytes())
        if summary["status"] != "complete":
            raise ValueError("expected closed A1 study phases")
        for line in (folder / "runs.jsonl").read_bytes().splitlines():
            row = json.loads(line)
            if (row["split"] == "development" and row["status"] == "valid"
                    and 0 < row["verified_n"] < row["case_metadata"]["judge_model_combined_upper_bound"]):
                groups[row["input_sha256"], row["verified_n"]].append(row)
    choices = [
        (left, right) for group in groups.values() for left, right in combinations(group, 2)
        if left["output_sha256"] != right["output_sha256"]
    ]
    if not choices:
        raise ValueError("expected distinct verified incumbents with the same problem and quota")
    return min(choices, key=lambda rows: (rows[0]["verified_n"] * rows[0]["case_metadata"]["kit_pieces"],
                                          Path(rows[0]["source_input_path"]).name, rows[0]["run"], rows[1]["run"]))


def run(args):
    cases = pair(args.archive)
    affinity = args.affinity
    if not any(core.group == 0 and core.efficiency_class == 0 and core.mask == affinity for core in topology()):
        raise ValueError("insertion study requires one E-core mask")
    matrix = {}
    on = ("full", "random-insert", "geometry-insert")
    args.output.mkdir(parents=True)
    with (args.output / "runs-private.jsonl").open("xb") as detail:
        for i, row in enumerate(cases):
            raw, wire, n = archive(row)
            official = Path(row["source_input_path"]).name
            dest = args.output / f"source-{i + 1}"
            dest.mkdir()
            (dest / official).write_bytes(raw)
            solver = WarmPackingSolver(dest / official, backend_path=args.backend, work_dir=dest,
                                       job_affinity_mask=affinity)
            solver.prepare_source(wire, deadline=monotonic() + 30)
            results = {}
            for mode in (on if i == 0 else reversed(on)):
                action = solver.run_action(target_k=n + 1, seed=206223, deadline=monotonic() + 22,
                                           variant=mode, source=wire, native_seconds=1.5)
                stats = record(detail, action, official, f"source-{i + 1}")
                results[mode] = {"outcome": action.outcome, "n": action.n,
                                 "preinserted": stats.get("preinserted_poses", 0),
                                 "requested": stats.get("requested_seed_poses", 0),
                                 "initial_retained": stats.get("submitted_poses_retained"),
                                 "final_source_retained": stats.get("original_poses_retained_final"),
                                 "wall_seconds": stats["ended_at"] - stats["started_at"]}
            matrix[f"source-{i + 1}"] = {"input": official, "source_n": n, "target_k": n + 1,
                                         "archived_arm": row["arm_id"], "arms": results}
    (args.output / "summary.json").write_text(json.dumps(matrix, indent=2) + "\n", encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--backend", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--host-lock", required=True, type=Path)
    parser.add_argument("--affinity", type=lambda value: int(value, 0), default=0x80000)
    args = parser.parse_args()
    with _exclusive(args.host_lock.resolve(strict=True)):
        run(args)


if __name__ == "__main__":
    main()
