"""Predeclare and run the exact-quota external solver against the 120 s control."""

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

    campaign = ResultFirst(workspace, stage)
    protocol = stage / "packing-ladder-protocol.json"
    runner = stage / "v05_packing_ladder.py"
    if args.phase == "lock":
        if (stage / "holdout-freeze.json").exists():
            raise ValueError("the development comparison must be predeclared before holdout")
        original = read(stage / "competitive-120.json")
        contender = {"id": "external-packing-ladder", "mode": "external", "argv": [
            sys.executable, str(runner), "{input}", "--work-dir", "{work_dir}", "--seconds", "{seconds}",
            "--seed", "{seed}", "--backend-path", str(campaign.d2),
        ], "artifacts": {str(path): digest(path) for path in (runner, campaign.d2)}}
        base = next(arm for arm in original["arms"] if arm["id"] == "v04-ils-warm")
        write(protocol, {"campaign_commit": campaign.commit, "source_sha256": digest(runner), "arms": [base, contender],
                         "cases": original["cases"], "seeds": original["seeds"], "outer_budget_seconds": original["wall_seconds"],
                         "scope": "Separate development comparison of native exact-quota ladder and pinned control. No selection role."})
        return
    frozen = read(protocol)
    if campaign.commit != frozen["campaign_commit"] or digest(runner) != frozen["source_sha256"]:
        raise ValueError("modified code after fixing the external ladder campaign")
    campaign.phase("packing-quota-ladder-120", frozen["cases"], frozen["arms"], frozen["outer_budget_seconds"], frozen["seeds"],
                   "Exact-quota fixed-sheet PackingSolver ladder with changing seeds and paired v0.4 under an equal outer cap")


if __name__ == "__main__":
    main()
