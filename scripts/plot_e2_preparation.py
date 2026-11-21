"""Plot every measured E2 observation; bars show observed medians, not CIs.

Requires matplotlib only for this optional host-side figure, not the runtime.
"""

import argparse
import json
from pathlib import Path
import statistics


def main():
    import matplotlib

    matplotlib.use("Agg")
    matplotlib.rcParams["svg.fonttype"] = "none"
    matplotlib.rcParams["svg.hashsalt"] = "e2-preparation-20261122"
    from matplotlib import pyplot as plt

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence")
    parser.add_argument("output_stem")
    args = parser.parse_args()
    evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
    measured = [row for row in evidence["observations"] if row["phase"] == "measured"]
    figure, axes = plt.subplots(1, 2, figsize=(8.5, 3.6), layout="constrained")
    for ax, field, title in zip(
        axes,
        ("stage_call_s", "command_wall_s"),
        ("Complete preparation-stage call", "Full Docker command"),
    ):
        for x, arm, color in ((0, "A", "#235789"), (1, "B", "#c65102")):
            rows = [row for row in measured if row["arm"] == arm]
            values = [row[field] for row in rows]
            offsets = (-0.12, -0.04, 0.04, 0.12)
            for row, offset in zip(rows, offsets):
                ax.scatter(x + offset, row[field], color=color, s=38, zorder=3)
                ax.annotate(
                    str(row["order_index"]),
                    (x + offset, row[field]),
                    xytext=(0, 6),
                    textcoords="offset points",
                    ha="center",
                    fontsize=8,
                    color=color,
                )
            median = statistics.median(values)
            ax.plot([x - 0.22, x + 0.22], [median, median], color="black", lw=2)
        ax.set_xticks([0, 1], ["local[1]", "local[2]"])
        ax.set_xlim(-0.5, 1.5)
        ax.set_ylim(0, max(row[field] for row in measured) * 1.2)
        ax.set_ylabel("Elapsed time (seconds)")
        ax.set_title(title, fontsize=11)
        ax.grid(axis="y", alpha=0.2)
        ax.spines[["top", "right"]].set_visible(False)
    figure.suptitle(
        "E2: fixed H02 v5 preparation; four measured runs per setting", fontsize=12
    )
    figure.supxlabel(
        "Numbers: execution order; black lines: medians; warmups excluded", fontsize=9
    )
    output = Path(args.output_stem)
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output.with_suffix(".png"), dpi=220)
    svg = output.with_suffix(".svg")
    figure.savefig(svg, metadata={"Date": None})
    svg.write_text(
        "\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n",
        encoding="utf-8",
    )
    plt.close(figure)


if __name__ == "__main__":
    main()
