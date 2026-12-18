"""Run development ablations and freeze all 1,000-input challenger arms."""

import argparse
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys

from adagraph_nest.r07.v06_adapt_fit import fit_model
from adagraph_nest.r07.v06_parallel import _atomic, _json, _write
from v06_baselines import Campaign, SEED, digest, ledger


def read(path):
    return json.loads(path.read_bytes())


def pin(path, value):
    if path.exists():
        if read(path) != value:
            raise ValueError(f"frozen decision would change: {path.name}")
    else:
        _write(path, value)


class Competitive(Campaign):
    def arm(self, id_, module, engine, options=(), *, model=None):
        arguments = [sys.executable, "-m", "adagraph_nest.r07." + module, "{input}", "--anytime",
                     "--engine", engine, "--seconds", "{seconds}", "--seed", "{seed}", "--work-dir", "{work_dir}"]
        artifacts = {}
        if module in ("v06_packing", "v06_dual"):
            arguments.extend(("--backend-path", str(self.backend)))
            artifacts[str(self.backend)] = digest(self.backend)
        arguments.extend(options)
        if model is not None:
            arguments.extend(("--policy-model", str(model)))
            artifacts[str(model)] = digest(model)
        return {"id": id_, "argv": arguments, "mode": "anytime", "artifacts": artifacts}

    def packing(self, growth, kernel="orthogonal"):
        return self.arm(f"packing-{growth}-{kernel}", "v06_packing", "packing-v06",
                        ("--growth", growth, "--first-kernel", kernel))

    def dual(self, name, schedule, *, policy=None, explore=None, model=None):
        options = ["--schedule", schedule, "--packing-backend", "v06", "--action-seconds", "7.5",
                   "--bound-profile", "v06"]
        if policy is not None:
            options.extend(("--policy", policy))
        if explore is not None:
            options.extend(("--exploration-rate", str(explore)))
        return self.arm(name, "v06_dual", "dual", options, model=model)

    def graph(self):
        arm = self.arm("d6-graph-portfolio", "solve", "D6", ("--d6-variant", "ils", "--sharing", "on", "--action-seconds", "6.0",
                                                            "--bound-profile", "certified", "--d5-graph", "spatial", "--d5-search", "quorum"))
        index = arm["argv"].index("--engine")
        arm["argv"][index:index+2] = ["--engines", "D6,D4,D5"]
        return arm

    def dev_external(self):
        register = self.root / "experiments/V05/data/external-development.json"
        by_job = {}
        for case in read(register):
            if case["split"] != "development":
                raise ValueError("external training register includes non-development")
            case["input"] = str((register.parent / case["input"]).resolve(strict=True))
            by_job.setdefault(case["metadata"]["source_job"], case)
        return list(by_job.values())

    def execute(self, name, cases, arms, wall, *, seeds=(SEED,), batch=None, external=False):
        if all(case["split"] == "heldout" for case in cases):
            dataset = "independent licensed holdout"
        else:
            dataset = "official and licensed related development" if external else "IT Hackathon official training"
        manifest = self.manifest(name, cases, arms, wall, seeds=seeds, dataset=dataset)
        point = read(self.stage / "operating-point.json")["selected"]
        result = self.stage / name
        if (result / "summary.json").exists():
            existing = read(result / "summary.json")
            if existing["status"] == "complete":
                return existing
        summary, _ = self.run(manifest, name, point["workers"], point["slots"], session=batch)
        print(name, summary["status"], summary["completed_runs"], summary["planned_runs"], flush=True)
        return summary

    def mechanisms(self):
        candidates = [self.packing("adaptive"), self.packing("exponential"), self.packing("bound"),
                      self.packing("linear", "auto"), self.dual("dual-alternate", "alternate"),
                      self.dual("dual-d6-first", "d6-first"), self.dual("dual-packing-first", "packing-first"),
                      self.dual("dual-switch", "switch"), self.graph()]
        self.execute("mechanisms-30", self.cases[:10] + self.dev_external()[:2], [*self.controls(), *candidates], 30,
                     seeds=(10617,), external=True)

    def resource_profile(self):
        arms = []
        spyrrow = self.root / "environments/w4-backends/.venv/Scripts/python.exe"
        spyrrow_extension = next((spyrrow.parents[1] / "Lib/site-packages/spyrrow").glob("*.pyd"))
        for engine in ("D0", "D1", "D2", "D3", "D4", "D5", "D6"):
            args = ["--action-seconds", "5.5", "--phase-profile", "--sharing", "own"]
            artifacts = ()
            if engine == "D2":
                args.extend(("--d2-path", str(self.backend)))
                artifacts = (self.backend,)
            elif engine == "D3":
                args.extend(("--d3-path", str(spyrrow)))
                artifacts = (spyrrow, spyrrow_extension)
            elif engine == "D5":
                args.extend(("--d5-graph", "spatial", "--d5-search", "quorum"))
            elif engine == "D6":
                args.extend(("--d6-variant", "ils"))
            arm = self.arm("resource-" + engine.lower(), "solve", engine, args)
            arm["artifacts"] = {str(path): digest(path) for path in artifacts}
            arms.append(arm)
        self.execute("standalone-resource-profile", self.cases[:4], arms, 18, seeds=(10621,))

    def collect(self):
        cases = self.cases[10:40] + self.dev_external()
        explorers = [self.dual("dual-explore", "switch", policy="bandit", explore=0.65)]
        self.execute("adaptive-collection", cases, explorers, 35, seeds=(10619,), external=True)

    def fit(self):
        target = self.stage / "decision-model.json"
        if target.exists():
            return target
        directory = self.stage / "adaptive-collection"
        rows = ledger(directory)
        external_jobs = sorted({row["case_metadata"]["source_job"] for row in rows if row["family"] != "contest-training"})
        if len(external_jobs) < 3:
            raise ValueError("adaptive fit requires independent development source jobs")
        calibration = set(external_jobs[-2:])
        groups, eligible = {}, []
        excluded = defaultdict(int)
        for row in rows:
            if row["status"] != "valid" or row.get("trace_gain_chain") != "consistent":
                excluded["invalid_or_unreconciled"] += 1
                continue
            timeline = Path(row["timeline_path"])
            if digest(timeline) != row["timeline_sha256"]:
                raise ValueError("adaptive evidence timeline changed")
            evidence = [json.loads(line)["reported"] for line in timeline.read_bytes().splitlines()]
            attempts = [{field: value[field] for field in ("decision", "started_at", "ended_at", "censored", "commits")}
                        for value in evidence if value["event"] == "policy_attempt"]
            if not attempts:
                excluded["no_policy_attempts"] += 1
                continue
            job = row["case_metadata"]["source_job"]
            groups[job] = "calibration" if job in calibration else "train"
            eligible.append({key: row[key] for key in ("run_id", "family", "split", "verified_n")} | {"job": job, "attempts": attempts})
        group_file = self.stage / "model-groups.json"
        attempts = self.stage / "model-attempts-private.jsonl"
        pin(group_file, {"version": 1, "group_by": "job", "groups": groups})
        _atomic(attempts, ("".join(_json(row) + "\n" for row in eligible)).encode("ascii"))
        _write(self.stage / "model-ingestion.json", {"eligible_runs": len(eligible), "excluded_runs": excluded,
                                                    "source_ledger_sha256": digest(directory / "runs.jsonl")})
        fit_model([attempts], group_file, target)
        return target

    def policies(self):
        model = self.fit()
        cases = self.cases[40:50] + self.dev_external()[-2:]
        arms = [self.dual("dual-switch-static", "switch", policy="static"), self.dual("dual-switch-bandit", "switch", policy="bandit"),
                self.dual("dual-switch-learned", "switch", policy="learned", model=model),
                self.dual("dual-switch-online", "switch", policy="learned-online", model=model)]
        self.execute("policy-ablation", cases, arms, 35, seeds=(10631, 10639), external=True)

    def rank(self, phase, candidates):
        table = defaultdict(list)
        for row in ledger(self.stage / phase):
            if row["arm_id"] in candidates:
                table[row["arm_id"]].append(row)
        if table.keys() != set(candidates) or len({len(rows) for rows in table.values()}) != 1:
            raise ValueError("selection requires every matched block for every candidate")
        return sorted(candidates, key=lambda name: (sum(row["status"] != "valid" for row in table[name]),
                                                    sum(Fraction(row["wa_upper_mm2"]) for row in table[name]),
                                                    sum(row["wall_seconds"] for row in table[name]), name))

    def selection(self):
        matches = read(self.stage / "mechanisms-30.json")["arms"]
        policy_arms = read(self.stage / "policy-ablation.json")["arms"]
        by_name = {arm["id"]: arm for arm in matches + policy_arms}
        packing = self.rank("mechanisms-30", [arm["id"] for arm in matches if arm["id"].startswith("packing-")])[:2]
        dual = self.rank("mechanisms-30", [arm["id"] for arm in matches if arm["id"].startswith("dual-")])[:2]
        policies = self.rank("policy-ablation", [arm["id"] for arm in policy_arms])[:2]
        arms = [*self.controls(), *(by_name[id_] for id_ in dict.fromkeys(packing + dual + policies))]
        self.execute("finalist-development-120", self.cases[50:56] + self.dev_external()[-2:], arms, 120,
                     seeds=(10651,), external=True)
        pack = self.rank("finalist-development-120", packing)[0]
        portfolio = self.rank("finalist-development-120", dual + policies)[0]
        overall = self.rank("finalist-development-120", [pack, portfolio, "v05-certified-d6", "v05-quota-ladder"])[0]
        # Reference recipes already have their own full 1,000-input measurements.
        frozen = {"version": 1, "code_commit": self.commit, "full_seed": SEED, "outer_budget_seconds": 120,
                  "selection_ledger_sha256": digest(self.stage / "finalist-development-120/runs.jsonl"),
                  "record_mapping": {"packing_variant": pack, "dual_portfolio": portfolio, "v06_integrated": overall},
                  "deduplicated_arm_ids": list(dict.fromkeys((pack, portfolio, overall))),
                  "arms": [arm for arm in arms if arm["id"] in {pack, portfolio, overall}]}
        pin(self.stage / "official-finalists-freeze.json", frozen)
        return frozen

    def frozen_challengers(self):
        freeze = read(self.stage / "official-finalists-freeze.json")
        if freeze["code_commit"] != self.commit:
            raise ValueError("frozen candidate package commit changed")
        if freeze["selection_ledger_sha256"] != digest(self.stage / "finalist-development-120/runs.jsonl"):
            raise ValueError("frozen development selection evidence changed")
        return [arm for arm in freeze["arms"] if arm["id"] not in {item["id"] for item in self.controls()}]

    def screen_full(self, *, batch_seconds=None):
        candidates = self.frozen_challengers()
        screen = [*candidates, self.graph(), self.dual("dual-full-exploration", "switch", policy="bandit", explore=0.38)]
        return self.execute("screen-v06-full", self.cases, screen, 15, batch=batch_seconds)

    def full_challengers(self, *, batch_seconds=None):
        return self.execute("full120-v06-challengers", self.cases, self.frozen_challengers(), 120, batch=batch_seconds)

    def controlled(self):
        name = "controlled-finalists-120"
        choices = self.frozen_challengers()
        cases = self.cases[51:53] + self.dev_external()[-1:]
        manifest = self.manifest(name, cases, [*self.controls(), *choices], 120,
                                 seeds=(10651,), dataset="controlled replay of matched 120-second development finalists")
        directory = self.stage / name
        if (directory / "summary.json").exists() and read(directory / "summary.json")["status"] == "complete":
            return
        result, _ = self.run(manifest, name, 1, 1, controlled=True)
        concurrent = {(row["case_id"], row["arm_id"], row["seed"]): row
                      for row in ledger(self.stage / "finalist-development-120")}
        rows = ledger(directory)
        pairs = []
        for row in rows:
            other = concurrent[row["case_id"], row["arm_id"], row["seed"]]
            pairs.append({"case_id": row["case_id"], "arm": row["arm_id"], "seed": row["seed"],
                          "controlled_status": row["status"], "throughput_status": other["status"],
                          "controlled_n": row["n"], "throughput_n": other["n"],
                          "wa_throughput_minus_controlled_mm2": str(Fraction(other["wa_upper_mm2"]) - Fraction(row["wa_upper_mm2"])),
                          "controlled_wall_seconds": row["wall_seconds"], "throughput_wall_seconds": other["wall_seconds"]})
        _write(self.stage / "controlled-vs-throughput-private.json", {"scope": "matched development checks", "pairs": pairs,
                   "controlled_ledger_sha256": digest(directory / "runs.jsonl"),
                   "throughput_ledger_sha256": digest(self.stage / "finalist-development-120/runs.jsonl")})
        print(name, result["status"], result["completed_runs"], flush=True)

    def hard_replay(self):
        sources = (self.stage / "full120-baselines", self.stage / "full120-v06-challengers")
        by_case = defaultdict(list)
        for phase in sources:
            if read(phase / "summary.json")["status"] != "complete":
                raise ValueError("additional seeds require both complete official 120-second cohorts")
            for row in ledger(phase):
                by_case[row["case_id"]].append(row)
        arms = [*self.controls(), *self.frozen_challengers()]
        if set(by_case) != {case["id"] for case in self.cases} or any(len(rows) != len(arms) for rows in by_case.values()):
            raise ValueError("the additional seed register must derive from complete per-input comparisons")
        by_id = {case["id"]: case for case in self.cases}

        def disagreement(case_id):
            wa = [Fraction(row["wa_upper_mm2"]) for row in by_case[case_id]]
            return max(wa) - min(wa)

        def from_bound(case_id):
            best = max(row["n"] for row in by_case[case_id])
            return by_id[case_id]["metadata"]["judge_model_combined_upper_bound"] - best

        differences = sorted(by_case, key=lambda key: (-disagreement(key), key))[:8]
        difficult = sorted(set(by_case) - set(differences), key=lambda key: (-from_bound(key), key))[:8]
        ids = differences + difficult
        seeds = [10667, 10673]
        pin(self.stage / "additional-seeds-freeze.json", {"code_commit": self.commit, "cases": ids, "seeds": seeds,
            "criteria": "eight largest WA disagreements, eight largest remaining local upper-bound gaps",
            "sources": {path.name: digest(path / "runs.jsonl") for path in sources}})
        self.execute("hard-cases-repeated-seeds-120", [by_id[key] for key in ids], arms, 120, seeds=tuple(seeds))

    def holdout(self, register):
        raw = read(register)
        cases = raw["cases"] if isinstance(raw, dict) else raw
        jobs, families = set(), set()
        for case in cases:
            case["input"] = str((register.parent / case["input"]).resolve(strict=True))
            if case["split"] != "heldout":
                raise ValueError("frozen validation expects independently registered heldout inputs")
            jobs.add(case["metadata"]["source_job"])
            families.add(case["family"])
        if len(jobs) < 2 or len(families) < 2:
            raise ValueError("holdout requires multiple independent jobs and design families")
        arms = [*self.controls(), *self.frozen_challengers()]
        seeds = (10703, 10723)
        freeze = {"code_commit": self.commit, "register_sha256": digest(register), "arms": arms, "seeds": list(seeds),
                  "input_ids": [row["id"] for row in cases], "outer_budgets": [30, 120],
                  "full_dataset_lock_sha256": digest(self.stage / "official-finalists-freeze.json"),
                  "evaluation": "reference verifier on final bytes, penalties included, compare WA and gain times by job and family"}
        pin(self.stage / "independent-holdout-freeze.json", freeze)
        for seconds in freeze["outer_budgets"]:
            self.execute(f"independent-holdout-{seconds}", cases, arms, seconds, seeds=seeds, external=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path)
    cli.add_argument("stage", type=Path)
    cli.add_argument("phase", choices=("mechanisms", "resource_profile", "collect", "fit", "policies", "selection", "screen_full",
                                       "full_challengers", "development", "controlled", "hard_replay", "holdout"))
    cli.add_argument("--batch-seconds", type=float)
    cli.add_argument("--holdout-register", type=Path)
    args = cli.parse_args()
    if args.batch_seconds is not None and not 0 < args.batch_seconds < float("inf"):
        cli.error("batch-seconds must be finite and positive")
    campaign = Competitive(args.workspace.resolve(), args.stage.resolve())
    if args.phase == "development":
        for phase in (campaign.resource_profile, campaign.mechanisms, campaign.collect, campaign.policies, campaign.selection):
            phase()
    elif args.phase in ("screen_full", "full_challengers"):
        getattr(campaign, args.phase)(batch_seconds=args.batch_seconds)
    elif args.phase == "holdout":
        if args.holdout_register is None:
            cli.error("holdout requires --holdout-register")
        campaign.holdout(args.holdout_register.resolve(strict=True))
    else:
        getattr(campaign, args.phase)()


if __name__ == "__main__":
    main()
