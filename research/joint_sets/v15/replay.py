"""Reproduce the exploratory V14 fee sweep. No V15 training or test data."""

import csv
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt

from ..robust import commitment, diagnose, transfer
from ..robust.core import Check, Problem, beliefs, family

HERE = Path(__file__).resolve().parent
PRICES = (0.0, 0.001, 0.005, 0.01, 0.015, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08)
POLICIES = ("nominal", "fixed_prior", "rectangular")


def csv_write(path, rows):
    with (HERE / path).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def replay():
    data = transfer.records()
    test = [r for r in data if r["year"] == 2025]
    plans = commitment.menu(transfer.problem())
    cards = [
        dict(stance="up", evidence_ids=["statement"], quality=1.0) for _ in range(4)
    ]
    rows = []
    for price in PRICES:
        task = Problem(
            cards,
            [Check(i, 1.0, 1.0, price) for i in (0, 3)],
            budget=0.16,
            targets=transfer.TARGETS,
        )
        for case in test:
            past = transfer.training(data, case)
            assert all(
                r["ticker"] != case["ticker"] and r["filed"] < case["filed"]
                for r in past
            )
            p, odds = transfer.fit(past)
            models = beliefs(*family(p, [0, 1, 2], odds))
            nominal = commitment.best(plans, models["N"], price)
            fixed = commitment.best(plans, models["R"], price)
            robust = task.solve(models["R"])
            stop, gain = diagnose.root_values(models["R"], price)
            # Agreement of two solvers for known priors and two independent
            # implementations of the per-history robust recursion.
            assert (
                abs(nominal[1] + max(0, nominal[2]) - task.solve(models["N"]).value)
                < 1e-9
            )
            assert abs(robust.value - stop - max(0, gain)) < 1e-9
            assert abs(stop - fixed[1]) < 1e-9 and fixed[2] >= gain - 1e-9
            # Settle only after selecting all three strategies.
            world = sum(b << i for i, b in enumerate(transfer.indicators(case)))
            row = dict(price=price, issuer=case["ticker"], quarter=case["quarter"])
            for key, (j, _, delta, net) in zip(POLICIES[:2], (nominal, fixed)):
                row[key + "_gain"] = round(delta, 10)
                row[key + "_queries"] = int(plans[3][j, world])
                row[key + "_net"] = round(float(net[world]), 8)
            row.update(
                rectangular_gain=round(gain, 10),
                rectangular_queries=int(robust.by_world[world, 4]),
                rectangular_net=round(float(robust.by_world[world, 0]), 8),
            )
            for key in POLICIES:
                assert (row[key + "_queries"] > 0) == (row[key + "_gain"] > 1e-12)
            rows.append(row)
    assert (
        len(rows)
        == len({(r["issuer"], r["quarter"], r["price"]) for r in rows})
        == 42 * len(PRICES)
    )
    return rows


def summarize(rows):
    out = []
    for price in PRICES:
        sample = [r for r in rows if r["price"] == price]
        row = dict(price=price, n=len(sample))
        for key in POLICIES:
            row[key + "_started"] = sum(r[key + "_queries"] > 0 for r in sample)
            for metric in ("gain", "queries", "net"):
                field = key + "_" + metric
                row[field] = round(mean(r[field] for r in sample), 9)
        out.append(row)
    return out


def chart(summary):
    plt.rcParams.update(
        {
            "svg.fonttype": "none",
            "svg.hashsalt": "v15-fees",
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "text.color": "#16304b",
            "axes.labelcolor": "#526778",
            "xtick.color": "#526778",
            "ytick.color": "#526778",
        }
    )
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.7))
    fig.subplots_adjust(left=0.07, right=0.97, bottom=0.22, top=0.68, wspace=0.22)
    fig.text(
        0.065,
        0.89,
        "How the cost of checking changes the decision",
        fontsize=18,
        weight="bold",
    )
    fig.text(
        0.065,
        0.82,
        "Exploratory V14 replay   /   42 filings from 14 issuers   /   up to two checks per filing",
        color="#526778",
        fontsize=11,
    )
    for ax, field, title in zip(
        axes,
        ("started", "net"),
        ("Filings with at least one check", "Mean realized net utility"),
    ):
        ax.set_title(
            title, loc="left", color="#16304b", weight="bold", pad=10, fontsize=11
        )
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=6)
        ax.set_xticks([0, 0.02, 0.04, 0.06, 0.08])
        ax.set_xlabel("Cost per check", labelpad=8)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#dbe4ed")
        for key, label, style, color in zip(
            POLICIES,
            (
                "Nominal",
                "One fixed adverse prior",
                "Adverse prior can change after answers",
            ),
            ("o-", "s-", "^--"),
            ("#285fa3", "#007568", "#bd4928"),
        ):
            ax.plot(
                PRICES,
                [r[key + "_" + field] for r in summary],
                style,
                label=label,
                color=color,
                markersize=5.5,
                linewidth=2,
                markeredgecolor="white",
                markeredgewidth=0.6,
            )
    axes[0].set(ylim=(-2, 44), yticks=[0, 10, 20, 30, 42])
    axes[1].set(ylim=(0, 0.36), yticks=[0, 0.1, 0.2, 0.3])
    fig.legend(
        *axes[0].get_legend_handles_labels(),
        loc="lower center",
        ncol=3,
        frameon=False,
        bbox_to_anchor=(0.5, 0.01)
    )
    fig.savefig(HERE / "cost.svg", metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    rows = replay()
    summary = summarize(rows)
    csv_write("by_case.csv", rows)
    csv_write("cost.csv", summary)
    chart(summary)
