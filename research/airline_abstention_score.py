"""Score observed-set predictions independently of the original unrounded winners."""

from statistics import mean
from research import airline_precision as precision, airline_abstention as test
from research import identification_audit
from research.counterfactual_run import write_once
from research.statement_evaluation import write_csv


def evaluate(batches, answers):
    rows = []
    for i, block in enumerate(batches):
        for j, r in enumerate(block):
            shown, truth = precision.certify(r["data"], 1.0)
            for arm in test.PROMPTS:
                guess = answers[f"rounded{i}-{arm}"][f"Q{j}"]
                rows.append(
                    dict(
                        issuer=r["issuer"],
                        pair=r["pair"],
                        kind=r["kind"],
                        side=r["side"],
                        method=arm,
                        batch=i,
                        question=j,
                        rounded=shown,
                        pivot=precision.boundary(r["data"])[1],
                        truth=truth or "unknown",
                        choice=guess,
                        correct=guess == (truth or "unknown"),
                        ambiguous=truth is None,
                        abstain=guess == "unknown",
                    )
                )
    result = {}
    for kind in ("all", "cost", "revenue"):
        result[kind] = {}
        for arm in test.PROMPTS:
            group = [
                r for r in rows if r["method"] == arm and kind in ("all", r["kind"])
            ]
            clear = [r for r in group if not r["ambiguous"]]
            unclear = [r for r in group if r["ambiguous"]]
            result[kind][arm] = dict(
                n=len(group),
                correct=sum(r["correct"] for r in group),
                clear=len(clear),
                clear_correct=sum(r["correct"] for r in clear),
                unclear=len(unclear),
                forced=sum(not r["abstain"] for r in unclear),
                abstain=sum(r["abstain"] for r in group),
                overabstain=sum(r["abstain"] for r in clear),
            )

    def accuracy(s, arm):
        return mean(
            r["correct"] for r in rows if r["issuer"] == s and r["method"] == arm
        )

    result["difference"] = identification_audit.paired(
        [accuracy(s, "boundary") - accuracy(s, "direct") for s in test.g.ISSUERS],
        "rounded",
    )
    return rows, result


def main():
    rows, summary = evaluate(*test.run())
    write_once(test.ROOT / "results.json", summary)
    write_csv(test.ROOT / "scores.csv", rows)
    print(summary)


if __name__ == "__main__":
    main()
