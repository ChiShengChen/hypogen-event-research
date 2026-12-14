"""Draw the two result figures from the archived tables, without model calls."""

import json
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import PercentFormatter
from numpy.polynomial import Polynomial
import numpy as np
from .analysis import read, HERE

INK = "#142e48"
MUTE = "#4d6379"
GRID = "#d9e3ed"
C = {"I": MUTE, "N": "#275db0", "S": "#007364", "R": "#b8461f"}
NAMES = {"N": "Nominal", "I": "Independent", "S": "Shrinkage", "R": "Robust"}
plt.rcParams.update(
    {
        "svg.fonttype": "none",
        "svg.hashsalt": "v14",
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "text.color": INK,
        "axes.labelcolor": MUTE,
        "axes.edgecolor": GRID,
        "xtick.color": MUTE,
        "ytick.color": MUTE,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.spines.bottom": False,
        "axes.axisbelow": True,
    }
)


def canvas(title, detail, h=6.5):
    fig = plt.figure(figsize=(12, h))
    fig.text(0.065, 0.91, title, size=20, weight="bold")
    fig.text(0.065, 0.852, detail, size=11.5, color=MUTE)
    return fig


def save(fig, name):
    fig.savefig(HERE / name, metadata={"Date": None})
    plt.close(fig)


def curves():
    stats = json.loads((HERE / "summary.json").read_text())
    fig = canvas(
        "How much sign error can each policy tolerate?",
        "Mean net utility relative to ignoring all edges. Markers show the 11 registered rates on 1,000 trees.",
    )
    ax = fig.add_axes([0.10, 0.19, 0.64, 0.59])
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.axhline(0, color=MUTE, linewidth=1.3)
    x = np.linspace(0, 1, 301)
    for policy, marker, y in zip("NSR", "os^", [0.70, 0.53, 0.36]):
        d = stats["gain_vs_I"][policy]
        poly = Polynomial(d["coeff"])
        line = ax.plot(
            x,
            poly(x),
            lw=2.6,
            color=C[policy],
            marker=marker,
            markevery=30,
            ms=6,
            markeredgecolor="white",
            markeredgewidth=0.8,
            zorder=3,
        )[0]
        line.set_linestyle({"N": "-", "R": (0, (4, 2)), "S": "-"}[policy])
        fig.text(0.78, y, NAMES[policy], size=12, weight="bold", color=C[policy])
        fig.text(
            0.78,
            y - 0.060,
            f"{d['first']:.2%}",
            size=20,
            weight="bold",
            color=C[policy],
        )
        ax.scatter(
            [d["first"]],
            [0],
            facecolor="white",
            edgecolors=C[policy],
            s=42,
            zorder=5,
            lw=2,
            marker=marker,
        )
    fig.text(0.78, 0.782, "BREAK-EVEN RATE", size=10, color=MUTE, weight="bold")
    ax.set(
        xlim=(-0.01, 1.01),
        ylim=(-0.064, 0.028),
        xticks=np.linspace(0, 1, 6),
        yticks=np.arange(-0.06, 0.021, 0.02),
        xlabel="Probability of reversing each edge sign",
    )
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=1))
    ax.tick_params(length=0, pad=8)
    ax.set_ylabel("Net utility gain", labelpad=10)
    ax.set_xlabel("Probability of reversing each edge sign", labelpad=10)
    fig.text(
        0.065,
        0.041,
        "Above zero, using the graph helps. The crossings depend on this generator, utility and query budget.",
        size=10.5,
        color=MUTE,
    )
    save(fig, "crossings.svg")


def transfer():
    fig = canvas(
        "The robust policy stopped in all 42 filing cases",
        "14 held-out issuers across three quarters in 2025. Each of the two observable fields cost 0.08 utility units.",
    )
    score = {r["policy"]: r for r in read("history_summary.csv")}
    keys = ["N", "R", "S", "I"]
    ax = fig.add_axes([0.19, 0.23, 0.36, 0.49])
    right = fig.add_axes([0.65, 0.23, 0.27, 0.49])
    for axis, field, title, limits, ticks in [
        (ax, "net", "Realized net utility", (-0.14, 0.27), [-0.1, 0, 0.1, 0.2]),
        (right, "questions", "Checks per filing", (0, 2), [0, 1, 2]),
    ]:
        axis.grid(axis="x", color=GRID)
        axis.axvline(0, color=MUTE, lw=1)
        axis.set(xlim=limits, ylim=(-0.55, 3.55), xticks=ticks, yticks=[])
        axis.set_title(title, loc="left", pad=12, weight="bold", size=13)
        axis.tick_params(length=0, pad=6)
        for i, key in enumerate(keys):
            y = 3 - i
            val = float(score[key][field])
            axis.barh(y, val, height=0.47, color=C[key])
            if field == "net":
                axis.text(
                    -0.151,
                    y,
                    NAMES[key],
                    ha="right",
                    va="center",
                    weight="bold",
                    color=C[key],
                )
                axis.text(
                    val + 0.008 if val >= 0 else 0.008,
                    y,
                    f"{val:+.3f}",
                    va="center",
                    size=11,
                )
            else:
                axis.text(val + 0.05, y, f"{val:.2f}", va="center", size=11)
    fig.text(
        0.065,
        0.092,
        "Only revenue growth and gross margin growth could be revealed. The targets were operating income and margin growth.",
        size=10.2,
        color=MUTE,
    )
    fig.text(
        0.065,
        0.048,
        "Retrospective partial-disclosure task. All estimates exclude the held-out issuer and later filings.",
        size=10.2,
        color=MUTE,
    )
    save(fig, "transfer.svg")


if __name__ == "__main__":
    curves()
    transfer()
