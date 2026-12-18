"""Read immutable A1 development traces and classify repeated next-quota misses."""

import argparse
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from adagraph_nest.r07.problem import parse


PHASES = ("horizon120", "horizon300", "horizon120-ladder", "horizon300-ladder")


def digest(raw):
    return sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def archived_run(phase, row):
    if row.get("split") != "development":
        raise ValueError("trace outside development")
    if row["trace_gain_chain"] != "consistent" or row["trace_truncated"] or row["trace_skipped_lines"]:
        raise ValueError("incomplete trace")
    run = phase / "runs" / f"{row['run']:06d}"
    inp = (run / "input.json").read_bytes()
    out = (run / "stdout.bin").read_bytes()
    timeline = (run / "timeline.jsonl").read_bytes()
    if (digest(inp) != row["input_sha256"] or digest(out) != row["output_sha256"]
            or digest(timeline) != row["timeline_sha256"]
            or parse(inp).problem_digest != row["problem_digest"]):
        raise ValueError("archive hash mismatch")
    if row["status"] != "valid" or row["verdict"] != "VALID":
        raise ValueError("unexpected non-valid archive row")
    token = read(run / "verify-0001" / "token.json")
    if (token["verdict"], token["n"], token["byte_sha256"], token["problem_digest"]) != (
        "VALID", row["verified_n"], digest(out), row["problem_digest"],
    ):
        raise ValueError("independent token mismatch")
    for name, expected in row["external_recheck_evidence"].items():
        if digest((run / "verify-0001" / name).read_bytes()) != expected:
            raise ValueError("external recheck evidence mismatch")
    return run, [json.loads(line) for line in timeline.splitlines()]


def backend_label(path, receipt, invocation):
    label = receipt["outcome"]
    if label == "backend_failure" and invocation.get("returncode") == 1:
        stderr = (path.parent / "native.stderr").read_text(encoding="utf-8", errors="replace")
        if "compute_boolean_operation_component" in stderr and "face area is not positive" in stderr:
            label += ":nonpositive_boolean_face"
    return label


def receipt_label(run, outcome, row, target, committed_hashes):
    receipt_ref = Path(outcome["receipt_path"])
    # Receipt paths in the ledger were captured at original execution.
    parts = receipt_ref.parts
    offset = max(i for i, part in enumerate(parts) if part == "work")
    path = run.joinpath(*parts[offset:])
    receipt = read(path)
    if (receipt["problem_digest"], receipt["target_k"], receipt["outcome"]) != (
        row["problem_digest"], target, outcome["outcome"],
    ):
        raise ValueError("action receipt disagrees with trace")
    label = backend_label(path, receipt, receipt.get("native_invocation", {}))
    final_hash = receipt.get("final_certificate_sha256")
    if final_hash:
        raw = (path.parent / "backend-result.json").read_bytes()
        if digest(raw) != final_hash:
            raise ValueError("certificate hash mismatch")
        if raw.strip() == b"null":
            label += ":json_null"
    if outcome["outcome"] in ("verifier_timeout", "verifier_failure"):
        for token_path in path.parent.glob("verify*/token.json"):
            if not token_path.stat().st_size:
                continue
            token = read(token_path)
            candidate = token_path.with_name("candidate.json")
            if (token["verdict"], token["n"], token["problem_digest"]) == (
                "VALID", target, row["problem_digest"],
            ) and digest(candidate.read_bytes()) == token["byte_sha256"]:
                if token["byte_sha256"] not in committed_hashes:
                    label += ":matching_valid_token_uncommitted"
                    break
    return label, receipt.get("backend_seed"), receipt.get("native_input_sha256")


