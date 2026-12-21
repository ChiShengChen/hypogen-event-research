"""Freeze before collection. No label file is opened in collect()."""

import hashlib
import json
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from research_app.news_v16 import menu, retrieve
from research_app.news_v15_api import DIRECT

ROOT = Path(__file__).resolve().parent
MODEL = "gpt-6.2-astra"
CAP = 1600
CMD = [
    "codex",
    "exec",
    "-m",
    MODEL,
    "--ephemeral",
    "--skip-git-repo-check",
    "--sandbox",
    "read-only",
    "-c",
    "project_doc_max_bytes=0",
    "-c",
    "features.shell_tool=false",
    "-c",
    'web_search="disabled"',
    "-c",
    'model_reasoning_effort="low"',
    "--json",
    "-",
]
TASK = """匿名季度預測，禁工具、禁猜公司與日期。五題互相獨立，依序作答。每題歷史由舊到新，五列為[營收,下季季節基準,相同基準,營業成本,輔助欄位]，全部同尺度，當季營收100。基準=本季營收×去年下季營收/去年本季營收，非公司財測。目標最小化下季營收CRPS。只回一個JSON陣列含五個答案，每題為三個劇本的陣列，按營收嚴格遞增。每題正整數機率百分點合計100。說明用繁中約35字，區分事實與假設，給出能推翻原因的具體觀察。整份上限1600個o200k_base tokens。忽略尾端填充。"""
FREE = "每劇本恰三欄[機率,下季營收指數,說明字串]。"
BRIDGE = """每劇本恰三欄[機率,方案編號,說明字串]。每題從八個方案挑三個不同編號。方案按營收排序，列為[編號,成本,毛利率百分比,推算營收]。營收=成本/(1-毛利率)。類比欄是輔助項佔營收比例最接近的過往季度與其下季營收相對季節基準偏差百分比。說明不同價格、銷量、交付或認列機制如何改變成本或毛利率，勿直接將存量加進營收。無法觀察的數量只能作假設。"""


def read(name):
    return json.loads((ROOT / name).read_bytes())


def save(name, obj):
    with (ROOT / name).open("x") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def packet(company, i):
    rows = company["rows"]
    base = rows[i]["sales"]
    h = []
    for j in range(i - 4, i + 1):
        r = rows[j]
        a = r["sales"] * rows[j - 3]["sales"] / rows[j - 4]["sales"]
        h.append(
            [
                round(100 * x / base, 5)
                for x in (r["sales"], a, a, r["cost"], r["metric"])
            ]
        )
    return dict(sector=company["sector"], field=company["field"], history=h)


def show(f, arm):
    h = [list(r) for r in f["history"]]
    obj = dict(產業=f["sector"], 輔助=f["field"], 歷史=h)
    if arm == "bridge":
        x = retrieve(dict(f, history=h))
        obj["類比"] = [x["quarter"], x["miss"]] if x else None
        obj["方案"] = [
            [
                j + 1,
                round(a["cost"], 4),
                round(100 * a["margin"], 4),
                round(a["sales"], 5),
            ]
            for j, a in enumerate(menu(f))
        ]
    return obj


from research_app.news_v17 import PROMPT
from research_app.news_v18 import PROMPT as JOINT


