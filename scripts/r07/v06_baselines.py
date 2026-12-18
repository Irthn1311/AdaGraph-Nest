"""Pin both v0.5 controls and advance the full official cohort under one host lock."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

from adagraph_nest.r07.v06_host import inventory, topology
from adagraph_nest.r07.v06_parallel import _write, run_benchmark


V05 = "ba630ae97360f7f06408279556d50966df4f6d84"
V05_LADDER = "79bc0d62ad01653a92b1d95cce069514070918da80c8a8e48cff2cbe80ba2819"
SEED = 10601


def digest(path):
    with path.open("rb") as stream:
        sha = sha256()
        for block in iter(lambda: stream.read(1 << 20), b""):
            sha.update(block)
    return sha.hexdigest()


def ledger(path):
    return [json.loads(line) for line in (path / "runs.jsonl").read_bytes().splitlines()]


class Campaign:
    def __init__(self, workspace, stage):
        self.root = workspace
        self.stage = stage
        self.repository = Path(__file__).resolve().parents[2]
        self.host_lock = workspace / "experiments/v06-benchmark.lock"
        self.v05_checkout = workspace / "worktrees/v05-integration"
        if self.git(self.v05_checkout, "rev-parse", "HEAD") != V05 or self.git(self.v05_checkout, "status", "--porcelain"):
            raise ValueError("v0.5 baseline must use its clean implementation checkpoint")
        self.commit = self.git(self.repository, "rev-parse", "HEAD")
        ledger_path = workspace / "experiments/V05/data/official-enriched/official-all-ranked.json"
        self.cases = json.loads(ledger_path.read_bytes())
        actual = {record["id"] for record in self.cases}
        if len(self.cases) != 1000 or actual != {f"set_{n:06d}" for n in range(1000)}:
            raise ValueError("full official register must contain the exact 1,000 input identifiers")
        for record in self.cases:
            record["input"] = str((ledger_path.parent / record["input"]).resolve(strict=True))
            if record["split"] != "development":
                raise ValueError("the official cohort is development")
        self.backend = next((workspace / "backends/packingsolver" / "43062ab1acda30b605fb406e0318a6a2eee1dbb0").rglob("packingsolver_irregular.exe"))
        self.ladder = workspace / "experiments/V05/v05_packing_ladder.py"
        if digest(self.ladder) != V05_LADDER:
            raise ValueError("original quota ladder file digest differs")
        self.stage.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def git(path, *args):
        return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()

    def controls(self):
        directory = self.repository / "scripts/r07"
        solver = directory / "v05_pinned_solver.py"
        ladder = directory / "v06_pinned_ladder.py"
        same = ["{input}", "--seconds", "{seconds}", "--seed", "{seed}", "--work-dir", "{work_dir}"]
        return [{"id": "v05-certified-d6", "mode": "anytime", "argv": [sys.executable, str(solver), str(self.v05_checkout), V05,
                 *same, "--anytime", "--engine", "D6", "--policy", "E0", "--sharing", "own", "--d6-variant", "ils",
                 "--bound-profile", "certified", "--action-seconds", "7.5"], "artifacts": {str(solver): digest(solver)}},
                {"id": "v05-quota-ladder", "mode": "external", "argv": [sys.executable, str(ladder), str(self.v05_checkout), V05,
                 str(self.ladder), *same, "--backend-path", str(self.backend)],
                 "artifacts": {str(path): digest(path) for path in (ladder, self.ladder, self.backend)}}]

    def manifest(self, name, cases, arms, wall, *, seeds=(SEED,), dataset="IT Hackathon official training"):
        out = self.stage / f"{name}.json"
        data = {"version": 1, "dataset": dataset, "code_commit": self.commit,
                "wall_seconds": wall, "solver_seconds": wall - (2 if wall >= 30 else 0.75),
                "cleanup_reserve_seconds": 0.35, "job_memory_limit_bytes": 768 << 20, "sample_working_set": True,
                "recheck_seconds": 16, "recheck_memory_limit_bytes": 384 << 20,
                "dataset_metadata": {"phase": name, "pinned_baseline": V05}, "seeds": list(seeds),
                "setup": {"cache_policy": "shared Windows filesystem cache; fresh run directory per attempt",
                          "host_conditions": "equivalent Windows physical cores, one logical CPU per process tree",
                          "split_notes": "frozen independent jobs" if all(case["split"] == "heldout" for case in cases)
                          else "development, with reserved external holdout excluded"},
                "order": {"strategy": "counterbalance", "seed": 10613}, "cases": cases, "arms": arms}
        if out.exists():
            if json.loads(out.read_bytes()) != data:
                raise ValueError(f"existing manifest differs: {out.name}")
        else:
            _write(out, data)
        return out

    def run(self, manifest, name, workers, slots, *, controlled=False, session=None):
        start = monotonic()
        destination = self.stage / name
        summary = run_benchmark(manifest, destination, profile="controlled" if controlled else "throughput",
                                workers=workers, slots_count=slots, core_class="performance", host_lock=self.host_lock,
                                session_seconds=session)
        if summary["status"] not in ("complete", "paused_session"):
            raise RuntimeError(f"{name} closed with {summary['status']}")
        return summary, monotonic() - start

    def calibrate(self):
        cores = topology()
        high = max(core.efficiency_class for core in cores)
        slots = sum(core.efficiency_class == high for core in cores)
        slots = min(slots, 8)
        _write(self.stage / "host-inventory.json", inventory())
        choice_file = self.stage / "operating-point.json"
        if choice_file.exists():
            return json.loads(choice_file.read_bytes())
        levels = sorted({1, *[level for level in (2, 4, 6, 8, slots) if level <= slots]})
        cases = self.cases[:max(8, slots)]
        frozen = self.manifest("calibration", cases, self.controls(), 12)
        results = []
        baseline = None
        for level in levels:
            phase = f"calibration-p{level}"
            path = self.stage / phase
            receipt = path / "calibration-observation.json"
            if receipt.exists():
                measured = json.loads(receipt.read_bytes())
            else:
                summary, elapsed = self.run(frozen, phase, level, level, controlled=level == 1)
                measured = {"seconds": elapsed, "hardware_status": summary["memory"],
                            "throughput_runs_hour": summary["throughput_runs_hour_since_resume"]}
                _write(receipt, measured)
            rows = ledger(path)
            if baseline is None:
                baseline = {(row["case_id"], row["seed"], row["arm_id"]): row for row in rows}
            wa = sum(Fraction(row["wa_upper_mm2"]) for row in rows)
            original_wa = sum(Fraction(baseline[row["case_id"], row["seed"], row["arm_id"]]["wa_upper_mm2"]) for row in rows)
            kits = sum(row["n"] for row in rows)
            original_kits = sum(baseline[row["case_id"], row["seed"], row["arm_id"]]["n"] for row in rows)
            valid_all = all(row["status"] == "valid" and row["deadline_met"] and row["cleanup_confirmed"] for row in rows)
            ratio = float((wa - original_wa) / original_wa) if original_wa else float(wa != 0)
            results.append({"workers": level, "slots": level, "kits": kits, "wa_mm2": str(wa),
                            "wa_relative_change": ratio, "eligible": valid_all and ratio <= 0.03 and kits >= 0.95 * original_kits,
                            "runs": len(rows), **measured})
        eligible = [row for row in results if row["eligible"]]
        if not eligible:
            raise RuntimeError("resource calibration did not produce an eligible profile")
        selected = max(eligible, key=lambda row: (row["throughput_runs_hour"], -row["workers"]))
        point = {"scope": "development topology calibration, not algorithm performance", "measured": results,
                 "selected": selected, "criterion": "same CPU class, all valid, <=3% WA increase and <=5% kits decrease"}
        _write(choice_file, point)
        return point

    def baseline(self, batch_seconds):
        selected = self.calibrate()["selected"]
        workers, slots = selected["workers"], selected["slots"]
        phases = [(self.manifest("full120-v05-baselines", self.cases, self.controls(), 120), "full120-baselines"),
                  (self.manifest("full-screen-v05-baselines", self.cases, self.controls(), 15), "screen-baselines")]
        while phases:
            remaining = []
            for manifest, name in phases:
                if (self.stage / "pause-baselines.request").exists():
                    print("Pause requested. All admitted invocation receipts are durable.", flush=True)
                    return
                path = self.stage / name / "summary.json"
                if path.exists() and json.loads(path.read_bytes())["status"] == "complete":
                    continue
                summary, _ = self.run(manifest, name, workers, slots, session=batch_seconds)
                print(name, summary["completed_runs"], summary["planned_runs"], summary["status"], flush=True)
                if summary["status"] != "complete":
                    remaining.append((manifest, name))
            phases = remaining


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path)
    cli.add_argument("stage", type=Path)
    cli.add_argument("--calibrate-only", action="store_true")
    cli.add_argument("--batch-seconds", type=float, default=600)
    args = cli.parse_args()
    if not 0 < args.batch_seconds < float("inf"):
        cli.error("batch-seconds must be finite and positive")
    campaign = Campaign(args.workspace.resolve(), args.stage.resolve())
    if args.calibrate_only:
        print(json.dumps(campaign.calibrate()), flush=True)
    else:
        campaign.baseline(args.batch_seconds)


if __name__ == "__main__":
    main()
