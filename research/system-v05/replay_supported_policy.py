"""Lock and measure an action menu at a horizon the frozen model supports."""

import argparse
from pathlib import Path
import sys


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path)
    cli.add_argument("stage", type=Path)
    cli.add_argument("phase", choices=("lock", "run"))
    args = cli.parse_args()
    workspace, stage = args.workspace.resolve(), args.stage.resolve()
    sys.path.insert(0, str(workspace / "worktrees/v05-integration/scripts/r07"))
    from v05_campaign import ResultFirst
    from v04_campaign import digest, read, write
    from adagraph_nest.r07.learning import load_model

    campaign = ResultFirst(workspace, stage)
    path = stage / "supported-policy-protocol.json"
    if args.phase == "lock":
        if path.exists() or (stage / "holdout-freeze.json").exists():
            raise ValueError("lock the supported-horizon development replay before seeing holdout results")
        horizon = 1.75
        model = load_model(campaign.model)
        for variant in ("ils", "guided"):
            for warm, source in ((False, "cold"), (True, "same_engine")):
                stratum = ("D6", warm, source, variant, 1)
                events, known = model.decision_support[stratum].counts(horizon)
                if (model.support[model.arms.index(stratum[:-1])] < horizon
                        or events < model.min_support_gains or known < model.min_support_actions):
                    raise ValueError(f"frozen model lacks the declared common support for {stratum}")
        arms = [campaign.candidate(name + "-supported-pair", "ils", horizon, policy=name,
                                   flags=("--action-menu", "d6-pair")) for name in ("E0", "E1", "E3", "E4")]
        cases = campaign.official()[4:6] + campaign.supplemental()[:2]
        write(path, {"code_commit": campaign.commit, "model_sha256": digest(campaign.model),
                     "outer_budget_seconds": 13, "seeds": [913, 919], "arms": arms, "cases": cases,
                     "scope": "Development-only support audit. Holdout outcome is excluded from selection and fitting."})
        return

    frozen = read(path)
    if frozen["code_commit"] != campaign.commit or frozen["model_sha256"] != digest(campaign.model):
        raise ValueError("development replay executable or model changed after lock")
    campaign.phase("supported-policy-replay", frozen["cases"], frozen["arms"], frozen["outer_budget_seconds"], frozen["seeds"],
                   "Short-horizon matched variant menu under verified training support, selected before holdout")


if __name__ == "__main__":
    main()
