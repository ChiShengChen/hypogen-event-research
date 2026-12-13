"""A blind human check of Nr4 against the native card, on a preregistered sample of the fresh cohort.

Plan: docs/experiments/economic-mechanism-generation/HUMAN-CHECK.md.

`build` draws the sample, assigns each card a side, and writes one standalone page: the reviewer opens
it in a browser (a phone works), picks a side for each pair, and exports a JSON file. The page carries
no arm names. The key that maps sides to arms is written outside the repository; only its SHA-256 is
committed, so the assignment is fixed before the review and can be checked after it.

    python -m research.human_check build --output <folder that holds fresh-nr4>
    python -m research.human_check score --output <folder> --answers human-check-answers.json
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
from collections import Counter
from datetime import date
from pathlib import Path

from research import economic_eval as ev
from research import economic_eval_cohort as cohort
from research import economic_eval_fresh as fr

PAIR, BACKBONE, SAMPLE, SEED = fr.PAIRS["Nr4vN"], "Terra", 24, "econgen-human-check-nr4-v1"
DOCS = Path("docs/experiments/economic-mechanism-generation/human-check")
LABELS = {"mechanism": "機制", "condition": "成立條件", "prediction": "預測", "invalidation": "推翻條件",
          "financial_effect": "財務影響", "baseline": "比較基準", "public_check": "公開查核"}
QUESTION = ("若只有一小時可追查，哪個首選假說更值得研究？只看：事件到現金流或營運的具體機制、與替代解釋的可區別性、"
            "當日可開始執行且可能改判的查核。尚未證實的假設可接受；虛構事實、不相符期間或無法核對的指標要扣分。"
            "同等可用時選平手。不要因篇幅、格式或擺放位置加分，也不要猜作者。")


def draw(events: list[dict]) -> list[dict]:
    """Half of each disclosure group, at random, in a random order."""
    rng, groups = random.Random(SEED), {}
    for event in events:
        groups.setdefault(event["group"], []).append(event)
    chosen = [event for name in sorted(groups) for event in rng.sample(groups[name], len(groups[name]) // 2)]
    rng.shuffle(chosen)
    return chosen[:SAMPLE]


def assign(sample: list[dict]) -> dict:
    """Which arm sits on side A for each pair: half of the pairs each way, in random positions."""
    rng = random.Random(SEED + "-sides")
    sides = [list(PAIR)] * (len(sample) // 2) + [list(PAIR[::-1])] * (len(sample) - len(sample) // 2)
    rng.shuffle(sides)
    return {f"P{n:02}": {"event": event["id"], "A": side[0], "B": side[1]}
            for n, (event, side) in enumerate(zip(sample, sides), 1)}


def pairs(store: ev.Store, sample: list[dict], key: dict) -> list[dict]:
    """What the page shows: the evidence and the two cards, filled fields only, with no arm name."""
    by_event, shown = {event["id"]: event for event in sample}, []
    for pair_id, entry in key.items():
        event = by_event[entry["event"]]
        cards = {side: store.read(f"cards/{event['id']}-{BACKBONE}-{entry[side]}.json")["card"] for side in "AB"}
        shown.append({"id": pair_id, "issuer": event["target"], "date": event["date"], "evidence": event["evidence"],
                      **{side: {field: card[field] for field in ev.FIELDS if (card.get(field) or "").strip()}
                         for side, card in cards.items()}})
    return shown


def page(shown: list[dict], sample_sha: str) -> str:
    data = json.dumps({"sample": sample_sha, "question": QUESTION, "labels": LABELS, "horizon": ev.HORIZON_DAYS,
                       "pairs": shown}, ensure_ascii=False).replace("</", "<\\/")
    return TEMPLATE.replace("__DATA__", data)


def build(root: Path, output: Path, docs: Path = DOCS) -> dict:
    if (root / docs / "seal.json").exists():
        raise FileExistsError(f"{docs}/seal.json exists; the sample and the sides are drawn once")
    events, cohort_seal = fr.load_events(root)
    store = ev.Store(output / "fresh-nr4")
    sample = draw(events)
    key = assign(sample)
    key_text = json.dumps(key, sort_keys=True, indent=1)
    sample_sha = cohort.sha256(json.dumps([event["id"] for event in sample]).encode())
    html = page(pairs(store, sample, key), sample_sha)
    (root / docs).mkdir(parents=True, exist_ok=True)
    (root / docs / "review.html").write_text(html)
    private = output / "fresh-nr4" / "human-check"
    private.mkdir(parents=True, exist_ok=True)
    (private / "key.json").write_text(key_text)
    seal = {"built": date.today().isoformat(), "seed": SEED, "comparison": "Nr4 vs N", "backbone": BACKBONE,
            "cohort_seal": cohort_seal, "source_seal": cohort.sha256((output / "fresh-nr4" / fr.SEAL).read_bytes()),
            "sample": [event["id"] for event in sample], "sample_sha256": sample_sha,
            "groups": dict(Counter(event["group"] for event in sample)),
            "key_sha256": cohort.sha256(key_text.encode()), "page_sha256": cohort.sha256(html.encode()),
            "code_sha256": cohort.sha256((root / "research/human_check.py").read_bytes())}
    (root / docs / "seal.json").write_text(json.dumps(seal, ensure_ascii=False, indent=1) + "\n")
    return seal


def score(root: Path, output: Path, answers: dict, docs: Path = DOCS) -> dict:
    seal = json.loads((root / docs / "seal.json").read_text())
    key_text = (output / "fresh-nr4" / "human-check" / "key.json").read_text()
    if cohort.sha256(key_text.encode()) != seal["key_sha256"]:
        raise ValueError("The key differs from the one sealed before the review")
    if answers.get("sample") != seal["sample_sha256"]:
        raise ValueError("These answers are for a different sample")
    key, chosen = json.loads(key_text), {a["pair"]: a for a in answers["answers"] if a.get("choice")}
    events, _ = fr.load_events(root)
    by_id = {event["id"]: event for event in events}
    sample = [by_id[event_id] for event_id in seal["sample"]]
    store = ev.Store(output / "fresh-nr4")
    judged = {}
    for judge in fr.JUDGES:
        rows, _ = fr.compare(store, sample, json.loads((store.root / "orders.json").read_text()), "Nr4vN", judge)
        judged[judge] = {row["id"]: row["outcome"] for row in rows}
    rows = []
    for pair_id, entry in key.items():
        answer = chosen.get(pair_id)
        outcome = None if not answer else "tie" if answer["choice"] == "tie" else entry[answer["choice"]]
        rows.append({"pair": pair_id, "event": entry["event"], "side_A": entry["A"], "side_B": entry["B"],
                     "choice": (answer or {}).get("choice"), "outcome": outcome,
                     "score": None if outcome is None else {PAIR[0]: 1.0, PAIR[1]: 0.0}.get(outcome, .5),
                     "seconds": (answer or {}).get("seconds"), "note": (answer or {}).get("note", ""),
                     **{judge: judged[judge][entry["event"]] for judge in fr.JUDGES}})
    done = [row for row in rows if row["outcome"] is not None]
    summary = fr._summary([row["score"] for row in done], "human-check-nr4-v1")
    summary |= {"sample": len(rows), "answered": len(done), "incomplete": len(done) < len(rows),
                "outcome": ("incomplete" if len(done) < len(rows) else
                            {"above": "supports", "below": "contradicts"}.get(summary["verdict"], "inconclusive")),
                "agreement": {judge: {"same": sum(row["outcome"] == row[judge] for row in done), "of": len(done)}
                              for judge in fr.JUDGES},
                "side_A_chosen": sum(row["choice"] == "A" for row in done),
                "side_B_chosen": sum(row["choice"] == "B" for row in done),
                "median_seconds": statistics.median(timed) if (timed := [row["seconds"] for row in done
                                                                           if row["seconds"]]) else None}
    return {"summary": summary, "rows": rows, "key": key}


TEMPLATE = """<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>首選假說人工盲評</title>
<style>
:root { color-scheme: light dark; --bg: #f6f5f1; --panel: #ffffff; --ink: #1f2328; --muted: #5d6470; --line: #d5d8dd;
  --accent: #0f5f8c; --accent-ink: #ffffff; --pick: #e3f1f8; }
@media (prefers-color-scheme: dark) { :root { --bg: #15171a; --panel: #1f2226; --ink: #e8eaed; --muted: #a2a9b4;
  --line: #3a3f47; --accent: #7cc4ea; --accent-ink: #0b1b24; --pick: #1d3340; } }
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink); line-height: 1.65;
  font: 16px/1.65 system-ui, -apple-system, "Noto Sans TC", "PingFang TC", "Microsoft JhengHei", sans-serif; }
main { max-width: 1100px; margin: 0 auto; padding: 16px 16px 120px; }
h1 { font-size: 1.25rem; margin: 8px 0 4px; }
h2 { font-size: 1.05rem; margin: 0 0 8px; }
p { margin: 0 0 10px; }
.muted { color: var(--muted); font-size: .92rem; }
.panel { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px; margin: 12px 0; }
.question { border-left: 4px solid var(--accent); }
details summary { cursor: pointer; font-weight: 600; }
.evidence { white-space: pre-wrap; font-size: .93rem; margin-top: 8px; overflow-wrap: anywhere; }
.cards { display: grid; grid-template-columns: 1fr; gap: 12px; }
@media (min-width: 820px) { .cards { grid-template-columns: 1fr 1fr; } }
.card.picked { background: var(--pick); border-color: var(--accent); }
dl { margin: 0; }
dt { font-weight: 700; font-size: .88rem; color: var(--muted); margin-top: 10px; }
dd { margin: 2px 0 0; overflow-wrap: anywhere; }
.choices { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 14px; }
button { font: inherit; padding: 12px 10px; border-radius: 8px; border: 1px solid var(--line); background: var(--panel);
  color: var(--ink); cursor: pointer; min-height: 48px; }
button:focus-visible, textarea:focus-visible, summary:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; }
button[aria-pressed="true"] { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); font-weight: 700; }
button:disabled { opacity: .45; cursor: default; }
textarea { width: 100%; min-height: 64px; font: inherit; padding: 8px; border-radius: 8px; border: 1px solid var(--line);
  background: var(--panel); color: var(--ink); margin-top: 10px; }
