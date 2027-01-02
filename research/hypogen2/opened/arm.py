"""One arm, run as a live event with the product's own code, a fixed clock and saved answers in place of the model.

  arm.py ROOT EVENTS.json COLLECTED.json ANSWERS.json OUT.json

``ROOT`` is main for one arm and this branch for the other. Both get the same first collection, so they
share the draft and the questions. The last check is the same code in both and is left out.
"""
from pathlib import Path
import importlib.util, json

spec = importlib.util.spec_from_file_location("undated_arm", Path(__file__).resolve().parents[1] / "undated" / "arm.py")
undated = importlib.util.module_from_spec(spec)
spec.loader.exec_module(undated)
base = undated.base
assert undated.OPEN


class Replay(base.Replay):
    def _generate(self, schema, instruction, data):
        if schema.__name__ == "Proofread":
            raise base.AdapterError("left out")
        return super()._generate(schema, instruction, data)


def run(e, raw, answers):
    event, engine = base.event_for(e).model_copy(update={"search_mode": "live"}), Replay(answers)
    docs, _ = base.discovery.collect(event, undated.Collected(raw), linkages=False, live_now=True, undated=True)
    event = event.model_copy(update={"documents": [*event.documents, *docs]})
    try:
        draft = base.deep_brief.generate(base.build_context(event), engine)
    except base.AdapterError:
        return {"pending": engine.pending}
    final = base.brief_refine.refine(event, draft, engine)
    if engine.pending:
        return {"pending": engine.pending, "draft": draft, "questions": (final["refinement"] or {}).get("questions", [])}
    final = {k: v for k, v in final.items() if k != "proofread"}
    # What a reader sees, without the program's own check and the note on the second search, which would tell the arms apart.
    text = base.deep_brief.markdown({**final, "refinement": None, "sources": []}).split("## 程式核對")[0].strip()
    return {"pending": [], "draft": draft, "final": final, "text": text, "evidence": engine.evidence, "calls": dict(engine.calls)}


if __name__ == "__main__":
    events, collected, answers = (json.load(open(p, encoding="utf-8")) for p in base.paths[:3])
    out = {e["id"]: run(e, collected[e["id"]], answers) for e in events}
    json.dump(out, open(base.paths[3], "w", encoding="utf-8"), ensure_ascii=False)
