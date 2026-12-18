"""Resumable, physical-core-pinned execution of R0.7 benchmark manifests."""

import argparse
from collections import Counter, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import csv
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import sys
from tempfile import NamedTemporaryFile
import time

from . import benchmark as bench, problem, verifier
from .v06_host import cpu_times, memory_status, topology


@dataclass(frozen=True, slots=True)
class Run:
    index: int
    block: int
    slot: int
    run_id: str
    case: bench.Case
    seed: int
    arm: bench.Arm


def _json(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def _atomic(path, raw):
    with NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        # Dashboard readers on Windows may briefly open the file without sharing delete.
        for retry in range(6):
            try:
                temporary.replace(path)
                break
            except PermissionError:
                if retry == 5:
                    raise
                time.sleep(0.03 * (retry + 1))
    finally:
        temporary.unlink(missing_ok=True)


def _write(path, value):
    _atomic(path, (_json(value) + "\n").encode("ascii"))


def _pin(path, raw):
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"resume binding changed: {path.name}")
    else:
        _atomic(path, raw)


@contextmanager
def _exclusive(lock_path):
    import msvcrt

    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+b") as stream:
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise ValueError(f"another benchmark coordinator owns {lock_path}") from exc
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def _plans(cases, seeds, arms, order, slot_count, manifest_digest):
    schedule, runs = [], []
    blocks = bench._ordered_blocks(cases, seeds, arms, order)
    if order and order["strategy"] == "counterbalance":
        first = blocks[0][2]
    else:
        first = None
    for block, (case, seed, assigned) in enumerate(blocks):
        wave, slot = divmod(block, slot_count)
        if first:
            # Cycle arm position separately on each physical core.
            offset = (wave + slot) % len(arms)
            assigned = first[offset:] + first[:offset]
        schedule.append({"case_id": case.id, "seed": seed, "arm_ids": [arm.id for arm in assigned], "cpu_slot": slot})
        for arm in assigned:
            identity = sha256(_json([manifest_digest, case.id, seed, arm.id]).encode("ascii")).hexdigest()
            runs.append(Run(len(runs) + 1, block, slot, identity, case, seed, arm))
    return blocks, schedule, runs


