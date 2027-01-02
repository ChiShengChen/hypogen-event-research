"""One arm, run with the product's own code and saved answers in place of the model.

  arm.py ROOT EVENTS.json COLLECTED.json ANSWERS.json OUT.json

``ROOT`` is the checkout whose ``research_app`` is used: main for one arm, this branch for the other.
A model call without a saved answer is written to OUT as pending; the caller has an agent answer it.
"""
from collections import Counter
from datetime import datetime, timezone
import hashlib, json, sys

ROOT, *paths = sys.argv[1:]
sys.path.insert(0, ROOT)
from research_app import brief_refine, deep_brief, discovery  # noqa: E402
from research_app.adapters import AdapterError, Codex  # noqa: E402
from research_app.auto_intake import AutoInput, to_event  # noqa: E402
from research_app.research import build_context  # noqa: E402

assert deep_brief.__file__.startswith(ROOT)
WIRES = ["sec.gov", "globenewswire.com", "businesswire.com", "prnewswire.com"]
CUTOFF = datetime(2026, 12, 22, 23, 59, 59, tzinfo=timezone.utc)


def event_for(e):
    domains = (WIRES + sorted({d.lower().removeprefix("www.") for d in e["issuer_domains"]}))[:8]
    event = to_event(AutoInput(text=e["source_title"], public_domains=domains))
    # Replay admits by publication date; the agents' retrieval time is not the product's.
    return event.model_copy(update={"as_of": CUTOFF, "research_target": e["target"], "search_mode": "historical_replay"})


class Collected:
    """The three saved collection rounds, passed through the product's own gates."""

    def __init__(self, raw):
        self.raw, self.n = raw, 0

    def search(self, schema, instruction, context):
        row, self.n = self.raw["rounds"][self.n], self.n + 1
        return schema.model_validate(row), [{"results": [{"url": u} for u in self.raw["seen_urls"]]}]


class Replay(Codex):
    def __init__(self, answers):
        super().__init__()
        self.answers, self.pending, self.calls, self.evidence = answers, [], Counter(), None

    def _ask(self, schema, instruction, data, search=False):
        text = self._prompt(instruction, data, search=search)
        key = hashlib.sha256(f"{schema.__name__}:{text}".encode()).hexdigest()[:12]
        self.calls[schema.__name__] += 1
        if key not in self.answers:
            self.pending.append({"key": key, "schema": schema.__name__, "text": text, "json": schema.model_json_schema()})
            raise AdapterError("pending")
        return self.answers[key]

    def _generate(self, schema, instruction, data):
        if schema is deep_brief.DeepBrief:
            self.evidence = [{k: r[k] for k in ("id", "source", "published_at", "quote")} for r in data["evidence"]]
        return schema.model_validate(self._ask(schema, instruction, data))

    def search(self, schema, instruction, data):
        row = self._ask(schema, instruction, data, search=True)
        return schema.model_validate({k: v for k, v in row.items() if k != "seen_urls"}), [{"results": [{"url": u} for u in row["seen_urls"]]}]


def run(e, raw, answers):
    event, engine = event_for(e), Replay(answers)
    docs, _ = discovery.collect(event, Collected(raw), linkages=False)
    event = event.model_copy(update={"documents": [*event.documents, *docs]})
    try:
        draft = deep_brief.generate(build_context(event), engine)
    except AdapterError:
        return {"pending": engine.pending}
    final = brief_refine.refine(event, draft, engine, live_now=False)
    if engine.pending:
        return {"pending": engine.pending, "draft": draft}
    # What a reader sees, without the program's own check and the note on the second search, which would tell the arms apart.
    text = deep_brief.markdown({**final, "refinement": None, "sources": []}).split("## 程式核對")[0].strip()
    return {"pending": [], "draft": draft, "final": final, "text": text, "evidence": engine.evidence, "calls": dict(engine.calls)}


if __name__ == "__main__":
    events, collected, answers = (json.load(open(p, encoding="utf-8")) for p in paths[:3])
    out = {e["id"]: run(e, collected[e["id"]], answers) for e in events}
    json.dump(out, open(paths[3], "w", encoding="utf-8"), ensure_ascii=False)
