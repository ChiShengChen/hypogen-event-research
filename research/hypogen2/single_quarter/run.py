"""Test of the question on the latest quarter alone (PROTOCOL.md). Stages: freeze, collect, rows, reports, step (repeat until nothing is pending), judge, verify, summarize."""
from collections import Counter
from pathlib import Path
import importlib.util, json, subprocess, sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("income_run", HERE.parent / "tw_income" / "run.py")
income = importlib.util.module_from_spec(spec)
spec.loader.exec_module(income)
tw, opened, tp = income.tw, income.opened, income.tp
read, write, short, response, swap = tw.read, tw.write, tw.short, tw.response, tw.undated.swap
WORK = Path("/home/claude/bench/sq")
# "current" is main at 7d5adc1, checked out next to the work files: git worktree add --detach WORK/main 7d5adc1
# This branch keeps the name "figures", as in the runners that this one builds on.
ARMS = {"current": WORK / "main", "figures": opened.REPO}
for module in (income, tw, opened, tp, tw.undated):
    module.HERE, module.WORK, module.ARMS = HERE, WORK, ARMS
tp.SEED = 20270107
tw.SAME = opened.SAME  # freeze() looks at the first collection and at the writer apart.
KEYS = ("quarter", "compared", "used")
opened.LINKS = swap(opened.LINKS, ("exactly as a search or an opened page gave it", "exactly as this file, a search or an opened page gave it"),
                    ("do not try to reach that page another way:", "do not try to reach that page another way, also not under another host name:"))
tw.SIZED = ("你是獨立查核員。每件有一則公司公告和一份深度假說。只就正文回答三個是非題，不評論好壞，也不查證數字。\n"
            "「公司」指公告公司，或任何一家會受這件事影響的上市或上櫃公司。「單季」指 2026 年第三季自己三個月的數字，不是前三季累計。"
            "正文附了證據編號 [E…]，或由附編號的數字算出才算；標成假設、背景或待查的都不算。\n"
            "quarter：有沒有寫出公司 2026 年第三季單季的實際毛利率、營業利益率或淨利率，或單季毛利、營業利益、淨利的金額？\n"
            "compared：有沒有拿這個單季的利潤率或獲利，和去年同季、前一季或今年上半年相比，說出升降？\n"
            "used：主假說、事件影響大小、劇本或改判門檻裡，有沒有至少一處直接用到這個單季的利潤率或獲利？\n"
            '只輸出 JSON 陣列，每件 {"id":"...","quarter":true,"compared":false,"used":false}。\n')
tw.PASSAGES = swap(tw.PASSAGES, ("寫成單季也是錯；", "寫成單季也是錯，把單季寫成累計也是；"))
old_snap, old_freeze, old_judge = income.snap, tw.freeze, tw.judge
FIRST = """
import json, sys
sys.path.insert(0, sys.argv[1])
from research_app import discovery
from research_app.auto_intake import AutoInput, to_event
class Asks:
    calls = []
    def search(self, schema, instruction, context):
        self.calls.append([schema.__name__, instruction, sorted(context)])
        return schema(sources=[], gaps=[], taiwan_companies=[]), []
event = to_event(AutoInput(text="x", public_domains=["issuer.test"])).model_copy(update={"search_mode": "live"})
discovery.collect(event, Asks(), linkages=False, live_now=True, undated=True)
print(json.dumps(Asks.calls))
"""


def snap():
    more = [HERE.parent / "tw_income" / name for name in ("run.py", "arm.py")]
    return old_snap() | {str(p.relative_to(opened.REPO)): tp.sha(p) for p in more}


for module in (income, tw, opened, tp):
    module.snap = snap


def freeze():
    """Both versions must ask the first collection for the same and give the writer the same instructions."""
    asked = [subprocess.run([sys.executable, "-B", "-c", FIRST, str(root)], check=True, capture_output=True, text=True, cwd=root).stdout for root in ARMS.values()]
    assert asked[0] == asked[1] and len(json.loads(asked[0])) == 3
    texts = [(root / "research_app/deep_brief.py").read_text(encoding="utf-8") for root in ARMS.values()]
    new = texts[1].replace('ASKED_BY = {"challenge": "反方查核　", "quarter": "固定追問　"}\n', "").replace("{ASKED_BY.get(row['side'], '')}", "{'反方查核　' * (row['side'] == 'challenge')}")
    assert new == texts[0]
    old_freeze()


