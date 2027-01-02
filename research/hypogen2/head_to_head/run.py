"""The long brief against the same model asked directly (PROTOCOL.md). Stages: freeze, collect, direct, rows, reports, step (repeat until nothing is pending), judge, verify, summarize."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import importlib.util, json, random, re, sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("quarter_run", HERE.parent / "single_quarter" / "run.py")
quarter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(quarter)
income, tw, opened, tp = quarter.income, quarter.tw, quarter.opened, quarter.tp
read, write, dumps, short, response, swap = tw.read, tw.write, tw.dumps, tw.short, tw.response, tw.undated.swap
WORK = Path("/home/claude/bench/hh")
PRODUCT = {"hypogen": opened.REPO}  # The product code of this branch is that of main at 0414fa8.
ARMS = ("direct", "hypogen")
for module in (quarter, income, tw, opened, tp, tw.undated):
    module.HERE, module.WORK, module.ARMS = HERE, WORK, PRODUCT
tp.SEED = 20270108
CHAIN = ("deep_brief_split", "turning_point", "undated", "opened", "tw_open_data", "tw_income", "single_quarter")
KEYS = ("size", "chain", "flip", "against")
SIZED = ("你是獨立查核員。每件有一則公司公告和一份深度假說。只就正文回答四個是非題，不評論好壞，也不查證數字。\n"
         "「有來源」指附了證據編號 [E…]，或由附編號的數字算出；標成假設、背景或待查的不算。\n"
         "size：有沒有把這件事換算成對公司獲利或每股盈餘影響多少錢，而且算式用到公司實際的利潤率、費用、稅率或股數，有來源？\n"
         "chain：有沒有指出公告沒有提到的供應商、客戶或競爭公司，寫出名稱、有來源，並說明它怎麼影響這件事的結果？\n"
         "flip：有沒有至少一個門檻，同時寫明是哪個數字、到多少、什麼時候或在哪份文件看得到，以及看到後怎麼改變主假說？\n"
         "against：有沒有寫出至少一件已經公開、對主假說不利的事實，有來源，並回應它？\n"
         '只輸出 JSON 陣列，每件 {"id":"...","size":true,"chain":false,"flip":true,"against":false}。\n')
SIZES = re.compile(r"營收|毛利|營業利益|營益率|淨利|獲利|盈餘|稅前|稅後|虧損|每股|現金流|EPS", re.I)


def snap():
    files = [HERE / n for n in ("run.py", "arm.py", "check.py", "PROTOCOL.md", "direct.txt", "events.json")]
    files += [HERE.parent / d / n for d in CHAIN for n in ("run.py", "arm.py") if (HERE.parent / d / n).exists()]
    files += [opened.REPO / n for n in (*tp.PRODUCT, "research_app/proofread.py", "research_app/tw_open_data.py")]
    return {str(p.relative_to(opened.REPO)): tp.sha(p) for p in files}


def freeze():
    if (HERE / "freeze.json").exists():
        raise RuntimeError("already frozen")
    write(HERE / "freeze.json", {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seed": tp.SEED, "hashes": snap()})


def direct():
    """One agent for each event, with one prompt and the web."""
    tp.frozen()
    names, prompt = {}, (HERE / "direct.txt").read_text(encoding="utf-8")
    for e in tw.events():
        names[e["id"]] = "o" + short("direct", e["id"])
        opened.emit(names[e["id"]], f"{prompt}\n公告：{e['source_title']}\n公司：{e['target']}（{e['ticker']}）\n公告日期：{e['as_of']}\n公告網址：{e['url']}\n今天：2026-12-22", "direct", {}, web=True)
    write(HERE / "direct_files.json", names)


def asked():
    """The briefs that were asked for directly, in the form that the readers of both sides get."""
    out = {}
    for i, name in read(HERE / "direct_files.json").items():
        if i not in tw.dropped():
            row = response(name)
            out[i] = {**{k: row[k] for k in ("unread", "searches", "opens")}, "text": row["brief"].strip(),
                      "evidence": [{"id": s["id"], "source": s["url"], "published_at": s["published_on"], "quote": s["summary"]} for s in row["sources"]]}
    return out


def finished():
    made = {"hypogen": tw.arms()["hypogen"], "direct": asked()}
    assert all("final" in row for row in made["hypogen"].values()), "calls are still pending"
    return made


def unread(row): return tw.unread(row) if "final" in row else row["unread"]


def context(name, private, made, title):
    """A brief with its evidence, the files it could not read and the official rows of the event's Taiwanese companies."""
    event, arm = private["brief"][name]["event"], private["brief"][name]["arm"]
    row, known = made[arm][event], tw.codes()[event]
    rows = {table: [found[code] for code in known if code in found] for table, found in income.tables().items()}
    return (f"\n\n######## {name}\n{title[event]}\n\n=== evidence ===\n{dumps(row['evidence'])}\n\n=== unread ===\n{dumps(unread(row))}\n\n"
            f"=== official ===\n{dumps({t: r for t, r in rows.items() if r})}\n\n=== brief ===\n{row['text']}")


