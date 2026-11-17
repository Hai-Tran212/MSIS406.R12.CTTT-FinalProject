"""Render aggregate EDA JSON into shareable PNG/SVG figures (Matplotlib required).

This optional plotting utility never opens Silver or changes the ML runtime.
"""

import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import platform

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    source, output = Path(args.profile), Path(args.output)
    report = json.loads(source.read_text(encoding="utf-8"))
    if report["status"] != "completed":
        raise ValueError("EDA profile must be completed")
    output.mkdir(parents=True, exist_ok=False)
    plt.rcParams.update(
        {"font.size": 10, "axes.spines.top": False, "axes.spines.right": False}
    )
    files = []

    def save(fig, name):
        fig.tight_layout()
        for extension in ("png", "svg"):
            path = output / f"{name}.{extension}"
            fig.savefig(path, dpi=160, bbox_inches="tight")
            files.append(
                {
                    "name": path.name,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 3.8))
    daily = report["daily"]
    days = [date.fromisoformat(row["event_date"]) for row in daily]
    ax.bar(
        days,
        [row["events"] for row in daily],
        color=["#2563eb" if row["window"] == "train" else "#d97706" for row in daily],
    )
    ax.axvline(
        date.fromisoformat(report["train_holdout_boundary_utc"][:10]),
        color="#475569",
        linestyle="--",
        label="Train / holdout boundary",
    )
    ax.set(title="Development cohort: daily events (UTC)", ylabel="Events")
    ax.legend(frameon=False)
    fig.autofmt_xdate()
    save(fig, "daily_events")

    kinds = sorted({row["event_type"] for row in report["window_event_types"]})
    counts = {
        (row["window"], row["event_type"]): row["count"]
        for row in report["window_event_types"]
    }
    fig, ax = plt.subplots(figsize=(7, 3.8))
    for offset, window, color in (
        (-0.2, "train", "#2563eb"),
        (0.2, "holdout", "#d97706"),
    ):
        bars = ax.bar(
            [index + offset for index in range(len(kinds))],
            [counts.get((window, kind), 0) for kind in kinds],
            width=0.38,
            label=window,
            color=color,
        )
        ax.bar_label(bars, fontsize=9, padding=3)
    ax.set_xticks(range(len(kinds)), kinds)
    ax.set(title="Event types by development window", ylabel="Events")
    ax.margins(y=0.18)
    ax.legend(frameon=False)
    save(fig, "event_types")

    fig, ax = plt.subplots(figsize=(7, 3.8))
    hist = report["user_activity_histogram"]
    ax.scatter(
        [row["events_per_user"] for row in hist],
        [row["users"] for row in hist],
        color="#2563eb",
        s=24,
    )
    ax.set(
        xscale="log",
        yscale="log",
        xlabel="Events per user (log scale)",
        ylabel="Users (log scale)",
        title="User activity: exact frequency distribution",
    )
    save(fig, "user_activity")

    fig, ax = plt.subplots(figsize=(10, 4.5))
    categories = list(reversed(report["category_codes"][:10]))
    bars = ax.barh(
        [row["category_code"] for row in categories],
        [row["events"] for row in categories],
        color=[
            "#94a3b8" if row["category_code"] == "unknown" else "#2563eb"
            for row in categories
        ],
    )
    ax.bar_label(bars, fontsize=9, padding=3)
    ax.set(
        title="Top 10 category-code groups (including normalized unknown)",
        xlabel="Events",
    )
    ax.margins(x=0.15)
    save(fig, "category_codes")

    fig, ax = plt.subplots(figsize=(9, 3.8))
    bins = report["price_bands"]
    names = [
        (
            f"[{row['lower_inclusive']}, {row['upper_exclusive']})"
            if row["upper_exclusive"] is not None
            else f"{row['lower_inclusive']}+"
        )
        for row in bins
    ]
    bars = ax.bar(names, [row["events"] for row in bins], color="#2563eb")
    ax.bar_label(bars, fontsize=9, padding=3)
    ax.set(
        title="Event-weighted price distribution",
        xlabel="Price bands (source units; unequal widths)",
        ylabel="Events",
    )
    ax.tick_params(axis="x", rotation=30)
    ax.margins(y=0.16)
    save(fig, "price_distribution")
    receipt = {
        "profile_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "python": platform.python_version(),
        "matplotlib": matplotlib.__version__,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "files": files,
    }
    (output / "figures.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    print(f"PASS: {len(files)} EDA figures written to {output}")


if __name__ == "__main__":
    main()