def step():
    """As before, but the question that only this branch asks goes three events to an agent."""
    tp.frozen()
    done, seen = Counter(), set()
    for arm, rows in opened.arms().items():
        waiting = {"DeepBrief": [], "GapPlan": [], "Search": []}
        for i, row in rows.items():
            done[arm, "final" if "final" in row else "draft" if "draft" in row else "nothing"] += 1
            for call in opened.ready(row["pending"]):
                if call["key"] not in seen:
                    seen.add(call["key"])
                    waiting["Search" if call["schema"].endswith("SearchPass") else call["schema"]].append((i, call))
        ids = dict.fromkeys(i for i, _ in waiting["Search"])
        searches = [[c for c in waiting["Search"] if c[0] == i] for i in ids] if arm == "current" else tp.halves(waiting["Search"], 3)
        for group in [[c] for c in waiting["DeepBrief"]] + tp.halves(waiting["GapPlan"], 4) + searches:
            form, labels = group[0][1]["schema"], {f"T{n}": call for n, (_, call) in enumerate(group, 1)}
            web = form.endswith("SearchPass")
            name = ("s" if web else {"DeepBrief": "b", "GapPlan": "p"}[form]) + short(arm, *(c["key"] for c in labels.values()))
            text = (f"This file holds {len(labels)} independent task(s): {', '.join(labels)}." + " Each has its own budget." * web + " Write one JSON object whose keys are the "
                    "task names. Every value must match the schema" + (", plus one extra key \"seen_urls\": every URL returned by a search or opened for that task" if web else "") +
                    f".\n\nSCHEMA\n{json.dumps(group[0][1]['json'], ensure_ascii=False)}" + "".join(f"\n\n===== {n} =====\n{c['text']}" for n, c in labels.items()))
            opened.emit(name, text, "calls", {"root": str(ARMS[arm]), "tasks": {n: form for n in labels}}, web=web)
            write(WORK / f"{name}.keys.json", {n: c["key"] for n, c in labels.items()})
    print(dict(done))


def fixed(row):
    """The question on the latest quarter and the evidence that it brought."""
    asked = row["final"]["refinement"]["questions"]
    return (asked[-1], opened.brought(row)[-1]) if asked and asked[-1]["side"] == "quarter" else (None, [])


def judge():
    """As before, and every file that the new question brought is opened once more by another agent."""
    old_judge()
    private, made, title = read(HERE / "private.json"), read(HERE / "briefs.json"), tp.head()
    private["documents"], private["pages"] = {}, []
    for i, pair in made.items():
        for d in fixed(pair["figures"])[1]:
            private["documents"]["d" + short("document", i, d["id"])[:6]] = {"event": i, "id": d["id"], "address": d["source"], "summary": d["quote"]}
    for group in tp.halves(sorted(private["documents"], key=lambda n: private["documents"][n]["event"]), 5):
        private["pages"].append("w" + short("pages", *group))
        opened.emit(private["pages"][-1], opened.PAGES + "".join(
            f"\n\n######## {n}\n{title[private['documents'][n]['event']]}\naddress: {private['documents'][n]['address']}\nsummary: {private['documents'][n]['summary']}" for n in group),
            "pages", {"ids": group}, web=True)
    write(HERE / "private.json", private)


