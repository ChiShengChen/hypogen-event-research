"""Generate GitHub SVGs and optional local PNGs for the technical note."""

import csv
import argparse
from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
from analysis import RESULTS, pct, baselines

HERE = RESULTS.parent
INK = "#132E40"
MUTED = "#506679"
GRID = "#DFE8EC"
TEAL = "#007D70"
BLUE = "#335DA8"
GOLD = "#B95427"
COLS = [TEAL, BLUE]
MODEL = ["astra", "terra"]
NAMES = ["Astra", "Terra"]
ARMLABEL = [
    "A0    Independent",
    "A1    Self-revision",
    "A2    Formula",
    "A3    Demonstrations",
    "A4    Calculations",
    "A5    Score",
    "A6    Counterexamples",
    "R      Random labels",
]
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "svg.fonttype": "none",
        "svg.hashsalt": "hypogen-case-20261215",
        "font.size": 11,
        "axes.edgecolor": GRID,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.labelcolor": INK,
        "text.color": INK,
        "axes.titlecolor": INK,
        "axes.titleweight": "bold",
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
    }
)


def read(model, file="summary"):
    with (RESULTS / model / (file + ".csv")).open() as f:
        return list(csv.DictReader(f))


def save(fig, name, png=None):
    dest = RESULTS / "figures"
    dest.mkdir(exist_ok=True)
    fig.savefig(dest / (name + ".svg"), metadata={"Date": None}, facecolor="white")
    if png:
        png.mkdir(exist_ok=True, parents=True)
        fig.savefig(png / (name + ".png"), facecolor="white", dpi=175)
    plt.close(fig)


def heading(fig, title, subtitle):
    fig.text(0.028, 0.948, title, fontsize=18, fontweight="bold", va="top")
    fig.text(0.028, 0.873, subtitle, fontsize=11.6, color=MUTED, va="top")


def overall(png):
    fig, axs = plt.subplots(1, 2, figsize=(12, 6.3), sharey=True)
    fig.subplots_adjust(left=0.214, right=0.963, top=0.705, bottom=0.165, wspace=0.14)
    heading(
        fig,
        "How well did the selected hypotheses generalize?",
        "Error after three proposals. Each card is chosen by its lowest visible error, with ties going to the earliest draft.",
    )
    summaries = [read(m) for m in MODEL]
    refs = baselines()
    benchmark = pct([v for v in refs.values() if v["method"] == "median"], "T")
    low = min(float(row[f]) for data in summaries for row in data for f in ["S3", "T3"])
    high = max(
        float(row[f]) for data in summaries for row in data for f in ["S3", "T3"]
    )
    for i, (ax, data) in enumerate(zip(axs, summaries)):
        ax.set_title(NAMES[i], loc="left", pad=12, fontsize=14)
        ax.axhspan(5.55, 6.45, color="#E8F3F1")
        ax.axvline(benchmark, color=GOLD, ls=(0, (3, 3)), lw=1.6)
        for j, row in enumerate(data):
            s, t = float(row["S3"]), float(row["T3"])
            ax.plot([s, t], [j, j], color="#B4C3CA", lw=2.4)
            ax.scatter(s, j, color="white", s=60, edgecolor=MUTED, zorder=4, lw=1.75)
            ax.scatter(t, j, color=COLS[i], s=68, zorder=5)
            ax.annotate(
                f"{t:.2f}%",
                (max(s, t), j),
                xytext=(9, 0),
                textcoords="offset points",
                va="center",
                fontsize=10.5,
                color=COLS[i],
                weight="bold",
            )
        ax.set_yticks(range(8), ARMLABEL, ha="right", color=INK)
        ax.set_ylim(7.5, -0.5)
        ax.set_xlim(min(benchmark, low) - 0.6, high + max(1.1, (high - low) * 0.26))
        ax.xaxis.set_major_locator(MaxNLocator(nbins=6, steps=[1, 2, 5, 10]))
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", pad=10)
        ax.grid(axis="x", color=GRID)
        ax.set_xlabel("Error (%)   ·   lower is better", labelpad=6)
    fig.legend(
        [
            Line2D([0], [0], marker="o", mfc="white", mec=MUTED, mew=1.5, ls=""),
            Line2D([0], [0], marker="o", color=INK, ls=""),
            Line2D([0], [0], ls="--", color=GOLD),
        ],
        [
            "Visible points",
            "Held-out points",
            f"Closed-form solver on held-out points ({benchmark:.2f}%)",
        ],
        loc="lower center",
        ncol=3,
        fontsize=11,
        frameon=False,
        bbox_to_anchor=(0.5, 0.002),
    )
    save(fig, "overview", png)


