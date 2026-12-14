"""Vector figures use only the analytic bounds and committed measurements."""

import csv
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import ScalarFormatter
from math import ceil, log2

navy, teal, orange, grey = "#172D46", "#007D79", "#C54F26", "#64788D"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.labelsize": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#94A5B5",
        "axes.labelcolor": navy,
        "text.color": navy,
        "axes.titleweight": "bold",
        "axes.titlesize": 10,
        "xtick.color": navy,
        "ytick.color": navy,
        "legend.frameon": False,
        "pdf.fonttype": 42,
        "svg.fonttype": "path",
        "svg.hashsalt": "threshold",
    }
)


def panel(ax, title):
    ax.set_title(title, loc="left", pad=10)
    ax.grid(axis="y", color="#DDE4E9", lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=2, pad=4)


def store(fig, name):
    fig.savefig(
        "paper/" + name + ".pdf",
        bbox_inches="tight",
        pad_inches=0.04,
        metadata={"CreationDate": None, "ModDate": None},
    )
    fig.savefig(name + ".png", bbox_inches="tight", pad_inches=0.04, dpi=190)
    plt.close(fig)


def phase():
    fig, (a, b) = plt.subplots(1, 2, figsize=(7, 2.65), gridspec_kw=dict(wspace=0.37))
    panel(a, "a   Crossing the margin")
    a.set_yscale("log")
    a.set(
        xlim=(0, 1.95),
        ylim=(1.9, 450),
        xlabel=r"Aggregate radius  $\epsilon / \gamma$",
        ylabel="Worst-case queries",
    )
    a.axvline(1, color=grey, lw=1, ls=":")
    a.plot([0, 1], [3, 3], color=navy, lw=2.5)
    a.scatter([1], [3], s=28, edgecolors=navy, facecolors="white", zorder=4)
    a.plot([1, 1.95], [200, 200], color=orange, lw=2.5)
    a.fill_between([1, 1.95], 8, 10, color=teal, alpha=0.35)
    for y in [8, 10]:
        a.plot([1, 1.95], [y, y], color=teal, lw=1)
    a.scatter([1, 1], [200, 10], s=22, color=[orange, teal], zorder=4)
    a.text(0.08, 4.5, "Both   3", weight="bold")
    a.text(1.08, 248, "Fixed   200", color=orange, weight="bold")
    a.text(1.07, 14, "Adaptive   8–10", color=teal, weight="bold", fontsize=8)
    a.text(0.08, 95, r"$n=3$" "\n" "$K=100$", fontsize=9)
    a.set_xticks([0, 0.5, 1, 1.5])
    a.set_yticks([3, 10, 50, 200], ["3", "10", "50", "200"])
    panel(b, "b   The cost of limited interaction")
    b.set_xscale("log", base=2)
    b.set_yscale("log", base=2)
    ks = [2**j for j in range(3, 11)]
    for name, ys, c, m in [
        ("Fixed", [2 * k for k in ks], orange, "o"),
        ("Two rounds", [6 * (ceil((k + 1) ** 0.5) - 1) for k in ks], grey, "s"),
        ("Adaptive", [max(6, 3 + ceil(log2(k))) for k in ks], teal, "^"),
    ]:
        b.plot(ks, ys, color=c, marker=m, lw=1.8, ms=4, label=name)
    b.set_xticks([8, 32, 128, 512], ["8", "32", "128", "512"])
    b.set_yticks([8, 32, 128, 512, 2048], ["8", "32", "128", "512", "2048"])
    b.set(
        xlabel=r"Resolution  $K=\lfloor B/\gamma\rfloor$",
        ylabel="Schedule upper bound",
        ylim=(4, 4500),
    )
    b.legend(loc="upper left", fontsize=7.8, handlelength=1, borderaxespad=0.15)
    store(fig, "phase")


def noise():
    with open("results/noise.csv") as f:
        rows = list(csv.DictReader(f))
    fig, axes = plt.subplots(1, 2, figsize=(7, 2.5), gridspec_kw=dict(wspace=0.30))
    for a, ch, t in zip(
        axes, ["iid", "copy"], ["a   Independent flips", "b   Repeated answers copied"]
    ):
        panel(a, t)
        a.set_xticks([0, 1, 2], ["16", "64", "256"])
        a.set(ylim=(40, 105), xlim=(-0.14, 2.15), xlabel="Resolution  K")
        for name, m, color, marker in [
            ("Binary × 3", "binary3", grey, "s"),
            ("Fixed ML", "ml3", orange, "D"),
            ("Tree walk", "walk", teal, "o"),
        ]:
            y = [
                100 * float(r["accuracy"])
                for r in rows
                if r["noise"] == ch and r["method"] == m
            ]
            a.plot(range(3), y, color=color, lw=1.9, marker=marker, ms=4, label=name)
    axes[0].set_ylabel("Correct on hard swaps (%)")
    axes[0].legend(loc="lower left", fontsize=8)
    store(fig, "noise")


if __name__ == "__main__":
    phase()
    noise()
