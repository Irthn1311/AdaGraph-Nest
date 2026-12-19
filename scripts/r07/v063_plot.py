"""Plot checkpoint gains from reconciled ADA-DO-03 evidence."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--phase", action="append", required=True)
    args = parser.parse_args()

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    phases = json.loads(args.summary.read_bytes())["phases"]
    figure, axes = plt.subplots(len(args.phase), 1, figsize=(9, 3.6 * len(args.phase)), squeeze=False,
                                constrained_layout=True)
    for label, axis in zip(args.phase, axes.flat, strict=True):
        phase = phases[label]
        for arm, row in phase["incumbent_checkpoints"].items():
            points = row["points"]
            axis.plot([point["seconds"] for point in points], [point["reported_kits"] for point in points],
                      marker="o", markersize=4, label=f"{arm} ({row['reconciled_traces']} trace)")
        axis.set_title(f"{label} · {phase['outer_seconds']} giây · {phase['profile']}", loc="left")
        axis.set_xlabel("Giây từ đầu lượt")
        axis.set_ylabel("Tổng kit đã admit ở mốc")
        axis.grid(axis="y", alpha=0.25)
        axis.legend(loc="lower right", fontsize=8, frameon=False)
    figure.savefig(args.output, dpi=180)


if __name__ == "__main__":
    main()
