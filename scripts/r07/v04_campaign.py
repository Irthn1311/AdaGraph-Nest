'''Reproducible stages and freeze for the v0.4 Windows campaign.'''

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

from adagraph_nest.r07.benchmark import run_benchmark

ENGINES = ("D6", "D0", "D4", "D5", "D2", "D3", "D1")
E0_V03_ORDER = ("D0", "D6", "D2", "D4", "D3", "D1", "D5")
SHA_BACKEND_D2 = "43062ab1acda30b605fb406e0318a6a2eee1dbb0"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def records(path):
    return [json.loads(line) for line in path.read_bytes().splitlines() if line]


def register(path, expected_split):
    rows = read(path)
    if isinstance(rows, dict):
        rows = rows["cases"]
    for row in rows:
        row["input"] = str((path.parent / row["input"]).resolve())
        if row["split"] != expected_split or digest(Path(row["input"])) != row["sha256"]:
            raise ValueError(f"wrong split or digest for {row['id']}")
    return rows


def keyed(rows, names):
    by_name = {row["id"]: row for row in rows}
    return [by_name[name] for name in names]


def unique_jobs(rows):
    seen = set()
    for row in rows:
        group = row["metadata"].get("source_job", row["id"])
        key = (row["family"], group)
        if key not in seen:
            seen.add(key)
            yield row