tp.snap, tp.finished, opened.context = snap, finished, context


def ready(pending):
    """Calls whose input is complete. The product goes on past an open call as it does past a failed one."""
    of = {name: [c for c in pending if c["schema"].endswith(name)] for name in ("GapPlan", "SearchPass", "DeepBrief")}
    return of["GapPlan"][:1] or of["SearchPass"] or of["DeepBrief"] or pending


def step():
    tp.frozen()
    done, waiting, root = Counter(), {"DeepBrief": [], "GapPlan": [], "SearchPass": [], "Proofread": []}, str(opened.REPO)
    for i, row in tw.arms()["hypogen"].items():
        done["final" if "final" in row else "draft" if "draft" in row else "nothing"] += 1
        for call in ready(row["pending"]):
            waiting["SearchPass" if call["schema"].endswith("SearchPass") else call["schema"]].append((i, call))
    searches = [[c for c in waiting["SearchPass"] if c[0] == i] for i in dict.fromkeys(i for i, _ in waiting["SearchPass"])]
    for group in [[c] for c in waiting["DeepBrief"] + waiting["Proofread"]] + tp.halves(waiting["GapPlan"], 4) + searches:
        form, labels = group[0][1]["schema"], {f"T{n}": call for n, (_, call) in enumerate(group, 1)}
        web = form.endswith("SearchPass")
        name = ("s" if web else {"DeepBrief": "b", "GapPlan": "p", "Proofread": "l"}[form]) + short(*(c["key"] for c in labels.values()))
        text = (f"This file holds {len(labels)} independent task(s): {', '.join(labels)}." + " Each has its own budget." * web + " Write one JSON object whose keys are the "
                "task names. Every value must match the schema" + (", plus one extra key \"seen_urls\": every URL returned by a search or opened for that task" if web else "") +
                f".\n\nSCHEMA\n{json.dumps(group[0][1]['json'], ensure_ascii=False)}" + "".join(f"\n\n===== {n} =====\n{c['text']}" for n, c in labels.items()))
        opened.emit(name, text, "calls", {"root": root, "tasks": {n: form for n in labels}}, web=web)
        write(WORK / f"{name}.keys.json", {n: c["key"] for n, c in labels.items()})
    print(dict(done))


def sides(at, rep): return ARMS[::-1] if at ^ rep else ARMS


