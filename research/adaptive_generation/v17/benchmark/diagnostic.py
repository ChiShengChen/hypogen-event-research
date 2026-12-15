"""Exploratory tie audit. No changes to the scored presentations or the application."""

from collections import Counter
from research_app.competing import Decision, rank_key
from research_app.scenario_research import ScenarioCase
from .design import HERE, load, write
from .replay import decision, run


def audit():
    output = {}
    for k, arms in run().items():
        row = arms["v17"]
        cases = {s: ScenarioCase(**r) for s, r in row["retained"].items()}
        decisions = {s: Decision(**decision(s, load("review")[k][s])) for s in cases}
        for s in cases:
            if s not in row["tests"]:
                decisions[s].test = None
        keys = {s: rank_key(case, decisions[s]) for s, case in cases.items()}
        first = min(keys, key=keys.get)
        assert row["selected"][0] == first
        tied = [s for s in cases if keys[s][:-1] == keys[first][:-1]]
        punctuated = {
            s: rank_key(
                c.model_copy(update={"mechanism": c.mechanism.rstrip("。") + "。"}), decisions[s]
            )
            for s, c in cases.items()
        }
        output[k] = dict(
            axes=dict(Counter(d.axis for d in decisions.values())),
            proxies=sum(d.proxy for d in decisions.values()),
            top_tied=tied,
            all_tied=len(tied) == len(cases),
            first=first,
            with_period=min(punctuated, key=punctuated.get),
        )
    return dict(
        cases=output,
        all_tied=sum(r["all_tied"] for r in output.values()),
        proxy_cards=sum(r["proxies"] for r in output.values()),
        one_axis=sum(len(r["axes"]) == 1 for r in output.values()),
        punctuation_changes=sum(r["first"] != r["with_period"] for r in output.values()),
    )


if __name__ == "__main__":
    write(HERE / "diagnostic.json", audit())