def paired_plot(png):
    fig, axs = plt.subplots(1, 2, figsize=(12, 5.9))
    fig.subplots_adjust(left=0.126, right=0.952, top=0.689, bottom=0.19, wspace=0.21)
    heading(
        fig,
        "Does an error example add value beyond the score?",
        "Held-out error of the reference minus A6, in percentage points. The first contrast was specified before inference.",
    )
    labels = ["A5   Score", "R     Random", "A4   Probes", "A0   Native"]
    rows = [[read(m, "comparisons")[k] for k in [0, 1, 3, 4]] for m in MODEL]
    raw = [read(m, "packets") for m in MODEL]
    lo, hi = -0.55, 0.55
    for i, (ax, tests, packets) in enumerate(zip(axs, rows, raw)):
        ax.set_title(NAMES[i], loc="left", pad=12, fontsize=14)
        ax.axhspan(-0.48, 0.48, color="#E8F3F1")
        ax.axvline(0, color=MUTED, lw=1.1)
        for j, test in enumerate(tests):
            differences = np.array(
                [
                    100 * (int(row[test["ref"]]) - int(row["A6"])) / 244
                    for row in packets
                ]
            )
            a, b, c = [float(test[f]) for f in ["lo", "gain_pp", "hi"]]
            lo, hi = min(lo, differences.min(), a), max(hi, differences.max(), c)
            ax.scatter(
                differences,
                j + np.random.default_rng(2026 + j).uniform(-0.12, 0.12, 12),
                s=22,
                color="#889DA8",
                alpha=0.56,
                edgecolor="none",
            )
            ax.plot([a, c], [j, j], color=COLS[i], lw=2.3)
            ax.scatter(
                b,
                j,
                s=66,
                color=COLS[i],
                marker="D",
                edgecolor="white",
                lw=0.8,
                zorder=5,
            )
            ax.text(
                b,
                j - 0.205,
                f"{b:+.2f}",
                ha="center",
                va="bottom",
                weight="bold",
                color=COLS[i],
                fontsize=10,
            )
        ax.set_yticks(range(4), labels, color=INK)
        ax.set_ylim(3.5, -0.55)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=7))
        ax.set_axisbelow(True)
        ax.grid(axis="x", color=GRID)
        ax.set_xlabel(
            "Reference better      ←      0      →      A6 better",
            fontsize=10.5,
            labelpad=9,
        )
    for ax in axs:
        ax.set_xlim(lo - 0.45, hi + 0.45)
    fig.text(
        0.5,
        0.04,
        "Dots show 12 paired packets. Diamonds show means. Lines show 95% paired bootstrap intervals.",
        ha="center",
        color=MUTED,
    )
    save(fig, "paired", png)


def gaps(png):
    fig, axs = plt.subplots(1, 2, figsize=(12, 5.6), sharey=True)
    fig.subplots_adjust(left=0.207, right=0.946, top=0.686, bottom=0.172, wspace=0.14)
    heading(
        fig,
        "Where is the remaining error?",
        "Excess over the best held-out rule in the entire class. The oracle can see test labels and is used only for diagnosis.",
    )
    data = [read(m) for m in MODEL]
    cap = max(float(x["proposal"]) + float(x["selection"]) for mm in data for x in mm)
    for i, ax in enumerate(axs):
        ax.set_title(NAMES[i], loc="left", pad=12, fontsize=14)
        a, b = [
            np.array([float(x[k]) for x in data[i]]) for k in ["proposal", "selection"]
        ]
        ax.barh(range(8), a, color=COLS[i], height=0.60, label="Proposal gap")
        ax.barh(
            range(8), b, left=a, color="#D77D45", height=0.60, label="Selection gap"
        )
        for j in range(8):
            ax.text(
                a[j] + b[j] + 0.06, j, f"{a[j]+b[j]:.2f}", va="center", fontsize=10.5
            )
        ax.set_yticks(range(8), ARMLABEL, color=INK)
        ax.tick_params(axis="y", pad=9)
        ax.set_ylim(7.5, -0.5)
        ax.set_xlim(0, cap * 1.16)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=6))
        ax.set_axisbelow(True)
        ax.grid(axis="x", color=GRID)
        ax.set_xlabel("Held-out error gap (percentage points)", fontsize=10.5)
    fig.text(
        0.5,
        0.024,
        "Blue or green shows the cost of missing a better rule. Orange shows the cost of choosing among proposed rules.",
        ha="center",
        color=MUTED,
    )
    save(fig, "gaps", png)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--png", type=Path)
    opt = cli.parse_args()
    for function in [overall, paired_plot, gaps]:
        function(opt.png)
