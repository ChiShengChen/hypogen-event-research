"""One arm, run as a live event with the product's own code, a fixed clock and saved answers in place of the model.

  arm.py ROOT EVENTS.json COLLECTED.json TABLES.json ANSWERS.json OUT.json

``ROOT`` is main for one arm and this branch for the other. Both get the same first collection. Main has
no use for the Taiwanese companies named in it, so its copy goes without them. This branch looks them up
in TABLES, rows copied from the official files. The last check is the same code in both and is left out.
"""
from pathlib import Path
import csv, importlib.util, io, json

spec = importlib.util.spec_from_file_location("opened_arm", Path(__file__).resolve().parents[1] / "opened" / "arm.py")
opened = importlib.util.module_from_spec(spec)
spec.loader.exec_module(opened)
base, undated = opened.base, opened.undated
try:
    from research_app import tw_open_data as official
    assert official.__file__.startswith(base.ROOT)
except ImportError:
    official = None


def site(tables):
    """``get(url)`` that gives the copied rows in the form of the official files."""

    def get(url):
        name, out = url.removeprefix(official.SITE).removesuffix(".csv"), io.StringIO()
        rows = list(tables.get(name, {}).values())
        columns = list(rows[0]) if rows else official.COLUMNS[official.REVENUE if name.startswith("t187ap05") else official.PROFILE]
        writer = csv.DictWriter(out, columns, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(rows)
        return out.getvalue().encode("utf-8-sig")

    return get


def run(e, raw, tables, answers):
    event, engine = base.event_for(e).model_copy(update={"search_mode": "live"}), opened.Replay(answers)
    if official is None:
        raw = {**raw, "rounds": [{k: v for k, v in r.items() if k != "taiwan_companies"} for r in raw["rounds"]]}
    docs, detail = base.discovery.collect(event, undated.Collected(raw), linkages=False, live_now=True, undated=True)
    event, extra = event.model_copy(update={"documents": [*event.documents, *docs]}), {}
    if official:
        named = [company for done in detail["rounds"] for company in done["taiwan_companies"]]
        event, extra["taiwan"] = official.enrich(event, None, named, site(tables), live=True)
    search = {"reason": "", "calls": 3, "accepted": len(docs), "rounds": detail["rounds"]}
    try:
        draft = base.deep_brief.generate(base.build_context(event), engine, search=search, **extra)
    except base.AdapterError:
        return {"pending": engine.pending}
    final = base.brief_refine.refine(event, draft, engine)
    if engine.pending:
        return {"pending": engine.pending, "draft": draft}
    final = {k: v for k, v in final.items() if k != "proofread"}
    # What a reader sees, without the program's own check and the notes on the searches, which would tell the arms apart.
    hidden = {"search": None, "taiwan": None, "refinement": None, "sources": []}
    text = base.deep_brief.markdown({**final, **hidden}).split("## 程式核對")[0].strip()
    return {"pending": [], "draft": draft, "final": final, "text": text, "evidence": engine.evidence, "calls": dict(engine.calls)}


if __name__ == "__main__":
    events, collected, tables, answers = (json.load(open(p, encoding="utf-8")) for p in base.paths[:4])
    out = {e["id"]: run(e, collected[e["id"]], tables, answers) for e in events}
    json.dump(out, open(base.paths[4], "w", encoding="utf-8"), ensure_ascii=False)
