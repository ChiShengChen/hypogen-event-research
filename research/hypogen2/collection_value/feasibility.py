"""Offline checks for the collection test. No model call and no network.

1. How often does the production trigger (supply_search.plan) ask for a search on the real events of six pilots?
2. Does discovery.collect accept results from an adapter other than Codex, and do its date, domain and URL gates hold?
"""
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
import json, sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from research_app import discovery, supply_search  # noqa: E402
from research_app.auto_intake import AutoInput, to_event  # noqa: E402

PILOTS = ("fresh_event_followup", "goal_fresh_blind", "goal_budgeted_blind", "goal_three_arm", "claude_three_arm", "native_first")


def events(name):
    base = ROOT / "research/hypogen2" / name
    path = next(p for p in (base / "events.json", base / "cases.json") if p.exists())
    rows = json.loads(path.read_text(encoding="utf-8"))
    return rows if isinstance(rows, list) else rows.get("events", rows.get("cases"))


def status(text):
    return supply_search.plan(to_event(AutoInput(text=text, public_domains=["sec.gov"])))["status"]


def trigger():
    out = {}
    for name in PILOTS:
        rows = []
        for e in events(name):
            head = e.get("source_title") or e["event_text"]
            long = head + "\n" + "\n".join([e.get("source_quote") or ""] + [
                f"{f['metric']}: {f['value']} in {f['period']}" for f in e.get("facts", [])])
            rows.append((status(head), status(long.strip())))
        out[name] = {"events": len(rows), "headline": dict(Counter(a for a, _ in rows)), "headline_and_excerpt": dict(Counter(b for _, b in rows))}
    return out


class Stub:
    """Returns one good, one off-domain, one unseen and one future source per round."""

    def __init__(self):
        self.tasks = []

    def search(self, schema, instruction, context):
        n = len(self.tasks)
        self.tasks.append(instruction)
        good, off = f"https://www.sec.gov/a{n}", f"https://example.org/a{n}"
        future = f"https://www.sec.gov/f{n}"
        rows = [(good, date(2026, 12, 1)), (off, date(2026, 12, 1)), (f"https://www.sec.gov/unseen{n}", date(2026, 12, 1)), (future, date(2099, 1, 1))]
        return (schema(sources=[dict(url=u, published_on=d, summary="摘要") for u, d in rows], gaps=[]),
                [{"results": [{"url": u} for u in (good, off, future)]}])


def replay():
    event = to_event(AutoInput(text="Acme Announces Supply Agreement", public_domains=["sec.gov"]))
    stub = Stub()
    docs, log = discovery.collect(event, stub)
    return {"rounds": [r["stage"] for r in log["rounds"]], "accepted": len(docs), "gates": log["rounds"][0]}


if __name__ == "__main__":
    result = {"ran_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "trigger": trigger(), "replay": replay()}
    (Path(__file__).parent / "feasibility.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=1))