class Checkpoint:
    """SQLite owns completion. The two NDJSON ledgers are durable, rebuildable views."""

    def __init__(self, root):
        self.root = root
        self.db = sqlite3.connect(root / "checkpoint.sqlite3")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS attempts (
            run INTEGER NOT NULL, attempt INTEGER NOT NULL, start REAL NOT NULL,
            row TEXT, terminal INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(run, attempt))""")

    def location(self, index, attempt):
        return self.root / "runs" / f"{index:06d}" if attempt == 1 else self.root / "retries" / f"{index:06d}-{attempt}"

    def claim(self, run):
        previous, = self.db.execute("SELECT max(attempt) FROM attempts WHERE run=?", (run.index,)).fetchone()
        attempt = (previous or 0) + 1
        with self.db:
            self.db.execute("INSERT INTO attempts(run,attempt,start) VALUES(?,?,?)", (run.index, attempt, time.time()))
        return attempt

    def _rows(self, terminal=False):
        condition = "terminal=1" if terminal else "row IS NOT NULL"
        return [json.loads(raw) for raw, in self.db.execute(f"SELECT row FROM attempts WHERE {condition} ORDER BY rowid")]

    def rebuild(self):
        for name, rows in (("attempts.jsonl", self._rows()), ("runs.jsonl", self._rows(terminal=True))):
            _atomic(self.root / name, b"".join((_json(row) + "\n").encode("ascii") for row in rows))

    def finish(self, row, terminal, *, append=True):
        raw = _json(row)
        with self.db:
            updated = self.db.execute("UPDATE attempts SET row=?,terminal=? WHERE run=? AND attempt=? AND row IS NULL",
                                      (raw, int(terminal), row["run"], row["attempt"]))
            if updated.rowcount != 1:
                raise ValueError("attempt was already closed or never claimed")
        if append:
            paths = ("attempts.jsonl", "runs.jsonl") if terminal else ("attempts.jsonl",)
            for name in paths:
                with (self.root / name).open("ab", buffering=0) as stream:
                    stream.write((raw + "\n").encode("ascii"))
                    os.fsync(stream.fileno())

    def restore(self, runs):
        for index, attempt in self.db.execute("SELECT run,attempt FROM attempts WHERE row IS NULL").fetchall():
            run = runs[index - 1]
            receipt = self.location(index, attempt) / "result.json"
            if receipt.exists():
                row = json.loads(receipt.read_bytes())
                if (row["run_id"], row["run"], row["attempt"]) != (run.run_id, index, attempt):
                    raise ValueError("attempt receipt does not match its schedule")
                self.finish(row, row["status"] != "infrastructure_retry", append=False)
            else:
                self.finish(_failure(run, attempt, "interrupted", "no result receipt before coordinator exit"),
                            False, append=False)
        self.rebuild()
        return self._rows(terminal=True)


def _failure(run, attempt, status, diagnostic):
    wa = problem.waste_area_interval(run.case.problem, 0)
    return {"run": run.index, "run_id": run.run_id, "attempt": attempt, "block": run.block, "cpu_slot": run.slot,
            "case_id": run.case.id, "seed": run.seed, "arm_id": run.arm.id, "family": run.case.family,
            "split": run.case.split, "case_metadata": run.case.metadata, "mode": run.arm.mode,
            "problem_digest": run.case.problem.problem_digest, "input_sha256": run.case.problem.source_sha256,
            "status": status, "diagnostic": diagnostic, "n": 0, "verified_n": None, "verdict": None,
            "wa_lower_mm2": str(wa[0]), "wa_upper_mm2": str(wa[1]), "wall_seconds": 0.0,
            "cleanup_confirmed": True, "external_recheck_cleanup_confirmed": None, "deadline_met": False,
            "completed_utc": datetime.now(timezone.utc).isoformat()}


def _run(root, run, attempt, attempt_dir, budget, seconds, recheck, affinity, efficiency, retries_used, workers, active):
    try:
        row = bench._run_case(root, run.index, run.case, run.seed, run.arm,
                              budget | {"job_affinity_mask": affinity}, seconds,
                              recheck | {"affinity_mask": affinity}, attempt_dir=attempt_dir)
    except OSError as exc:
        # The runner already returns observed process failures. An exception
        # here can be a staging or storage error, so retain the attempt.
        row = _failure(run, attempt, "infrastructure_error", str(exc))
    row.update(run_id=run.run_id, attempt=attempt, block=run.block, cpu_slot=run.slot,
               workers_requested=workers, concurrent_invocations_at_admission=active,
               efficiency_class=efficiency, completed_utc=datetime.now(timezone.utc).isoformat())
    if row["status"] == "runner_error" and row.get("pid") is None and row["cleanup_confirmed"]:
        row["status"] = "infrastructure_error"
    if row["status"] == "infrastructure_error" and retries_used < 1:
        row["status"] = "infrastructure_retry"
    attempt_dir.mkdir(parents=True, exist_ok=True)
    _write(attempt_dir / "result.json", row)
    return row


def _status(terminal, total, cases, initial, start, elapsed_cpu, active, *, state):
    elapsed = max(time.monotonic() - start, 0.01)
    added = len(terminal) - initial
    rate = added * 3600 / elapsed
    complete_cases = sum(1 for key, count in cases[0].items() if count == cases[1][key])
    current = cpu_times()
    ticks = current[1] - elapsed_cpu[1]
    return {"status": state, "completed_runs": len(terminal), "planned_runs": total,
            "completed_inputs": complete_cases, "planned_inputs": len(cases[1]), "active_runs": active,
            "throughput_runs_hour_since_resume": rate, "eta_hours_since_resume": (total - len(terminal)) / rate if rate else None,
            "cpu_busy_percent_since_resume": 100 * (1 - (current[0] - elapsed_cpu[0]) / ticks) if ticks > 0 else None,
            "memory": memory_status(), "status_counts": Counter(row["status"] for row in terminal.values()),
            "updated_utc": datetime.now(timezone.utc).isoformat()}


def _execute(checkpoint, runs, slots, workers, budget, seconds, recheck, reserve, min_disk, session_seconds, acknowledge_cleanup):
    root = checkpoint.root
    done = {row["run"]: row for row in checkpoint.restore(runs)}
    if not acknowledge_cleanup and any(not row["cleanup_confirmed"] or row["external_recheck_cleanup_confirmed"] is False
                                       for row in done.values()):
        raise ValueError("a saved attempt has unconfirmed cleanup. Audit the process tree before resuming")
    counts = Counter(row["case_id"] for row in done.values()), Counter(run.case.id for run in runs)
    queues = [deque(run for run in runs if run.slot == slot and run.index not in done) for slot in range(len(slots))]
    used = Counter(index for index, in checkpoint.db.execute("SELECT run FROM attempts WHERE json_extract(row,'$.status')='infrastructure_retry'"))
    initial, started, host_cpu = len(done), time.monotonic(), cpu_times()
    cap = max(budget["job_memory_limit_bytes"], recheck["memory_bytes"])
    running = {}
    abort = False
    last_update = -float("inf")
    state = "running"
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="r07bench") as pool:
        while any(queues) or running:
            pausing = session_seconds is not None and time.monotonic() - started >= session_seconds
            state = "draining_cleanup_failure" if abort else "draining_session" if pausing else "running"
            available = memory_status()
            remaining_ram = min(available["available_bytes"], available["commit_available_bytes"])
            disk_ok = shutil.disk_usage(root).free >= min_disk
            if not abort and not pausing and disk_ok:
                busy = {run.slot for run in running.values()}
                for slot, queue in enumerate(queues):
                    if len(running) == workers or remaining_ram < reserve + (len(running) + 1) * cap:
                        break
                    if not queue or slot in busy:
                        continue
                    run = queue.popleft()
                    attempt = checkpoint.claim(run)
                    mask, efficiency = slots[slot]
                    future = pool.submit(_run, root, run, attempt, checkpoint.location(run.index, attempt),
                                         budget, seconds, recheck, mask, efficiency, used[run.index], workers, len(running) + 1)
                    running[future] = run
            if not abort and not pausing and not disk_ok:
                state = "waiting_disk"
            elif not abort and not pausing and not running and any(queues):
                state = "waiting_memory"
            if time.monotonic() - last_update >= 5:
                _write(root / "progress.json", _status(done, len(runs), counts, initial, started,
                                                       host_cpu, len(running), state=state))
                last_update = time.monotonic()
            if not running:
                if abort or pausing:
                    break
                time.sleep(2)
                continue
            finished, _ = wait(running, timeout=2, return_when=FIRST_COMPLETED)
            for future in finished:
                run = running.pop(future)
                row = future.result()
                retry = row["status"] == "infrastructure_retry"
                checkpoint.finish(row, not retry)
                if retry:
                    used[run.index] += 1
                    queues[run.slot].appendleft(run)
                else:
                    done[run.index] = row
                    counts[0][row["case_id"]] += 1
                if not row["cleanup_confirmed"] or row["external_recheck_cleanup_confirmed"] is False:
                    abort = True
    state = "aborted_cleanup_unconfirmed" if abort else "complete" if len(done) == len(runs) else "paused_session"
    return done, _status(done, len(runs), counts, initial, started, host_cpu, 0, state=state)


def run_benchmark(manifest, output, *, profile, workers, slots_count, core_class, host_lock,
                  reserve_bytes=1 << 30, min_disk_bytes=8 << 30, acknowledge_cleanup=False, session_seconds=None):
    manifest = manifest.resolve(strict=True)
    output = output.resolve()
    cores = topology()
    classes = sorted({core.efficiency_class for core in cores})
    tier = classes[-1] if core_class == "performance" else classes[0]
    eligible = [core for core in cores if core.efficiency_class == tier]
    if not 1 <= workers <= slots_count <= len(eligible) or core_class not in ("performance", "efficiency"):
        raise ValueError(f"requested slots/workers exceed {len(eligible)} physical cores of one Windows efficiency class")
    if profile not in ("controlled", "throughput") or (profile == "controlled" and workers != 1):
        raise ValueError("controlled measurements require one active invocation")
    slots = [(core.one_thread, core.efficiency_class) for core in eligible[:slots_count]]
    with _exclusive(host_lock.resolve()), _exclusive(output / ".coordinator.lock"):
        progress = output / "progress.json"
        if progress.exists() and json.loads(progress.read_bytes())["status"] == "aborted_cleanup_unconfirmed" and not acknowledge_cleanup:
            raise ValueError("prior cleanup failure requires a fresh process-tree audit before resuming")
        raw = manifest.read_bytes()
        data, seeds, cases, arms, budget, seconds, recheck = bench._read_manifest(raw, manifest.parent)
        if budget["job_affinity_mask"] is not None or budget["job_memory_limit_bytes"] is None:
            raise ValueError("parallel manifest requires an explicit memory limit and no fixed job affinity")
        dig = sha256(raw).hexdigest()
        blocks, schedule, runs = _plans(cases, seeds, arms, data.get("order"), slots_count, dig)
        code = bench._code_provenance(data.get("code_commit"))
        if code["r07_source_dirty"] is not False:
            raise ValueError("parallel campaign requires an observed clean harness checkout")
        bound_profile = {"profile": profile, "core_class": core_class, "slots": slots,
                         "reserve_bytes": reserve_bytes, "minimum_free_disk_bytes": min_disk_bytes,
                         "order_version": "counterbalanced-per-slot-v1"}
        provenance = {"version": 1, "manifest_path": str(manifest), "manifest_sha256": dig, "dataset": data["dataset"],
                      "setup": data["setup"], "budget": budget, "external_recheck_budget": recheck,
                      "solver_seconds": seconds, "contract": problem.CONTRACT_VERSION, "model_id": verifier.MODEL_ID,
                      "verifier_version": verifier.VERIFIER_VERSION, "planned_runs": len(runs), "platform": platform.platform(),
                      "python_executable_sha256": bench._hash_file(Path(sys.executable)), "runtime_profile": bound_profile,
                      "arms": [{**asdict(arm), "cwd": str(arm.cwd) if arm.cwd is not None else None} for arm in arms], **code}
        # Auto-pin unpinned case contents so a resumed run cannot silently change input.
        if any("sha256" not in record for record in data["cases"]):
            provenance["input_sha256_by_case"] = {case.id: case.problem.source_sha256 for case in cases}
        schedule_raw = (_json(schedule) + "\n").encode("ascii")
        provenance["schedule_sha256"] = sha256(schedule_raw).hexdigest()
        _pin(output / "manifest.json", raw)
        _pin(output / "schedule.json", schedule_raw)
        _pin(output / "provenance.json", (_json(provenance) + "\n").encode("ascii"))
        checkpoint = Checkpoint(output)
        try:
            done, summary = _execute(checkpoint, runs, slots, workers, budget, seconds, recheck,
                                     reserve_bytes, min_disk_bytes, session_seconds, acknowledge_cleanup)
            _write(output / "progress.json", summary)
            scores = {}
            for row in done.values():
                scores.setdefault((row["case_id"], row["seed"]), {})[row["arm_id"]] = {
                    key: row[key] for key in ("run", "status", "n", "wa_lower_mm2", "wa_upper_mm2")
                }
            _write(output / "matched-quality.json", bench._matched_quality(blocks, arms, scores))
            _write(output / "summary.json", summary)
            names = {case.id: case.path.name for case in cases}
            with (output / "results.csv").open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=bench.TEAM_RESULT_FIELDS)
                writer.writeheader()
                for _, row in sorted(done.items()):
                    writer.writerow(bench.readable_result(row, names[row["case_id"]], budget["wall_seconds"]))
            return summary
        finally:
            checkpoint.db.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("manifest", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--profile", choices=("controlled", "throughput"), required=True)
    cli.add_argument("--workers", type=int, required=True)
    cli.add_argument("--slots", type=int, required=True)
    cli.add_argument("--core-class", choices=("performance", "efficiency"), default="performance")
    cli.add_argument("--host-lock", type=Path, required=True)
    cli.add_argument("--acknowledge-cleanup-audit", action="store_true")
    cli.add_argument("--session-seconds", type=float, help="stop admitting new runs after this elapsed interval and drain")
    args = cli.parse_args()
    if args.session_seconds is not None and not 0 < args.session_seconds < float("inf"):
        cli.error("session-seconds must be positive and finite")
    summary = run_benchmark(args.manifest, args.output, profile=args.profile, workers=args.workers,
                            slots_count=args.slots, core_class=args.core_class, host_lock=args.host_lock,
                            acknowledge_cleanup=args.acknowledge_cleanup_audit, session_seconds=args.session_seconds)
    print(_json(summary), flush=True)
    return 0 if summary["status"] in ("complete", "paused_session") else 2


if __name__ == "__main__":
    raise SystemExit(main())
