"""Recount outcomes and semantic passes from raw answers and ballots. Offline only."""

from collections import Counter
from math import isclose
import json
from astra_experiment.score import score, ROOT
from astra_experiment.run import GENERATORS, PANEL
from research.identification import ARMS, STANCES


def read(f):
    return json.loads((ROOT / f).read_text())


def main():
    summary = score()
    plan, ans, votes, outcomes = [
        read(f + ".json") for f in ("plan", "answers", "votes", "outcomes")
    ]
    ledger = [
        json.loads(line) for line in (ROOT / "ledger.jsonl").read_text().splitlines()
    ]
    new = {
        p.stem
        for p in (ROOT / "calls").glob("*.json")
        if p.stem.startswith("Astra-") or "-Luna-" in p.stem
    }
    assert len(new) == 64 and Counter(t["key"] for t in ledger) == Counter(new)
    assert all(
        t.get("seconds", 0) > 0
        and t["model"] == read("calls/" + t["key"] + ".json")["model"]
        for t in ledger
    )
    for g in GENERATORS:
        checked = read(g + "/checked.json")
        for m in ARMS:
            d = summary[g]["methods"][m]
            strict = cond = joint = top = rps = 0
            for k, o in outcomes.items():
                a = ans[g][k][m]
                for s in STANCES:
                    yes = checked[k][m][s]["structural"]
                    for j in PANEL:
                        for i in (0, 1):
                            left = plan["order"][k + "-" + j][i]
                            side = "left" if left == m else "right"
                            mark = votes[f"{g}-{k}-{j}-{i}"][side][s]
                            yes &= mark["distinct"] and mark["linked"]
                    assert yes == checked[k][m][s]["strict"]
                    strict += yes
                fc = a["forecast"]
                assert sum(fc.values()) == 100
                zone = {"bull": "above", "bear": "below", "base": "within"}[o["stance"]]
                best = [z for z in fc if fc[z] == max(fc.values())]
                credit = (zone in best) / len(best)
                top += credit
                rps += (
                    sum((fc[z] / 100 - (z == zone)) ** 2 for z in ("below", "above"))
                    / 2
                )
                pp = a[o["stance"]]["paths"]
                hit = bool(
                    pp
                    and [pp[0]["A"], pp[0]["B"]] == o["signature"]
                    and not checked[k][m][o["stance"]]["records"][0]["error"]
                )
                cond += hit
                joint += credit * hit
            assert strict == d["strict"] and cond == d["preselected_first"]
            assert (
                top == 8 * d["top_credit"]
                and joint == 8 * d["joint_credit"]
                and isclose(rps / 8, d["rps"])
            )
    print(
        "Verified 64 fresh receipts, 32 archived receipts, 128 paired slots and 32 forecasts."
    )


if __name__ == "__main__":
    main()
