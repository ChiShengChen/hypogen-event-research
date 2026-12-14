"""Generate the two figures used in the experiment note."""

import numpy as np, csv
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch
from tasks import OUT, ROOT, GRID, values
from challenge import hard

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "text.color": "#193347",
        "axes.labelcolor": "#193347",
        "xtick.color": "#193347",
        "ytick.color": "#193347",
        "axes.titleweight": "bold",
    }
)


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def save(fig, key):
    fig.savefig(ROOT / "paper" / (key + ".png"), dpi=230, facecolor="white")
    plt.close(fig)


def challenge_plot():
    data = read("challenge")
    mat = np.zeros((4, 12), int)
    for r in data:
        mat["FCGP".index(r["slot"]), int(r["task"])] = int(r["fit"]) + int(r["exact"])
    palette = ["#b44031", "#f3ad4e", "#0a766c"]
    fig, ax = plt.subplots(figsize=(8.1, 2.86))
    fig.subplots_adjust(left=0.228, right=0.915, top=0.82, bottom=0.23)
    ax.imshow(mat, aspect="auto", cmap=ListedColormap(palette), vmin=0, vmax=2)
    labels = [
        "F   Examples only",
        "C   Draft + loss",
        "G   Aligned errors",
        "P   Reversed errors",
    ]
    ax.set_yticks(range(4), labels)
    ax.set_xticks(range(12), [f"{i:02d}" for i in range(12)])
    ax.xaxis.tick_top()
    ax.tick_params(length=0, pad=7)
    for i in range(4):
        for j in range(12):
            v = mat[i, j]
            ax.text(
                j,
                i,
                ["×", "S", "✓"][v],
                ha="center",
                va="center",
                fontsize=13,
                color="white" if v != 1 else "#3e321d",
                fontweight="bold",
            )
        ax.text(
            11.65,
            i,
            str(sum(mat[i] == 2)) + "/12",
            ha="left",
            va="center",
            fontweight="bold",
        )
    for j in range(13):
        ax.axvline(j - 0.5, color="white", lw=2.2)
    for i in range(5):
        ax.axhline(i - 0.5, color="white", lw=2.2)
    for sp in ax.spines.values():
        sp.set_visible(False)
    fig.legend(
        handles=[
            Patch(color=palette[i], label=s)
            for i, s in [
                (2, "Exact on 277 hidden points"),
                (1, "Fits 12 examples only"),
                (0, "Fails on examples"),
            ]
        ],
        ncol=3,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.007),
        frameon=False,
        handlelength=1.2,
        columnspacing=1.8,
    )
    save(fig, "challenge")


def counterexamples():
    data = read("challenge")
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 4.25))
    fig.subplots_adjust(left=0.085, right=0.96, bottom=0.245, top=0.865, wspace=0.26)
    for ax, i in zip(axes, [11, 5]):
        t = hard()[i]
        r = next(r for r in data if int(r["task"]) == i and r["slot"] == "F")
        x, y = np.array(GRID).T
        grid = np.zeros((17, 17))
        grid[y + 8, x + 8] = values(r["answer"]) != values(t["expr"])
        ax.imshow(
            grid,
            origin="lower",
            extent=(-8.5, 8.5, -8.5, 8.5),
            vmin=0,
            vmax=1,
            cmap=ListedColormap(["#dfece9", "#eea881"]),
        )
        ax.add_patch(plt.Rectangle((-4.5, -4.5), 9, 9, fill=False, lw=1, ec="#3c6380"))
        ax.scatter(
            x[t["tr"]],
            y[t["tr"]],
            marker="o",
            s=18,
            c="#174157",
            lw=0.4,
            edgecolors="white",
        )
        q = next(q for q in read("query") if int(q["task"]) == i)
        ax.scatter(
            int(q["query_x"]),
            int(q["query_y"]),
            s=130,
            c="#b11941",
            marker="*",
            edgecolor="white",
            lw=0.65,
            zorder=4,
        )
        ax.set_xticks([-8, -4, 0, 4, 8])
        ax.set_yticks([-8, -4, 0, 4, 8])
        ax.set_title(
            f"Task {i:02d}    ·    {277-int(grid.sum())}/277 correct",
            fontsize=11,
            pad=8,
        )
        ax.set_xlabel("x", labelpad=0)
        ax.set_ylabel("y", rotation=0, labelpad=6)
        ax.tick_params(length=0)
        for sp in ax.spines.values():
            sp.set_visible(False)
    from matplotlib.lines import Line2D

    fig.legend(
        handles=[
            Patch(color="#dfece9", label="Matches"),
            Patch(color="#eea881", label="Wrong"),
            Line2D([], [], marker="o", color="#174157", ls="", label="Shown"),
            Line2D(
                [], [], marker="*", color="#b11941", ls="", markersize=11, label="Query"
            ),
        ],
        loc="lower center",
        ncol=4,
        frameon=False,
        bbox_to_anchor=(0.5, 0.015),
        handlelength=1.2,
        columnspacing=1.7,
    )
    save(fig, "witness")


if __name__ == "__main__":
    challenge_plot()
    counterexamples()