def ladder_receipts(run, dispatch, row):
    ordered = sorted((event["at"], action, event["target_k"]) for action, event in dispatch.items())
    starts = [at for at, _, _ in ordered]
    receipts = {}
    for path in (run / "work").glob("packing-fixed-*/receipt.json"):
        receipt = read(path)
        native = receipt.get("native", {})
        invocation = native.get("invocation")
        if invocation is None:
            continue
        i = bisect_right(starts, invocation["started_at"]) - 1
        if i < 0:
            raise ValueError("ladder native invocation before any dispatch")
        _, action, target = ordered[i]
        if (action in receipts or native["supply_kits"] != target
                or receipt["problem_digest"] != row["problem_digest"]
                or (i + 1 < len(starts) and invocation["finished_at"] > starts[i + 1])):
            raise ValueError("ladder receipt cannot be uniquely bound to launch")
        receipts[action] = (backend_label(path, receipt, invocation), receipt.get("backend_seed"),
                            receipt.get("native_input_sha256"))
    return receipts


def phase_audit(phase):
    records = []
    raw_ledger = (phase / "runs.jsonl").read_bytes()
    for line in raw_ledger.splitlines():
        row = json.loads(line)
        run, events = archived_run(phase, row)
        dispatch = {}
        outcomes = {}
        commits = {}
        for event in events:
            info = event["reported"]
            kind = info["event"]
            if kind == "dispatch":
                dispatch[info["action_id"]] = info
            elif kind == "action_outcome":
                outcomes[info["action_id"]] = info
            elif kind == "verification" and info["outcome"] == "committed":
                commits[info["action_id"]] = info
        n = 0
        final_next = Counter()
        pending = []
        committed_hashes = {event["header"]["byte_sha256"] for event in commits.values()}
        for action, start in dispatch.items():
            if action in commits:
                event = commits[action]
                if event["b_before"] != n or event["b_after"] <= n:
                    raise ValueError("commit chain mismatch")
                n = event["b_after"]
                pending.clear()
            elif start["target_k"] == n + 1:
                pending.append((action, start["target_k"]))
        if n != row["verified_n"]:
            raise ValueError("trace does not end at independent n")
        legacy_receipts = ladder_receipts(run, dispatch, row) if phase.name.endswith("-ladder") else {}
        fail_seeds = set()
        fail_inputs = set()
        for action, target in pending:
            outcome = outcomes.get(action)
            if outcome is None:
                status, seed, shape = legacy_receipts.get(action, ("missing_action_outcome", None, None))
            else:
                status, seed, shape = receipt_label(run, outcome, row, target, committed_hashes)
            final_next[status] += 1
            if status == "backend_failure:nonpositive_boolean_face":
                fail_seeds.add(seed)
                fail_inputs.add(shape)
        records.append({
            "run": row["run"], "case_id": row["case_id"], "arm": row["arm_id"], "seed": row["seed"],
            "n": n, "input_sha256": row["input_sha256"], "snapshot_sha256": row["output_sha256"],
            "last_commit_outer_seconds": row["time_to_last_gain_outer_seconds_reported"],
            "wall_seconds": row["wall_seconds"], "kit_pieces": row["case_metadata"]["kit_pieces"],
            "upper": row["case_metadata"]["judge_model_combined_upper_bound"],
            "nonpositive_face_distinct_seeds": len(fail_seeds - {None}),
            "nonpositive_face_distinct_native_inputs": len(fail_inputs - {None}),
            "final_next_misses": sum(final_next.values()), "labels": dict(final_next),
        })
    labels = Counter()
    for record in records:
        labels.update(record["labels"])
    observed = [row for row in records if row["last_commit_outer_seconds"] is not None]
    return {
        "ledger_sha256": digest(raw_ledger), "runs": len(records),
        "repeat_next_runs": sum(row["final_next_misses"] >= 2 for row in records),
        "unique_case_seed_repeat_next": len({(r["case_id"], r["seed"]) for r in records
                                             if r["final_next_misses"] >= 2}),
        "final_next_labels": dict(labels),
        "median_seconds_after_last_commit": median(
            row["wall_seconds"] - row["last_commit_outer_seconds"] for row in observed
        ) if observed else None,
        "records": records,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    audit = {phase: phase_audit(args.archive / phase) for phase in PHASES}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(audit, stream, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