nav { position: fixed; left: 0; right: 0; bottom: 0; background: var(--panel); border-top: 1px solid var(--line);
  padding: 10px 16px; display: flex; gap: 8px; align-items: center; justify-content: center; flex-wrap: wrap; }
nav .count { min-width: 9em; text-align: center; font-variant-numeric: tabular-nums; }
progress { width: 100%; height: 8px; margin-top: 6px; }
#done textarea { min-height: 160px; font-family: ui-monospace, monospace; font-size: .8rem; }
[hidden] { display: none !important; }
</style>
</head>
<body>
<main>
  <h1>首選假說人工盲評</h1>
  <p class="muted">每題是同一則公告的兩張首選假說卡，來源已隱去，左右順序隨機。作答存在這個瀏覽器，關掉再開會接著做。全部答完後匯出結果檔。</p>
  <progress id="bar" max="1" value="0" aria-label="完成進度"></progress>

  <section id="work">
    <div class="panel question"><h2 id="title"></h2><p id="question"></p></div>
    <details class="panel" open><summary>公告原文節錄</summary><p class="muted" id="meta"></p><div class="evidence" id="evidence"></div></details>
    <div class="cards">
      <div class="panel card" id="cardA"><h2>甲</h2><dl id="fieldsA"></dl></div>
      <div class="panel card" id="cardB"><h2>乙</h2><dl id="fieldsB"></dl></div>
    </div>
    <div class="choices" role="group" aria-label="你的判斷">
      <button type="button" data-choice="A" aria-pressed="false">甲較值得研究</button>
      <button type="button" data-choice="tie" aria-pressed="false">平手</button>
      <button type="button" data-choice="B" aria-pressed="false">乙較值得研究</button>
    </div>
    <label class="muted" for="note" style="display:block;margin-top:12px">理由或備註（可不填）</label>
    <textarea id="note"></textarea>
  </section>

  <section id="done" class="panel" hidden>
    <h2>匯出結果</h2>
    <p id="status"></p>
    <button type="button" id="download">下載結果檔</button>
    <button type="button" id="copy">複製到剪貼簿</button>
    <p class="muted" style="margin-top:10px">下載不了的話，複製下面的文字貼回對話即可。</p>
    <textarea id="json" readonly aria-label="結果 JSON"></textarea>
  </section>
