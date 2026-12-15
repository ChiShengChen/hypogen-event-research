"""Deterministic audit. No calls to a model, web search or future outcome files."""

from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json

from research_app.adapters import ScenarioCodex, V16_EXTRA, with_generation
from research_app.hypothesis_shortlist import build_shortlist
from research_app.joint_session import Record, Start, evaluate
from research_app.schema import Event
from research_app.store import Store


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARCHIVE = ROOT / "docs/experiments/dev12-one-hour-review/Hypogen_dev12_sealed_replay.zip"
ORDER = {"D04": "B", "D06": "A", "D10": "A", "D12": "B"}


def event_for(key):
    with ZipFile(ARCHIVE) as archive:
        packet = json.loads(archive.read(f"packets/{key}.json"))
    item, cutoff = packet["evidence"][0], packet["as_of"]
    assert len(packet["evidence"]) == 1 and item["id"] == "S:1"
    return Event.model_validate(dict(
        event_text=packet["event_text"], as_of=cutoff, research_target=packet["target"],
        research_horizon=packet["horizon"], search_mode="off",
        documents=[dict(id="S", source=item["source"], kind="disclosure", text_format="summary",
                        availability_basis="replay_day_end", published_at=cutoff,
                        obtained_at=cutoff, paragraphs={"1": item["quote"]})],
    ))


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def draft(context, rows):
    """Supply neutral placeholders for untested sections outside the compact task."""
    assert len(rows) == 2 and len(context["evidence"]) == 1
    assert context["evidence"][0]["id"] == "S:1"
    blank = "此欄不在精簡測試範圍內"
    return dict(
        hypotheses=[dict(stance=stance, target=context["target"], horizon=context["horizon"],
                         mechanism=m, catalyst=c, prediction=p, invalidation=f, claim_ids=["fact:S:1"])
                    for stance, (m, c, p, f) in zip(["bull", "bear"], rows, strict=True)],
        assessment=dict(thesis=blank, key_gap=blank, next_check=blank,
                        evidence_limits=[dict(evidence_id="S:1", limit=blank)], public_checks=[],
                        supply_chain=[], trade_opportunities=[]),
        stance_cases=[], business_linkages=[], business_linkage_gap=blank,
    )


class Replay(ScenarioCodex):
    def __init__(self, rows):
        super().__init__()
        self.rows = rows
        self.calls = []
        self.identity = dict(mode="codex", model="compact-replay", prompt_version=12)

    def _generate(self, schema, instruction, data):
        self.calls.append((instruction, data))
        return schema.model_validate(draft(data, self.rows))


def paired(db):
    outputs = read("outputs.json")
    judges = read("reviews.json")
    assert V16_EXTRA in (HERE / "PLAN.md").read_text(encoding="utf-8")
    assert list(outputs) == list(judges[0]) == list(reversed(judges[1])) == list(ORDER)
    cases = {}
    counts = {"v12": [], "v16": []}
    for key, side in ORDER.items():
        event = event_for(key)
        reports, inputs, lengths = {}, [], {}
        for letter in ("A", "B"):
            generation = "v16" if letter == side else "v12"
            rows = outputs[key][letter]
            length = sum(len(text) for row in rows for text in row)
            lengths[generation] = length
            counts[generation].append(length)
            engine = with_generation(Replay(rows), generation)
            run = db.create(event, engine)
            assert run == db.create(event, engine) and len(engine.calls) == 1
            instruction, context = engine.calls[0]
            assert (V16_EXTRA in instruction) == (generation == "v16")
            inputs.append(context)
            report = db.revision(run["report_id"], 1)
            assert len(report["hypothesis_shortlist"]["candidates"]) == 2
            reports[generation] = run["report_id"]
        assert inputs[0] == inputs[1] and len(set(reports.values())) == 2
        votes = []
        for index, review in enumerate(judges):
            vote = review[key][0]
            assert vote in ("A", "B", "T")
            votes.append("tie" if vote == "T" else "v16" if (vote == side) != bool(index) else "v12")
        cases[key] = dict(target=event.research_target, v16_side_first=side, votes=votes,
                          characters=lengths, consensus=votes[0] if votes[0] == votes[1] != "tie" else "unresolved")
    return dict(cases=cases, consensus=dict(Counter(c["consensus"] for c in cases.values())),
                agreements=sum(c["votes"][0] == c["votes"][1] for c in cases.values()),
                mean_characters={k: mean(v) for k, v in counts.items()},
                overruns=sum(n > 320 for seq in counts.values() for n in seq))


def selection():
    archive = ROOT / "docs/guidance-table/scenario-draft.json"
    report = json.loads(archive.read_text(encoding="utf-8"))
    old = build_shortlist(report)
    # Preserve the source object, change only the selection rule for the counterfactual.
    alt = dict(report, report_id="simulation", revision=1, adapter=dict(report["adapter"], prompt_version=16))
    new = build_shortlist(alt)
    assert old["candidates"] == new["candidates"] and old["selected_ids"] == new["source_order_ids"]
    labels = {c["id"]: f"H{i}" for i, c in enumerate(new["candidates"], 1)}
    _, first = evaluate(alt, [])
    assert new["selected_ids"] == first["stop"]["selected_ids"]
    assert first["action"] == "ask"
    def selected(view):
        return [labels[k] for k in view["selected_ids"]]
    def after(answer):
        key = first["next_id"]
        _, view = evaluate(alt, [], action=Record(token=first["token"], observation=dict(
            id=key, outcome=answer, source="simulation", note="counterfactual only")))
        return dict(posterior=round(view["posterior"][key], 6), selected=selected(view["stop"]),
                    next=labels.get(view["next_id"]), spent=view["spent"])
    zero = Start(token=first["token"], plan=dict(first["plan"], budget=0.0))
    _, blocked = evaluate(alt, [], action=zero)
    assert blocked["reason"] == "budget" and not blocked["can_regenerate"]
    return dict(archive_sha256=sha256(archive.read_bytes()).hexdigest(),
                cards={labels[c["id"]]: [c["stance"], *c["source_paths"]] for c in new["candidates"]},
                v12=selected(old), v16=selected(new), first_check=labels[first["next_id"]],
                responses={x: after(x) for x in ("support", "contradict", "unknown")},
                zero_budget=blocked["reason"])


def run():
    with TemporaryDirectory() as directory:
        result = paired(Store(Path(directory) / "audit.db"))
    return dict(compact=result, fixed_asml=selection())


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
