"""Collect native and construction actions underrepresented in the broad menu."""

import argparse
from pathlib import Path
import sys


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path)
    cli.add_argument("stage", type=Path)
    args = cli.parse_args()
    root, stage = args.workspace.resolve(), args.stage.resolve()
    sys.path.insert(0, str(root / "worktrees/v05-integration/scripts/r07"))
    from v05_campaign import ResultFirst

    campaign = ResultFirst(root, stage)
    cases = campaign.official()[1:3] + campaign.supplemental()[:2]
    arms = [campaign.arm(f"coverage-{engine}", (engine,), policy="E2", sharing="off", slice_seconds=6,
                         flags=("--action-menu", "v05", "--exploration-rate", "0.85"))
            for engine in ("D1", "D2", "D3")]
    campaign.phase("sparse-action-collection", cases, arms, 18, (929,),
                   "Targeted development-only exposure for D1/D2/D3. Outside the frozen v0.5 fit and holdout selection.")


if __name__ == "__main__":
    main()
