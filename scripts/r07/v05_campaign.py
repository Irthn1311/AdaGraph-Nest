"""Serial v0.5 screening, protocol freezes and fair external-solver comparisons."""

import argparse
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys

from adagraph_nest.r07.benchmark import run_benchmark
from v04_campaign import Campaign, digest, read, records, register, write


BASE = "177379fd930fc094dcde20cd54bac3400ded65f4"
CONTROLS = ("v04-ils-warm", "v04-ils-cold", "v04-d6-base", "v04-static-cold")
V04_ORDER = ("D0", "D6", "D2", "D4", "D3", "D1", "D5")
VARIANTS = ("opportunity", "guided", "restart", "combined")


class ResultFirst(Campaign):
    def __init__(self, root, stage):
        super().__init__(root, stage)
        self.repository = Path.cwd()
        self.baseline = root / "worktrees/r07-integration"
        self.model = self.stage / "decision-model.json"
        self.source = self.repository / "src"
        self.sparrow = root / "backends/sparrow-v0.3.0/target/release/sparrow.exe"
        self.sparrow_lock = root / "backends/sparrow-v0.3.0/Cargo.lock"
        self.external_variants = ("packing-knapsack", "spyrrow-strip", "sparrow-strip", "sparrow-bootstrap")

    def pinned(self, name, engines, *, sharing="off", slice_seconds=7.5, flags=()):
        arm = self.arm(name, tuple(engines), sharing=sharing, slice_seconds=slice_seconds, flags=flags)
        launcher = self.repository / "scripts/r07/v05_pinned_solver.py"
        arm["argv"][1:3] = [str(launcher), str(self.baseline), BASE]
        arm["artifacts"][str(launcher)] = digest(launcher)
        return arm

    def external(self, name, mode):
        if mode.startswith("sparrow-"):
            argv = [sys.executable, "-m", "adagraph_nest.r07.v05_sparrow", "{input}", "--seconds", "{seconds}",
                    "--seed", "{seed}", "--work-dir", "{work_dir}", "--native-profile",
                    mode.removeprefix("sparrow-"), "--backend-path", str(self.sparrow)]
            return {"id": name, "mode": "external", "argv": argv,
                    "artifacts": {str(path): digest(path) for path in (self.sparrow, self.sparrow_lock)}}
        argv = [sys.executable, "-m", "adagraph_nest.r07.v05_external", "{input}",
                "--seconds", "{seconds}", "--seed", "{seed}", "--work-dir", "{work_dir}",
                "--mode", mode]
        backend = self.d2 if mode.startswith("packing") else self.d3
        argv.extend(("--backend-path", str(backend)))
        artifacts = [backend]
        if backend == self.d3:
            artifacts.append(self.d3_module)
        return {"id": name, "mode": "external", "argv": argv,
                "artifacts": {str(p): digest(p) for p in artifacts}}

    def restricted(self):
        factory = self.root / "backends/shadoks-CGSHOP2024/python/factory.py"
        arm = {"id":"shadoks-python-translation-only","mode":"external",
               "argv":[sys.executable,"-m","adagraph_nest.r07.v05_shadoks","{input}",
                       "--seconds","{seconds}","--seed","{seed}","--work-dir","{work_dir}",
                       "--factory",str(factory)],
               "artifacts":{str(p):digest(p) for p in factory.parent.glob("*.py")}}
        cases = self.official()[:4]
        self.phase("restricted-translational",cases,[arm,self.dev_arms(5.0)[0]],14,(659,661),
                   "Translation-only Shadoks proof of applicability under true output verification. Its restricted search domain excludes ranking admission.")

    def fixed(self):
        cases = [{**row,"target_k":2} for row in self.official()[1:5]]
        comparator = {"id":"packing-fixed-direct", "mode":"fixed",
                      "argv":[sys.executable,"-m","adagraph_nest.r07.v05_external","{input}","--seconds","{seconds}",
                              "--seed","{seed}","--work-dir","{work_dir}","--mode","packing-fixed",
                              "--target-k","{target_k}","--backend-path",str(self.d2)],
                      "artifacts":{str(self.d2):digest(self.d2)}}
        def worker(name, engine, native=()):
            argv=[sys.executable,"-m","adagraph_nest.r07.solve","{input}","--engine",engine,
                  "--seconds","{seconds}","--seed","{seed}","--work-dir","{work_dir}","--target-k","{target_k}"]
            return {"id":name,"mode":"fixed","argv":argv+list(native),
                    "artifacts":{str(self.d2):digest(self.d2)} if engine=="D2" else {}}
        self.phase("fixed-feasibility",cases,[comparator,worker("packing-fixed-integrated","D2",("--d2-path",str(self.d2))),
                   worker("packing-fixed-slack","D2",("--d2-path",str(self.d2),"--native-profile","slack","--d2-verifier-fallback")),
                   worker("d6-ils-fixed","D6",("--d6-variant","ils"))],12,(653,),
                   "Same fixed target and scorer; exact native solver time and adapter measured separately")

    def native_standalone(self, seconds):
        return [self.arm("D2-integrated", ("D2",), slice_seconds=seconds),
                self.arm("D3-integrated", ("D3",), slice_seconds=seconds)]

    def dev_arms(self, horizon):
        return [
            self.pinned(CONTROLS[0], ("D6",), sharing="own", slice_seconds=horizon, flags=("--d6-variant", "ils")),
            self.pinned(CONTROLS[1], ("D6",), slice_seconds=horizon, flags=("--d6-variant", "ils")),
            self.pinned(CONTROLS[2], ("D6",), slice_seconds=horizon),
            self.pinned(CONTROLS[3], V04_ORDER, slice_seconds=horizon),
        ]

    def candidate(self, label, variant, horizon, *, sharing="own", flags=(), policy="E0"):
        return self.arm(label, ("D6",), policy=policy, sharing=sharing, slice_seconds=horizon,
                        flags=("--d6-variant", variant, *flags))

    def official(self):
        return register(self.stage / "data/official-development.json", "development")

    def supplemental(self):
        path = self.stage / "data/external-development.json"
        if path.is_file():
            return register(path, "development")
        return self.development()[::4][:2]

    def phase(self, name, cases, arms, wall, seeds, purpose):
        if not cases or not arms:
            raise ValueError("cannot measure an empty phase")
        spec = {
            "version": 1, "dataset": "exact R07 contest training and licensed registered external jobs",
            "dataset_metadata": {"protocol": purpose, "baseline_commit": BASE},
            "setup": {
                "cache_policy": "Shared OS cache; fresh scratch and balanced arm order",
                "host_conditions": "Serial local Windows jobs; equal affinity, memory and wall cap",
                "split_notes": "Development selection uses no holdout results",
            },
            "wall_seconds": wall, "solver_seconds": wall - (2 if wall >= 30 else 0.75),
            "code_commit": self.commit, "cleanup_reserve_seconds": 0.35,
            "job_affinity_mask": 1, "job_memory_limit_bytes": 768 << 20,
            "sample_working_set": wall >= 30, "recheck_seconds": 16, "recheck_memory_limit_bytes": 384 << 20,
            "order": {"strategy": "counterbalance", "seed": 12289},
            "seeds": list(seeds), "cases": list(cases), "arms": arms,
        }
        path = self.stage / f"{name}.json"
        write(path, spec)
        print(name, len(cases) * len(arms) * len(seeds), "planned", flush=True)
        outcome = run_benchmark(path, self.stage / f"{name}-results")
        print(name, outcome["completed_runs"], outcome["status"], flush=True)
        if outcome["status"] != "complete":
            raise RuntimeError(f"{name} stopped: {outcome['status']}")

    def competitive(self):
        cases = self.official()[0:10:2] + self.official()[9:10] + self.supplemental()[:2]
        arms = [*self.dev_arms(5.0), *self.native_standalone(5.0),
                *[self.external(f"external-{mode}", mode) for mode in self.external_variants]]
        self.phase("competitive-short", cases, arms, 14, (667, 691),
                   "Exploratory common-constraint complete-kit comparison. Native raw objectives are audited separately.")

    def native_replay(self):
        original = read(self.stage / "competitive-short.json")
        modes = ("packing-knapsack", "spyrrow-strip", "sparrow-strip", "sparrow-bootstrap")
        arms = [self.dev_arms(5.0)[0], *[self.external(f"external-{mode}", mode) for mode in modes],
                self.arm("D3-retained-slack", ("D3",), slice_seconds=5.0,
                         flags=("--native-profile", "slack", "--d3-retained-crop"))]
        self.phase("native-replay", original["cases"], arms, original["wall_seconds"], original["seeds"],
                   "Matched rerun after preserving complete native snapshots and budgeting Spyrrow startup."
                   " The pre-fix ledger remains available for diagnosis.")

    def mechanism(self):
        cases = self.official()[:6] + self.supplemental()[:2]
        arms = [*self.dev_arms(4.7),
                *[self.candidate(f"d6-{variant}", variant, 4.7) for variant in VARIANTS],
                self.candidate("d6-certified-ils","ils",4.7,flags=("--bound-profile","certified"))]
        self.phase("mechanisms", cases, arms, 12, (701, 743),
                   "Paired algorithm ablation and pinned v0.4 controls")

    def geometry_screen(self):
        cases = register(self.stage / "data/official-enriched/official-geometry-screen.json", "development")
        names = self.ranking(("mechanisms",), tuple(f"d6-{variant}" for variant in VARIANTS))[:2]
        arms = [self.pinned(CONTROLS[0], ("D6",), sharing="own", slice_seconds=5.0,
                            flags=("--d6-variant", "ils", "--phase-profile"))]
        arms.extend(self.candidate(name, name.removeprefix("d6-"), 5.0, flags=("--phase-profile",)) for name in names)
        arms.append(self.candidate("d6-certified-ils", "ils", 5.0, flags=("--bound-profile", "certified", "--phase-profile")))
        self.phase("official-geometry-profile", cases, arms, 15, (751,),
                   "Paired profiling on unused contest inputs crossing area bound and hull deficit ranks")

    def ranking(self, names, candidates, control="v04-ils-warm"):
        # Rank only complete valid pairs. Diagnostic runs never enter holdout selection.
        values = defaultdict(Fraction)
        counts = defaultdict(int)
        valid_candidates = set(candidates)
        for name in names:
            p = self.stage / f"{name}-results/runs.jsonl"
            data = records(p)
            base = {(r["case_id"], r["seed"]): Fraction(r["wa_upper_mm2"])
                    for r in data if r["arm_id"] == control and r["status"] == "valid"}
            for candidate in tuple(sorted(valid_candidates)):
                rows = [r for r in data if r["arm_id"] == candidate]
                if not rows:
                    continue
                if len(rows) != len(base) or any(
                    r["status"] != "valid" or (r["case_id"], r["seed"]) not in base for r in rows
                ):
                    valid_candidates.discard(candidate)
                    continue
                for row in rows:
                    values[candidate] += Fraction(row["wa_upper_mm2"]) - base[row["case_id"], row["seed"]]
                    counts[candidate] += 1
        return sorted((a for a in valid_candidates if counts[a]), key=lambda a: (values[a] / counts[a], a))

    def finalist_arms(self):
        alternative = self.ranking(("mechanisms",), (*[f"d6-{v}" for v in VARIANTS],"d6-certified-ils"))[:2]
        modes = self.ranking(("native-replay",), tuple(f"external-{m}" for m in self.external_variants))[:2]
        if "external-packing-knapsack" not in modes:
            # A strip-family short screen alone cannot retire the direct fixed-sheet knapsack track.
            modes.append("external-packing-knapsack")
        controls = self.dev_arms(7.5)
        arms = [controls[0], controls[1], controls[3]]
        for name in alternative:
            selected = next(a for a in read(self.stage/"mechanisms.json")["arms"] if a["id"]==name)
            selected["argv"][selected["argv"].index("--action-seconds")+1]="7.5"
            arms.append(selected)
        arms.extend(self.external(name, name.removeprefix("external-")) for name in modes)
        if (self.stage/"policies-results/summary.json").exists():
            policy_arms = self.ranking(("policies",), ("E1-context", "E1-guided", "E2-context", "E3-context", "E4-context",
                                                         "E0-pair", "E1-pair", "E2-pair", "E3-pair", "E4-pair"))
            if policy_arms:
                selected = next(a for a in read(self.stage/"policies.json")["arms"] if a["id"]==policy_arms[0])
                selected["id"] = "d6-policy-" + policy_arms[0]
                arms.append(selected)
        return arms

    def full(self):
        arms = self.finalist_arms()
        self.phase("competitive-120", self.official()[1:3] + self.supplemental()[:1],
                   arms, 120, (769,), "Competitive development finalists under the full end-to-end budget")

    def long(self):
        available = self.finalist_arms()
        external = next((a for a in available if a["id"].startswith("external-")), None)
        chosen = next((a for a in available if a["id"].startswith("d6-")), available[0])
        arms = [chosen] if external is None else [chosen, external]
        self.phase("bks-long", self.official()[3:4], arms, 183, (797,),
                   "Exploratory BKS-long. Explicitly outside the 120-second comparison.")

    def freeze(self):
        holdout = self.stage / "data/heldout-cases.json"
        destination = self.stage / "holdout-freeze.json"
        if destination.exists():
            raise FileExistsError(f"holdout freeze already exists: {destination}")
        arms = self.finalist_arms()
        best_internal = self.ranking(("competitive-120",), [a["id"] for a in arms if a["id"].startswith("d6-") or a["id"] == CONTROLS[1]])
        best_external = self.ranking(("competitive-120",), [a["id"] for a in arms if a["id"].startswith("external-")])
        selected = set(best_internal[:1] + best_external[:1] + [CONTROLS[0]])
        frozen = [a for a in arms if a["id"] in selected]
        previous = ("mechanisms", "competitive-short", "native-replay", "policies", "competitive-120")
        cases = register(holdout, "heldout")
        families = {}
        for row in sorted(cases, key=lambda row: row["id"]):
            families.setdefault(row["family"], row)
        if len(families) < 2 or len({row["metadata"]["source_job"] for row in families.values()}) != len(families):
            raise ValueError("registered holdout families must have independent jobs")
        write(destination, {
            "code_commit": self.commit,
            "baseline_commit": BASE,
            "register_sha256": digest(holdout),
            "development_ledgers": {name: digest(self.stage/f"{name}-results/runs.jsonl") for name in previous},
            "seeds": [821, 863], "wall_budgets": [30,120], "arms": frozen,
            "cases": [{key: row[key] for key in ("id", "sha256", "family")} for row in families.values()],
            "evaluation": {"affinity_mask": 1, "tree_memory_limit_bytes": 768 << 20,
                           "scorer": "independent reference verifier on exact output bytes",
                           "outcome_order": ["valid_within_resources", "lower_wa", "paired_quality_over_time"],
                           "uncertainty_unit": "source_job_or_family"},
            "selection": "Best valid paired score among internal challengers (including v0.4 D6-ILS cold) and external finalists on development-120. Keep exact v0.4 D6-ILS warm.",
            "pairing": "All cases, arms and seeds at both budgets. Report wins and WA on paired blocks with job/family dependence.",
        })

    def holdout(self):
        path = self.stage / "data/heldout-cases.json"
        locked = read(self.stage / "holdout-freeze.json")
        if locked["code_commit"] != self.commit or locked["register_sha256"] != digest(path):
            raise ValueError("frozen inputs or executable code changed")
        for name, expected in locked["development_ledgers"].items():
            if digest(self.stage / f"{name}-results/runs.jsonl") != expected:
                raise ValueError(f"selection ledger changed: {name}")
        cases = register(path, "heldout")
        by_id = {row["id"]: row for row in cases}
        selected = [by_id[item["id"]] for item in locked["cases"]]
        if any({key: row[key] for key in frozen} != frozen for row, frozen in zip(selected, locked["cases"], strict=True)):
            raise ValueError("selected holdout inputs differ from the freeze")
        for wall in locked["wall_budgets"]:
            self.phase(f"holdout-{wall}", selected, locked["arms"], wall, locked["seeds"],
                       "Frozen independent holdout; common verifier and serial affinity.")

    def collect(self):
        cases = self.official()[:4] + self.supplemental()[:2] + self.development()[-2:-1]
        arms = [self.candidate("collect-cold","ils",4.0,sharing="off",policy="E2",
                               flags=("--action-menu","v05","--exploration-rate","0.85")),
                self.candidate("collect-own","ils",4.5,policy="E2",
                               flags=("--action-menu","v05","--exploration-rate","0.70","--bottleneck-profile")),
                self.arm("collect-cross",("D6","D4","D5"),policy="E2",sharing="on",slice_seconds=5.5,
                         flags=("--d6-variant","ils","--action-menu","v05","--exploration-rate","0.55","--bottleneck-profile")),
                self.arm("collect-all-engines", V04_ORDER, policy="E2", sharing="on", slice_seconds=4.5,
                         flags=("--d6-variant","ils","--action-menu","v05","--exploration-rate","0.80")),
                self.candidate("collect-d6-pair","ils",4.3,policy="E2",
                               flags=("--action-menu","d6-pair","--exploration-rate","1.0"))]
        self.phase("action-collection", cases, arms, 13, (883,887), "Targeted development collection across concrete D6 actions and source modes")

    def fit(self):
        collector = read(self.stage/"action-collection.json")
        official = {row["family"] for row in self.official()}
        family = {case["family"]:("train" if case["family"] in official else "calibration") for case in collector["cases"]}
        if "calibration" not in family.values():
            raise ValueError("a distinct development calibration family is required")
        manifest = self.stage/"policy-families.json"
        write(manifest,{"version":1,"families":family})
        result = subprocess.run([sys.executable,"-m","adagraph_nest.r07.learning","--action-variants",
                                 "--families",str(manifest),"--harness-dir",str(self.stage/"action-collection-results"),
                                 "--output",str(self.model)],check=False)
        if result.returncode:
            write(self.stage/"model-fit-status.json",{"state":"insufficient_or_failed","returncode":result.returncode})

    def policy_screen(self):
        cases = self.official()[4:6] + self.supplemental()[:2]
        contextual = ("--action-menu","v05")
        pair = ("--action-menu","d6-pair")
        arms = [
            self.dev_arms(3.5)[0],
            self.candidate("E0-context","ils",3.5,flags=contextual),
            self.candidate("E1-context","ils",3.5,policy="E1",flags=contextual),
            self.candidate("E1-guided","ils",3.5,policy="E1",flags=contextual+("--bottleneck-profile",)),
            self.candidate("E2-context","ils",3.5,policy="E2",flags=contextual+("--exploration-rate","0.30")),
        ]
        arms.extend(self.candidate(policy+"-pair", "ils", 4.2, policy=policy, flags=pair)
                    for policy in ("E0", "E1", "E2"))
        if self.model.is_file():
            arms.extend(self.candidate(policy+"-context","ils",3.5,policy=policy,flags=contextual)
                        for policy in ("E3","E4"))
            arms.extend(self.candidate(policy+"-pair", "ils", 4.2, policy=policy, flags=pair)
                        for policy in ("E3", "E4"))
        self.phase("policies",cases,arms,13,(907,911),"Matched broad D6 and matched two-variant menus; equal resources per block")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("phase", choices=("competitive", "native_replay", "restricted", "fixed", "mechanism", "geometry_screen", "full", "long", "collect", "fit", "policy_screen", "freeze", "holdout"))
    args = parser.parse_args()
    r = ResultFirst(args.workspace.resolve(), args.stage.resolve())
    getattr(r, args.phase)()

if __name__ == "__main__":
    main()
