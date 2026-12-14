"""Data-bound manuscript exhibits. Requires only released CSV files and matplotlib."""

import csv
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
from tasks import ROOT, OUT, MODELS, BOOK

NAVY, BLUE, TEAL, RUST, GREY, PALE = (
    "#183449",
    "#2658a2",
    "#007060",
    "#a34226",
    "#536b7d",
    "#d7e3eb",
)
MODE = ["qwen", "smol"]
LABELS = ["Qwen2.5-Coder 0.5B", "SmolLM2 360M"]
POL = ["draft", "FF", "CC", "PP", "GG", "GT", "TT"]
NAMES = ["Draft", "Restart", "Score", "Shifted", "Residual", "Mixed", "Targets"]
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 8.2,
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
        "axes.titlesize": 9.6,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "axes.axisbelow": True,
    }
)


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def save(fig, name):
    fig.savefig(
        ROOT / "paper" / (name + ".png"),
        dpi=310,
        bbox_inches="tight",
        pad_inches=0.06,
        facecolor="white",
    )
    plt.close(fig)


def selection():
    info = {(r["model"], r["policy"]): r for r in read("transfer")}
    fig, axs = plt.subplots(1, 2, figsize=(7.1, 2.72))
    maxr = max(float(r["own_coverage"]) for r in info.values())
    upper = max(10, 5 * np.ceil((maxr * 100 + 3) / 5))
    for j, (ax, model) in enumerate(zip(axs, MODE)):
        for i, p in enumerate(POL):
            r = info[model, p]
            y = len(POL) - 1 - i
            acc, cov, shuffle = [
                100 * float(r[k]) for k in ["own", "own_coverage", "reassigned"]
            ]
            ax.plot([0, cov], [y, y], lw=5, color=PALE, solid_capstyle="butt")
            ax.scatter(
                [cov], [y], s=36, facecolors="white", edgecolor=NAVY, lw=1.05, zorder=4
            )
            ax.scatter([acc], [y], s=14, c=TEAL, zorder=5)
            ax.scatter([shuffle], [y], s=20, marker="|", color=RUST, lw=1.5, zorder=6)
            ax.text(
                cov + 0.035 * upper,
                y,
                f"{acc:.1f}",
                va="center",
                ha="left",
                fontsize=7.4,
            )
        ax.set(
            xlim=(-0.025 * upper, upper * 1.07),
            ylim=(-0.6, 6.6),
            yticks=range(len(POL)),
            yticklabels=NAMES[::-1] if j == 0 else [""] * len(POL),
        )
        ax.set_title(("A   " if not j else "B   ") + LABELS[j], pad=8)
        ax.grid(axis="x", lw=0.65, color=PALE)
        ax.xaxis.set_major_locator(MaxNLocator(5, steps=[1, 2, 2.5, 5, 10]))
        ax.axhline(5.55, lw=0.6, color=PALE)
    legend = [
        Line2D([], [], ls="", marker="o", color=TEAL, ms=4, label="Selected (%)"),
        Line2D(
            [],
            [],
            ls="",
            marker="o",
            mfc="white",
            mec=NAVY,
            ms=6,
            label="Oracle coverage",
        ),
        Line2D(
            [],
            [],
            ls="",
            marker="|",
            color=RUST,
            mew=1.5,
            ms=8,
            label="Reassigned pool",
        ),
    ]
    fig.subplots_adjust(bottom=0.20, top=0.87, left=0.125, right=0.975, wspace=0.11)
    fig.legend(
        handles=legend,
        loc="lower center",
        ncol=3,
        frameon=False,
        handletextpad=0.3,
        columnspacing=1.6,
        bbox_to_anchor=(0.5, -0.035),
    )
    save(fig, "selection")


def shifts():
    fig, (a, b) = plt.subplots(
        1, 2, figsize=(7.15, 2.85), gridspec_kw={"width_ratios": [0.95, 1.18]}
    )
    a.set_title("A   Paired accuracy differences", pad=10)
    b.set_title("B   Recovery by rule group (%)", pad=10)
    rows = [r for r in read("contrasts") if r["model"] == "pooled"]
    a.axvline(0, lw=1, color=NAVY)
    a.grid(axis="x", lw=0.6, color=PALE)
    a.set_yticks(range(4), [(r["left"] + " − " + r["right"]) for r in rows][::-1])
    for i, r in enumerate(rows):
        mid, lo, hi = [float(r[k]) for k in ["pp", "lo", "hi"]]
        c = BLUE if i < 2 else TEAL
        a.plot([lo, hi], [3 - i] * 2, color=c, lw=1.6)
        a.scatter(mid, 3 - i, color=c, s=24, edgecolor="white", linewidth=0.6, zorder=4)
    a.set_ylim(-0.48, 3.48)
    a.set_xlabel("Percentage points", labelpad=5)
    a.xaxis.set_major_locator(MaxNLocator(5))
    data = {
        (r["policy"], r["group"]): 100 * float(r["exact"])
        for r in read("strata")
        if r["model"] == "pooled"
    }
    mat = np.array([[data[p, k] for p in POL[1:]] for k in BOOK])
    cm = LinearSegmentedColormap.from_list(
        "sea", ["#f0f5f7", "#92ccbf", TEAL, "#143b50"]
    )
    top = max(10, mat.max())
    b.imshow(mat, cmap=cm, vmin=0, vmax=top, aspect="auto")
    for i, j in np.ndindex(mat.shape):
        v = mat[i, j]
        b.text(
            j,
            i,
            "0" if v == 0 else f"{v:.1f}",
            color=NAVY if v < 0.58 * top else "white",
            ha="center",
            va="center",
            fontsize=7.2,
        )
    b.set(
        xticks=range(6),
        xticklabels=POL[1:],
        yticks=range(6),
        yticklabels=[k.title() for k in BOOK],
    )
    b.tick_params(labelsize=7.5)
    fig.subplots_adjust(bottom=0.18, top=0.86, left=0.113, right=0.986, wspace=0.41)
    save(fig, "comparison")


if __name__ == "__main__":
    selection()
    shifts()