def judge():
    tp.frozen()
    made, title, ids, rng = finished(), tp.head(), [e["id"] for e in tw.events()], random.Random(tp.SEED)
    def slim(row): return row | {k: {n: v for n, v in row[k].items() if n != "markdown"} for k in ("draft", "final") if k in row}
    write(HERE / "briefs.json", {i: {arm: slim(made[arm][i]) for arm in ARMS} for i in ids})
    private = {"first": {i: rng.randrange(2) for i in ids}, "judge": {"0": [], "1": []}, "sized": {"0": [], "1": []}, "brief": {}, "passages": {}, "audit": [], "documents": {}, "pages": []}
    for rep in range(2):
        for part in range(4):
            text, group = opened.JUDGE, ids[part::4]
            for i in group:
                text += f"\n\n######## 事件 {i}\n{title[i]}" + "".join(
                    f"\n\n=== {side} 的證據 ===\n{dumps(made[arm][i]['evidence'])}\n\n=== {side} ===\n{made[arm][i]['text']}" for side, arm in zip("AB", sides(private["first"][i], rep)))
            private["judge"][str(rep)].append("j" + short("judge", rep, part))
            opened.emit(private["judge"][str(rep)][-1], text, "votes", {"ids": group})

    # One reader sees one side of an event, in both jobs.
    groups = [[] for _ in range(8)]
    for n, i in enumerate(sorted(ids, key=lambda i: short("read", i))):
        for at, arm in enumerate(ARMS):
            name, row = "k" + short("brief", i, arm)[:6], made[arm][i]
            private["brief"][name] = {"event": i, "arm": arm}
            groups[(n + 4 * at) % 8].append(name)
            lines = [t for t in map(str.strip, row["text"].splitlines()) if len(t) > 20 and not t.startswith("#") and SIZES.search(t) and opened.native_check.figures(t)]
            for k in sorted(random.Random(short("sample", i, arm)).sample(range(len(lines)), min(10, len(lines)))):
                private["passages"]["p" + short("passage", i, arm, k)[:6]] = {"in": name, "text": lines[k]}
            # Two sources that the brief cites, opened again. The official tables are copied by the test and checked there.
            cited = [d for d in row["evidence"] if d["id"] in re.findall(r"E\d+", row["text"]) and not d["source"].startswith(tw.official.SITE) and opened.native_check.figures(d["quote"])]
            for d in random.Random(short("page", i, arm)).sample(cited, min(2, len(cited))):
                private["documents"]["d" + short("document", i, arm, d["id"])[:6]] = {"event": i, "arm": arm, "id": d["id"], "address": d["source"], "summary": d["quote"]}
    for rep in range(2):
        for part in range(4):
            group = (groups[part] + groups[(part + 5) % 8 if part < 3 else 4])[::-1 if rep else 1]
            assert len({private["brief"][name]["event"] for name in group}) == len(group)
            private["sized"][str(rep)].append("z" + short("sized", rep, part))
            opened.emit(private["sized"][str(rep)][-1], SIZED + "".join(
                f"\n\n######## {name}\n{title[private['brief'][name]['event']]}\n\n{made[private['brief'][name]['arm']][private['brief'][name]['event']]['text']}" for name in group), "sized", {"ids": group})
    for n, group in enumerate(groups):
        listed = {name: [p for p, x in private["passages"].items() if x["in"] == name] for name in group}
        private["audit"].append("a" + short("audit", n))
        opened.emit(private["audit"][-1], tw.PASSAGES + "".join(context(name, private, made, title) + "".join(
            f"\n\n=== passage {p} ===\n{private['passages'][p]['text']}" for p in listed[name]) for name in group), "audit", {"ids": [p for name in group for p in listed[name]]})
    docs = private["documents"]
    for group in tp.halves(sorted(docs, key=lambda n: (docs[n]["event"], n)), 6):
        private["pages"].append("w" + short("pages", *group))
        opened.emit(private["pages"][-1], opened.PAGES + "".join(f"\n\n######## {n}\n{title[docs[n]['event']]}\naddress: {docs[n]['address']}\nsummary: {docs[n]['summary']}" for n in group), "pages", {"ids": group}, web=True)
    write(HERE / "private.json", private)


