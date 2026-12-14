"""Produce the manuscript charts from offline CSV files. No external fonts needed."""

import csv
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator
from matplotlib.lines import Line2D
from trial import OUT

NAVY, BLUE, TEAL, RED, GREY, PALE = (
    "#153047",
    "#315da8",
    "#007767",
    "#b44726",
    "#536779",
    "#dde5ec",
)
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.spines.bottom": False,
        "text.color": NAVY,
        "axes.labelcolor": NAVY,
        "xtick.color": GREY,
        "ytick.color": NAVY,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.titlesize": 10,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "axes.axisbelow": True,
    }
)


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def save(fig, file):
    fig.savefig(
        OUT.parent / "paper" / (file + ".png"),
        dpi=310,
        bbox_inches="tight",
        pad_inches=0.055,
        facecolor="white",
    )
    plt.close(fig)


def hosted():
    rows = {
        r["policy"]: float(r["selected_pct"])
        for r in read("lm_scores")
        if r["subset"] == "all"
    }
    packets = read("lm_packets")
    fig, (a, b) = plt.subplots(
        1,
        2,
        figsize=(7.55, 2.8),
        gridspec_kw={"width_ratios": [1.1, 1]},
        layout="constrained",
    )
    for ax in (a, b):
        ax.grid(axis="x", color=PALE, lw=0.75)
    for i, (key, label) in enumerate(
        [("GG", "Two G"), ("GT", "One each"), ("TT", "Two T")]
    ):
        y = 2 - i
        a.barh(y, rows[key], 0.55, color=[BLUE, TEAL, NAVY][i])
        a.text(
            rows[key] + 1.4,
            y,
            f"{rows[key]:.2f}%",
            va="center",
            fontweight="bold",
            fontsize=9,
        )
    a.set(
        yticks=[2, 1, 0],
        yticklabels=["Two G", "One each", "Two T"],
        xlim=(0, 90),
        ylim=(-0.6, 2.6),
        xticks=[0, 20, 40, 60, 80],
        xlabel="Exact recovery (%)",
    )
    a.set_title("A   Same three-call budget", pad=11)
    a.axvline(rows["draft"], ls=(0, (3, 2)), color=RED, lw=1.3)
    a.text(
        rows["draft"] - 1,
        -0.56,
        "Draft",
        color=RED,
        ha="right",
        va="bottom",
        fontsize=8,
    )
    b.set_title("B   Mixed minus repeated", pad=11)
    b.axvline(0, color=NAVY, lw=0.9, zorder=1)
    b.axhline(5.5, color=PALE, lw=1)
    for i, p in enumerate(
        sorted(packets, key=lambda r: (r["model"], int(r["packet"])))
    ):
        for k, offset, c, m in [("GG", 0.115, BLUE, "o"), ("TT", -0.115, RED, "s")]:
            val = float(p["GT"]) - float(p[k])
            b.plot([0, val], [11 - i + offset] * 2, color=c, lw=1.15)
            b.scatter(
                val,
                11 - i + offset,
                c=c,
                s=17,
                marker=m,
                label=("vs " + k if i == 0 else None),
                zorder=3,
                edgecolor="white",
                linewidth=0.35,
            )
    b.set(
        yticks=np.arange(11, -1, -1),
        yticklabels=["T" + str(i) for i in range(1, 7)]
        + ["S" + str(i) for i in range(1, 7)],
        xticks=[-25, 0, 25, 50],
        ylim=(-0.6, 11.6),
        xlim=(-29, 54),
        xlabel="Difference by packet (pp)",
    )
    b.tick_params(axis="y", labelsize=7)
    b.legend(fontsize=8, frameon=False, loc="lower right", handletextpad=0.12)
    save(fig, "hosted")


def effects():
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.35, 2.46), layout="constrained")
    names = ["Gaussian", "Products", "Correlated", "Noisy"]
    regs = ["normal", "product", "correlated", "noisy"]
    for j, (ax, table, key, kind, cols) in enumerate(
        [
            (a, "numeric_contrasts", "delta_pp", "control", ["GG", "TT", "HH"]),
            (b, "pair_contrasts", "selected_pp", "channel", ["G", "T", "H"]),
        ]
    ):
        ax.set_title(
            ["A   Mixed minus repeated", "B   Coupled minus independent"][j], pad=8
        )
        ax.grid(axis="x", color=PALE, lw=0.7)
        ax.axvline(0, color=NAVY, lw=0.9, zorder=1)
        for ri, r in enumerate(regs):
            for i, c in enumerate(cols):
                row = next(
                    t
                    for t in read(table)
                    if t[["dataset", "regime"][j]] == r and t[kind] == c
                )
                v, lo, hi = [float(row[k]) for k in (key, "lo", "hi")]
                color = [BLUE, RED, TEAL][i]
                y = 3 - ri + (0.20 - i * 0.20)
                ax.plot([lo, hi], [y, y], lw=1.25, c=color)
                ax.scatter(
                    v,
                    y,
                    c=color,
                    marker=["o", "s", "^"][i],
                    s=19,
                    zorder=2,
                    label=c if ri == 0 else None,
                )
        ax.set(
            yticks=[3, 2, 1, 0],
            yticklabels=names if not j else [""] * 4,
            xlim=(-1.19, 1.29),
            ylim=(-0.42, 3.42),
            xticks=[-1, -0.5, 0, 0.5, 1],
        )
        ax.tick_params(axis="x", labelsize=8)
        ax.legend(
            ncol=3,
            frameon=False,
            loc="upper center",
            bbox_to_anchor=(0.5, -0.09),
            columnspacing=0.88,
            handletextpad=0.12,
            fontsize=8,
        )
    save(fig, "numerical")


if __name__ == "__main__":
    hosted()
    effects()
