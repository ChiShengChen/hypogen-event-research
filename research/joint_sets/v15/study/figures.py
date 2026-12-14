"""Draw figures from the public scores. SVG text remains selectable."""

import json
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
from .external import read
from .experiment import OUT

INK = "#162e45"
GREY = "#50647b"
GRID = "#dae4eb"
TEAL = "#00786d"
BLUE = "#315db3"
RUST = "#b54422"
plt.rcParams.update(
    {
        "svg.fonttype": "none",
        "svg.hashsalt": "hypogen15",
        "font.family": "DejaVu Sans",
        "font.size": 10.5,
        "text.color": INK,
        "axes.labelcolor": GREY,
        "axes.edgecolor": GRID,
        "axes.spines.top": False,
        "axes.spines.bottom": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "xtick.color": GREY,
        "ytick.color": GREY,
        "axes.axisbelow": True,
    }
)


def canvas(title, subtitle):
    fig = plt.figure(figsize=(12, 5.5))
    fig.text(0.055, 0.898, title, size=19, weight="bold")
    fig.text(0.055, 0.829, subtitle, size=11.5, color=GREY)
    return fig


def save(fig, name, remark):
    fig.text(0.055, 0.048, remark, size=10, color=GREY)
    fig.savefig(OUT / (name + ".svg"), metadata={"Date": None})
    plt.close(fig)


def prep(ax, title, grid="y"):
    ax.set_title(title, loc="left", pad=15, weight="bold", color=INK, fontsize=12)
    ax.grid(axis=grid, color=GRID, lw=0.8)
    ax.tick_params(length=0, pad=6)


def primary():
    fig = canvas(
        "Small gains in simulation did not transfer",
        "Left, 2,000 paired test trees. Right, mean utilities on held-out issuer and digit groups at a cost of 0.04 per check.",
    )
    ax = fig.add_axes([0.165, 0.245, 0.322, 0.45])
    prep(ax, "Paired net utility gain", "x")
    ax.axvline(0, color=GREY, lw=1.2)
    data = json.loads((OUT / "primary.json").read_text())["primary"]
    for i, key in enumerate(("nominal", "mixture", "global")):
        r = data[key]
        ax.plot([r["lo"], r["hi"]], [2 - i] * 2, lw=2.7, color=TEAL)
        ax.scatter([r["delta"]], [2 - i], s=66, color=TEAL, zorder=5, edgecolor="white")
        ax.text(
            r["delta"],
            2 - i + 0.19,
            f"+{r['delta']:.5f}",
            ha="center",
            color=TEAL,
            weight="bold",
        )
    ax.set(
        xlim=(-0.0004, 0.0101),
        ylim=(-0.4, 2.58),
        yticks=[2, 1, 0],
        yticklabels=["vs nominal", "vs 30% mixture", "vs global scale"],
        xticks=[0, 0.0025, 0.005, 0.0075, 0.01],
    )
    ax.set_xlabel("Learned edge weights minus comparator", labelpad=10)
    other = fig.add_axes([0.59, 0.245, 0.36, 0.45])
    prep(other, "Realized net utility", "y")
    table = {(r["dataset"], r["method"]): float(r["net"]) for r in read("external")}
    for j, (k, lab, col) in enumerate(
        [
            ("nominal", "Nominal", BLUE),
            ("adaptive", "Learned", TEAL),
            ("independent", "Independent", GREY),
        ]
    ):
        for i, domain in enumerate(["filing", "digits"]):
            v = table[domain, k]
            x = i + 0.27 * (j - 1)
            other.bar(x, v, color=col, width=0.235, label=lab if i == 0 else None)
            other.text(x, v + 0.045, f"{v:.3f}", ha="center", size=9.2)
    other.set(
        ylim=(0, 1.65),
        xticks=[0, 1],
        xticklabels=["54 filings", "1,797 digit images"],
        yticks=[0, 0.5, 1.0, 1.5],
    )
    other.legend(
        ncol=3,
        frameon=False,
        loc="lower center",
        bbox_to_anchor=(0.5, -0.36),
        fontsize=9,
    )
    save(
        fig,
        "outcomes",
        "Intervals use a paired bootstrap with 98.33% coverage per contrast. External scores give equal weight to each held-out group.",
    )


