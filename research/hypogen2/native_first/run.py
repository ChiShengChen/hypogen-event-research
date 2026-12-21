"""Native-first run. Stages: freeze, revise, cards, summarize. Model calls are separate agents (see PROTOCOL.md)."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib, json, random, shutil, sys

ROOT, HERE = Path(__file__).resolve().parents[3], Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE.parent / "claude_three_arm"))
from research_app import auto_questions as aq, native_check  # noqa: E402
from worker import FRAME, NATIVE, NativeCard, dumps  # noqa: E402

WORK, SEED, CAP = Path("/home/claude/bench/nf/run"), 20261222, 3200
ARMS = ("native", "self", "check")
PAIRS = (("check", "native"), ("check", "self"))
REVISE = ("以下是你先前寫的卡片初稿。請對照資料逐一核對每個數字、期間、指標、方向、計算與引用，改正錯誤，"
          "再輸出完整的定稿卡片。沒有問題的內容請保留原文，不必為改而改。\n")
FOUND = "自動核對找出下列項目，請逐項處理；核對只看數字與引用，可能誤報，也看不出數字是否配錯指標或期間：\n"
AUDIT = ("你是獨立查核員。以下每一列有一份事件資料 packet 和一張研究卡 card。只對照 packet，找出卡片中的事實錯誤："
         "與資料矛盾（數值、指標、期間、方向或計算錯誤），或把資料沒有的內容當成已知事實。"
         "假說、條件式預測、標明為自訂的門檻、明說缺少的資料、查核建議，都不算錯誤；四捨五入正確也不算。"
         "請自行驗算每個計算值。沒有錯誤就給空陣列，不要硬找。只輸出 JSON 陣列，每張卡一列："
         '{"id":"...","errors":[{"field":"欄位","quote":"卡片原文片段","why":"與資料哪一點不符"}]}。\n')
JUDGE = ("你是獨立盲評員，不猜系統身分。僅依提供的事件資料逐題評估 A、B 假說卡：證據是否確實、機制與競爭解釋是否區別、"
         "公開查核是否可行、問題能否改變營運判斷。不能用事後知識。兩者差不多或都差請 tie。只輸出 JSON 陣列，"
         '每列 {"id":"...","winner":"A"或"B"或"tie","reason":"具體一句話"}。\n')


def read(p): return json.loads(Path(p).read_text(encoding="utf-8"))
def write(p, v): Path(p).write_text(json.dumps(v, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def snap():
    files = [ROOT / "research_app/native_check.py", ROOT / "research_app/auto_questions.py", HERE / "run.py",
             HERE / "PROTOCOL.md", HERE / "events.json", HERE / "packets.json"]
    return {str(p.relative_to(ROOT)): sha(p) for p in files}


def frozen():
    if read(HERE / "freeze.json")["hashes"] != snap():
        raise RuntimeError("frozen inputs changed")


def token(key): return "n" + hashlib.sha256(f"{SEED}{key}".encode()).hexdigest()[:10]


def emit(key, text):
    (HERE / "prompts").mkdir(exist_ok=True)
    (HERE / "prompts" / f"{key}.txt").write_text(text + "\n", encoding="utf-8")
    shutil.copyfile(HERE / "prompts" / f"{key}.txt", WORK / f"{token(key)}.txt")
    print(key, token(key))


def schema(): return "\n\nResponse JSON schema (one JSON object that validates against it):\n" + json.dumps(NativeCard.model_json_schema(), ensure_ascii=False)


def response(key):
    text = (WORK / f"{token(key)}.response.json").read_text(encoding="utf-8")
    if len(text.strip()) > CAP:
        raise ValueError("over cap " + key)
    (HERE / "responses").mkdir(exist_ok=True)
    (HERE / "responses" / f"{key}.json").write_text(text, encoding="utf-8")
    return NativeCard.model_validate(json.loads(text)).model_dump()


def line(f):
    now = f"{f['metric']} ({f['basis']}): {f['value']} in {f['period']}"
    return now + (f"; {f['prior_value']} in {f['prior_period']}" if f.get("prior_value") else "")


def freeze():
    if (HERE / "freeze.json").exists():
        raise RuntimeError("already frozen")
    WORK.mkdir(parents=True, exist_ok=True)
    now, packets = datetime.now(timezone.utc).isoformat(timespec="seconds"), {}
    for e in read(HERE / "events.json"):
        published = min(e["as_of"] + "T23:59:59+00:00", now)
        ev = [{"id": f"E{i}", "kind": "disclosure", "synthetic": False, "text_format": "structured_figures", "quote": line(f),
               "source": e["url"], "published_at": published, "obtained_at": now} for i, f in enumerate(e["facts"], 1)]
        packets[e["id"]] = aq.context({"event_text": e["source_title"], "target": e["target"], "as_of": now,
                                       "horizon": "公告後一年", "evidence": ev, "stance_cases": [], "assessment": {}}, 1)
    write(HERE / "packets.json", packets)
    write(HERE / "freeze.json", {"frozen_at": now, "seed": SEED, "cap": CAP, "hashes": snap()})
    shutil.copyfile(HERE.parent / "claude_three_arm/validate.py", WORK / "validate.py")
    for i, p in packets.items():
        emit(f"{i}_native", NATIVE + "\n" + FRAME + "\n\n" + dumps(p) + schema())


def revise():
    frozen()
    found = {}
    for i, p in read(HERE / "packets.json").items():
        draft = response(f"{i}_native")
        found[i] = native_check.check(draft, p)
        base = NATIVE + "\n" + FRAME + "\n\n" + dumps(p) + "\n\n" + REVISE
        emit(f"{i}_self", base + dumps(draft) + schema())
        if found[i]:
            emit(f"{i}_check", base + FOUND + "\n".join("- " + s for s in native_check.report(found[i])) + "\n\n" + dumps(draft) + schema())
    write(HERE / "findings.json", found)


def cards():
    """Collect final cards; write two audit prompts per half and the judging prompts."""
    frozen()
    packets, found, out = read(HERE / "packets.json"), read(HERE / "findings.json"), {}
    for i in packets:
        draft = response(f"{i}_native")
        out[i] = {"native": draft, "self": response(f"{i}_self"), "check": response(f"{i}_check") if found[i] else draft}
    write(HERE / "cards.json", out)
    rng, rows, names = random.Random(SEED), [], {}
    for i, c in out.items():
        distinct = {}
        for arm in ARMS:
            distinct.setdefault(dumps(c[arm]), []).append(arm)
        for text, arms in distinct.items():
            name = "k" + hashlib.sha256((str(SEED) + i + text).encode()).hexdigest()[:8]
            names[name] = {"event": i, "arms": arms}
            rows.append({"id": name, "packet": packets[i], "card": json.loads(text)})
    rng.shuffle(rows)
    parts = [rows[k::4] for k in range(4)]
    for k, part in enumerate(parts):
        for a in range(2):
            emit(f"audit{a}_{k}", AUDIT + dumps(part if a == 0 else part[::-1]))
    judge = {}
    for left, right in PAIRS:
        ids = [i for i in out if out[i][left] != out[i][right]]
        first = {i: rng.randrange(2) for i in ids}
        judge[f"{left}_{right}"] = first
        for rep in range(2):
            data = []
            for i in ids:
                a, b = (left, right) if first[i] ^ rep else (right, left)
                data.append({"id": i, "event_packet": packets[i], "A": out[i][a], "B": out[i][b]})
            if data:
                emit(f"judge_{left}_{right}_{rep}", JUDGE + dumps(data))
                (WORK / f"{token(f'judge_{left}_{right}_{rep}')}.ids").write_text(",".join(ids))
    write(HERE / "private.json", {"cards": names, "audit_parts": [[r["id"] for r in p] for p in parts], "judge_first": judge})


def summarize():
    frozen()
    private, result = read(HERE / "private.json"), {"audit": {}, "pairs": {}}
    raw = lambda key: json.loads((WORK / f"{token(key)}.response.json").read_text(encoding="utf-8"))
    for k, part in enumerate(private["audit_parts"]):
        for a in range(2):
            got = raw(f"audit{a}_{k}")
            write(HERE / "responses" / f"audit{a}_{k}.json", got)
            if sorted(x["id"] for x in got) != sorted(part):
                raise ValueError("audit ids")
            for x in got:
                result["audit"].setdefault(x["id"], {**private["cards"][x["id"]], "auditors": [None, None]})["auditors"][a] = x["errors"]
    for pair, first in private["judge_first"].items():
        left, right = pair.split("_")
        votes = []
        for rep in range(2):
            got = raw(f"judge_{pair}_{rep}") if first else []
            write(HERE / "responses" / f"judge_{pair}_{rep}.json", got)
            votes.append({x["id"]: ("tie" if x["winner"] == "tie" else (left if (x["winner"] == "A") == bool(first[x["id"]] ^ rep) else right), x["reason"]) for x in got})
        result["pairs"][pair] = {i: {"outcome": votes[0][i][0] if votes[0][i][0] == votes[1][i][0] != "tie" else "undecided",
                                     "votes": [v[i] for v in votes]} for i in first}
    write(HERE / "summary.json", result)
    for pair, r in result["pairs"].items():
        print(pair, {o: sum(x["outcome"] == o for x in r.values()) for o in (*pair.split("_"), "undecided")})
    for x in sorted(result["audit"].values(), key=lambda x: (x["event"], x["arms"])):
        print(x["event"], x["arms"], [len(e) for e in x["auditors"]])


if __name__ == "__main__":
    {"freeze": freeze, "revise": revise, "cards": cards, "summarize": summarize}[sys.argv[1]]()
