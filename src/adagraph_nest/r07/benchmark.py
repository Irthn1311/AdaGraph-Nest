"""Sequential Windows benchmark using the R0.7 local reference checker.

Run python -m adagraph_nest.r07.benchmark MANIFEST NEW_OUTPUT_DIR with the
lane src on PYTHONPATH. The manifest is strict JSON. Example (replace paths
with local values; hashes are collected automatically):

{
  "version": 1,
  "dataset": "pinned dataset revision or fixture identifier",
  "setup": {
    "cache_policy": "fresh per-run work dir with inherited OS file cache",
    "host_conditions": "operator observations of load, power and thermals",
    "split_notes": "family grouping, prior exposure and config freeze"
  },
  "wall_seconds": 5,
  "solver_seconds": 4,
  "cleanup_reserve_seconds": 0.25,
  "job_memory_limit_bytes": 134217728,
  "job_affinity_mask": 1,
  "seeds": [13, 17],
  "cases": [
    {"id": "set_000001", "input": "data/set_000001.json",
     "split": "development", "family": "family-a", "target_k": 2}
  ],
  "arms": [
    {"id": "D0", "argv": ["path/to/python.exe", "-m", "adagraph_nest.r07.solve",
      "{input}", "--engine", "D0", "--target-k", "{target_k}",
      "--seconds", "{seconds}", "--seed", "{seed}", "--work-dir", "{work_dir}"]}
  ]
}

Relative paths in input, argv[0], optional arm cwd, and optional arm
artifacts (a list of file paths, or a legacy path-to-SHA-256 object)
resolve against the manifest directory. Case sha256 is optional: when supplied,
it is checked as before. Otherwise the actual input digest is recorded automatically. Other literal arguments pass through
as written. Use absolute paths there for files outside the child cwd, which
defaults to a fresh per-run work directory. Placeholders occupy whole argv
elements and the solver writes only official output bytes to stdout. Every
arm must bind input, seed and seconds. Arms default to mode "fixed" and may
bind target_k. For mode "anytime", use --anytime with --engine or --engines
and omit target_k from argv. Cases require target_k when any arm is fixed.

Optional order with strategy "shuffle" or "counterbalance" and an integer seed
predeclares the order of case/seed blocks and arms within those blocks. The
default is manifest case, seed, then arm order. Optional dataset_metadata and
case metadata are JSON objects recorded in the evidence. Optional code_commit
declares the code Git SHA and is checked against the harness checkout.

The same outer wall, cleanup reserve, job memory cap and Windows affinity
mask apply to every arm. Wall time covers invocation through reap. The
isolated external reference check has its own recheck_seconds and
recheck_memory_limit_bytes (default 5 s and 256 MiB) and preserves its
evidence. Failed invocations receive n=0 and full sheet WA. The matched
quality report uses exact rational WA intervals in mm² and local reference
verdicts. Treat the manifest and executables as trusted.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, product
import csv
import ctypes
import json
import math
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time

from . import isolated_verify, problem, runner, verifier


_SPLITS = {"development", "heldout"}
_FIELDS = {"input", "input_name", "target_k", "seconds", "seed", "work_dir"}
_PLACEHOLDER = re.compile(r"\{[a-zA-Z_][a-zA-Z_0-9]*\}")
_TRACE_LIMIT = 8 << 20
_TRACE_LINE_LIMIT = 128 << 10


@dataclass(frozen=True)
class Case:
    id: str
    path: Path
    split: str
    family: str
    target_k: int | None
    metadata: dict
    raw: bytes
    problem: problem.Problem


@dataclass(frozen=True)
class Arm:
    id: str
    argv: tuple[str, ...]
    cwd: Path | None
    executable_sha256: str
    artifacts: dict[str, str]
    mode: str


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate manifest key {key!r}")
        result[key] = value
    return result


def _fields(value, label, required, optional=()):
    if not isinstance(value, dict) or not set(required) <= value.keys() <= set(required) | set(optional):
        raise ValueError(f"invalid fields in {label}")
    return value


def _string(value, label):
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise ValueError(f"{label} must be a nonempty string without NUL")
    return value


def _list(value, label):
    if not isinstance(value, list) or not value:
        raise ValueError(f"{label} must be a nonempty array")
    return value


def _integer(value, label, minimum):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label} must be an integer >= {minimum}")
    return value


def _seconds(value, label):
    if type(value) not in (float, int) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{label} must be finite and positive")
    return float(value)


def _digest(value, label):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", value):
        raise ValueError(f"{label} must be a 64-digit SHA-256")
    return value.lower()


def _hash_file(path):
    # Support Python 3.10, which predates hashlib.file_digest.
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _path(base, value, label):
    return (base / _string(value, label)).resolve(strict=True)


def _read_cases(items, base):
    cases = []
    families = {}
    content = {}
    for record in _list(items, "cases"):
        _fields(record, "case", ("id", "input", "split", "family"), ("sha256", "target_k", "metadata"))
        case_id = _string(record["id"], "case id")
        path = _path(base, record["input"], f"{case_id} input")
        expected = _digest(record["sha256"], f"{case_id} input hash") if "sha256" in record else None
        split = _string(record["split"], "split")
        if split not in _SPLITS:
            raise ValueError(f"{case_id} split must be development or heldout")
        family = _string(record["family"], "family")
        target = _integer(record["target_k"], "target_k", 1) if "target_k" in record else None
        metadata = record.get("metadata", {})
        if not isinstance(metadata, dict):
            raise ValueError("case metadata must be an object")
        with path.open("rb") as stream:
            raw = stream.read(problem.MAX_INPUT_BYTES + 1)
        try:
            parsed = problem.parse(raw)
        except problem.ContractError as exc:
            raise ValueError(f"{case_id} invalid input: {exc}") from exc
        if expected is not None and parsed.source_sha256 != expected:
            raise ValueError(f"{case_id} input SHA-256 mismatch")
        if families.setdefault(family, split) != split:
            raise ValueError(f"family {family!r} crosses development and heldout")
        if content.setdefault(parsed.problem_digest, split) != split:
            raise ValueError(f"{case_id} canonical input crosses development and heldout")
        cases.append(Case(case_id, path, split, family, target, metadata, raw, parsed))
    return cases


def _read_arms(items, base):
    arms = []
    for record in _list(items, "arms"):
        _fields(record, "arm", ("id", "argv"), ("cwd", "artifacts", "mode"))
        arm_id = _string(record["id"], "arm id")
        argv = _list(record["argv"], f"{arm_id} argv")
        executable = _path(base, argv[0], f"{arm_id} executable")
        if not executable.is_file():
            raise ValueError(f"{arm_id} argv[0] must be an existing executable file")
        used = set()
        for arg in argv[1:]:
            if not isinstance(arg, str) or "\0" in arg:
                raise ValueError(f"{arm_id} argv arguments must be strings without NUL")
            for token in _PLACEHOLDER.findall(arg):
                if token != arg or token[1:-1] not in _FIELDS:
                    raise ValueError(f"{arm_id} invalid placeholder {token!r}")
                used.add(token[1:-1])
        if not {"input", "seed", "seconds"} <= used:
            raise ValueError(f"{arm_id} argv must bind input, seed and seconds")
        mode = record.get("mode", "fixed")
        if mode not in ("fixed", "anytime", "external"):
            raise ValueError(f"{arm_id} mode must be fixed, anytime or external")
        if mode == "anytime":
            if "--anytime" not in argv or not any(
                arg in ("--engine", "--engines") or arg.startswith(("--engine=", "--engines="))
                for arg in argv[1:]
            ):
                raise ValueError(f"{arm_id} anytime argv must declare --anytime and --engine or --engines")
            if "target_k" in used or any(
                arg == "--target-k" or arg.startswith("--target-k=") for arg in argv[1:]
            ):
                raise ValueError(f"{arm_id} anytime argv cannot bind a fixed target")
        elif mode == "external" and "target_k" in used:
            raise ValueError(f"{arm_id} external complete-kit arm cannot bind a fixed target")
        elif "--anytime" in argv:
            raise ValueError(f"{arm_id} must declare mode anytime to use --anytime")
        cwd = _path(base, record["cwd"], f"{arm_id} cwd") if "cwd" in record else None
        if cwd is not None and not cwd.is_dir():
            raise ValueError(f"{arm_id} cwd must be a directory")
        artifacts = {}
        declared = record.get("artifacts", {})
        if isinstance(declared, list):
            for artifact in declared:
                path = _path(base, artifact, "artifact")
                artifacts[str(path)] = _hash_file(path)
        elif isinstance(declared, dict):
            for artifact, digest in declared.items():
                path = _path(base, artifact, "artifact")
                actual = _hash_file(path)
                if actual != _digest(digest, "artifact hash"):
                    raise ValueError(f"{arm_id} artifact SHA-256 mismatch for {path}")
                artifacts[str(path)] = actual
        else:
            raise ValueError(f"{arm_id} artifacts must be file paths or a path-to-digest object")
        arms.append(Arm(arm_id, (str(executable), *argv[1:]), cwd, _hash_file(executable), artifacts, mode))
    return arms


def _read_manifest(raw, base):
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_object)
    # JSON floats can overflow to infinity without NaN/Infinity literals.
    json.dumps(data, allow_nan=False)
    _fields(data, "manifest", (
        "version", "dataset", "setup", "wall_seconds", "solver_seconds", "seeds", "cases", "arms",
    ), ("cleanup_reserve_seconds", "job_memory_limit_bytes", "job_affinity_mask",
        "dataset_metadata", "order", "recheck_seconds", "recheck_memory_limit_bytes", "code_commit", "sample_working_set"))
    if type(data["version"]) is not int or data["version"] != 1:
        raise ValueError("unsupported manifest version")
    _string(data["dataset"], "dataset")
    if not isinstance(data.get("dataset_metadata", {}), dict):
        raise ValueError("dataset_metadata must be an object")
    if "code_commit" in data:
        commit = _string(data["code_commit"], "code_commit")
        if not re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", commit):
            raise ValueError("code_commit must be a full Git SHA")
    if "order" in data:
        order = _fields(data["order"], "order", ("strategy", "seed"))
        if order["strategy"] not in ("shuffle", "counterbalance"):
            raise ValueError("order strategy must be shuffle or counterbalance")
        _integer(order["seed"], "order seed", 0)
    setup = _fields(data["setup"], "setup", ("cache_policy", "host_conditions", "split_notes"))
    for key, value in setup.items():
        _string(value, key)
    wall = _seconds(data["wall_seconds"], "wall_seconds")
    solver = _seconds(data["solver_seconds"], "solver_seconds")
    reserve = _seconds(data.get("cleanup_reserve_seconds", min(wall / 4, 0.25)), "cleanup_reserve_seconds")
    if reserve >= wall or solver > wall - reserve:
        raise ValueError("solver_seconds must fit the wall budget after the cleanup reserve")
    cap = None
    if data.get("job_memory_limit_bytes") is not None:
        cap = _integer(data["job_memory_limit_bytes"], "job_memory_limit_bytes", 1)
        if cap > ctypes.c_size_t(-1).value:
            raise ValueError("job_memory_limit_bytes exceeds SIZE_T")
    mask = None
    if data.get("job_affinity_mask") is not None:
        mask = _integer(data["job_affinity_mask"], "job_affinity_mask", 1)
        if mask > ctypes.c_size_t(-1).value:
            raise ValueError("job_affinity_mask exceeds ULONG_PTR")
    seeds = [_integer(seed, "seed", 0) for seed in _list(data["seeds"], "seeds")]
    cases = _read_cases(data["cases"], base)
    arms = _read_arms(data["arms"], base)
    if any(arm.mode == "fixed" for arm in arms) and any(case.target_k is None for case in cases):
        raise ValueError("every case needs target_k when a fixed arm is present")
    for label, values in (("seed", seeds), ("case id", [c.id for c in cases]), ("arm id", [a.id for a in arms])):
        if len(values) != len(set(values)):
            raise ValueError(f"duplicate {label}")
    sample_working_set = data.get("sample_working_set", False)
    if type(sample_working_set) is not bool:
        raise ValueError("sample_working_set must be boolean")
    budget = dict(
        **({"sample_working_set": True} if sample_working_set else {}),
        wall_seconds=wall, cleanup_reserve_seconds=reserve,
        job_memory_limit_bytes=cap, job_affinity_mask=mask,
    )
    recheck = {
        "seconds": _seconds(data.get("recheck_seconds", 5), "recheck_seconds"),
        "memory_bytes": _integer(data.get("recheck_memory_limit_bytes", 256 << 20),
                                 "recheck_memory_limit_bytes", 1),
    }
    if recheck["memory_bytes"] > ctypes.c_size_t(-1).value:
        raise ValueError("recheck_memory_limit_bytes exceeds SIZE_T")
    return data, seeds, cases, arms, budget, solver, recheck


def _capture(path):
    """Hash the entire file and retain bytes only within the verifier byte cap."""
    digest = sha256()
    size = 0
    bounded = bytearray()
    try:
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1 << 20), b""):
                digest.update(chunk)
                size += len(chunk)
                if size <= verifier.DEFAULT_MAX_BYTES:
                    bounded.extend(chunk)
    except FileNotFoundError:
        return None, None, None
    raw = bytes(bounded) if size <= verifier.DEFAULT_MAX_BYTES else None
    return digest.hexdigest(), size, raw


def _invocation_failure(result):
    if result.status == "timed_out" or result.finished_at > result.deadline:
        return "timeout", "invocation exceeded its execution cutoff or wall deadline"
    if not result.cleanup_confirmed:
        return "cleanup_error", "job cleanup was not confirmed"
    if result.status != "exited" or result.errors:
        return "runner_error", "runner reported an invocation error"
    if result.returncode != 0:
        return "nonzero_exit", f"solver exit code {result.returncode}"
    return None, None


def _time(value):
    if type(value) in (int, float) and 0 <= value < math.inf:
        return value
    return None


def _solver_trace(stderr, timeline, result, output_hash, verified_n):
    """Write the bounded parent trace and reconcile its gain chain with final bytes."""
    events = []
    dispatch_times = {}
    truncated = False
    skipped = 0
    if stderr.is_file():
        with stderr.open("rb") as stream:
            raw = stream.read(_TRACE_LIMIT + 1)
        truncated = len(raw) > _TRACE_LIMIT
        if truncated:
            raw = raw[:_TRACE_LIMIT].rpartition(b"\n")[0]
        for line_number, line in enumerate(raw.splitlines(), 1):
            if len(line) > _TRACE_LINE_LIMIT:
                skipped += 1
                continue
            try:
                event = json.loads(line, object_pairs_hook=_object)
                if not isinstance(event, dict) or not isinstance(event.get("event"), str):
                    raise ValueError("non-event stderr")
                json.dumps(event, allow_nan=False)
            except (ValueError, RecursionError):
                skipped += 1
                continue
            header = event.get("header")
            action_id = event.get("action_id", header.get("action_id") if isinstance(header, dict) else None)
            if type(action_id) is not int or action_id < 1:
                action_id = None
            timestamp = _time(event.get("at"))
            outer_elapsed = None
            if timestamp is not None and result.started_at <= timestamp <= result.finished_at:
                outer_elapsed = timestamp - result.started_at
            if outer_elapsed is not None and action_id is not None and event["event"] == "dispatch":
                dispatch_times.setdefault(action_id, outer_elapsed)
            dispatch_at = dispatch_times.get(action_id)
            action_elapsed = None
            if dispatch_at is not None and outer_elapsed is not None and outer_elapsed >= dispatch_at:
                action_elapsed = outer_elapsed - dispatch_at
            events.append({
                "stderr_line": line_number, "action_id": action_id,
                "outer_elapsed_seconds": outer_elapsed, "action_elapsed_seconds": action_elapsed,
                "solver_elapsed_seconds": _time(event.get("elapsed_seconds")), "reported": event,
            })
    with timeline.open("w", encoding="utf-8") as stream:
        for event in events:
            stream.write(json.dumps(event, ensure_ascii=True, allow_nan=False) + "\n")

    counts = Counter(event["reported"]["event"] for event in events)
    finals = [event["reported"] for event in events if event["reported"]["event"] == "final"]
    final = finals[0] if len(finals) == 1 and output_hash and finals[0].get("byte_sha256") == output_hash else {}
    gain_events = [
        event for event in events if event["reported"]["event"] == "verification"
        and event["reported"].get("outcome") == "committed"
    ]
    explicit_commits = [event for event in events if event["reported"]["event"] == "commit"]
    trajectory = []
    previous_n = 0
    previous_time = -1
    consistent = not truncated and bool(final) and type(final.get("n")) is int and final["n"] == verified_n
    if finals and events[-1]["reported"]["event"] != "final":
        consistent = False
    for gain in gain_events:
        report = gain["reported"]
        before, after = report.get("b_before"), report.get("b_after")
        elapsed = gain["solver_elapsed_seconds"]
        if (type(before) is not int or type(after) is not int or before != previous_n
                or after <= before or elapsed is None or not previous_time <= elapsed <= result.elapsed_seconds):
            consistent = False
            break
        trajectory.append({
            "action_id": gain["action_id"], "n_before": before, "n_after": after,
            "solver_elapsed_seconds": elapsed, "outer_elapsed_seconds": gain["outer_elapsed_seconds"],
            "action_elapsed_seconds": gain["action_elapsed_seconds"],
        })
        previous_n, previous_time = after, elapsed
    if explicit_commits:
        expected = [(g["action_id"], g["n_after"]) for g in trajectory]
        observed = [(e["action_id"], e["reported"].get("b_C")) for e in explicit_commits]
        consistent = consistent and expected == observed
    # When available, bind the final gain's byte identity as well as its n.
    if gain_events:
        header = gain_events[-1]["reported"].get("header")
        commit_hash = header.get("byte_sha256") if isinstance(header, dict) else None
        if explicit_commits:
            commit_hash = explicit_commits[-1]["reported"].get("byte_sha256", commit_hash)
        consistent = consistent and (commit_hash is None or commit_hash == output_hash)
    consistent = consistent and previous_n == verified_n
    gains = trajectory if consistent else []
    outcome = final.get("engine_outcome")
    return {
        "timeline_path": str(timeline), "timeline_sha256": _hash_file(timeline),
        "trace_event_counts": counts, "trace_skipped_lines": skipped, "trace_truncated": truncated,
        "trace_gain_chain": "consistent" if consistent else ("unreconciled" if events else "unavailable"),
        "engine_outcome_reported": outcome if isinstance(outcome, str) and len(outcome) <= 100 else None,
        "first_commit_solver_seconds_reported": gain_events[0]["solver_elapsed_seconds"] if gain_events else None,
        "gain_trajectory_reported": gains,
        "time_to_first_gain_solver_seconds_reported": gains[0]["solver_elapsed_seconds"] if gains else None,
        "time_to_last_gain_solver_seconds_reported": gains[-1]["solver_elapsed_seconds"] if gains else None,
        "time_to_first_gain_outer_seconds_reported": gains[0]["outer_elapsed_seconds"] if gains else None,
        "time_to_last_gain_outer_seconds_reported": gains[-1]["outer_elapsed_seconds"] if gains else None,
    }


def _external_recheck(case, input_path, run_dir, raw, output_hash, budget):
    started = time.monotonic()
    check = isolated_verify.IsolatedVerifier(input_path, run_dir, budget["memory_bytes"],
                                             **({"affinity_mask": budget["affinity_mask"]} if "affinity_mask" in budget else {}))
    verified = None
    try:
        verified = check(case.problem, raw, verifier.DEFAULT_MAX_BYTES, started + budget["seconds"])
        if verified.byte_sha256 != output_hash:
            raise problem.ContractError("isolated verifier returned a different output SHA-256")
        status, diagnostic = verified.verdict.lower(), verified.diagnostic
    except TimeoutError as exc:
        status, diagnostic = "recheck_timeout", str(exc)
        verified = None
    except (OSError, problem.ContractError) as exc:
        status, diagnostic = "recheck_error", str(exc)
        verified = None
    elapsed = time.monotonic() - started
    trial = run_dir / "verify-0001"
    invocation = trial / "invocation.json"
    record = json.loads(invocation.read_bytes()) if invocation.is_file() else {}
    if elapsed > budget["seconds"] and verified is not None:
        status, diagnostic, verified = "recheck_timeout", "external recheck deadline exceeded", None
    resources = {
        "external_recheck_seconds": elapsed,
        "external_recheck_cleanup_confirmed": record.get("cleanup_confirmed", False),
        "external_recheck_cpu_seconds": record.get("cpu_seconds"),
        "external_recheck_reported_peak_job_memory_bytes": record.get("reported_peak_job_memory_bytes"),
        "external_recheck_total_processes": record.get("total_processes"),
        "external_recheck_evidence": {name: _hash_file(trial / name) for name in (
            "candidate.json", "token.json", "verifier.stderr", "invocation.json",
        ) if (trial / name).is_file()},
    }
    return status, diagnostic, verified, resources


def _run_case(root, index, case, seed, arm, budget, solver_seconds, recheck_budget, *, attempt_dir=None):
    run_dir = attempt_dir or root / "runs" / f"{index:06d}"
    work_dir = run_dir / "work"
    work_dir.mkdir(parents=True)
    input_path = run_dir / "input.json"
    input_path.write_bytes(case.raw)
    stdout = run_dir / "stdout.bin"
    stderr = run_dir / "stderr.bin"
    substitutions = {
        "{input}": str(input_path), "{seed}": str(seed), "{seconds}": str(solver_seconds),
        "{target_k}": str(case.target_k), "{work_dir}": str(work_dir), "{input_name}": case.path.name,
    }
    argv = [arm.argv[0], *(substitutions.get(arg, arg) for arg in arm.argv[1:])]
    result = runner.run_invocation(
        argv, cwd=arm.cwd or work_dir, stdout_path=stdout, stderr_path=stderr, **budget,
    )
    output_hash, output_size, raw = _capture(stdout)
    stderr_hash = _hash_file(stderr) if stderr.is_file() else None
    try:
        input_hash_after = _hash_file(input_path)
    except FileNotFoundError:
        input_hash_after = None

    status, diagnostic = _invocation_failure(result)
    recheck = dict(
        external_recheck_seconds=None, external_recheck_cleanup_confirmed=None,
        external_recheck_cpu_seconds=None, external_recheck_reported_peak_job_memory_bytes=None,
        external_recheck_total_processes=None, external_recheck_evidence=None,
    )
    verified = None
    if status is None:
        if input_hash_after != case.problem.source_sha256:
            status, diagnostic = "input_changed", "staged input SHA-256 changed during invocation"
        elif raw is None:
            status, diagnostic = "invalid", "stdout is missing or exceeds the reference output byte limit"
        else:
            status, diagnostic, verified, recheck = _external_recheck(
                case, input_path, run_dir, raw, output_hash, recheck_budget,
            )
    n = verified.n if status == "valid" else 0
    verified_n = verified.n if verified else None
    wa = verified.wa_interval if status == "valid" else problem.waste_area_interval(case.problem, 0)
    trace = _solver_trace(stderr, run_dir / "timeline.jsonl", result, output_hash, verified_n)
    invocation = asdict(result)
    invocation["runner_status"] = invocation.pop("status")
    invocation["runner_job_affinity_mask"] = invocation.pop("job_affinity_mask")
    return {
        "run": index, "case_id": case.id, "family": case.family, "split": case.split,
        "arm_id": arm.id, "seed": seed, "mode": arm.mode, "case_metadata": case.metadata,
        "target_k": case.target_k if arm.mode == "fixed" else None,
        "source_input_path": str(case.path), "input_path": str(input_path),
        "input_sha256": case.problem.source_sha256, "input_sha256_after": input_hash_after,
        "problem_digest": case.problem.problem_digest,
        "output_sha256": output_hash, "output_bytes": output_size, "stderr_sha256": stderr_hash,
        "status": status, "diagnostic": diagnostic, "verdict": verified.verdict if verified else None,
        "n": n, "verified_n": verified_n,
        "wa_lower_mm2": str(wa[0]), "wa_upper_mm2": str(wa[1]),
        "wall_seconds": result.elapsed_seconds, **trace, **recheck,
        "requested_job_affinity_mask": budget["job_affinity_mask"],
        "deadline_met": result.deadline_met, **invocation,
    }


TEAM_RESULT_FIELDS = ("input", "arm", "seed", "budget_seconds", "status", "kits",
                      "wa_lower_m2", "wa_upper_m2", "wall_seconds", "deadline_met", "cleanup_confirmed")


def readable_result(row, input_name, seconds):
    """Human-readable view of a ledger row; do not modify or replace the evidence."""
    return dict(zip(TEAM_RESULT_FIELDS, (
        input_name, row["arm_id"], row["seed"], seconds, row["status"], row["n"],
        f"{float(Fraction(row['wa_lower_mm2']) / 1_000_000):.6f}",
        f"{float(Fraction(row['wa_upper_mm2']) / 1_000_000):.6f}",
        row.get("wall_seconds"), row.get("deadline_met"), row.get("cleanup_confirmed"),
    )))


def _write_json(stream, data):
    stream.write(json.dumps(data, ensure_ascii=True, allow_nan=False) + "\n")
    stream.flush()


def _ordered_blocks(cases, seeds, arms, order):
    blocks = list(product(cases, seeds))
    if order is None:
        return [(case, seed, arms) for case, seed in blocks]

    def key(*parts):
        # Domain-separated SHA-256 keys make the schedule independent of Python RNG versions.
        return sha256(json.dumps([order["seed"], *parts], ensure_ascii=True).encode("ascii")).digest()

    blocks.sort(key=lambda block: key("block", block[0].id, block[1]))
    base_arms = sorted(arms, key=lambda arm: key("initial-arm", arm.id))
    result = []
    for index, (case, seed) in enumerate(blocks):
        if order["strategy"] == "shuffle":
            block_arms = sorted(arms, key=lambda arm: key("block-arm", case.id, seed, arm.id))
        else:
            offset = index % len(arms)
            block_arms = base_arms[offset:] + base_arms[:offset]
        result.append((case, seed, block_arms))
    return result


def _code_provenance(declared):
    source_dir = Path(__file__).resolve().parent
    git_prefix = ["git", "--no-optional-locks", "-C", str(source_dir)]
    head = None
    dirty = None
    try:
        head = subprocess.run(
            [*git_prefix, "rev-parse", "--verify", "HEAD"], capture_output=True, text=True,
            check=True, timeout=3,
        ).stdout.strip()
        dirty = bool(subprocess.run(
            [*git_prefix, "status", "--porcelain", "--untracked-files=all", "--", "."],
            capture_output=True, check=True, timeout=3,
        ).stdout)
    except (OSError, subprocess.SubprocessError):
        pass
    if declared is not None:
        declared = declared.lower()
        if head is not None and declared != head:
            raise ValueError("code_commit does not match harness Git HEAD")
    return {
        "code_commit": head or declared, "declared_code_commit": declared,
        "observed_git_head": head, "r07_source_dirty": dirty,
        "source_sha256": {path.name: _hash_file(path) for path in sorted(source_dir.glob("*.py"))},
    }


def _matched_quality(blocks, arms, scores):
    matched = []
    totals = {}
    complete_blocks = 0
    for case, seed, _ in blocks:
        block = scores.get((case.id, seed), {})
        if len(block) != len(arms):
            continue
        complete_blocks += 1
        for left, right in combinations(arms, 2):
            a, b = block[left.id], block[right.id]
            n_gain = a["n"] - b["n"]
            # Same problem on both sides. Correlated area bounds cancel for a tie.
            lo, hi = sorted(n_gain * area for area in case.problem.a_kit_interval)
            outcome = "win" if n_gain > 0 else "loss" if n_gain < 0 else "tie"
            matched.append({
                "case_id": case.id, "family": case.family, "split": case.split, "seed": seed,
                "arm_a": left.id, "arm_b": right.id, "a": a, "b": b, "outcome_for_a": outcome,
                "wa_b_minus_a_lower_mm2": str(lo), "wa_b_minus_a_upper_mm2": str(hi),
            })
            key = case.split, left.id, right.id
            counts, delta_lo, delta_hi = totals.get(key, (Counter(), Fraction(), Fraction()))
            counts[outcome] += 1
            totals[key] = counts, delta_lo + lo, delta_hi + hi
    return {
        "model_id": verifier.MODEL_ID, "verifier_version": verifier.VERIFIER_VERSION,
        "basis": "Independent local recheck of final stdout. Failures score n=0 and full sheet WA.",
        "complete_blocks": complete_blocks, "planned_blocks": len(blocks),
        "pairs": matched,
        "totals_by_split_and_pair": [
            {"split": split, "arm_a": a, "arm_b": b, "pairs": counts.total(),
             "wins_for_a": counts["win"], "ties": counts["tie"], "losses_for_a": counts["loss"],
             "sum_wa_b_minus_a_lower_mm2": str(lo), "sum_wa_b_minus_a_upper_mm2": str(hi)}
            for (split, a, b), (counts, lo, hi) in totals.items()
        ],
    }


def run_benchmark(manifest_path: Path, output_dir: Path) -> dict:
    """Validate and run a manifest. Refuse to reuse an existing evidence directory."""
    manifest_path = manifest_path.resolve(strict=True)
    raw = manifest_path.read_bytes()
    data, seeds, cases, arms, budget, solver, recheck = _read_manifest(raw, manifest_path.parent)
    if os.name != "nt":
        raise ValueError("the benchmark runner requires Windows Job Objects")

    code = _code_provenance(data.get("code_commit"))
    blocks = _ordered_blocks(cases, seeds, arms, data.get("order"))
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / "manifest.json").write_bytes(raw)
    schedule = output_dir / "schedule.json"
    with schedule.open("w", encoding="utf-8") as stream:
        _write_json(stream, [
            {"case_id": case.id, "seed": seed, "arm_ids": [arm.id for arm in block_arms]}
            for case, seed, block_arms in blocks
        ])
    provenance = {
        "version": 1,
        "manifest_path": str(manifest_path), "manifest_sha256": sha256(raw).hexdigest(),
        "dataset": data["dataset"], "dataset_metadata": data.get("dataset_metadata", {}),
        "setup": data["setup"], "seeds": seeds,
        "budget": budget, "solver_seconds": solver, "external_recheck_budget": recheck,
        "order": data.get("order", "case, seed, then arm in manifest order"),
        "schedule_sha256": _hash_file(schedule),
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(), "machine": platform.machine(),
        "logical_cpu_count": os.cpu_count(), "python": sys.version,
        "python_executable": sys.executable, "python_executable_sha256": _hash_file(Path(sys.executable)),
        "pythonpath": os.environ.get("PYTHONPATH"),
        "arms": [{**asdict(arm), "cwd": str(arm.cwd) if arm.cwd is not None else None} for arm in arms],
        **code,
        "contract": problem.CONTRACT_VERSION, "model_id": verifier.MODEL_ID,
        "verifier_version": verifier.VERIFIER_VERSION,
        "output_limit_bytes": verifier.DEFAULT_MAX_BYTES,
        "trace_limit_bytes": _TRACE_LIMIT, "trace_line_limit_bytes": _TRACE_LINE_LIMIT,
        "planned_runs": len(cases) * len(seeds) * len(arms),
        "limitations": [
            "Only local reference verification; official checker and judge parity are unverified.",
            "Family labels and split history are operator-declared. The harness checks family and canonical "
            "problem digest overlap. Near-duplicates and previous exposure require dataset audit.",
            "Arms execute sequentially with the same requested limits. CPU seconds are accounting data. "
            "The optional Windows job memory limit applies to aggregate committed memory.",
            "A configured affinity mask requests a Windows job restriction. The runner field "
            "records that setting. Effective process affinity and CPU isolation require separate evidence.",
            "The inherited environment, OS caches, previous tuning and undeclared dependencies are "
            "outside manifest control. Executable and declared artifact hashes are preflight observations.",
            "Order is predeclared. Cache effects and host drift can persist across blocks. "
            "Host conditions and cache policy are operator observations.",
            "Wall time includes solver startup through job cleanup. Staging, external output hashing, "
            "recheck and ledger writes are separate harness work.",
            "The solver reports intermediate gains, selection, resource usage and receipts. Trace "
            "reconciliation checks consistency with independently verified final stdout. Earlier "
            "candidate geometries are outside the external recheck.",
            "A declared commit without observed Git HEAD is unverified. Source hashes record the "
            "harness checkout. Child tools and external backends need declared artifacts.",
        ],
    }
    if any("sha256" not in record for record in data["cases"]):
        provenance["input_sha256_by_case"] = {case.id: case.problem.source_sha256 for case in cases}
    with (output_dir / "provenance.json").open("w", encoding="utf-8") as stream:
        _write_json(stream, provenance)

    completed = 0
    summaries = {}
    scores = {}
    aborted = False
    with (output_dir / "runs.jsonl").open("w", encoding="utf-8") as ledger, (
        output_dir / "runs.csv"
    ).open("w", encoding="utf-8", newline="") as table, (
        output_dir / "results.csv"
    ).open("w", encoding="utf-8", newline="") as readable:
        writer = None
        team_writer = csv.DictWriter(readable, fieldnames=TEAM_RESULT_FIELDS)
        team_writer.writeheader()
        for index, (case, seed, arm) in enumerate(
            ((case, seed, arm) for case, seed, block_arms in blocks for arm in block_arms), 1,
        ):
            row = _run_case(output_dir, index, case, seed, arm, budget, solver, recheck)
            _write_json(ledger, row)
            csv_row = {key: json.dumps(value, ensure_ascii=True) if isinstance(value, (dict, list, tuple)) else value
                       for key, value in row.items()}
            if writer is None:
                writer = csv.DictWriter(table, fieldnames=csv_row.keys())
                writer.writeheader()
            writer.writerow(csv_row)
            table.flush()
            team_writer.writerow(readable_result(row, case.path.name, budget["wall_seconds"]))
            readable.flush()
            completed += 1
            key = case.split, arm.id, seed
            counts, lo, hi = summaries.get(key, (Counter(), Fraction(), Fraction()))
            counts[row["status"]] += 1
            summaries[key] = counts, lo + Fraction(row["wa_lower_mm2"]), hi + Fraction(row["wa_upper_mm2"])
            scores.setdefault((case.id, seed), {})[arm.id] = {
                field: row[field] for field in ("run", "status", "n", "wa_lower_mm2", "wa_upper_mm2")
            }
            if not row["cleanup_confirmed"] or row["external_recheck_cleanup_confirmed"] is False:
                aborted = True
                break

    summary = {
        "completed_runs": completed,
        "planned_runs": provenance["planned_runs"],
        "status": "aborted_cleanup_unconfirmed" if aborted else "complete",
        "matched_quality_path": "matched-quality.json",
        "by_split_arm_seed": [
            {"split": split, "arm_id": arm_id, "seed": seed, "runs": counts.total(),
             "status_counts": counts, "valid_fraction": counts["valid"] / counts.total(),
             "sum_wa_lower_mm2": str(lo), "sum_wa_upper_mm2": str(hi)}
            for (split, arm_id, seed), (counts, lo, hi) in summaries.items()
        ],
    }
    with (output_dir / "summary.json").open("w", encoding="utf-8") as stream:
        _write_json(stream, summary)
    with (output_dir / "matched-quality.json").open("w", encoding="utf-8") as stream:
        _write_json(stream, _matched_quality(blocks, arms, scores))
    return summary


def main() -> int:
    title, _, details = __doc__.partition("\n\n")
    cli = argparse.ArgumentParser(
        description=title, epilog=details, formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    cli.add_argument("manifest", type=Path)
    cli.add_argument("output_dir", type=Path, help="new directory for the local evidence")
    args = cli.parse_args()
    try:
        summary = run_benchmark(args.manifest, args.output_dir)
    except (ValueError, OSError, OverflowError) as exc:
        print(f"benchmark: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({key: summary[key] for key in ("status", "completed_runs", "planned_runs")}))
    return 0 if summary["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