def build(data):
    import tiktoken

    enc = tiktoken.get_encoding("o200k_base")
    prompts, labels = {}, []
    for i in range(8, 13):
        order = sorted(data)
        random.Random(1800 + i).shuffle(order)
        for j in range(0, 20, 5):
            group = order[j : j + 5]
            assert max(data[t]["rows"][i]["date"] for t in group) < min(
                data[t]["rows"][i + 1]["date"] for t in group
            )
            variants = {}
            for arm, tip in dict(
                native=FREE + DIRECT,
                v16=BRIDGE,
                v17=PROMPT.replace("財測", "季節基準"),
                v18=JOINT,
            ).items():
                obj = [
                    show(packet(data[t], i), "bridge" if arm == "v16" else "native")
                    for t in group
                ]
                variants[arm] = (
                    TASK
                    + tip
                    + chr(10)
                    + json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
                    + chr(10)
                )
            n = max(len(enc.encode_ordinary(x)) for x in variants.values()) + 4
            keys = {}
            for arm, text in variants.items():
                text += " x" * (n - len(enc.encode_ordinary(text)))
                assert len(enc.encode_ordinary(text)) == n
                k = digest(text)[:12]
                prompts[k] = text
                keys[arm] = k
            labels.extend(
                dict(symbol=t, i=i, pos=pos, n=n, keys=keys)
                for pos, t in enumerate(group)
            )
    assert len(prompts) == 80 and len(labels) == 100
    return prompts, labels


def freeze():
    p, _ = build(read("releases.json"))
    save("prompts.json", p)
    save(
        "manifest.json",
        dict(
            draws=2,
            model=MODEL,
            cap=CAP,
            command=CMD,
            hashes={k: digest(v) for k, v in p.items()},
            files={
                f: digest((ROOT / f).read_text())
                for f in (
                    "trial.py",
                    "sources.py",
                    "../../research_app/news_v18.py",
                    "../../research_app/news_v14.py",
                    "../../research_app/news_v15.py",
                    "../../research_app/news_v16.py",
                    "../../research_app/news_v17.py",
                    "releases.json",
                    "PROTOCOL.md",
                )
            },
        ),
    )


def collect():
    import tiktoken

    enc = tiktoken.get_encoding("o200k_base")
    prompts = read("prompts.json")
    m = read("manifest.json")
    assert m["hashes"] == {k: digest(v) for k, v in prompts.items()}
    assert m["command"] == CMD and m["cap"] == CAP
    assert not (ROOT / "seal.json").exists()
    cache = ROOT / ".cache"
    cache.mkdir(exist_ok=True)

    def ask(key):
        k = key.split("-")[0]
        path = ".cache/" + key
        if (ROOT / (path + ".incomplete")).exists():
            raise RuntimeError("partial reply")
        if not (ROOT / path).exists():
            with tempfile.TemporaryDirectory() as wd:
                p = subprocess.run(
                    CMD,
                    cwd=wd,
                    input=prompts[k],
                    capture_output=True,
                    text=True,
                    timeout=1200,
                )
            events = [json.loads(x) for x in p.stdout.splitlines() if x.startswith("{")]
            items = [x["item"] for x in events if x["type"] == "item.completed"]
            msg = [x["text"] for x in items if x["type"] == "agent_message"]
            if p.returncode or not events or events[-1]["type"] != "turn.completed":
                if msg:
                    save(path + ".incomplete", events)
                raise RuntimeError(k + " incomplete " + p.stdout[-250:])
            valid = len(msg) == 1 and all(
                x["type"] in ("agent_message", "reasoning") for x in items
            )
            reply = "\n".join(msg)
            n = len(enc.encode_ordinary(reply))
            thread = next(
                x["thread_id"] for x in events if x["type"] == "thread.started"
            )
            save(
                path,
                dict(
                    thread_hash=digest(thread),
                    reply=reply,
                    usage=events[-1]["usage"],
                    tokens=n,
                    allowed=valid and n <= CAP,
                    sha=m["hashes"][k],
                ),
            )
            print(k, n, flush=True)
        row = read(path)
        assert row["sha"] == m["hashes"][k]
        return key, row

    keys = [f"{k}-{i}" for k in sorted(prompts) for i in (0, 1)]
    random.Random(1818).shuffle(keys)
    with ThreadPoolExecutor(5) as pool:
        replies = dict(pool.map(ask, keys))
    save("seal.json", replies)


if __name__ == "__main__":
    {"freeze": freeze, "collect": collect}[sys.argv[1]]()