def summarize():
    tp.frozen()
    private, made = read(HERE / "private.json"), read(HERE / "briefs.json")
    votes = [{r["id"]: ("tie" if r["winner"] == "tie" else tw.sides(private["first"][r["id"]], rep)["AB".index(r["winner"])], r["reason"])
              for f in private["judge"][str(rep)] for r in response(f)} for rep in range(2)]
    pairs = {i: {"outcome": "same brief"} if i not in votes[0] else
             {"outcome": votes[0][i][0] if votes[0][i][0] == votes[1][i][0] != "tie" else "undecided", "votes": [v[i] for v in votes]} for i in private["first"]}
    said = [{r["id"]: r for f in private["sized"][str(rep)] for r in response(f)} for rep in range(2)]
    verdicts = {r["id"]: r for f in private["verify"] for r in response(f)}
    checked = {r["id"]: r for f in private["pages"] for r in response(f)}
    out = {"preference": {"total": dict(Counter(e["outcome"] for e in pairs.values())), "events": pairs}, "arms": {},
           "sized": {n: b | {k: [s[n][k] for s in said] for k in KEYS} for n, b in private["brief"].items()},
           "claims": {c: {**x, **private["brief"][private["passages"][x["passage"]]["in"]], "verdict": verdicts[c]["verdict"], "reason": verdicts[c]["reason"]} for c, x in private["claims"].items()},
           "asked": {i: {"status": q["status"], "answer": q["answer"], "documents": len(docs)} for i, pair in made.items() for q, docs in [fixed(pair["figures"])] if q},
           "documents": {n: {k: d[k] for k in ("event", "id", "address")} | {k: checked[n][k] for k in ("opened", "confirmed", "unclear", "wrong")} for n, d in private["documents"].items()}}
    for arm in ARMS:
        rows, sized = [made[i][arm] for i in made], [s for s in out["sized"].values() if s["arm"] == arm]
        mine = {p for p, x in private["passages"].items() if private["brief"][x["in"]]["arm"] == arm}
        errors = {v: {c["passage"] for c in out["claims"].values() if c["arm"] == arm and c["verdict"] == v} for v in ("material", "minor")}
        out["arms"][arm] = {
            "briefs": len(rows), **{f"both_say_{k}": sum(all(s[k]) for s in sized) for k in KEYS}, "both_say_compared_and_used": sum(all(s["compared"] + s["used"]) for s in sized),
            "readers_disagree": sum(s[k][0] != s[k][1] for s in sized for k in KEYS),
            "passages": len(mine), "passages_with_material_error": len(errors["material"]), "passages_with_minor_error_only": len(errors["minor"] - errors["material"]),
            "planned_questions": dict(Counter(q["status"] for row in rows for q in row["final"]["refinement"]["questions"] if q["side"] != "quarter")),
            "characters": round(sum(len(row["text"]) for row in rows) / len(rows)), "calls": 3 * len(rows) + sum(sum(row["calls"].values()) for row in rows)}
        print(arm, out["arms"][arm])
    old, new, wins = out["arms"]["current"], out["arms"]["figures"], out["preference"]["total"]
    passed = {arm: {s["event"] for s in out["sized"].values() if s["arm"] == arm and all(s["compared"] + s["used"])} for arm in ARMS}
    out["gap"] = {"without_it_before": sorted(set(made) - passed["current"]), "gained": sorted(passed["figures"] - passed["current"]), "lost": sorted(passed["current"] - passed["figures"])}
    net, missing = len(out["gap"]["gained"]) - len(out["gap"]["lost"]), len(out["gap"]["without_it_before"])
    wrong = sum(bool(d["wrong"]) for d in out["documents"].values())
    out["new_question"] = {"status": dict(Counter(a["status"] for a in out["asked"].values())), "documents": len(out["documents"]),
                           "documents_opened_again": sum(d["opened"] for d in out["documents"].values()), "documents_with_a_wrong_figure": wrong}
    out["rule"] = {"1 a third of the briefs without the quarter gain it, net of losses, and at least two": net >= 2 and 3 * net >= missing,
                   "2 at most one more event lost than won": wins.get("current", 0) - wins.get("figures", 0) <= 1,
                   "3 at most two more passages with a material error": new["passages_with_material_error"] <= old["passages_with_material_error"] + 2,
                   "4 at most two files of the new question with a wrong figure": wrong <= 2}
    print(out["preference"]["total"], out["gap"], out["new_question"], out["rule"], sep="\n")
    write(HERE / "summary.json", out)


if __name__ == "__main__":
    {f.__name__: f for f in (freeze, tw.collect, tw.rows, income.reports, step, judge, opened.verify, summarize)}[sys.argv[1]]()