def summarize():
    tp.frozen()
    private, made, events = read(HERE / "private.json"), read(HERE / "briefs.json"), {e["id"]: e for e in tw.events()}
    votes = [{r["id"]: ("tie" if r["winner"] == "tie" else sides(private["first"][r["id"]], rep)["AB".index(r["winner"])], r["reason"])
              for f in private["judge"][str(rep)] for r in response(f)} for rep in range(2)]
    pairs = {i: {"outcome": votes[0][i][0] if votes[0][i][0] == votes[1][i][0] != "tie" else "undecided", "votes": [v[i] for v in votes],
                 "characters": {arm: len(made[i][arm]["text"]) for arm in ARMS}} for i in private["first"]}
    said = [{r["id"]: r for f in private["sized"][str(rep)] for r in response(f)} for rep in range(2)]
    verdicts, checked = ({r["id"]: r for f in private[k] for r in response(f)} for k in ("verify", "pages"))
    def total(ids): return dict(Counter(pairs[i]["outcome"] for i in ids))
    out = {"preference": {"total": total(pairs), "taiwan": total([i for i in pairs if events[i]["market"].startswith("TW")]), "abroad": total([i for i in pairs if not events[i]["market"].startswith("TW")]),
                          "longer_wins": sum(e["outcome"] == max(ARMS, key=e["characters"].get) for e in pairs.values()), "events": pairs}, "arms": {},
           "sized": {n: b | {k: [s[n][k] for s in said] for k in KEYS} for n, b in private["brief"].items()},
           "claims": {c: {**x, **private["brief"][private["passages"][x["passage"]]["in"]], "verdict": verdicts[c]["verdict"], "reason": verdicts[c]["reason"]} for c, x in private["claims"].items()},
           "documents": {n: {k: d[k] for k in ("event", "arm", "id", "address")} | {k: checked[n][k] for k in ("opened", "confirmed", "unclear", "wrong")} for n, d in private["documents"].items()}}
    for arm in ARMS:
        rows, sized = [made[i][arm] for i in made], [s for s in out["sized"].values() if s["arm"] == arm]
        mine, docs = {p for p, x in private["passages"].items() if private["brief"][x["in"]]["arm"] == arm}, [d for d in out["documents"].values() if d["arm"] == arm]
        errors = {v: {c["passage"] for c in out["claims"].values() if c["arm"] == arm and c["verdict"] == v} for v in ("material", "minor")}
        out["arms"][arm] = {
            "briefs": len(rows), **{f"both_say_{k}": sum(all(s[k]) for s in sized) for k in KEYS}, "readers_disagree": sum(s[k][0] != s[k][1] for s in sized for k in KEYS),
            "passages": len(mine), "passages_with_material_error": len(errors["material"]), "passages_with_minor_error_only": len(errors["minor"] - errors["material"]),
            "sources_checked": len(docs), "sources_opened": sum(d["opened"] for d in docs), "sources_with_a_wrong_figure": sum(bool(d["wrong"]) for d in docs),
            "characters": round(sum(len(row["text"]) for row in rows) / len(rows)), "sources": round(sum(len(row["evidence"]) for row in rows) / len(rows), 1), "unread": sum(len(unread(row)) for row in rows)}
        print(arm, out["arms"][arm])
    out["arms"]["direct"] |= {k: [made[i]["direct"][k] for i in made] for k in ("searches", "opens")}
    out["arms"]["hypogen"]["model_calls"] = 3 * len(made) + sum(sum(made[i]["hypogen"]["calls"].values()) for i in made)
    old, new, wins = out["arms"]["direct"], out["arms"]["hypogen"], out["preference"]["total"]
    lead = wins.get("hypogen", 0) - wins.get("direct", 0)
    out["rule"] = {"hypogen ahead by at least five events": lead >= 5, "direct ahead by at least five events": lead <= -5,
                   "at most two more passages with a material error": new["passages_with_material_error"] <= old["passages_with_material_error"] + 2,
                   "at most two more sources with a wrong figure": new["sources_with_a_wrong_figure"] <= old["sources_with_a_wrong_figure"] + 2}
    ahead, behind, *careful = out["rule"].values()
    out["verdict"] = "hypogen is better" if ahead and all(careful) else "asking directly is better" if behind else "no clear difference"
    print({k: v for k, v in out["preference"].items() if k != "events"}, out["rule"], out["verdict"], sep="\n")
    write(HERE / "summary.json", out)


if __name__ == "__main__":
    {f.__name__: f for f in (freeze, tw.collect, direct, tw.rows, income.reports, step, judge, opened.verify, summarize)}[sys.argv[1]]()
