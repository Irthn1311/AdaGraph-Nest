"""Measure the marginal runtime effect of the certified bound on observed ORP."""

import argparse
import json
from pathlib import Path
import sys


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path)
    cli.add_argument("stage", type=Path)
    args = cli.parse_args()
    workspace, stage = args.workspace.resolve(), args.stage.resolve()
    sys.path.insert(0, str(workspace / "worktrees/v05-integration/scripts/r07"))
    from v05_campaign import ResultFirst

    legacy = workspace / "experiments/V04/holdout-120-results/runs.jsonl"
    rows = [json.loads(line) for line in legacy.read_bytes().splitlines()]
    row = next(row for row in rows if row["family"] == "orp-robotics-plates" and row["n"] == 4
               and row["arm_id"] == "D6-ils-warm" and row["status"] == "valid")
    case = {"id": "observed-orp-robotics-plates", "input": row["input_path"], "sha256": row["input_sha256"],
            "split": "development", "family": row["family"], "metadata": row["case_metadata"]}
    campaign = ResultFirst(workspace, stage)
    arms = [campaign.candidate("d6-ils-current", "ils", 7.5),
            campaign.candidate("d6-ils-certified", "ils", 7.5, flags=("--bound-profile", "certified"))]
    campaign.phase("orp-bound-replay", [case], arms, 120, (397, 419),
                   "Observed ORP, exact same solver code, only certified upper bound differs; outside holdout selection")


if __name__ == "__main__":
    main()
