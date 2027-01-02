"""Post-score sensitivities only. No model or original forecast changes."""

from .trial import read
from .sources import days
from pathlib import Path
from statistics import mean
import gzip, json, sys


def compare(cache, rows):
    revisions = []
    for t, f in read("releases.json").items():
        facts = json.load(gzip.open(cache / (t + ".gz")))["facts"]["us-gaap"][
            "RevenueFromContractWithCustomerExcludingAssessedTax"
        ]["units"]["USD"]
        for j in range(8, 13):
            cut = f["rows"][j]
            if cut["fp"] == "FY":
                continue
            then = f["rows"][j - 4]
            matches = [
                e["val"]
                for e in facts
                if e["accn"] == cut["acc"]
                and e["end"] == then["end"]
                and 75 <= days(e["start"], e["end"]) <= 105
            ]
            if len(matches) == 1 and abs(matches[0] / then["sales"] - 1) > 0.01:
                scale = 100 * f["rows"][j - 3]["sales"]
                revisions.append(
                    dict(
                        symbol=t,
                        i=j,
                        date=cut["date"],
                        url=cut["url"],
                        original=then["sales"],
                        comparative=matches[0],
                        base=scale / then["sales"],
                        alternate=scale / matches[0],
                    )
                )

    def summary(sub):
        return dict(
            n=len(sub),
            **{
                k: mean(r["scores"][k] for r in sub)
                for k in ("native", "v18", "adaptive", "fixed")
            }
        )

    return dict(
        revisions=revisions,
        complete=summary([r for r in rows if not any(r["invalid"]["native"])]),
        unflagged=summary(
            [
                r
                for r in rows
                if not any(
                    x["symbol"] == r["symbol"] and x["i"] == r["i"] for x in revisions
                )
            ]
        ),
    )


if __name__ == "__main__":
    print(
        json.dumps(compare(Path(sys.argv[1]), read("results.json")["rows"]), indent=2)
    )