class Campaign:
    def __init__(self, root, stage):
        self.root = root
        self.stage = stage
        self.stage.mkdir(parents=True, exist_ok=True)
        self.commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        self.d2 = next((root / "backends/packingsolver" / SHA_BACKEND_D2).rglob("packingsolver_irregular.exe"))
        self.d3 = root / "environments/w4-backends/.venv/Scripts/python.exe"
        self.d3_module = next((self.d3.parents[1] / "Lib/site-packages/spyrrow").glob("*.pyd"))
        self.v03 = root / "experiments/I6-I7-R07/data"
        self.model = stage / "frozen-decision-model.json"

    def arm(self, name, engines=ENGINES, *, policy="E0", sharing="off", slice_seconds=3.2, flags=()):
        argv = [sys.executable, "-m", "adagraph_nest.r07.solve", "{input}", "--seconds", "{seconds}",
                "--seed", "{seed}", "--work-dir", "{work_dir}", "--job-memory-mib", "512",
                "--anytime", "--policy", policy, "--action-seconds", str(slice_seconds), "--sharing", sharing]
        argv += (["--engine", engines[0]] if len(engines) == 1 else ["--engines", ",".join(engines)])
        artifacts = []
        if "D2" in engines:
            argv.extend(("--d2-path", str(self.d2)))
            artifacts.append(self.d2)
        if "D3" in engines:
            argv.extend(("--d3-path", str(self.d3)))
            artifacts.extend((self.d3, self.d3_module))
        if policy in {"E3", "E4"}:
            argv.extend(("--policy-model", str(self.model)))
            artifacts.append(self.model)
        return {"id": name, "mode": "anytime", "argv": argv + list(flags),
                "artifacts": {str(path): digest(path) for path in artifacts}}

    def run(self, name, cases, arms, wall, seeds, purpose):
        manifest_path = self.stage / f"{name}.json"
        if list(cases):
            manifest = {
                "version": 1, "dataset": "R0.7 normalized competition and external provenance registers",
                "dataset_metadata": {"protocol": purpose},
                "setup": {"cache_policy": "Fresh scratch, shared OS cache, seed-block counterbalance", "host_conditions": "Serial Windows jobs with a common logical CPU and memory cap", "split_notes": "Development and new holdout are separate registers"},
                "code_commit": self.commit, "wall_seconds": wall,
                "solver_seconds": wall - (2.0 if wall >= 30 else 0.75),
                "cleanup_reserve_seconds": 0.35, "job_memory_limit_bytes": 768 << 20,
                "job_affinity_mask": 1, "sample_working_set": wall >= 30, "recheck_seconds": 12, "recheck_memory_limit_bytes": 384 << 20,
                "order": {"strategy": "counterbalance", "seed": 187},
                "seeds": list(seeds), "cases": list(cases), "arms": arms,
            }
            write(manifest_path, manifest)
            print(name, len(cases) * len(arms) * len(seeds), "planned", flush=True)
            result = run_benchmark(manifest_path, self.stage / f"{name}-results")
            print(name, result["completed_runs"], result["status"], flush=True)
            if result["status"] != "complete":
                raise RuntimeError(f"cleanup gate stopped {name}")

    def development(self):
        return register(self.v03 / "development-cases.json", "development")

    def contest(self):
        registry = self.stage / "contest-development-local.json"
        return register(registry, "development") if registry.exists() else []

    def collection(self, span):
        dev = self.development()
        rows = list(unique_jobs(dev))
        if span == 9:
            plan = [self.arm("E2-explore", policy="E2", sharing="on", slice_seconds=2.9,
                             flags=("--exploration-rate", "0.70"))]
            seeds = (117, 179)
        else:
            plan = [self.arm("E2-explore-own", policy="E2", sharing="own", slice_seconds=4.8,
                             flags=("--exploration-rate", "0.50"))]
            seeds = (251,)
        self.run(f"exploration-{span}", rows, plan, span, seeds,
                 "development only; one kit per documented job; exploration probability fixed")

    def screen(self, *, short):
        cases = keyed(self.development(), ("gardeyn1-kit01", "gardeyn2-kit01", "gardeyn7-kit01", "gardeyn8-kit02"))
        cases += self.contest()[:2]
        external = self.stage / "data/development-cases.json"
        if external.exists():
            cases += list(unique_jobs(register(external, "development")))[:2]
        d6 = ("D6",)
        ils = ("--d6-variant", "ils")
        new_budget = ("--runtime-profile", "measured")
        raw = [self.arm(f"D{i}-base", (f"D{i}",)) for i in range(7)]
        raw += [self.arm("D6-warm", d6, sharing="own"), self.arm("D6-ils", d6, flags=ils),
                self.arm("D6-grid", d6, flags=("--d6-variant", "grid")),
                self.arm("D6-ils-warm", d6, sharing="own", flags=ils),
                self.arm("E0-cold", E0_V03_ORDER), self.arm("E0-cold-D6-first"), self.arm("E0-shared", sharing="on"),
                self.arm("E1-cold", policy="E1"), self.arm("E1-shared", policy="E1", sharing="on")]
        if short:
            self.run("screen-short", cases, raw, 9, (131, 197), "development engine and share matrix")
            return
        variants = [
            self.arm("D6-base", d6, slice_seconds=5.5),
            self.arm("D6-ils-warm", d6, sharing="own", slice_seconds=5.5, flags=ils),
            self.arm("E0-cold", slice_seconds=5.5),
            self.arm("E1-shared", policy="E1", sharing="on", slice_seconds=5.5),
            self.arm("D6-D4", ("D6", "D4"), sharing="on", slice_seconds=5.5),
            self.arm("D5-compact", ("D5",), slice_seconds=5.5, flags=("--d5-search", "compact")),
            self.arm("D6-D5", ("D6", "D5"), sharing="on", slice_seconds=5.5, flags=("--d5-search", "quorum")),
            self.arm("D6-D4-D5-rank", ("D6", "D4", "D5"), sharing="on", slice_seconds=5.5,
                     flags=("--d5-search", "quorum", "--source-ranking", "pose_space")),
            self.arm("D6-measured", d6, slice_seconds=5.5, flags=new_budget),
            self.arm("D6-measured-slicing", d6, slice_seconds=5.5,
                     flags=new_budget + ("--slice-profile", "adaptive")),
        ]
        self.run("screen-medium", cases, variants, 18, (211,), "development runtime and hybrid matrix")

    def fit(self):
        groups = {"version": 1, "families": {
            "garment": "train", "almacam-metalworking-shipbuilding": "calibration",
        }}
        families = self.stage / "learning-families.json"
        write(families, groups)
        subprocess.run([sys.executable, "-m", "adagraph_nest.r07.learning", "--families", str(families),
                        "--harness-dir", str(self.stage / "exploration-9-results"),
                        "--harness-dir", str(self.stage / "exploration-15-results"),
                        "--output", str(self.model)], check=True)

    def learned(self):
        cases = keyed(self.development(), ("gardeyn2-kit02", "gardeyn8-kit01"))
        raw = [self.arm("D6-base", ("D6",), slice_seconds=2.6), self.arm("E0-cold", slice_seconds=2.6)]
        for menu, action_flags in ((ENGINES, ()), (("D6", "D0", "D2"), ())):
            for policy in ("E1", "E3", "E4"):
                name = "broad" if menu == ENGINES else "reduced"
                raw.append(self.arm(f"{policy}-{name}", menu, policy=policy, slice_seconds=2.6,
                                    flags=action_flags))
        self.run("learned", cases, raw, 15, (263, 307), "paired learned and rules; restricted menu is exploratory")

    def diagnostics(self):
        cases = keyed(self.development(), ("gardeyn1-kit01", "gardeyn8-kit02"))
        flags = ("--phase-profile",)
        raw = [self.arm("D6-base", ("D6",), sharing="own", slice_seconds=5.0, flags=flags),
               self.arm("D6-ils", ("D6",), sharing="own", slice_seconds=5.0,
                        flags=flags + ("--d6-variant", "ils")),
               self.arm("D6-measured", ("D6",), sharing="own", slice_seconds=5.0,
                        flags=flags + ("--runtime-profile", "measured"))]
        self.run("pipeline-profile", cases, raw, 15, (127,), "diagnostic overhead belongs to these runs")

    def long_development(self):
        cases = keyed(self.development(), ("gardeyn4-kit01", "gardeyn8-kit02"))
        raw = [self.arm("D6-base", ("D6",), slice_seconds=10.5),
               self.arm("D6-measured", ("D6",), slice_seconds=10.5,
                        flags=("--runtime-profile", "measured")),
               self.arm("E0-cold", slice_seconds=10.5)]
        self.run("development-120", cases, raw, 120, (349,), "elapsed and quality under 120 second cap")

    def freeze(self, holdout_path):
        names = ("screen-medium", "development-120")
        evidence = {name: self.stage / f"{name}-results/runs.jsonl" for name in names}
        medium, _ = (records(evidence[name]) for name in names)
        def best_delta(rows, base, names):
            blocks = {(r["case_id"], r["seed"]): Fraction(r["wa_upper_mm2"])
                      for r in rows if r["arm_id"] == base}
            score = defaultdict(Fraction)
            eligible = set(names)
            counts = Counter()
            for r in rows:
                if r["arm_id"] in eligible:
                    if r["status"] != "valid":
                        eligible.discard(r["arm_id"])
                    else:
                        score[r["arm_id"]] += Fraction(r["wa_upper_mm2"]) - blocks[r["case_id"], r["seed"]]
                        counts[r["arm_id"]] += 1
            return min((a for a in eligible if counts[a] == len(blocks)), key=lambda a: (score[a], a))
        candidate = best_delta(medium, "D6-base", ("D6-measured", "D6-measured-slicing", "D6-ils-warm",
                                                  "E1-shared", "D6-D4", "D6-D5", "D6-D4-D5-rank"))
        indexed = {r["id"]: r for r in read(self.stage / "screen-medium.json")["arms"]}
        raw = [self.arm("D6-base", ("D6",), slice_seconds=7.5),
               self.arm("E0-cold", E0_V03_ORDER, slice_seconds=7.5)]
        selected = indexed[candidate]
        selected["argv"][selected["argv"].index("--action-seconds") + 1] = "7.5"
        raw.append(selected)
        freeze = {"code_commit": self.commit, "dataset_register_sha256": digest(holdout_path),
                  "development_ledgers": {name: digest(path) for name, path in evidence.items()},
                  "rule": "lowest total WA difference vs D6-base among designated medium mechanism arms, all paired valid",
                  "development_only_selection": candidate, "arms": raw,
                  "seeds": [397, 419], "wall_budgets": [30, 60, 120],
                  "selection_120": "lexically first case per family; all registered jobs at 30 and 60",
                  "method": "per input and seed paired n/WA; stratify and cluster on upstream jobs; one registered kit per job"}
        write(self.stage / "holdout-freeze.json", freeze)

    def holdout(self, holdout_path):
        frozen = read(self.stage / "holdout-freeze.json")
        if frozen["code_commit"] != self.commit or frozen["dataset_register_sha256"] != digest(holdout_path):
            raise ValueError("frozen commit/register drift")
        cases = list(unique_jobs(register(holdout_path, "heldout")))
        if len(cases) < 2:
            raise ValueError("holdout requires distinct source jobs")
        one_per_family = {}
        for case in sorted(cases, key=lambda row: row["id"]):
            one_per_family.setdefault(case["family"], case)
        for wall in frozen["wall_budgets"]:
            cohort = list(one_per_family.values()) if wall == 120 else cases
            self.run(f"holdout-{wall}", cohort, frozen["arms"], wall, frozen["seeds"],
                     "frozen independent jobs and seeds; independent reference verifier")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--holdout-register", type=Path)
    parser.add_argument("phase", choices=("collect-short", "collect-medium", "fit", "screen-short", "screen-medium", "learned", "profile",
                                          "development-120", "freeze", "holdout"))
    args = parser.parse_args()
    campaign = Campaign(args.workspace.resolve(), args.stage.resolve())
    tasks = {"collect-short": lambda: campaign.collection(9), "collect-medium": lambda: campaign.collection(15),
             "fit": campaign.fit, "screen-short": lambda: campaign.screen(short=True),
             "screen-medium": lambda: campaign.screen(short=False),
             "learned": campaign.learned, "profile": campaign.diagnostics,
             "development-120": campaign.long_development, "freeze": lambda: campaign.freeze(args.holdout_register),
             "holdout": lambda: campaign.holdout(args.holdout_register)}
    tasks[args.phase]()


if __name__ == "__main__":
    main()