def diagnostics():
    fig = canvas(
        "Where edge shrinkage helps, and where it fails",
        "The calibrator assesses sign confidence. A separate model estimates edge strength for the decision policy.",
    )
    a = fig.add_axes([0.10, 0.255, 0.335, 0.43])
    b = fig.add_axes([0.575, 0.255, 0.365, 0.43])
    prep(a, "Observed sign accuracy")
    a.plot([0.40, 1], [0.40, 1], ls=":", lw=1.4, color=GREY)
    for name, label, col, m in [
        ("normal", "Normal approximation", RUST, "o"),
        ("logistic", "Logistic calibration", TEAL, "s"),
    ]:
        rows = [r for r in read("bins") if r["method"] == name]
        a.plot(
            [float(r["estimated"]) for r in rows],
            [float(r["observed"]) for r in rows],
            marker=m,
            lw=2,
            color=col,
            label=label,
        )
    a.set(xlim=(0.4, 1), ylim=(0.4, 1), xticks=[0.4, 0.6, 0.8, 1])
    a.set_xlabel("Predicted probability of a correct sign", labelpad=10)
    a.legend(frameon=False, fontsize=9, loc="upper left")
    prep(b, "Net utility relative to independence")
    b.axhline(0, color=GREY, lw=1)
    for key, col, label, marker in [
        ("nominal", BLUE, "Nominal", "o"),
        ("adaptive", TEAL, "Learned", "s"),
        ("rectangular", RUST, "Robust", "^"),
    ]:
        records = [r for r in read("sensitivity") if r["method"] == key]
        b.plot(
            [float(r["error"]) for r in records],
            [float(r["gain"]) for r in records],
            color=col,
            label=label,
            marker=marker,
            markersize=4,
        )
    b.set(ylim=(-0.125, 0.030), xlim=(-0.01, 1.01), yticks=[-0.12, -0.08, -0.04, 0])
    b.xaxis.set_major_formatter(PercentFormatter(xmax=1))
    b.set_xlabel("Extra sign flips per edge", labelpad=10)
    b.legend(frameon=False, fontsize=9, loc="lower left")
    save(
        fig,
        "diagnostics",
        "Finite history already creates estimation errors at 0% extra flips. The 11 points reuse the same trees and are not independent trials.",
    )


def costs():
    fig = canvas(
        "Most of the apparent gain comes from allocating checks",
        "All three strategies use the same learned graph and the same average number of checks at each fee.",
    )
    ax = fig.add_axes([0.11, 0.225, 0.82, 0.46])
    prep(ax, "Net utility")
    for rows, key, label, color, marker in [
        (read("fees"), "fixed_match", "Fixed, uniform allocation", GREY, "^"),
        (
            read("allocation"),
            "allocated_fixed",
            "Fixed, prioritized allocation",
            RUST,
            "s",
        ),
        (read("fees"), "adaptive", "Adaptive", TEAL, "o"),
    ]:
        sub = [r for r in rows if r["method"] == key]
        ax.plot(
            [float(r["fee"]) for r in sub],
            [float(r["net"]) for r in sub],
            label=label,
            color=color,
            marker=marker,
            lw=2,
            markersize=6,
            markeredgecolor="white",
            markeredgewidth=0.5,
        )
    ax.set_ylim(0.775, 0.832)
    ax.set_xlabel("Fee per observed field", labelpad=8)
    ax.legend(frameon=False, loc="upper right", fontsize=10)
    save(
        fig,
        "allocation",
        "The prioritized comparator was added after the primary test. It may choose cases but must fix its questions before seeing any answers.",
    )


if __name__ == "__main__":
    primary()
    diagnostics()
    costs()