</main>
<nav aria-label="題目導覽">
  <button type="button" id="prev">上一題</button>
  <span class="count" id="count" aria-live="polite"></span>
  <button type="button" id="next">下一題</button>
  <button type="button" id="finish">匯出</button>
</nav>
<script type="application/json" id="data">__DATA__</script>
<script>
const data = JSON.parse(document.getElementById("data").textContent);
const storeKey = "human-check-" + data.sample;
const state = Object.assign({index: 0, answers: {}}, JSON.parse(localStorage.getItem(storeKey) || "{}"));
const $ = id => document.getElementById(id);
let shownAt = Date.now();

function save() { localStorage.setItem(storeKey, JSON.stringify(state)); }
function answer(pair) { return state.answers[pair] || (state.answers[pair] = {choice: null, note: "", seconds: 0}); }
function clock() {
  const pair = data.pairs[state.index];
  if (pair && !$("work").hidden) answer(pair.id).seconds += Math.round((Date.now() - shownAt) / 1000);
  shownAt = Date.now();
}
function fields(target, card) {
  target.replaceChildren();
  for (const [field, label] of Object.entries(data.labels)) {
    if (!card[field]) continue;
    const dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = label; dd.textContent = card[field];
    target.append(dt, dd);
  }
}
function answered() { return data.pairs.filter(p => (state.answers[p.id] || {}).choice).length; }
function render() {
  const pair = data.pairs[state.index], current = answer(pair.id);
  $("title").textContent = `第 ${state.index + 1} 題，共 ${data.pairs.length} 題`;
  $("question").textContent = data.question;
  $("meta").textContent = `${pair.issuer}｜公告日 ${pair.date}｜研究期間 ${data.horizon} 天`;
  $("evidence").textContent = pair.evidence;
  fields($("fieldsA"), pair.A); fields($("fieldsB"), pair.B);
  for (const button of document.querySelectorAll("[data-choice]"))
    button.setAttribute("aria-pressed", String(button.dataset.choice === current.choice));
  $("cardA").classList.toggle("picked", current.choice === "A");
  $("cardB").classList.toggle("picked", current.choice === "B");
  $("note").value = current.note;
  $("prev").disabled = state.index === 0;
  $("next").disabled = state.index === data.pairs.length - 1;
  $("count").textContent = `已答 ${answered()} / ${data.pairs.length}`;
  $("bar").value = answered() / data.pairs.length;
  shownAt = Date.now();
}
function go(index) { clock(); state.index = index; save(); $("work").hidden = false; $("done").hidden = true; render(); scrollTo(0, 0); }
function exported() {
  return JSON.stringify({version: 1, sample: data.sample, exported_at: new Date().toISOString(),
    answers: data.pairs.map(p => Object.assign({pair: p.id}, answer(p.id)))}, null, 1);
}
for (const button of document.querySelectorAll("[data-choice]"))
  button.addEventListener("click", () => {
    const current = answer(data.pairs[state.index].id);
    current.choice = current.choice === button.dataset.choice ? null : button.dataset.choice;
    clock(); save(); render();
  });
