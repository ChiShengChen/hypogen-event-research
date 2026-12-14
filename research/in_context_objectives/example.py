"""A concrete accepted change, selected after observing Astra's results."""

from design import bank, effect, predict, errors
from runner import replay
from figures import plt, np, save, heading, INK, TEAL, GOLD, GRID, Line2D


def figure(png=None):
    answers, _ = replay("astra")
    row = bank()[8]["a"]
    hs = [answers[8, "A6", r]["a"] for r in [0, 2]]
    assert hs == [(4, 9, 3), (3, 10, 3)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 6))
    fig.subplots_adjust(left=0.065, right=0.955, bottom=0.202, top=0.716, wspace=0.16)
    heading(
        fig,
        "A better verifier score can hide more mistakes",
        "Astra A6   /   packet 8, item a   /   compute savings   /   true effect = min(10 + x, 18) × (11 + y) − 228",
    )
    boundaries = [
        sum(effect(row["task"], x, y) <= 0 for y in range(11)) for x in range(11)
    ]
    for i, (ax, h) in enumerate(zip(axes, hs)):
        s, l, r = h
        xs = np.arange(12) - 0.5
        true = [v - 0.5 for v in boundaries]
        pred = [(l if x < s else r) - 0.5 for x in range(11)]
        ax.set_title(
            f"{'First' if i==0 else 'Selected'} rule   {h}   ·   {errors(row,h)} visible, {errors(row,h,'T')} held-out errors",
            fontsize=11.4,
            pad=12,
        )
        ax.fill_between(xs, true + [true[-1]], 10.5, step="post", color="#E4F0ED")
        ax.step(xs, true + [true[-1]], where="post", color=TEAL, lw=1.5)
        ax.step(xs, pred + [pred[-1]], where="post", color=INK, lw=2.2, ls="--")
        for split, color, marker in [("S", "#2B5CBA", "o"), ("T", GOLD, "X")]:
            points = [
                xy
                for xy in row[split]
                if predict(h, *xy) != (effect(row["task"], *xy) > 0)
            ]
            x, y = zip(*points)
            ax.scatter(
                x, y, c=color, s=68, marker=marker, edgecolor="white", lw=0.7, zorder=6
            )
        ax.set_xlim(-0.5, 10.5)
        ax.set_ylim(-0.5, 10.5)
        ax.set_xticks(range(11))
        ax.set_yticks(range(11))
        ax.set_xlabel("Demand index x")
        if i == 0:
            ax.set_ylabel("Saving index y")
        ax.set_axisbelow(True)
        ax.grid(color=GRID, alpha=0.8)
    fig.legend(
        [
            Line2D([], [], c=TEAL),
            Line2D([], [], c=INK, ls="--"),
            Line2D([], [], c="#2B5CBA", marker="o", ls=""),
            Line2D([], [], c=GOLD, marker="X", ls=""),
        ],
        ["True threshold", "Proposed threshold", "Visible error", "Held-out error"],
        loc="lower center",
        bbox_to_anchor=(0.5, 0.013),
        frameon=False,
        ncol=4,
    )
    save(fig, "example", png)


if __name__ == "__main__":
    figure()
