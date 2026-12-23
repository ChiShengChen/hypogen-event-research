"""The long brief as ``POST /events/deep`` writes it, last check included, with saved answers in place of the model.

  arm.py ROOT EVENTS.json COLLECTED.json TABLES.json ANSWERS.json OUT.json

As in ../tw_income, but the last check is not left out here. The step that reads SEC filings is: it needs
files that the page reader of this environment cannot hand over.
"""
from pathlib import Path
import importlib.util, json

spec = importlib.util.spec_from_file_location("income_arm", Path(__file__).resolve().parents[1] / "tw_income" / "arm.py")
income = importlib.util.module_from_spec(spec)
spec.loader.exec_module(income)
base, official, undated = income.base, income.official, income.tw.undated


def run(e, raw, tables, answers):
    event, engine = base.event_for(e).model_copy(update={"search_mode": "live"}), base.Replay(answers)
    docs, detail = base.discovery.collect(event, undated.Collected(raw), linkages=False, live_now=True, undated=True)
    event = event.model_copy(update={"documents": [*event.documents, *docs]})
    named = [company for done in detail["rounds"] for company in done["taiwan_companies"]]
    event, taiwan = official.enrich(event, None, named, income.site(tables), live=True)
    search = {"reason": "", "calls": 3, "accepted": len(docs), "rounds": detail["rounds"]}
    try:
        draft = base.deep_brief.generate(base.build_context(event), engine, search=search, taiwan=taiwan)
    except base.AdapterError:
        return {"pending": engine.pending}
    final = base.brief_refine.refine(event, draft, engine)
    if engine.pending:
        return {"pending": engine.pending, "draft": draft}
    # What a reader sees, without the program's own check and its notes on the searches, which only this side has.
    hidden = {"search": None, "taiwan": None, "refinement": None, "proofread": None, "sources": []}
    text = base.deep_brief.markdown({**final, **hidden}).split("## 程式核對")[0].strip()
    return {"pending": [], "draft": draft, "final": final, "text": text, "evidence": engine.evidence, "calls": dict(engine.calls)}


if __name__ == "__main__":
    events, collected, tables, answers = (json.load(open(p, encoding="utf-8")) for p in base.paths[:4])
    out = {e["id"]: run(e, collected[e["id"]], tables, answers) for e in events}
    json.dump(out, open(base.paths[4], "w", encoding="utf-8"), ensure_ascii=False)
