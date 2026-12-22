"""Each changed passage read on its own: one wording, inside its brief, by a reader who does not know that there is another.

After the decision (RESULTS.md) this was run on the 67 passages of this test. Stages: read, verify, summarize.
"""
from collections import Counter
from pathlib import Path
import sys

HERE, SIDES = Path(__file__).resolve().parent, {"before": "current", "after": "checked"}
READ = ("你是獨立查核員。每件有一則公司公告、證據 evidence、程式算好的推估 estimates、一份深度假說 brief，以及其中要檢查的幾個段落 passages。"
        "estimates 的 only_this_moves 是只動一個假設、其他維持中間值的結果；lowest 與 highest 是各假設取 when 列出的值時最低與最高的結果。\n"
        "只檢查列出的段落，其餘內容用來看上下文。每一段都把數字、期間、口徑、條件、歸因與結論對照證據和上下文，並代回算式重算。"
        "寫了條件或門檻時，自己找出剛好過線的組合，看原文的條件是不是太寬或太嚴。\n"
        "errors 只列確實有錯的地方：和證據、算式或上下文矛盾；條件或門檻不成立；期間、單位或口徑對不上；重複計算；歸因站不住；把證據沒有的內容寫成已揭露。沒有錯就空陣列，不要硬找。\n"
        '只輸出 JSON 陣列，每段 {"id":"...","errors":[{"quote":"原文片段","why":"錯在哪裡，附正確值"}]}。\n')


def material(name, case, side, passages=()):
    text = f"\n\n######## {name}\n{case['title']}\n\n=== evidence ===\n{case['evidence']}\n\n=== estimates ===\n{case['estimates']}\n\n=== brief ===\n{case['text'][side]}"
    return text + "".join(f"\n\n=== passage {i}（{where}）===\n{passage}" for i, where, passage in passages)


def read(tp, cases, files):
    """One file per reader. The two wordings of an event go to different readers."""
    private, groups = {"passages": {}, "names": {}, "files": []}, [[] for _ in range(files)]
    for n, i in enumerate(sorted(cases, key=lambda i: tp.short("read", i))):
        for side, at in zip(SIDES, (n, n + files // 2)):
            groups[at % files].append((i, side))
    for n, group in enumerate(groups):
        text, ids = READ, []
        for i, side in sorted(group, key=lambda g: tp.short("place", *g)):
            name, rows = "r" + tp.short("read", i, side)[:6], []
            private["names"][name] = {"event": i, "side": side}
            for k, change in enumerate(cases[i]["changes"], 1):
                rows.append(("p" + tp.short("read", i, k, side)[:6], change["where"], change[side]))
                private["passages"][rows[-1][0]] = {"passage": f"{i}-{k}", "side": side, "in": name}
            ids += [r[0] for r in rows]
            text += material(name, cases[i], side, rows)
        private["files"].append("q" + tp.short("read", n))
        tp.emit(private["files"][-1], text, "audit", {"ids": ids})
    return private


def verify(tp, cases, private, prompt, parts):
    private["claims"], private["verify"], groups = {}, [], {}
    for f in private["files"]:
        for r in tp.response(f):
            for k, x in enumerate(r["errors"]):
                cid = "e" + tp.short("reread claim", r["id"], k)[:7]
                private["claims"][cid] = {**private["passages"][r["id"]], **x}
                groups.setdefault(private["passages"][r["id"]]["in"], []).append({"id": cid, "quote": x["quote"], "why": x["why"]})
    for part in range(parts):
        group = sorted(groups)[part::parts]
        private["verify"].append("w" + tp.short("reread verify", part))
        text = prompt + "".join(material(n, cases[private["names"][n]["event"]], private["names"][n]["side"]) for n in group)
        listed = sorted(({"brief": n, **c} for n in group for c in groups[n]), key=lambda c: c["id"])
        tp.emit(private["verify"][-1], text + "\n\n######## claims\n" + tp.dumps(listed), "verify", {"ids": [c["id"] for c in listed]})
    return private


def count(tp, private):
    """Passages with a confirmed error, by wording. A passage counts once, under its worst error."""
    verdicts = {r["id"]: r for f in private["verify"] for r in tp.response(f)}
    claims = {c: {**x, "verdict": verdicts[c]["verdict"], "reason": verdicts[c]["reason"]} for c, x in private["claims"].items()}
    worst = {}
    for c in claims.values():
        if c["verdict"] != "rejected":
            worst[c["passage"], c["side"]] = "material" if "material" in (c["verdict"], worst.get((c["passage"], c["side"]))) else "minor"
    total = len(private["passages"]) // 2
    return {"passages": total, "listed": len(claims), "verdicts": dict(Counter(c["verdict"] for c in claims.values())),
            **{side: dict(Counter(v for (_, s), v in worst.items() if s == side)) for side in SIDES},
            "material": {side: sorted(p for (p, s), v in worst.items() if s == side and v == "material") for side in SIDES}, "claims": claims}


def cases_of(run):
    """What the readers need from a finished test."""
    out, title, rows, edits = run.finished(), run.head(), {e["id"]: e for e in run.events()}, {}
    for i, corrections in run.changes(out).items():
        if corrections:
            worked = out[i]["checked"]["estimates"]
            edits[i] = {"title": title[i], "evidence": run.dumps(run.shown(rows[i])), "estimates": run.dumps([run.proofread._given(r) for r in worked]),
                        "text": {side: run.text_of(out[i][arm]) for side, arm in SIDES.items()},
                        "changes": [{"where": c["where"], **{side: run.deep_brief.estimates.mark(c[side], worked) for side in SIDES}} for c in corrections]}
    return edits


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    import run

    run.frozen()
    stage, saved, cases = sys.argv[1], HERE / "reread_private.json", cases_of(run)
    if stage == "read":
        run.write(saved, read(run.tp, cases, 11))
    elif stage == "verify":
        private = verify(run.tp, cases, run.read(saved), run.tp.base.VERIFY, 4)
        run.write(saved, private)
        print(len(private["claims"]), "listed errors")
    else:
        result = count(run.tp, run.read(saved))
        run.write(HERE / "reread.json", result)
        print({k: v for k, v in result.items() if k != "claims"})
