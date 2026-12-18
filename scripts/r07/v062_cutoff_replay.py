"""Replay an exact sample of parent-admission candidates lost to verifier cutoff."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from adagraph_nest.r07.v06_parallel import _exclusive
from v061_bottleneck import contained, read, replay, request, run_evidence, sample_timeouts, write
from v062_evidence import read_phase
from v062_kernel_build import checked_affinity


def candidates(root):
    phase = read_phase(root)
    all_actions = defaultdict(list)
    for row in phase.rows:
        if row["arm_id"] != "dual-parent":
            continue
        source, events = run_evidence(phase.root, row)
        by_action = {(event["event"], event["action_id"]): event
                     for event in events if type(event.get("action_id")) is int}
        for job_path in sorted((source.parent / "work").rglob("verify-invocation.json")):
            job = read(job_path)
            if job["status"] != "timed_out":
                continue
            if not job["cleanup_confirmed"] or not job["deadline_met"] or job["errors"]:
                raise ValueError("cutoff sample contains an unmatched cleanup error")
            action = int(job_path.parent.name.removeprefix("action-"))
            dispatched = by_action["dispatch", action]
            proposal = by_action["proposal", action]
            finished = by_action["action_outcome", action]
            if proposal["disposition"] != "queued" or finished["outcome"] != "verify_timeout":
                raise ValueError("coordinator timeout has no matching queued proposal and cutoff outcome")
            candidate_path = contained(source.parent, job_path.parent / "candidate.json")
            record = request(row, candidate_path, source, action, dispatched["target_k"], "parent_verifier_timeout")
            if record["candidate_sha256"] != proposal["byte_sha256"]:
                raise ValueError("archived candidate differs from queued bytes")
            record.update(historical_token=None, input_name=Path(row["source_input_path"]).name,
                          original_cutoff_budget_seconds=job["execution_cutoff"] - job["started_at"])
            key = record["problem_digest"], record["candidate_sha256"]
            all_actions[key].append(record)
    return all_actions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--host-lock", type=Path, required=True)
    parser.add_argument("--affinity", type=lambda value: int(value, 0), default=0x80000)
    parser.add_argument("--index-only", action="store_true")
    args = parser.parse_args()
    indexed = candidates(args.phase)
    chosen = sample_timeouts([group[0] for group in indexed.values()])
    summary = {"cutoff_actions": sum(map(len, indexed.values())), "distinct_layouts": len(indexed),
               "planned_replays": len(chosen), "historical_score_unchanged": True}
    args.output.mkdir(parents=True)
    write(args.output / "index-private.json", {"summary": summary, "selected": chosen})
    if args.index_only:
        return
    checked_affinity(args.affinity)
    with _exclusive(args.host_lock.resolve(strict=True)):
        observed = replay(chosen, args.output / "verifier-replay", args.affinity)
    summary.update(replayed=len(observed), verdicts=Counter(row["diagnostic_category"] for row in observed),
                   matched_cutoff_actions=sum(
                       len(indexed[row["problem_digest"], row["candidate_sha256"]])
                       for row in observed if row["diagnostic_category"] == "exact_valid"))
    write(args.output / "summary.json", summary)


if __name__ == "__main__":
    main()
