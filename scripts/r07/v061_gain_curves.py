"""Build shared incumbent curves from reconciled traces without publishing layouts."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from adagraph_nest.r07.v06_parallel import _write


def curves(raw):
    source = json.loads(raw)
    by_budget = defaultdict(lambda: defaultdict(dict))
    for row in source["runs"]:
        if row["budget_seconds"] not in (120, 300) or row["treatment"].startswith("at120_of_300"):
            continue
        key = row["case_alias"], row["seed"]
        arm = by_budget[row["budget_seconds"]][row["arm"]]
        if key in arm:
            raise ValueError("duplicate solver arm in one horizon curve")
        arm[key] = row
    figure = {"scope": "development", "time_clock": "outer startup-inclusive seconds",
              "source_sha256": sha256(raw).hexdigest(), "horizons": {}}
    for budget, arms in sorted(by_budget.items()):
        if len(arms) < 2:
            continue
        keys = set.intersection(*(set(arm) for arm in arms.values()))
        eligible = {key for key in keys if all(arm[key]["status"] == "valid"
                    and (arm[key]["n"] == 0 or arm[key]["trajectory"]
                         and arm[key]["trajectory"][-1]["n"] == arm[key]["n"]) for arm in arms.values())}
        series = {}
        for name, arm in arms.items():
            deltas = defaultdict(int)
            for key in eligible:
                prev = 0
                for event in arm[key]["trajectory"]:
                    t, n = event["seconds"], event["n"]
                    if not 0 <= t <= budget or n <= prev:
                        raise ValueError("inconsistent verified gain trace")
                    deltas[t] += n - prev
                    prev = n
            steps = [[0, 0]]
            for elapsed, increment in sorted(deltas.items()):
                steps.append([elapsed, steps[-1][1] + increment])
            steps.append([budget, steps[-1][1]])
            series[name] = {"reported_incumbent_steps": steps,
                            "credited_terminal_all_matched": sum(arm[key]["n"] for key in keys),
                            "terminal_valid_matched": sum(arm[key]["status"] == "valid" for key in keys)}
        figure["horizons"][str(budget)] = {"common_blocks": len(keys), "curve_blocks": len(eligible), "series": series}
    return figure


def plot(data, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    panels = data["horizons"]
    figure, axes = plt.subplots(1, len(panels), sharey=True, squeeze=False, figsize=(5.7 * len(panels), 4.2))
    for axis, (horizon, panel) in zip(axes[0], panels.items(), strict=True):
        for arm, row in panel["series"].items():
            x, y = zip(*row["reported_incumbent_steps"], strict=True)
            axis.step(x, y, where="post", label=arm, linewidth=2)
        axis.set(xlabel="Time since invocation start (s)", ylabel="Total reported kits" if axis is axes[0][0] else "",
                 title=f"Fresh {horizon} s · {panel['curve_blocks']}/{panel['common_blocks']} matched blocks",
                 xlim=(0, int(horizon)))
        axis.grid(axis="y", alpha=.25)
        if int(horizon) > 120:
            axis.axvline(120, linestyle="--", color="#777777", linewidth=1)
        axis.legend(loc="lower right", fontsize=8)
    figure.suptitle("ADA-DO-01 · Reported gains reconciled to verified final layouts", fontsize=13)
    figure.tight_layout()
    figure.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--headroom", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plot", type=Path)
    args = parser.parse_args()
    data = curves(args.headroom.read_bytes())
    _write(args.output, data)
    if args.plot and data["horizons"]:
        plot(data, args.plot)


if __name__ == "__main__":
    main()
