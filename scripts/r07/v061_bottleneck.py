"""Audit preserved V06 bottlenecks. Optional replay runs only the isolated verifier."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic

from adagraph_nest.r07.isolated_verify import IsolatedVerifier, _read_token
from adagraph_nest.r07.problem import ContractError, MAX_OUTPUT_BYTES, parse
from adagraph_nest.r07.v06_host import topology
from adagraph_nest.r07.v06_registry_profile import distribution, records


CHECKPOINTS = ("full120-baselines", "full120-v06-challengers")
DEVELOPMENT = "finalist-development-120"


def read(path):
    return json.loads(path.read_bytes())


def digest(raw):
    return sha256(raw).hexdigest()


def checked_bytes(path, expected):
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError(f"SHA-256 mismatch in {path}")
    return raw


def contained(root, path):
    path = path.resolve(strict=True)
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"archived receipt leaves {root}: {path}")
    return path


def checkpoint_rows(root):
    """Reconcile both export views against a copy, so SQLite cannot touch the source."""
    final = (root / "runs.jsonl").read_bytes()
    attempts = (root / "attempts.jsonl").read_bytes()
    db_path = root / "checkpoint.sqlite3"
    db = db_path.read_bytes()
    wal_path = db_path.with_suffix(".sqlite3-wal")
    wal = wal_path.read_bytes() if wal_path.exists() else b""
    with TemporaryDirectory() as folder:
        local_db = Path(folder) / db_path.name
        local_db.write_bytes(db)
        if wal:
            local_db.with_suffix(".sqlite3-wal").write_bytes(wal)
        with closing(sqlite3.connect(local_db)) as connection:
            saved = connection.execute(
                "SELECT run, attempt, row, terminal FROM attempts WHERE row IS NOT NULL"
            ).fetchall()

    def index(rows):
        keyed = {(row["run"], row["attempt"]): row for row in rows}
        if len(keyed) != len(rows):
            raise ValueError(f"duplicate run/attempt in {root}")
        return keyed

    saved_rows = {(run, attempt): json.loads(row) for run, attempt, row, _ in saved}
    terminal = {(run, attempt): saved_rows[run, attempt] for run, attempt, _, flag in saved if flag}
    rows = records(final)
    if index(records(attempts)) != saved_rows or index(rows) != terminal:
        raise ValueError(f"checkpoint and JSONL disagree in {root}")
    if len({row["run"] for row in rows}) != len(rows):
        raise ValueError(f"multiple terminal attempts per run in {root}")
    if (db_path.read_bytes() != db or (wal_path.read_bytes() if wal_path.exists() else b"") != wal
            or (root / "runs.jsonl").read_bytes() != final
            or (root / "attempts.jsonl").read_bytes() != attempts):
        raise ValueError(f"checkpoint changed while being audited: {root}")
    return rows, {"runs_sha256": digest(final), "attempts_sha256": digest(attempts),
                  "checkpoint_sha256": digest(db), "wal_sha256": digest(wal),
                  "terminal_runs": len(rows), "status": dict(Counter(row["status"] for row in rows))}


def run_evidence(root, row):
    input_path = contained(root, Path(row["input_path"]))
    timeline = contained(input_path.parent, Path(row["timeline_path"]))
    events = [entry["reported"] for entry in records(checked_bytes(timeline, row["timeline_sha256"]))]
    return input_path, events


def span(start, end):
    if end < start:
        raise ValueError("archived phase timestamps are reversed")
    return end - start


def duration(invocation):
    return span(invocation["started_at"], invocation["finished_at"])


def token_for(path, *, candidate_sha256, problem_digest):
    token = _read_token(path)
    if token.byte_sha256 != candidate_sha256 or token.problem_digest != problem_digest:
        raise ValueError(f"archived token identity mismatch in {path}")
    return token


def request(row, path, input_path, action, target, kind):
    return {"kind": kind, "run": row["run"], "arm": row["arm_id"], "action": action, "target": target,
            "candidate": str(path), "candidate_sha256": digest(path.read_bytes()),
            "input": str(input_path), "input_sha256": row["input_sha256"],
            "problem_digest": row["problem_digest"]}


def failed_checkpoint(root, row):
    input_path, events = run_evidence(root, row)
    stdout = contained(input_path.parent, Path(row["stdout_path"]))
    stderr = contained(input_path.parent, Path(row["stderr_path"]))
    checked_bytes(stdout, row["output_sha256"])
    checked_bytes(stderr, row["stderr_sha256"])
    final = next(event for event in reversed(events) if event["event"] == "final")
    stopped = next(event for event in reversed(events) if event["event"] == "search_stopped")
    commits = [event for event in events if event["event"] == "verification" and event["outcome"] == "committed"]
    last = commits[-1]
    if final["byte_sha256"] != row["output_sha256"] or last["header"]["byte_sha256"] != row["output_sha256"]:
        raise ValueError("stdout digest does not match last reported commit")
    action = final["unreaped_action_ids"][0]
    [action_dir] = (input_path.parent / "work").rglob(f"action-{action:04d}")
    [receipt_path] = action_dir.glob("*-invocation.json")
    worker = read(receipt_path)
    dispatches = [event for event in events if event["event"] == "dispatch"]
    finished = [event for event in events if event["event"] == "worker_finished"]
    failed_dispatch = next(event for event in dispatches if event["action_id"] == action)
    receipts = list((input_path.parent / "work").rglob("token.json"))
    matches = []
    for path in receipts:
        if path.stat().st_size and read(path).get("byte_sha256") == row["output_sha256"]:
            token = token_for(path, candidate_sha256=row["output_sha256"], problem_digest=row["problem_digest"])
            if token.verdict == "VALID" and token.n == final["n"]:
                matches.append(str(path))
    if not matches:
        raise ValueError("no matching internal valid token for emitted incumbent")
    replays = [request(row, stdout, input_path, last["header"]["action_id"], final["n"], "checkpoint_stdout")]
    for candidate in sorted(action_dir.glob("packing-v06-*/action-*/verify-*/candidate.json")):
        replays.append(request(row, candidate, input_path, action, failed_dispatch["target_k"],
                               "checkpoint_interrupted_worker_candidate"))
    return {
        "run": row["run"], "arm": row["arm_id"], "category": "cleanup" if final["cleanup_overrun"] else "unresolved",
        "stop_reason": stopped["reason"], "returncode": row["returncode"],
        "outer_deadline_met": row["deadline_met"], "outer_cleanup_confirmed": row["cleanup_confirmed"],
        "external_recheck": row["external_recheck_evidence"], "last_internal_commit_n": final["n"],
        "matching_internal_token_paths": matches, "terminal_worker_status": worker["status"],
        "terminal_worker_cleanup_confirmed": worker["cleanup_confirmed"], "terminal_worker_errors": worker["errors"],
        "terminal_worker_action": action, "terminal_worker_engine": failed_dispatch["engine"],
        "terminal_worker_target": failed_dispatch["target_k"],
        "terminal_worker_proposal_bytes": (action_dir / "proposal.bin").stat().st_size,
        "actions": len(dispatches), "verified_commits": len(commits),
        "seconds": {
            "outer_wall": duration(row), "outer_deadline_slack": span(row["finished_at"], row["deadline"]),
            "outer_start_to_first_selection": span(row["started_at"], dispatches[0]["selected_at"]),
            "outer_start_to_last_internal_commit": span(row["started_at"], last["at"]),
            "reported_worker_wall_sum": sum(event["wall_seconds"] for event in finished),
            "terminal_worker_wall": duration(worker),
            "terminal_worker_cutoff_to_return": span(worker["execution_cutoff"], worker["finished_at"]),
            "coordinator_stop_to_final_event": span(stopped["at"], final["at"]),
            "final_event_to_outer_return": span(final["at"], row["finished_at"]),
        },
    }, replays


def certificate_category(path, check):
    raw = checked_bytes(path, check["certificate_sha256"])
    try:
        document = json.loads(raw)
    except (ValueError, RecursionError):
        if check["outcome"] != "certificate_rejected":
            raise
        return "schema"
    if document is None or (isinstance(document, dict) and document.get("bins") == []):
        return "no_certificate_candidate"
    if check["outcome"] == "certificate_rejected":
        diagnostic = check.get("diagnostic", "")
        if "quot" in diagnostic.lower() or "incomplete target counts" in diagnostic.lower():
            return "quota"
        return "schema_or_adapter_rejection"
    return None


def verdict_category(token, target):
    if token.verdict == "VALID":
        return "exact_valid" if token.n == target else "quota"
    if token.verdict == "UNKNOWN":
        return "geometry_unknown"
    if token.diagnostic.startswith("output contract:"):
        if any(word in token.diagnostic.lower() for word in ("quota", "count", "incomplete")):
            return "quota"
        return "schema"
    return "invalid_geometry"


def packing_profile(root, rows):
    timings = defaultdict(list)
    outcomes, categories, verifier_status, terminal = Counter(), Counter(), Counter(), Counter()
    timeouts = []
    paired = 0
    for row in sorted(rows, key=lambda item: item["run"]):
        input_path, events = run_evidence(root, row)
        dispatches = {e["action_id"]: e for e in events if e["event"] == "dispatch" and e["engine"] == "Packing"}
        if "--packing-backend" not in row["argv"]:
            continue
        action_roots = {}
        for file in (input_path.parent / "work").rglob("packing-result.json"):
            action = int(file.parent.name.removeprefix("action-"))
            if action in action_roots or action not in dispatches:
                raise ValueError("unmatched Packing result")
            action_roots[action] = file
        terminal["packing_dispatches"] += len(dispatches)
        worker_events = {event["action_id"]: event for event in events if event["event"] == "worker_finished"}
        missing = dispatches.keys() - action_roots.keys()
        terminal["no_worker_result"] += len(missing)
        for action in missing:
            worker = worker_events.get(action, {})
            if worker.get("cleanup_confirmed") is False:
                terminal["no_worker_result_cleanup_unconfirmed"] += 1
        for action, file in sorted(action_roots.items()):
            dispatch = dispatches[action]
            result = read(file)
            native_path = contained(file.parent, file.parent / result["receipt"])
            native = read(native_path)
            target = dispatch["target_k"]
            if (native["target_k"] != target or native["problem_digest"] != row["problem_digest"]
                    or native["outcome"] != result["outcome"]):
                raise ValueError(f"mismatched Packing receipt: {native_path}")
            outcome = result["outcome"]
            outcomes[outcome] += 1
            call = native.get("native_invocation")
            if call is not None:
                timings["selection_to_native_invocation"].append(span(dispatch["selected_at"], call["started_at"]))
                timings["adapter_start_to_native_invocation"].append(span(native["started_at"], call["started_at"]))
                timings["native_invocation"].append(duration(call))
            checks = native.get("certificate_checks", ())
            for check in checks:
                name = "backend-result.json" if check["source"] == "final" else "recovered-certificate.json"
                category = certificate_category(native_path.parent / name, check)
                if category is not None:
                    categories[category] += 1
            if call is not None and not checks and "final_certificate_sha256" not in native:
                categories["no_archived_certificate_after_native"] += 1
            elif call is None:
                categories["native_not_started"] += 1
            local = []
            for receipt in sorted(native_path.parent.glob("verify-*/invocation.json")):
                invocation = read(receipt)
                start = invocation["started_at"]
                measured = duration(invocation)
                local.append(measured)
                timings["native_return_to_worker_verify_start"].append(span(call["finished_at"], start))
                timings["worker_verifier_wall"].append(measured)
                verifier_status[f'{invocation["status"]}/{invocation["cleanup_confirmed"]}/{invocation["deadline_met"]}'] += 1
                token_path = receipt.parent / "token.json"
                candidate_path = receipt.parent / "candidate.json"
                if invocation["status"] == "timed_out":
                    timings["timed_out_worker_verifier_wall"].append(measured)
                    timings["timed_out_worker_verifier_budget_to_cutoff"].append(span(start, invocation["execution_cutoff"]))
                    timings["timed_out_worker_verifier_cutoff_to_return"].append(
                        span(invocation["execution_cutoff"], invocation["finished_at"])
                    )
                    diagnostic = request(row, candidate_path, input_path, action, target, "worker_verifier_timeout")
                    diagnostic["original_cutoff_budget_seconds"] = span(start, invocation["execution_cutoff"])
                    diagnostic["historical_token"] = None
                    if token_path.stat().st_size:
                        token = token_for(token_path, candidate_sha256=diagnostic["candidate_sha256"],
                                          problem_digest=row["problem_digest"])
                        diagnostic["historical_token"] = verdict_category(token, target)
                    timeouts.append(diagnostic)
                else:
                    timings["returned_worker_verifier_wall"].append(measured)
                    if token_path.stat().st_size:
                        token = token_for(token_path, candidate_sha256=digest(candidate_path.read_bytes()),
                                          problem_digest=row["problem_digest"])
                        categories[f"worker_token_{verdict_category(token, target)}"] += 1
            parent = file.parent / "verify-invocation.json"
            if parent.exists():
                parent_wall = duration(read(parent))
                timings["coordinator_verifier_wall"].append(parent_wall)
                if local:
                    paired += 1
                    timings["paired_verifier_wall_sum"].append(sum(local) + parent_wall)
    return {"outcomes": outcomes, "certificate_and_worker_token_categories": categories,
            "worker_verifier_status_cleanup_deadline": verifier_status, "coverage": terminal,
            "paired_verifier_actions": paired, "seconds": {name: distribution(series) for name, series in timings.items()},
            "timed_out_with_token": Counter(item["historical_token"] or "no_token" for item in timeouts),
            "distinct_timed_out_problem_candidate_pairs": len({
                (item["problem_digest"], item["candidate_sha256"]) for item in timeouts
            }),
            "worker_timeout_index": timeouts}


def sample_timeouts(index):
    """Take one archived-token positive control and low/median/high target tokenless cases."""
    token_cases = [item for item in index if item["historical_token"] == "exact_valid"]
    selected = token_cases[:1]
    unique = {}
    for item in index:
        if item["historical_token"] is None:
            unique.setdefault((item["problem_digest"], item["candidate_sha256"]), item)
    ranked = sorted(unique.values(), key=lambda x: (x["target"], x["original_cutoff_budget_seconds"], x["run"], x["action"]))
    if ranked:
        indexes = {round((len(ranked) - 1) * fraction) for fraction in (0, .25, .5, .75, 1)}
        selected.extend(ranked[i] for i in sorted(indexes))
    return selected


def replay(requests, output, mask):
    output.mkdir()
    results = []
    for index, item in enumerate(requests, start=1):
        sandbox = output / f"diagnostic-{index:02d}"
        sandbox.mkdir()
        raw = checked_bytes(Path(item["candidate"]), item["candidate_sha256"])
        problem_path = sandbox / "input.json"
        problem_path.write_bytes(checked_bytes(Path(item["input"]), item["input_sha256"]))
        problem = parse(problem_path.read_bytes())
        if problem.problem_digest != item["problem_digest"]:
            raise ValueError("diagnostic input problem mismatch")
        verify = IsolatedVerifier(problem_path, sandbox, 768 << 20, profile_phases=True, affinity_mask=mask)
        receipt = {**item, "affinity_mask": mask, "wall_cap_seconds": 20, "historical_score_unchanged": True}
        try:
            token = verify(problem, raw, MAX_OUTPUT_BYTES, monotonic() + 20)
            if token.byte_sha256 != item["candidate_sha256"]:
                raise ValueError("diagnostic token does not match archived bytes")
            receipt.update(token=asdict(token), diagnostic_category=verdict_category(token, item["target"]))
        except (TimeoutError, ContractError) as exc:
            receipt.update(diagnostic_category="unresolved", error=str(exc))
        invocation = sandbox / "verify-0001" / "invocation.json"
        if invocation.exists() and not read(invocation)["cleanup_confirmed"]:
            receipt["diagnostic_category"] = "cleanup"
        write(sandbox / "diagnostic.json", receipt)
        results.append(receipt)
        if receipt["diagnostic_category"] == "cleanup":
            break
    return results


def write(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, default=str)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, required=True, help="preserved experiments/V06 directory")
    parser.add_argument("--output", type=Path, required=True, help="new private output directory outside V06")
    parser.add_argument("--diagnostic-affinity-mask", type=lambda value: int(value, 0),
                        help="opt in to bounded serial verifier-only replays on one recorded E-core")
    args = parser.parse_args()
    stage, output = args.stage.resolve(strict=True), args.output.resolve()
    if output.is_relative_to(stage) or output.exists():
        parser.error("output must be a new directory outside the historical evidence tree")
    mask = args.diagnostic_affinity_mask
    if mask is not None:
        cores = read(stage / "host-inventory.json")["cores"]
        if not any(core["group"] == 0 and core["efficiency_class"] == 0 and core["mask"] == mask for core in cores):
            parser.error("choose one E-core mask from the archived host inventory")
        if not any(core.group == 0 and core.efficiency_class == 0 and core.mask == mask for core in topology()):
            parser.error("the archived E-core mask is unavailable on this host")

    report = {"analysis_kind": "offline archived evidence", "checkpoint": {}}
    replays = []
    for phase in CHECKPOINTS:
        rows, evidence = checkpoint_rows(stage / phase)
        evidence["failures"] = []
        for row in sorted(rows, key=lambda item: item["run"]):
            if row["status"] != "valid":
                failure, proposals = failed_checkpoint(stage / phase, row)
                evidence["failures"].append(failure)
                replays.extend(proposals)
        report["checkpoint"][phase] = evidence
    rows, evidence = checkpoint_rows(stage / DEVELOPMENT)
    report["development"] = {**evidence, **packing_profile(stage / DEVELOPMENT, rows)}
    replays.extend(sample_timeouts(report["development"]["worker_timeout_index"]))
    output.mkdir(parents=True)
    write(output / "archive-audit-private.json", report)
    if mask is not None:
        write(output / "diagnostic-summary-private.json", replay(replays, output / "posthoc-verifier", mask))


if __name__ == "__main__":
    main()
