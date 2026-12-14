"""Build the figures from archived CSV rows only."""

from pathlib import Path
import csv
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

HERE = Path(__file__).resolve().parent
INK = "#17304B"
TEAL = "#007F73"
GOLD = "#B26419"
BLUE = "#3465AE"
PLUM = "#894F87"
GRAY = "#64768A"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.titleweight": "bold",
        "axes.labelcolor": INK,
        "text.color": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "xtick.color": INK,
        "ytick.color": INK,
        "axes.edgecolor": "#BCC6CE",
        "axes.axisbelow": True,
        "axes.grid": False,
        "legend.frameon": False,
        "figure.dpi": 160,
    }
)


def read(name):
    with open(HERE / "results" / f"{name}.csv") as f:
        return list(csv.DictReader(f))


def finish(fig, name):
    fig.savefig(
        HERE / "paper" / f"{name}.png",
        dpi=290,
        facecolor="white",
        bbox_inches="tight",
        pad_inches=0.07,
    )
    plt.close(fig)


def trajectory():
    data = read("randomized")
    fig, axes = plt.subplots(1, 3, figsize=(8.2, 2.7))
    fig.subplots_adjust(wspace=0.34, top=0.81, bottom=0.25)
    for ax, metric, title in zip(
        axes,
        ["raw_pct", "selected_pct", "repeat_pct"],
        ["A   Current proposal", "B   Best visible fit", "C   Repeated proposals"],
    ):
        for name, label, color, marker in [
            ("fixed", "Fixed residual", GOLD, "s"),
            ("haar", "Haar", GRAY, "^"),
            ("static", "Randomized response", BLUE, "D"),
            ("adaptive", "Randomized residual", TEAL, "o"),
        ]:
            rows = [
                r
                for r in data
                if r["arm"] == name
                and r["regime"] == "normal"
                and (metric != "repeat_pct" or int(r["step"]) > 0)
            ]
            ax.plot(
                [int(r["step"]) for r in rows],
                [float(r[metric]) for r in rows],
                lw=1.55,
                marker=marker,
                ms=4,
                markeredgewidth=0.5,
                markeredgecolor="white",
                label=label,
                color=color,
            )
        ax.set_title(title, loc="left", pad=9)
        ax.set_xticks(range(1 if metric == "repeat_pct" else 0, 5))
        ax.set_xlabel("Revision", labelpad=3)
        ax.tick_params(axis="both", length=0, pad=4, labelsize=8)
        ax.grid(axis="y", color="#DBE4EC", lw=0.55)
        ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
        if metric == "raw_pct":
            ax.set_yticks([55, 56, 57, 58])
            ax.set_ylim(54.6, 58.2)
        if metric == "selected_pct":
            ax.set_yticks([55, 60, 65, 70, 75])
            ax.set_ylim(54, 76)
        if metric == "repeat_pct":
            ax.set_yticks([60, 70, 80, 90, 100])
            ax.set_ylim(58, 102)
    fig.legend(
        *axes[0].get_legend_handles_labels(),
        loc="upper center",
        bbox_to_anchor=(0.51, 0.054),
        ncol=4,
        columnspacing=1.8,
        fontsize=8.7,
    )
    finish(fig, "trajectory")


def contrasts():
    a = read("contrasts")
    b = read("replication")
    fig, axs = plt.subplots(1, 2, figsize=(7.6, 1.92), sharey=True)
    fig.subplots_adjust(wspace=0.18)
    for ax, stage, title in zip(
        axs, ["raw", "selected"], ["A   Current proposal", "B   After selection"]
    ):
        ax.axvline(0, linestyle="--", color="#8292a0", linewidth=1)
        for i, (ctrl, study) in enumerate(
            [("independent", 0), ("independent", 1), ("response", 0), ("response", 1)]
        ):
            r = next(
                r
                for r in (a if study == 0 else b)
                if r["stage"] == stage
                and (
                    r.get("control") == ctrl
                    or (
                        r.get("regime") == "normal"
                        and r["left"] == "balanced"
                        and r["right"] == ctrl
                    )
                )
            )
            m, lo, hi = [
                float(r[x])
                for x in ("difference_pp" if study == 0 else "pp", "lo", "hi")
            ]
            ax.errorbar(
                m,
                3 - i,
                xerr=[[m - lo], [hi - m]],
                marker="o" if not study else "s",
                color=BLUE if i < 2 else TEAL,
                markersize=5,
                capsize=3,
                lw=1.45,
            )
        ax.set_title(title, loc="left", pad=9)
        ax.set_xticks([-1, 0, 1, 2, 3, 4])
        ax.set_xlim(-1.1, 4.1)
        ax.set_xlabel("Recovery difference (pp)")
        ax.set_ylim(-0.55, 3.55)
        ax.axhline(1.5, lw=0.65, color="#DCE1E8")
        ax.tick_params(length=0, pad=4)
    axs[0].set_yticks(
        [3, 2, 1, 0],
        [
            "vs random · initial",
            "vs random · repeat",
            "vs response · initial",
            "vs response · repeat",
        ],
    )
    finish(fig, "contrasts")


def language():
    rows = read("language_summary")[:6]
    fig, ax = plt.subplots(figsize=(4.1, 2.5))
    for j, r in enumerate(rows):
        a, b = int(r["raw_hit"]), int(r["selected_hit"])
        ax.plot([a, b], [5 - j] * 2, color="#B6C2CE", lw=2, zorder=1)
        ax.scatter(
            b,
            5 - j,
            marker="s",
            s=52,
            color="white",
            edgecolor=BLUE,
            zorder=2,
            label="Selected" if j == 0 else None,
        )
        ax.scatter(
            a, 5 - j, s=18, color=TEAL, zorder=3, label="Raw" if j == 0 else None
        )
        ax.text(max(a, b) + 1, 5 - j, f"{a} / {b}", ha="left", va="center", fontsize=8)
    ax.set_yticks(
        range(5, -1, -1),
        ["Draft", "Self-review", "Score", "Gradient", "Permuted", "Static"],
    )
    high = max(int(r[k]) for r in rows for k in ["raw_hit", "selected_hit"])
    ax.set_xlim(-0.5, high * 1.28 + 3)
    ax.set_ylim(-0.65, 5.6)
    ax.tick_params(length=0, pad=4, labelsize=8)
    ax.grid(axis="x", lw=0.5, color="#DBE4EC")
    ax.set_xlabel("Exact equations out of 48 (raw / selected)")
    h, l = ax.get_legend_handles_labels()
    ax.legend(
        h[::-1],
        l[::-1],
        loc="lower left",
        bbox_to_anchor=(-0.05, 1.0),
        ncol=2,
        fontsize=8,
    )
    finish(fig, "language")


if __name__ == "__main__":
    trajectory()
    contrasts()
    if (HERE / "results/language_summary.csv").exists():
        language()
