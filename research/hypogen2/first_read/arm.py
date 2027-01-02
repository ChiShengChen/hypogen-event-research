"""One arm, run as a live event with the product's own code, a fixed clock and saved answers in place of the model.

  arm.py ROOT EVENTS.json COLLECTED.json ANSWERS.json OUT.json

``ROOT`` is main for one arm and this branch for the other. Each has its own first collection; an event
that has none yet gives back the instructions of its three rounds. The last check is the same code in
both and is left out.
"""
from pathlib import Path
import importlib.util, json

spec = importlib.util.spec_from_file_location("opened_arm", Path(__file__).resolve().parents[1] / "opened" / "arm.py")
opened = importlib.util.module_from_spec(spec)
spec.loader.exec_module(opened)
base, undated = opened.base, opened.undated


class Asked:
    """Keeps what a round asks for and finds nothing."""

    def __init__(self): self.calls = []

    def search(self, schema, instruction, context):
        self.calls.append({"instruction": instruction, "context": context})
        return schema(sources=[], gaps=[]), []


def run(e, raw, answers):
    event, live = base.event_for(e).model_copy(update={"search_mode": "live"}), dict(linkages=False, live_now=True, undated=True)
    if raw is None:
        asked = Asked()
        base.discovery.collect(event, asked, **live)
        return {"pending": [], "rounds": asked.calls}
    docs, detail = base.discovery.collect(event, undated.Collected(raw), **live)
    event, engine = event.model_copy(update={"documents": [*event.documents, *docs]}), opened.Replay(answers)
    search = {"reason": "", "calls": 3, "accepted": len(docs), "rounds": detail["rounds"]}
    try:
        draft = base.deep_brief.generate(base.build_context(event), engine, search=search)
    except base.AdapterError:
        return {"pending": engine.pending}
    final = base.brief_refine.refine(event, draft, engine)
    if engine.pending:
        return {"pending": engine.pending, "draft": draft}
    final = {k: v for k, v in final.items() if k != "proofread"}
    # What a reader sees, without the program's own check and the notes on the searches, which would tell the arms apart.
    text = base.deep_brief.markdown({**final, "search": None, "refinement": None, "sources": []}).split("## 程式核對")[0].strip()
    return {"pending": [], "draft": draft, "final": final, "text": text, "evidence": engine.evidence, "collected": len(docs), "calls": dict(engine.calls)}


if __name__ == "__main__":
    events, collected, answers = (json.load(open(p, encoding="utf-8")) for p in base.paths[:3])
    json.dump({e["id"]: run(e, collected.get(e["id"]), answers) for e in events}, open(base.paths[3], "w", encoding="utf-8"), ensure_ascii=False)
