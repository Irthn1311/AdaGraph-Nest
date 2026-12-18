"""Profile nested Packing actions from a complete paired Dual benchmark."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from adagraph_nest.r07.v06_parallel import _write
from adagraph_nest.r07.v06_registry_profile import distribution


def read(path):
    return json.loads(path.read_bytes())


def elapsed(invocation):
    return invocation["finished_at"] - invocation["started_at"]


def summarize(root):
    summary = read(root / "summary.json")
    raw = (root / "runs.jsonl").read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    if summary["status"] != "complete" or len(rows) != summary["planned_runs"]:
        raise ValueError("expected the complete paired phase")
    timings = defaultdict(list)
    outcomes, verifier_failures, arms = Counter(), Counter(), Counter()
    for row in rows:
        if "--packing-backend" not in row.get("argv", ()) or not row.get("input_path") or not row.get("timeline_path"):
            continue
        timeline = Path(row["timeline_path"]).read_bytes()
        if sha256(timeline).hexdigest() != row["timeline_sha256"]:
            raise ValueError("changed timeline receipt")
        events = [json.loads(line)["reported"] for line in timeline.splitlines()]
        dispatch = {event["action_id"]: event["selected_at"] for event in events if event["event"] == "dispatch"
                    and event["engine"] == "Packing"}
        work = Path(row["input_path"]).parent / "work"
        for result in work.rglob("packing-result.json"):
            data = read(result)
            target = (result.parent / data["receipt"]).resolve(strict=True)
            if not target.is_relative_to(result.parent.resolve()):
                raise ValueError("Packing receipt leaves its action directory")
            native = read(target)
            outcomes[data["outcome"]] += 1
            arms[row["arm_id"]] += 1
            if "native_invocation" in native:
                call = native["native_invocation"]
                timings["native_argv_stage_to_start"].append(call["started_at"] - native["started_at"])
                timings["native_invocation"].append(elapsed(call))
                action = int(result.parent.name.removeprefix("action-"))
                if action in dispatch:
                    timings["dispatch_to_native_start"].append(call["started_at"] - dispatch[action])
            local = []
            for check in target.parent.glob("verify-*/invocation.json"):
                invocation = read(check)
                duration = elapsed(invocation)
                timings["worker_local_recheck"].append(duration)
                local.append(duration)
                if data["outcome"] == "verifier_failure":
                    key = "/".join(str(invocation[k]) for k in ("status", "cleanup_confirmed", "deadline_met"))
                    verifier_failures[key] += 1
            parent = result.parent / "verify-invocation.json"
            if parent.is_file():
                duration = elapsed(read(parent))
                timings["parent_recheck"].append(duration)
                if local:
                    timings["paired_worker_and_parent_recheck"].append(sum(local) + duration)
    if not arms:
        raise ValueError("phase has no Packing action receipts")
    return {"scope": "Packing worker action receipts on the paired development phase. Stage durations can overlap.",
            "ledger_sha256": sha256(raw).hexdigest(), "actions_by_arm": arms, "worker_outcomes": outcomes,
            "worker_verifier_failed_status_cleanup_deadline": verifier_failures,
            "seconds": {name: distribution(values) for name, values in timings.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    _write(args.output, summarize(args.phase))


if __name__ == "__main__":
    main()
