"""Freeze before collection. No label file is opened in collect()."""
import hashlib
import json
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from research_app.news_v14 import hybrid

ROOT = Path(__file__).resolve().parent
MODEL = "gpt-6.2-astra"
CAP = 480
CMD = ["codex", "exec", "-m", MODEL, "--ephemeral", "--skip-git-repo-check",
       "--sandbox", "read-only", "-c", "project_doc_max_bytes=0",
       "-c", "features.shell_tool=false", "-c", 'web_search="disabled"',
       "-c", 'model_reasoning_effort="low"', "--json", "-"]
TASK = """匿名企業最新季報。只依下列五季資料，不猜公司、日期，不用工具。每列為[實際營收,當季公布的下季營收指引下限,上限]，由舊到新，本季營收=100，全部同尺度。請獨立預測下一季營收分布，目標最小化CRPS。只回一行JSON二維陣列，恰好三列，每列恰好三欄：[正整數機率百分點,下一季營收指數,"繁中解釋"]。機率合計100，營收嚴格遞增。各列用約40字說明不同的營運假說、數字依據與能推翻它的觀察，區分推測和事實。整份回答最多480個o200k_base tokens。資料如下
"""


def read(name):
    return json.loads((ROOT / name).read_bytes())


def save(name, obj):
    with (ROOT / name).open("x") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def packet(rows):
    return [[round(r[k] * 100 / rows[-1]["sales"], 5) for k in ("sales", "lo", "hi")]
            for r in rows[-5:]]


def build(data):
    prompts, labels = {}, {}
    for cik, series in data.items():
        assert len(series) == 10 and all(a["date"] < b["date"] for a,b in zip(series,series[1:]))
        for i in range(4, 9):
            history = packet(series[:i+1])
            text = TASK + json.dumps(history, separators=(",", ":"))
            key = digest(text)[:12]
            prompts[key] = text
            labels[key] = dict(cik=cik, date=series[i]["date"],
                               y=100 * series[i+1]["sales"] / series[i]["sales"])
    assert len(prompts) == len(labels) == 15
    return prompts, labels


def freeze():
    p, _ = build(read("releases.json"))
    save("prompts.json", p)
    save("manifest.json", dict(model=MODEL, cap=CAP, command=CMD,
         hashes={k:digest(v) for k,v in p.items()},
         files={f:digest((ROOT/f).read_text()) for f in
                ("trial.py","../../research_app/news_v14.py","releases.json","PROTOCOL.md")}))


def collect():
    import tiktoken
    enc = tiktoken.get_encoding("o200k_base")
    prompts = read("prompts.json")
    m = read("manifest.json")
    assert m["hashes"] == {k:digest(v) for k,v in prompts.items()}
    assert m["command"] == CMD and m["cap"] == CAP
    assert not (ROOT / "seal.json").exists()
    cache = ROOT / ".cache"
    cache.mkdir(exist_ok=True)

    def ask(k):
        path = ".cache/" + k
        if not (ROOT/path).exists():
            with tempfile.TemporaryDirectory() as wd:
                p = subprocess.run(CMD, cwd=wd, input=prompts[k], capture_output=True,
                                   text=True, timeout=1200)
            events = [json.loads(x) for x in p.stdout.splitlines() if x.startswith("{")]
            items = [x["item"] for x in events if x["type"]=="item.completed"]
            msg = [x["text"] for x in items if x["type"]=="agent_message"]
            if p.returncode or not events or events[-1]["type"]!="turn.completed":
                if msg:
                    save(path+".incomplete", events)
                raise RuntimeError(k+" incomplete "+p.stdout[-250:])
            valid = len(msg)==1 and all(x["type"] in ("agent_message","reasoning") for x in items)
            reply = "\n".join(msg)
            n = len(enc.encode_ordinary(reply))
            save(path, dict(reply=reply, usage=events[-1]["usage"], tokens=n,
                            allowed=valid and n<=CAP, sha=m["hashes"][k]))
            print(k, n, flush=True)
        row = read(path)
        assert row["sha"] == m["hashes"][k]
        return k, row

    keys = sorted(prompts)
    random.Random(1414).shuffle(keys)
    with ThreadPoolExecutor(4) as pool:
        replies = dict(pool.map(ask, keys))
    save("seal.json", replies)


if __name__ == "__main__":
    {"freeze":freeze, "collect":collect}[sys.argv[1]]()
