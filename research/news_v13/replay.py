"""Run from repository root with python -m research.news_v13.replay RELEASES.json."""

import json
import sys
from pathlib import Path
from statistics import mean

from research_app.news_v11 import crps, distribution
from research_app.news_v13 import Request, forecast


def replay(data):
    results = []
    for i in range(5, len(data)):
        history = [{k: v for k, v in row.items() if k not in ("url", "news")} for row in data[:i]]
        prediction = forecast(Request(filings=history))
        base = history[-1]["sales"]
        guide = 100 * history[-1]["guide"] / base
        actual = 100 * data[i]["sales"] / base
        empirical = [
            (x["probability"], 100 * x["sales"] / base)
            for x in prediction["empirical"]
        ]
        scores = dict(
            guide=abs(guide - actual),
            empirical=crps(empirical, actual),
            compact=crps(distribution(prediction["raw"]), actual),
        )
        results.append(dict(as_of=prediction["as_of"], actual=actual,
                            paths=prediction["raw"], scores=scores))
    return dict(mean_crps={k: mean(r["scores"][k] for r in results)
                           for k in results[0]["scores"]}, cases=results)


if __name__ == "__main__":
    print(json.dumps(replay(json.loads(Path(sys.argv[1]).read_bytes())),
                     ensure_ascii=False, indent=2, allow_nan=False))