$("note").addEventListener("input", () => { answer(data.pairs[state.index].id).note = $("note").value; save(); });
$("prev").addEventListener("click", () => go(state.index - 1));
$("next").addEventListener("click", () => go(state.index + 1));
$("finish").addEventListener("click", () => {
  clock(); save();
  const left = data.pairs.length - answered();
  $("status").textContent = left ? `還有 ${left} 題沒選，可以先匯出，之後再補。` : "全部答完了，謝謝。";
  $("json").value = exported();
  $("work").hidden = true; $("done").hidden = false; scrollTo(0, 0);
});
$("download").addEventListener("click", () => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([exported()], {type: "application/json"}));
  link.download = "human-check-answers.json"; link.click(); URL.revokeObjectURL(link.href);
});
$("copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(exported()); $("status").textContent = "已複製。"; }
  catch { $("json").select(); $("status").textContent = "請手動全選下方文字複製。"; }
});
addEventListener("pagehide", () => { clock(); save(); });
state.index = Math.min(state.index, data.pairs.length - 1);
render();
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("phase", choices=("build", "score"))
    parser.add_argument("--output", type=Path, default=ev.OUTPUT, help="folder that holds fresh-nr4")
    parser.add_argument("--answers", type=Path, help="the JSON the page exported")
    args = parser.parse_args()
    root = Path.cwd()
    if args.phase == "build":
        seal = build(root, args.output)
        print(json.dumps({key: seal[key] for key in ("sample", "groups", "key_sha256")}, ensure_ascii=False))
        return
    if not args.answers:
        raise SystemExit("score needs --answers")
    result = score(root, args.output, json.loads(args.answers.read_text()))
    folder = root / DOCS
    ev._write_csv(folder / "answers.csv", result["rows"])
    (folder / "summary.json").write_text(json.dumps(result["summary"], ensure_ascii=False, indent=1) + "\n")
    (folder / "key.json").write_text(json.dumps(result["key"], sort_keys=True, indent=1))  # revealed with the result
    print(json.dumps(result["summary"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
