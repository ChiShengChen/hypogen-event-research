"""Compare local repairs with V21 on identical archived decisions and calls."""
from collections import Counter
import json
from pathlib import Path
from unittest.mock import patch

from research.verification_v21 import replay as frozen
from research_app import evidence_repair
from research_app.evidence_repair import configure
from research.quality_cost_v1.design import ARMS, events, client
from research.quality_cost_v1.judge import load


# Replay uses the historical terminology because it affects the token budget.
# Keep live reports on the current accounting terminology.
@patch.object(evidence_repair, "IMPLIED_COST_LABEL", "隱含營業費用")
def evaluate():
    groups, cases, stops = {}, {}, Counter()
    unique, seen = Counter(), set()

    def enabled(arm):
        engine = client(arm)
        with patch.dict("os.environ", {"RESEARCH_EVIDENCE_REPAIR": "on"}, clear=True):
            configure(engine.identity)
        return engine

    for case, event in events():
        for arm in ARMS[1:]:
            row = load(case, arm)
            before = frozen.replay(case, event, arm, row, True)
            with patch.object(frozen, "client", enabled):
                after = frozen.replay(case, event, arm, row, True)
            audit = after["evidence_repair"]
            assert set(before["accepted"]) <= set(after["accepted"])
            assert set(audit["retained"]) == set(after["accepted"]) - set(before["accepted"])
            assert after["calls"] == before["calls"] and audit["spent"] <= 3000
            counts = Counter(drafts=len(after["drafts"]), before=len(before["accepted"]),
                             after=len(after["accepted"]), repaired=len(audit["retained"]),
                             attempts=len(audit["attempts"]), spent=audit["spent"])
            groups.setdefault(arm, Counter()).update(counts)
            key = (case, tuple(row["trace"]))
            if key not in seen:
                unique.update(counts)
                seen.add(key)
            stops.update(log["stop"] for log in audit["attempts"].values())
            cases[f"{case}/{arm}"] = dict(before=before["accepted"], after=after["accepted"],
                                           attempts=audit["attempts"], spent=audit["spent"])
    return dict(totals=sum(groups.values(), Counter()), unique=unique, groups=groups, stops=stops, cases=cases)


if __name__ == "__main__":
    result = evaluate()
    Path(__file__).with_name("results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print({k: v for k, v in result.items() if k != "cases"})
