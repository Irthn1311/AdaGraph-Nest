"""Extract predispatch state and action outcomes from closed A3–A4 ledgers."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path

from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.problem import MAX_OUTPUT_BYTES
from adagraph_nest.r07.v06_registry import _run_directory
from adagraph_nest.r07.v06_registry_profile import distribution, records
from v062_evidence import read_phase

OLD_STAGE = Path("experiments/V063/A3-A4/private")
NEW_STAGE = Path("experiments/V064/A5/private")
PRIORITY = frozenset(f"set_{number:06d}" for number in (326, 130, 495, 700, 232, 755, 98, 229))
PHASES = ("c3-integrated", "c2-components", "c4-team", "c4-team-admission", "c5-headroom")
GEOMETRY = ("stratum", "kit_pieces", "piece_types", "disk_pieces", "vertices_with_multiplicity",
            "polygon_concavity", "judge_model_combined_upper_bound")


def _document(path, root, limit=128 << 10):
    try:
        path = path.resolve(strict=True)
        if path.is_relative_to(root):
            return json.loads(read_bounded_file(path, limit))
    except (OSError, ValueError, RecursionError):
        pass
    return None


def _seconds(start, end):
    if type(start) in (int, float) and type(end) in (int, float) and math.isfinite(end - start) and end >= start:
        return end - start
    return None


def _verifier_attempt(folder, root, problem_digest):
    invocation = _document(folder / "invocation.json", root)
    if not isinstance(invocation, dict):
        return None
    token = _document(folder / "token.json", root, 4096)
    verified_bytes = False
    if isinstance(token, dict) and token.get("verdict") == "VALID" and token.get("problem_digest") == problem_digest:
        try:
            candidate = (folder / "candidate.json").resolve(strict=True)
            if candidate.is_relative_to(root):
                verified_bytes = sha256(read_bounded_file(candidate, MAX_OUTPUT_BYTES)).hexdigest() == token["byte_sha256"]
        except (OSError, KeyError, ValueError):
            pass
    return {
        "status": invocation["status"],
        "cleanup_confirmed": invocation["cleanup_confirmed"],
        "verdict": token.get("verdict") if isinstance(token, dict) else None,
        "positive_exact_token": verified_bytes and type(token.get("n")) is int and token["n"] > 0,
        "wall_seconds": _seconds(invocation.get("started_at"), invocation.get("finished_at")),
        "budget_seconds": _seconds(invocation.get("started_at"), invocation.get("deadline")),
    }


def _action_receipts(root, outcome, digest):
    name = (outcome or {}).get("receipt_path")
    if not isinstance(name, str):
        return {}, [], False, None
    path = Path(name).resolve()
    if not path.is_relative_to(root):
        return {}, [], False, None
    folder = path.parent
    if folder.name == "coordinator-admission" or folder.name.startswith("verify-"):
        folder = folder.parent
    receipt = _document(folder / "receipt.json", root)
    receipt = receipt if isinstance(receipt, dict) else {}
    verifier_folders = [folder / "coordinator-admission", *sorted(folder.glob("verify-*"))]
    checks = [value for p in verifier_folders if (value := _verifier_attempt(p, root, digest)) is not None]
    certificate_null = False
    certificate = folder / "backend-result.json"
    try:
        if certificate.resolve(strict=True).is_relative_to(root) and certificate.stat().st_size <= 8:
            certificate_null = read_bounded_file(certificate, 8).strip() == b"null"
    except (OSError, ValueError):
        pass
    repair = _document(folder / "repair.json", root)
    return receipt, checks, certificate_null, repair.get("reason") if isinstance(repair, dict) else None


def _failure(outcome, cleanup, checks, receipt, certificate_null, repair):
    if cleanup is False:
        return "cleanup_unconfirmed"
    if outcome == "verified":
        return None
    if outcome is None:
        return "interrupted_action"
    if any(c["status"] == "timed_out" for c in checks):
        return "verified_bytes_timeout" if any(c["positive_exact_token"] for c in checks) else "verifier_timeout_unresolved"
    if any(c["verdict"] == "INVALID" for c in checks):
        return "geometry_or_quota_invalid"
    if certificate_null:
        return "native_no_certificate"
    if outcome == "certificate_rejected":
        diagnostics = " ".join(item.get("diagnostic", "") for item in receipt.get("certificate_checks", ()))
        return "certificate_quota" if "quota" in diagnostics.lower() else "certificate_conversion"
    if repair:
        if "quota" in repair or "pool" in repair:
            return "sampled_pool_" + ("quota" if "quota" in repair else "exhausted")
        if "reference" in repair or "source" in repair:
            return "state_import"
    if outcome in ("backend_timeout", "native_timeout"):
        return "native_timeout"
    if outcome in ("no_proposal", "repair_search_miss"):
        return "search_miss"
    return outcome


def inspect_trace(phase, row):
    root = _run_directory(phase.root, row).parent
    if not row["timeline_path"]:
        return []
    path = Path(row["timeline_path"]).resolve(strict=True)
    if path.parent != root:
        raise ValueError("timeline lies outside its closed attempt")
    data = read_bounded_file(path, 64 << 20)
    if sha256(data).hexdigest() != row["timeline_sha256"]:
        raise ValueError("timeline does not match the ledger")
    before = 0
    last_gain = None
    starts, outcomes, credited = {}, {}, {}
    seen = Counter()
    for item in records(data):
        event = item["reported"]
        action_id = event.get("action_id")
        if event["event"] == "dispatch" and action_id is not None:
            operator = event.get("operator") or ("team" if row["arm_id"] == "team-native" else "direct")
            n = event.get("n", before)
            signature = (n, event.get("target_k"), operator)
            at = event.get("at")
            starts[action_id] = (event, operator, n, last_gain, seen[signature])
            seen[signature] += 1
        elif event["event"] == "action_outcome" and action_id is not None:
            outcomes[action_id] = event
        elif event["event"] == "verification" and event.get("outcome") == "committed":
            n = event["b_after"]
            if row["status"] == "valid" and row["trace_gain_chain"] == "consistent":
                credited[action_id] = n - before
            before, last_gain = n, event.get("at")
    results = []
    for ident, (dispatch, operator, n, last, repeats) in starts.items():
        outcome = outcomes.get(ident, {})
        receipt, verifier, null, repair = _action_receipts(root, outcome, row["problem_digest"])
        native = receipt.get("native_invocation") or {}
        at = dispatch.get("at")
        actual = outcome.get("outcome")
        results.append({
            "phase": phase.root.name, "input": row["case_id"] + ".json", "arm": row["arm_id"],
            "seed": row["seed"], "run": row["run"], "action": ident,
            "operator": operator, "current_k": n, "target_k": dispatch.get("target_k"),
            "geometry": {key: row["case_metadata"].get(key) for key in GEOMETRY},
            "source": "verified_incumbent" if n and operator not in ("direct", "widen", "cold", "team") else "cold",
            "repeated_signature": repeats, "consecutive_misses_at_target": dispatch.get("misses"),
            "stagnant_seconds": dispatch.get("stagnation_seconds", _seconds(last, at)),
            "remaining_outer_seconds": _seconds(at, row.get("deadline")),
            "allocation_seconds": dispatch.get("allocation_seconds"),
            "native_wall_seconds": _seconds(native.get("started_at"), native.get("finished_at")),
            "native_budget_seconds": _seconds(native.get("started_at"), native.get("deadline")),
            "verifier_attempts": verifier, "actual_wall_seconds": outcome.get("seconds", _seconds(at, outcome.get("at"))),
            "cleanup_confirmed": outcome.get("cleanup_confirmed"),
            "outcome": actual, "credited_gain": credited.get(ident, 0),
            "failure_class": _failure(actual, outcome.get("cleanup_confirmed"), verifier, receipt, null, repair),
        })
    return results


def _summary(rows):
    return {
        "actions": len(rows), "gain_actions": sum(r["credited_gain"] > 0 for r in rows),
        "gain_kits": sum(r["credited_gain"] for r in rows),
        "repeated_signatures": sum(r["repeated_signature"] > 0 for r in rows),
        "failures": Counter(r["failure_class"] for r in rows if r["failure_class"]),
        "action_wall_seconds": distribution([r["actual_wall_seconds"] for r in rows if r["actual_wall_seconds"] is not None]),
    }


def audit(workspace, output):
    if output.exists() or not output.is_relative_to((workspace / NEW_STAGE).resolve()):
        raise ValueError("choose a fresh output inside the private A5 evidence directory")
    actions = []
    phase_hashes = {}
    for name in PHASES:
        phase = read_phase(workspace / OLD_STAGE / name)
        if not phase.manifest["dataset"].startswith("AdaGraph-Nest ADA-DO-03 "):
            raise ValueError("not a closed A3–A4 development phase")
        phase_hashes[name] = phase.hashes["runs.jsonl"]
        for row in phase.rows:
            if name != "c3-integrated" and row["case_id"] not in PRIORITY:
                continue
            actions.extend(inspect_trace(phase, row))
    by_operator, by_case = defaultdict(list), defaultdict(list)
    for row in actions:
        by_operator[(row["phase"], row["arm"], row["operator"])].append(row)
        if row["input"].removesuffix(".json") in PRIORITY:
            by_case[row["input"]].append(row)
    public = {
        "phase_ledger_sha256": phase_hashes,
        "by_operator": [{"phase": p, "arm": a, "operator": o, **_summary(rows)}
                        for (p, a, o), rows in sorted(by_operator.items())],
        "priority_inputs": {name: _summary(group) for name, group in sorted(by_case.items())},
        "scope": "Full closed C3 and priority inputs in C2 component, C4 team, C4 team-admission and C5",
    }
    output.mkdir(parents=True)
    (output / "opportunity-aggregate.json").write_text(
        json.dumps(public, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    with (output / "actions.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for row in actions:
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
    return len(actions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        count = audit(args.workspace.resolve(strict=True), args.output.resolve())
    except (OSError, KeyError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    print(f"Reconciled {count} historical actions across {len(PHASES)} immutable A3–A4 phases.")


if __name__ == "__main__":
    main()
