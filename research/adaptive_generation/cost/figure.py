"""Rebuild the figure from the two locked response sets, without new model calls."""

import json
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

from .design import HERE

navy, teal, muted = "#142e47", "#00786f", "#52677c"
mpl.rcParams.update(
    {
        "font.size": 9,
        "text.color": navy,
        "axes.labelcolor": navy,
        "xtick.color": muted,
        "ytick.color": muted,
        "font.family": "DejaVu Sans",
    }
)
s = json.loads((HERE / "results/natural.json").read_text())["summary"]
fig, ax = plt.subplots(figsize=(4.4, 2.50))
fig.subplots_adjust(left=0.12, right=0.61, top=0.92, bottom=0.19)
ax.set(
    xlim=(1.9, 3.12),
    ylim=(0.15, 0.39),
    xticks=[2, 3],
    yticks=[0.15, 0.2, 0.25, 0.3, 0.35],
)
ax.set_xticklabels(["2 fields", "3 fields"], color=navy)
ax.set_axisbelow(True)
ax.grid(axis="y", color="#dce3eb", lw=0.7)
ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
ax.tick_params(length=0)
for sp in ax.spines.values():
    sp.set_visible(False)
x = [2, 3]
for label, keys, col, style in [
    ("Hindsight limit", ["upper2", "upper3"], muted, "--"),
    ("Original", ["V", "V"], navy, "-"),
    ("Cost reminder", ["C", "C"], teal, "-"),
]:
    vals = [s[k][f"score{n}"] for n, k in zip(x, keys)]
    ax.plot(x, vals, color=col, lw=1.9, ls=style, marker="o", ms=5, clip_on=False)
    offset = (
        -0.024
        if label == "Original"
        else 0.020 if label == "Hindsight limit" else 0.008
    )
    ax.text(
        2.03,
        vals[0] + offset,
        f"{vals[0]:.1%}",
        color=col,
        weight="bold",
        bbox=dict(facecolor="white", edgecolor="none", pad=0.4, alpha=0.95),
    )
    ax.text(
        3.07,
        vals[1],
        f"{vals[1]:.1%}  {label}",
        color=col,
        va="center",
        clip_on=False,
        fontsize=8.5,
        weight="bold" if label != "Hindsight limit" else "normal",
    )
ax.set_xlabel("Verification budget", labelpad=5, fontsize=9)
fig.savefig(
    HERE / "paper/budget.png",
    dpi=240,
    bbox_inches="tight",
    pad_inches=0.06,
    facecolor="white",
)
