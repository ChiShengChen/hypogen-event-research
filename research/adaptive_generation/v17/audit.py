"""Offline checks for V17. The 100 archived inputs exercise filters only, never quality."""
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from research_app.adapters import with_generation
from research_app.competing import CrossReview
from research_app.observations import Observation, record, status
from research_app.research import build_report
from research_app.schema import Event
from research_app.store import Store
from .replay import HERE, Replay, read

ARCHIVE = HERE.parents[2] / "docs/experiments/economic-mechanism-generation"


def corpus():
    sources = ["cohort-fresh/fresh.json", "cohort/holdout.json", "cohort/dev.json"]
    seen = set()
    for name in sources:
        for row in json.loads((ARCHIVE / name).read_text()):
            if row["cik"] in seen:
                continue
            seen.add(row["cik"])
            yield row
            if len(seen) == 100:
                return


def historical(row):
    day = date.fromisoformat(row["date"])
    cutoff = day.isoformat() + "T23:59:59Z"
    after = (day + timedelta(days=1)).isoformat() + "T00:00:00Z"
    doc = dict(id="public", kind="disclosure", availability_basis="replay_day_end",
               published_at=cutoff, obtained_at=cutoff, source=row["url"], paragraphs={"1": row["evidence"]})
    documents = [
        doc, dict(doc, id="late", obtained_at=after), dict(doc, id="future", published_at=after, obtained_at=after),
        dict(doc, id="sim", synthetic=True), dict(doc, id="assumption", kind="scenario"),
        dict(doc, id="unknown", kind="unspecified"),
    ]
    return Event(event_text="測試公告時點與缺證處理", research_target=row["target"], as_of=cutoff,
                 research_horizon=(day + timedelta(days=180)).isoformat(), documents=documents)


class Adversarial(Replay):
    """Deliberate fault injection. The mock reviewer requests acceptance of every invalid case."""

    def __init__(self, day):
        super().__init__()
        for side, bad in zip(("bull", "base", "bear", "wait"), ("future:1", "late:1", "sim:1", "assumption:1")):
            self.responses[side]["case"].update(evidence_ids=[bad], review_by=day)

    def _generate(self, schema, instruction, data):
        assert [r["id"] for r in data["evidence"]] == ["public:1"]
        if schema is CrossReview:
            for item in self.responses["review"]["items"]:
                item["keep"] = True
        return super()._generate(schema, instruction, data)


def stress():
    conditions = Counter()
    results = []
    for row in corpus():
        event = historical(row)
        engine = with_generation(Adversarial(event.research_horizon), "v17")
        rep = build_report(event, engine)
        assert len(engine.calls) == 5
        assert not rep["hypothesis_shortlist"]["candidates"]
        assert len(rep["competition"]["gaps"]) == 4
        assert all(reason.startswith("引用") for reason in rep["competition"]["gaps"].values())
        empty = event.model_copy(update={"documents": event.documents[1:]})
        no_sources = build_report(empty, engine)
        assert no_sources["competition"]["calls"] == 0 and len(engine.calls) == 5
        conditions[row["group"]] += 1
        results.append(row["id"])
    assert len(results) == 100
    return {"development_only": True, "model_calls": 0, "type": "mocked evidence isolation",
            "issuer_count": len(results), "rejected_ineligible_cards": 4 * len(results),
            "no_source_abstentions": len(results), "groups": conditions, "inputs": results}


def costco():
    with TemporaryDirectory() as folder:
        db = Store(Path(folder) / "test.db")
        model = with_generation(Replay(), "v17")
        case = Event.model_validate(read("costco.json"))
        created = db.create(case, model)
        assert len(model.calls) == 5
        report = db.revision(created["report_id"], 1)
        initial = status(db, report)
        # No access to subsequent disclosures during compilation. The result is a historical replay.
        fact = read("actual.json")
        for row in initial["items"]:
            observation = Observation(**fact, card_id=row["card_id"], metric=row["metric"], period=row["period"])
            record(db, report, observation)
        outcomes = status(db, report)
        assert report == db.revision(created["report_id"], 1)
        return {r["stance"]: r["status"] for r in outcomes["items"]}


if __name__ == "__main__":
    print(json.dumps({"stress": stress(), "historical_costco": costco()}, indent=2, ensure_ascii=False))
