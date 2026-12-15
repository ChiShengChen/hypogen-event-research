"""Describe why the product did or did not surface a proposed question. No score edits."""

from collections import Counter
from .design import CASES, HERE, NEW, ARMS, read, location, jobs, write
from .panels import run
from .score import BASE


def lead_reason(text):
    if text.startswith("暫緩。主指標欠缺"):
        return "no_public_primary"
    if text.startswith("暫緩。相同觀察"):
        return "overlap"
    if text.startswith("暫緩。總體、間接"):
        return "proxy"
    return text.split("，")[0]


def summary():
    data = run()
    raw = {k: {} for k in CASES}
    for name, _, a in jobs():
        for k, resp in read(location(name)).items():
            raw[k][a] = resp

    def inspect(ids, a):
        pending = Counter()
        reasons = Counter()
        for k in ids:
            item = data[k][a]
            for card in item["desk"][item["selected"] :]:
                pending[lead_reason(card[5][2])] += 1
            reasons.update(q["reason"] for q in item["rejected"])
        return dict(
            leads=dict(pending),
            rejected=dict(reasons),
            input_candidates=sum(len(raw[k][a].get("candidates", [])) for k in ids),
            proposed_supply_paths=(
                sum(len(raw[k][a].get("paths", [])) for k in ids) if a == "v20" else None
            ),
            path_slots=sum(len(data[k][a]["path"]) for k in ids),
            path_events=[k for k in ids if data[k][a]["path"]],
        )

    fresh = {}
    for k in NEW:
        item = data[k]["v20"]
        fresh[k] = dict(
            capacity=item["capacity"],
            first_checks=[p[0] for p in item["path"]],
            mechanisms=[p[1] for p in item["path"]],
            gaps=item["gaps"],
        )
    return dict(
        counts={
            name: {a: inspect(ids, a) for a in ARMS}
            for name, ids in [("development", BASE), ("fresh", list(NEW))]
        },
        fresh=fresh,
        omissions={
            k: {a: t["rejected"] for a, t in row.items() if t["rejected"]}
            for k, row in data.items()
            if any(t["rejected"] for t in row.values())
        },
    )


if __name__ == "__main__":
    write(HERE / "diagnostics.json", summary())
