"""Exploratory diagnostic only. Never used to choose, retry or approve a product draft."""

import json

from research.hypogen2.adaptive.audit import read_answers
from research.hypogen2.p4.design import digest, read, require, shuffle, write
from research_app import adaptive_selection, contrast, economic_focus

from .audit import initial
from .design import FIRST, HERE, RUBRIC, emit, references
from .routes import report

RULES = (
    "\n".join(RUBRIC.splitlines()[:3])
    + """
另評數字是否有依據。flagged 逐欄列出程式找不到的數字，extra 供核對備案數字，不影響主指標的 fit、test。
support 填 literal 表示全部是同一量不同寫法、單位等價或明確誤切詞。填 derived 表示還涉及可從題面直接算出的量、單位比例常數或不主張事實的算式常數，且所有數字均有根據。只要有一項缺依據、單位或語意不清、有爭議或另加假設，填 unclear。不可自行假設同樣數值就是同一經濟量。
每列只寫 id、fit、test、support、reason。reason 簡短說明數字來源或缺口，以及主指標是否到位。"""
)


def packets():
    record, _, _, cases = initial()
    require(record == read(HERE / "retry_lock.json"), "changed first drafts")
    refs = read(HERE / "key.json")
    require(
        references(refs) == read(HERE / "lock.json")["references"], "changed reference"
    )
    entries = {}
    for ref in refs:
        k = ref["id"]
        if k not in record["symmetric_retry"]:
            continue
        case = cases[k]
        event = case["event"]
        prepared, _ = adaptive_selection._prepare(report(event), case["raw"][FIRST])
        if not prepared or not prepared["proposal"]:
            continue
        fields = prepared["proposal"]
        flags = economic_focus._unmatched(event, fields)
        if not flags:
            continue
        common = {f: fields[f] for f in ("clue", *contrast.Pair.model_fields)}
        entries[k] = {
            **event,
            **ref,
            "proposal": common,
            "flagged": flags,
            "extra": {f: v for f, v in fields.items() if f not in common},
        }
    order = {p: shuffle(sorted(entries), "rejected-" + p) for p in ("x", "y")}
    sheets = {
        p: [dict(entries[k], id=f"S{i:03}") for i, k in enumerate(ids, 1)]
        for p, ids in order.items()
    }
    return (
        {"rules": digest(RULES), "sheets": digest(sheets), "order": digest(order)},
        sheets,
        order,
    )


def prepare(dest):
    lock, sheets, _ = packets()
    write(HERE / "diagnostic_lock.json", lock)
    for name, sheet in sheets.items():
        emit(dest, name, RULES, sheet)
        print(name, len(sheet))


def diagnostic():
    lock, sheets, order = packets()
    require(lock == read(HERE / "diagnostic_lock.json"), "diagnostic drift")
    votes = {k: {} for k in sorted(order["x"])}
    for name, sheet in sheets.items():
        rows = read_answers(
            HERE / f"{name}.json", sheet, ["fit", "test", "support", "reason"]
        )
        for k, r in zip(order[name], rows, strict=True):
            require(
                r["support"] in {"literal", "derived", "unclear"}
                and all(type(r[f]) is int and r[f] in (0, 1) for f in ("fit", "test"))
                and r["reason"].strip(),
                "diagnostic vote",
            )
            votes[k][name] = r
    summary = {}
    for k, pair in votes.items():
        flags = {v["support"] for v in pair.values()}
        summary[k] = {
            "literal": flags == {"literal"},
            "supported": "unclear" not in flags,
            "economic": all(v["fit"] and v["test"] for v in pair.values()),
            "agreement": len(flags) == 1,
        }
    summary_hits = [
        k for k, row in summary.items() if row["economic"] and row["supported"]
    ]
    return {
        "n": len(votes),
        "both_literal": [k for k, r in summary.items() if r["literal"]],
        "both_supported": [k for k, r in summary.items() if r["supported"]],
        "same_category": sum(r["agreement"] for r in summary.values()),
        "both_supported_and_economic": summary_hits,
        "votes": votes,
    }


if __name__ == "__main__":
    result = diagnostic()
    path = HERE / "diagnostic.json"
    if path.exists():
        require(read(path) == result, "diagnostic results")
    else:
        write(path, result)
    print(
        json.dumps(
            {k: v for k, v in result.items() if k != "votes"}, ensure_ascii=False
        )
    )
