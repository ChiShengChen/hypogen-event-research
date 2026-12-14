"""All curves are deterministic. Times are counts of binary queries."""

import csv
from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from experiments import write, grid, laws, lengths, kernel
from policy import Policy, capacity


def table(name):
    with Path("results", name + ".csv").open() as f:
        return list(csv.DictReader(f))


def comparison():
    for h in range(4, 17, 2):
        K = capacity(3, h)
        x = grid(3, K)
        v = np.arange(1, K + 1)
        r = 2 * np.ceil(np.log2(3 * v) / 2)
        prob = laws(K)["small"]
        base = lengths(Policy(3, K, h), x).reshape(K, 6).mean(1)
        extra = lengths(Policy(3, K, h + 1, kernel(K, 1)), x).reshape(K, 6).mean(1)
        lower = h - prob @ r + 5 / 3
        assert prob @ base >= lower - 1e-8
        yield dict(h=h, K=K, base=prob @ base, lower=lower, extra=prob @ extra)


navy, teal, brown, grey = "#142F46", "#007963", "#AD491F", "#6C8191"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 8.3,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#A6B3B7",
        "axes.titlesize": 9.4,
        "axes.titleweight": "bold",
        "axes.titlepad": 9,
        "axes.labelcolor": navy,
        "axes.titlecolor": navy,
        "text.color": navy,
        "xtick.color": navy,
        "ytick.color": navy,
        "legend.frameon": False,
        "legend.fontsize": 7.3,
        "pdf.fonttype": 42,
        "axes.axisbelow": True,
    }
)


def save(fig, name):
    for ext in ["pdf", "png"]:
        meta = {"CreationDate": None, "ModDate": None} if ext == "pdf" else None
        fig.savefig(
            "paper/" + name + "." + ext,
            metadata=meta,
            bbox_inches="tight",
            pad_inches=0.06,
            dpi=200,
        )
    plt.close(fig)


def frontier():
    write("frontier", comparison())
    data = table("frontier")
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.05, 2.55), gridspec_kw={"wspace": 0.37})
    a.set_title("a   One more allowed query", loc="left")
    h = [int(r["h"]) for r in data]
    for key, lab, c, mark in [
        ("base", "Tight construction", navy, "o-"),
        ("lower", "Lower bound at h", brown, "--"),
        ("extra", "Weighted at h + 1", teal, "s-"),
    ]:
        a.plot(
            h, [float(r[key]) for r in data], mark, color=c, label=lab, lw=1.65, ms=3.6
        )
    a.set(
        xlabel="Minimum worst-case depth  h",
        ylabel="Mean queries",
        xticks=h,
        yticks=range(2, 17, 2),
        ylim=(1, 16.8),
    )
    a.legend(loc="upper left", handlelength=1.7, borderpad=0.25)
    a.grid(axis="y", color="#DFE5E7")
    b.set_title("b   Slack at a fixed budget of 12", loc="left")
    rows = [r for r in table("budgets") if r["law"] == "small" and r["budget"] == "12"]
    S = [int(r["spare"]) for r in rows]
    for key, lab, c, mark in [
        ("mean", "Weighted tree", teal, "s-"),
        ("L", "Cost estimate L", navy, "o--"),
        ("lower", "Entropy lower bound", brown, "--"),
    ]:
        b.plot(
            S, [float(r[key]) for r in rows], mark, color=c, label=lab, lw=1.6, ms=3.5
        )
    b.set_xscale("log", base=2)
    b.set(
        xlabel="Unused binary slots  S = 4096 − 3K",
        ylabel="Mean queries",
        ylim=(0, 13),
        yticks=range(0, 13, 2),
    )
    b.set_xticks([1, 8, 64, 512, 2048], ["1", "8", "64", "512", "2048"])
    b.legend(loc="lower left", handlelength=1.7, borderpad=0.2)
    b.grid(axis="y", color="#DFE5E7")
    save(fig, "frontier")


def external():
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.05, 2.63), gridspec_kw={"wspace": 0.55})
    names = ["Small", "Middle", "Mixture", "Flat"]
    a.set_title("a   Savings after a distribution shift", loc="left")
    data = table("shift")
    values = np.array(
        [100 * (1 - float(r["validation"]) / float(r["base"])) for r in data]
    ).reshape(4, 4)
    a.imshow(
        values,
        aspect="auto",
        norm=TwoSlopeNorm(vcenter=0, vmin=-10, vmax=55),
        cmap=LinearSegmentedColormap.from_list(
            "diff", ["#E39C75", "#F5F6F3", "#007763"]
        ),
    )
    for i, j in np.ndindex(values.shape):
        v = values[i, j]
        a.text(
            j,
            i,
            ("0%" if abs(v) < 0.05 else f"{v:+.1f}%").replace("-", "−"),
            ha="center",
            va="center",
            color="white" if v > 24 else navy,
            fontsize=8.2,
            weight="bold",
        )
    a.set_xticks(range(4), names)
    a.set_yticks(range(4), names)
    a.set(xlabel="Test distribution", ylabel="Training distribution")
    a.tick_params(length=0, labelsize=7.3)
    rows = table("replay_summary")
    b.set_title("b   Unrestricted held-out replay", loc="left")
    for key, lab, col, marker in [
        ("refine", "Refinement", navy, "o"),
        ("learned", "Guard", brown, "^"),
        ("selected", "Selected", teal, "s"),
    ]:
        y = np.arange(4) + {"refine": -0.16, "learned": 0, "selected": 0.16}[key]
        b.scatter(
            [float(r[key]) for r in rows], y, color=col, label=lab, s=27, marker=marker
        )
    b.set(xlabel="Mean queries", ylim=(3.45, -0.5), xlim=(0, 24))
    b.set_yticks(range(4), ["PVF", "PVMF", "Digits 3", "Digits 4"])
    b.grid(axis="x", color="#DFE5E7")
    b.legend(loc="lower right", handletextpad=0.3, handlelength=1)
    save(fig, "heldout")


if __name__ == "__main__":
    frontier()
    external()
