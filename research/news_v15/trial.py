"""Freeze before collection. No label file is opened in collect()."""
import hashlib
import json
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from research_app.news_v15 import route

ROOT = Path(__file__).resolve().parent
MODEL = "gpt-6.2-astra"
CAP = 480
CMD = ["codex", "exec", "-m", MODEL, "--ephemeral", "--skip-git-repo-check",
       "--sandbox", "read-only", "-c", "project_doc_max_bytes=0",
       "-c", "features.shell_tool=false", "-c", 'web_search="disabled"',
       "-c", 'model_reasoning_effort="low"', "--json", "-"]
TASK = """匿名季報。禁止工具、猜公司和年份。僅用附件預測下一季營收，最小化CRPS。歷史由舊到新，每列[實際營收,當時公布的下季營收指引下限,上限]，最新營收=100，全段同尺度。營運欄位如有提供也用同尺度，每項依序為前季與本季，文字是當期管理層說法摘要。只回一行JSON二維陣列，三列各三欄[正整數機率百分點,下季營收指數,"繁中解釋"]。機率合計100，營收嚴格遞增。各列約55字，說明不同營運假說、數字依據和可推翻它的觀察。區分推測與事實，總計480個o200k_base tokens以內，忽略末尾填充。"""
DIRECT = "獨立選擇你的最佳預測方法。"
MECHANISM = "從產品、客群、庫存或合約認列找三條不同因果路徑。各列點名一個附件內的具體營運變數，寫出怎樣改變營收及可觀察的數值反證。避免只改快慢或泛稱出貨。已反映在指引的變化不可重計。若無營運欄位，據歷史推論並註明未知。"
TERMS = {
 "運動服飾":"庫存 毛利 美國 美洲 國際 新品 加拿大 假期 商品 品類 渠道",
 "記憶體":"庫存 毛利 HBM NAND DRAM SSD 資料中心 消費 記憶體",
 "電子代工":"庫存 合約資產 資本設備 雲端 資料中心 網路 數位商務 行動裝置",
 "創意軟體":"訂閱 RPO 履約 創意 文件 消費者 行銷 AI 年化 經常收入"
}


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


def facts(rows):
    r = rows[-1]
    return dict(歷史=packet(rows),產業=r["sector"],
                營運={name:[round(100*x["metrics"][i]/r["sales"],4) for x in rows[-2:]]
                      for i,name in enumerate(r["names"])},摘要=r["note"])


def build(data):
    import tiktoken
    enc = tiktoken.get_encoding("o200k_base")
    prompts, labels = {}, {}
    for cik, series in data.items():
        assert len(series)==10 and all(a["date"]<b["date"] for a,b in zip(series,series[1:]))
        for i in range(4,9):
            f = facts(series[:i+1])
            group = {}
            for arm in ("native","proposal","masked"):
                obj = f if arm!="masked" else {"歷史":f["歷史"]}
                text = TASK + (DIRECT if arm=="native" else MECHANISM) + chr(10)
                text += json.dumps(obj,ensure_ascii=False,separators=(",",":")) + chr(10)
                group[arm] = text
            target = max(len(enc.encode_ordinary(t)) for t in group.values())+4
            keys = {}
            for arm,t in group.items():
                t += " x"*(target-len(enc.encode_ordinary(t)))
                assert len(enc.encode_ordinary(t))==target
                k = digest(t)[:12]
                keys[arm] = k
                prompts[k] = t
            labels[keys["native"]] = dict(cik=cik, date=series[i]["date"], keys=keys,
                 n=target, y=100*series[i+1]["sales"]/series[i]["sales"])
    assert len(prompts)==60 and len(labels)==20
    return prompts, labels


def freeze():
    p, _ = build(read("releases.json"))
    save("prompts.json", p)
    save("manifest.json", dict(model=MODEL, cap=CAP, command=CMD,
         hashes={k:digest(v) for k,v in p.items()},
         files={f:digest((ROOT/f).read_text()) for f in
                ("trial.py","../../research_app/news_v14.py","../../research_app/news_v15.py","releases.json","PROTOCOL.md")}))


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
        if (ROOT/(path+".incomplete")).exists():
            raise RuntimeError("partial reply")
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
    random.Random(1515).shuffle(keys)
    with ThreadPoolExecutor(4) as pool:
        replies = dict(pool.map(ask, keys))
    save("seal.json", replies)


if __name__ == "__main__":
    {"freeze":freeze, "collect":collect}[sys.argv[1]]()
