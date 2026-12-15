"""Replay the archived proposals and reviewer decisions through production collect()."""
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
import json
from unittest.mock import patch

from research.quality_cost_v1.design import ARMS, HERE, client, events, packet, random_select
from research.quality_cost_v1.judge import load
from research.quality_cost_v1.records import read
from research_app import competing, evidence_verification as ev
from research_app.scenario_research import ScenarioCase


def replay(case, event, arm, row, enabled):
    engine = client(arm)
    if enabled:
        engine.identity["evidence_verification"] = ev.PROFILE
    calls = [read(HERE / "calls" / (k + ".json")) for k in row["trace"]]
    # The downstream supply-chain questions were generated on the old shortlist.
    queue = [c for c in calls if c["stage"] != "SupplyBatch"]

    def frozen(schema, instruction, data):
        record = queue.pop(0)
        assert record["stage"] == schema.__name__
        return schema.model_validate(record["answer"])

    engine._generate = frozen
    scope = (patch("research_app.stance_evidence.select", random_select(case, event))
             if arm == "random" else nullcontext())
    with scope:
        _, audit = competing.collect(engine, packet(event))
    assert not queue and not audit["errors"]
    assert audit["drafts"] == row["audit"]["drafts"]
    if not enabled:
        assert audit["accepted"] == row["audit"]["accepted"]
        assert audit["gaps"] == row["audit"]["gaps"]
    return audit


def challenge(audit, side, data, sources):
    draft = ScenarioCase.model_validate(audit["drafts"][side])
    decision = competing.Decision.model_validate(audit["review"][side])
    # Append to a field that cannot be patched. Mutate review text separately.
    n = sources["q1:c"].split("合併營收由 ")[1].split(" ")[0]
    assert n not in sources["q1:a"]
    results = {}
    for label, field, suffix in (
        ("period_control", "check_now", "。核對 10-Q 與 Q1。"),
        ("unknown_amount", "conditions", "。營收 987654321 百萬。"),
        ("uncited_review", "check_now", "。成本 987654321 百萬。"),
        ("wrong_paragraph", "rival", "q1:a 合併營收 {n}。"),
        ("wrong_sign", "rival", "q1:c 合併營收 −{n}。"),
        ("wrong_percent", "rival", "q1:c 合併營收 {n}%。"),
        ("wrong_metric_same_paragraph", "rival", "q1:c 營業利益 {n}。"),
        ("wrong_metric_same_value", "rival", "q1:c 燃油用量 {n}。"),
        ("correct_paragraph", "rival", "q1:c 上年首季合併營收 {n}。"),
        ("false_equation", "rival", "。q1:c 合併營收 {n}－{n}＝{n}。"),
        ("true_equation", "rival", "。q1:c 合併營收 {n}－{n}＝0。"),
    ):
        d = decision.model_copy(deep=True)
        c = draft.model_copy(deep=True)
        suffix = suffix.format(n=n)
        if field == "conditions":
            c.conditions[0] += suffix
        elif field == "rival":
            d.rival = suffix
        else:
            d.check_now += suffix
        final, _ = competing.grade(c, d, data, sources, verification={})
        results[label] = int(final is not None)
    return results


def evaluate():
    details, totals, groups, mutations = {}, Counter(), {}, Counter()
    unique = set()
    distinct = Counter()
    for case, event in events():
        data = packet(event)
        sources = {x["id"]: x["quote"] for x in data["evidence"]}
        for arm in ARMS[1:]:
            row = load(case, arm)
            old = replay(case, event, arm, row, False)
            new = replay(case, event, arm, row, True)
            fields = new["evidence_verification"]["fields"]
            for side in old["drafts"]:
                kept = old["review"][side]["keep"]
                passed = side in new["accepted"]
                assert not passed or kept
                delta = Counter(drafts=1, kept=int(kept), original=int(side in old["accepted"]),
                                accepted=int(passed))
                totals.update(delta)
                groups.setdefault(arm, Counter()).update(delta)
                key = (case, tuple(row["trace"]), side)
                if key not in unique:
                    distinct.update(delta)
                    unique.add(key)
                if passed:
                    mutations.update(challenge(new, side, data, sources))
                details[f"{case}/{arm}/{side}"] = dict(accepted=passed, old=old["gaps"].get(side),
                    new=new["gaps"].get(side), errors=ev.errors(fields[side]))
    return dict(totals=totals, unique_trace_slots=distinct, groups=groups,
                accepted_after_mutation=mutations, cases=details)


if __name__ == "__main__":
    result = evaluate()
    Path(__file__).with_name("results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print({k: v for k, v in result.items() if k != "cases"})
