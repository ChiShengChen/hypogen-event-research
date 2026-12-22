"""One arm, run as a live event with the product's own code, a fixed clock and saved answers in place of the model.

  arm.py ROOT EVENTS.json COLLECTED.json ANSWERS.json OUT.json

``ROOT`` is main for one arm and this branch for the other. Both get the same first collection; main
has no use for documents without a date, so they are left out of its copy.
"""
from datetime import datetime
from pathlib import Path
import importlib.util, inspect, json

spec = importlib.util.spec_from_file_location("turning_arm", Path(__file__).resolve().parents[1] / "turning_point" / "arm.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
OPEN = "undated" in inspect.signature(base.discovery.collect).parameters


class Clock(datetime):
    """The product stamps what it finds with the current time; a replay needs the same time every run."""

    @classmethod
    def now(cls, tz=None):
        return base.CUTOFF


base.discovery.datetime = base.brief_refine.datetime = Clock


class Collected(base.Collected):
    def search(self, schema, instruction, context):
        row, self.n = self.raw["rounds"][self.n], self.n + 1
        if not OPEN:
            row = {**row, "sources": [{k: v for k, v in s.items() if k != "covers"} for s in row["sources"] if s["published_on"]]}
        return schema.model_validate(row), [{"results": [{"url": u} for u in self.raw["seen_urls"]]}]


def run(e, raw, answers):
    event, engine = base.event_for(e).model_copy(update={"search_mode": "live"}), base.Replay(answers)
    docs, _ = base.discovery.collect(event, Collected(raw), linkages=False, live_now=True, **({"undated": True} if OPEN else {}))
    event = event.model_copy(update={"documents": [*event.documents, *docs]})
    try:
        draft = base.deep_brief.generate(base.build_context(event), engine)
    except base.AdapterError:
        return {"pending": engine.pending}
    final = base.brief_refine.refine(event, draft, engine)
    if engine.pending:
        return {"pending": engine.pending, "draft": draft}
    # What a reader sees, without the program's own check and the note on the second search.
    text = base.deep_brief.markdown({**final, "refinement": None, "sources": []}).split("## 程式核對")[0].strip()
    return {"pending": [], "draft": draft, "final": final, "text": text, "evidence": engine.evidence, "calls": dict(engine.calls)}


if __name__ == "__main__":
    events, collected, answers = (json.load(open(p, encoding="utf-8")) for p in base.paths[:3])
    out = {e["id"]: run(e, collected[e["id"]], answers) for e in events}
    json.dump(out, open(base.paths[3], "w", encoding="utf-8"), ensure_ascii=False)
