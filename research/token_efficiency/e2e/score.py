"""Audit all attempts. A valid JSON object or ID alone earns no quality credit."""
from collections import Counter
import json

from research_app.competing import STANCE_LABELS, key
from .run import HERE, PROFILES, evaluate, log_path

FIELDS = ("mechanism", "baseline", "public_metric", "prediction", "falsifier")


def diagnostic(case):
    fields = [key(case[field]) for field in FIELDS]
    flags = []
    if len(set(fields)) < 3:
        flags.append("repeated_fields")
    if fields[-2] == fields[-1]:
        flags.append("identical_prediction_and_falsifier")
    if not all(key(text) for text in case["conditions"]):
        flags.append("empty_condition")
    if len(set(case["evidence_ids"])) != len(case["evidence_ids"]):
        flags.append("duplicate_reference")
    return flags


def score(results, records):
    assert results.keys() == PROFILES.keys()
    summary = {}
    for name, row in results.items():
        calls = [records[d] for d in row["trace"]]
        assert [c["stage"] for c in calls[:4]] == list(STANCE_LABELS)
        assert calls[-1]["stage"] == "SupplyBatch"
        assert all(c["finish"] == "stop" for c in calls)
        assert all(c["usage"]["total_tokens"] == c["usage"]["prompt_tokens"] +
                   c["usage"]["completion_tokens"] for c in calls)
        audit = row["audit"]
        final = {g["stance"]: c for g in row["final"] for c in g["cases"]}
        assert set(final) == set(audit["accepted"])
        issues = {s: diagnostic(case) for s, case in audit["drafts"].items()}
        abstained = [c["stage"] for c in calls[:4] if json.loads(c["answer"])["case"] is None]
        stages = Counter()
        for c in calls:
            stages["draft" if c["stage"] in STANCE_LABELS else c["stage"]] += c["usage"]["total_tokens"]
        summary[name] = dict(**row["usage"], stages=stages, abstained=abstained,
                             drafts=len(issues), draft_flags=issues, flagged_numbers=audit["flags"],
                             identical=sum("identical_prediction_and_falsifier" in x for x in issues.values()),
                             review_keep=sum(d["keep"] for d in audit["review"].values()),
                             accepted=len(final), final_flags={s: diagnostic(c) for s, c in final.items()},
                             selected_questions=len(row["questions"]["selected"]))
    for row in summary.values():
        row["savings_pct"] = round(100 * (1 - row["total_tokens"] / summary["off"]["total_tokens"]), 2)
    return summary


def verify(natural):
    path = HERE / ("natural.json" if natural else "results.json")
    results = evaluate(natural=natural)
    assert json.loads(json.dumps(results)) == json.loads(path.read_text())
    records = {r["key"]: r for r in map(json.loads, log_path(natural).read_text().splitlines())}
    assert set(records) == {d for row in results.values() for d in row["trace"]}
    return score(results, records)


if __name__ == "__main__":
    result = {name: verify(name == "natural") for name in ("natural", "forced")}
    (HERE / "summary.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
