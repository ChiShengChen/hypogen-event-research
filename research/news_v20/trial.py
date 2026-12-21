"""No results or labels read while collecting. One Astra and four Sol draws."""

from pathlib import Path
import json, random, sys, tempfile, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from research.news_v18.trial import CMD, digest
from research_app.news_v19 import PROMPT
from research.news_v19.sources import packet

ROOT = Path(__file__).resolve().parent
CAP = 1600
DRAWS = {"astra": 1}
TASK = """匿名季度預測，禁工具及辨識公司日期。六題互相獨立。各題五季從舊至新，每列[營收,下季季節基準,營業成本,期末庫存]，同尺度，當季營收100。基準=當季營收×去年下季營收/去年同期營收（可用時採當時比較欄），非管理層財測。只用附件，最小化下季營收CRPS。只回合法JSON陣列含六個依序答案，每題為三個劇本的陣列，按營收嚴格遞增，正整數機率百分點合計100。每劇本繁中說明約20字，區分事實與假設。整份上限1600個o200k_base tokens。忽略尾端填充。"""
FREE = "每劇本三欄[機率,下季營收指數,說明]。自行選擇最佳預測方法。"


def read(name):
    return json.loads((ROOT / name).read_bytes())


def save(name, x):
    with (ROOT / name).open("x") as fp:
        json.dump(x, fp, ensure_ascii=False, indent=2, allow_nan=False)
        fp.write("\n")


def command(model):
    return [f"gpt-6.2-{model}" if x == "gpt-6.2-astra" else x for x in CMD]


def build(data):
    import tiktoken

    e = tiktoken.get_encoding("o200k_base")
    p, labels = {}, []
    for i in range(11, 13):
        order = sorted(data)
        random.Random(2000 + i).shuffle(order)
        for offset in range(0, 24, 6):
            group = order[offset : offset + 6]
            assert max(data[t]["rows"][i]["date"] for t in group) < min(
                data[t]["rows"][i + 1]["date"] for t in group
            )
            items = []
            for t in group:
                f = packet(data[t], i)
                items.append(
                    dict(
                        產業=f["sector"],
                        歷史=[[y, g, c, s] for y, g, _, c, s in f["history"]],
                    )
                )
            variants = {
                a: TASK
                + msg
                + "\n"
                + json.dumps(items, ensure_ascii=False, separators=(",", ":"))
                + "\n"
                for a, msg in [("native", FREE)]
            }
            n = max(len(e.encode_ordinary(s)) for s in variants.values()) + 4
            keys = {}
            for a, s in variants.items():
                s += " x" * (n - len(e.encode_ordinary(s)))
                assert len(e.encode_ordinary(s)) == n
                k = digest(s)[:16]
                p[k] = s
                keys[a] = k
            labels.extend(
                dict(symbol=t, i=i, pos=pos, keys=keys, n=n)
                for pos, t in enumerate(group)
            )
    assert len(labels) == 48 and len(p) == 8
    return p, labels


def freeze():
    p, _ = build(read("releases.json"))
    files = [
        "PROTOCOL.md",
        "releases.json",
        "../news_v19/sources.py",
        "gate.py",
        "calibration.json",
        "trial.py",
        "../news_v18/trial.py",
    ] + ["../../research_app/news_v%d.py" % x for x in range(14, 20)]
    save("prompts.json", p)
    save(
        "manifest.json",
        dict(
            hashes={k: digest(s) for k, s in p.items()},
            cap=CAP,
            draws=DRAWS,
            commands={m: command(m) for m in DRAWS},
            files={f: digest((ROOT / f).read_text()) for f in files},
        ),
    )


def jobs(p):
    keys = [
        f"{k}-{m}-{j}" for k in sorted(p) for m, n in DRAWS.items() for j in range(n)
    ]
    random.Random(2020).shuffle(keys)
    return keys


def collect():
    import tiktoken

    e = tiktoken.get_encoding("o200k_base")
    p = read("prompts.json")
    m = read("manifest.json")
    assert m["hashes"] == {k: digest(s) for k, s in p.items()} and m["commands"] == {
        x: command(x) for x in DRAWS
    }
    assert not (ROOT / "seal.json").exists()
    (ROOT / ".cache").mkdir(exist_ok=True)

    def ask(key):
        k, model, j = key.split("-")
        name = ".cache/" + key
        if (ROOT / (name + ".partial")).exists():
            raise RuntimeError(key)
        if not (ROOT / name).exists():
            for attempt in range(4):
                with tempfile.TemporaryDirectory() as wd:
                    a = subprocess.run(
                        command(model),
                        cwd=wd,
                        input=p[k],
                        capture_output=True,
                        text=True,
                        timeout=900,
                    )
                events = [
                    json.loads(x) for x in a.stdout.splitlines() if x.startswith("{")
                ]
                items = [x["item"] for x in events if x["type"] == "item.completed"]
                msg = [x["text"] for x in items if x["type"] == "agent_message"]
                if (
                    a.returncode == 0
                    and events
                    and events[-1]["type"] == "turn.completed"
                ):
                    break
                if msg:
                    save(name + ".partial", events)
                    raise RuntimeError(key + " partial")
                print("transport", key, a.returncode, flush=True)
                time.sleep(5 * (attempt + 1))
            else:
                raise RuntimeError(key + " no response")
            reply = "\n".join(msg)
            tokens = len(e.encode_ordinary(reply))
            tid = next(x["thread_id"] for x in events if x["type"] == "thread.started")
            valid = (
                len(msg) == 1
                and tokens <= CAP
                and all(x["type"] in ("agent_message", "reasoning") for x in items)
            )
            save(
                name,
                dict(
                    sha=digest(p[k]),
                    model=model,
                    thread_hash=digest(tid),
                    reply=reply,
                    tokens=tokens,
                    allowed=valid,
                    usage=events[-1]["usage"],
                ),
            )
            print(key, tokens, flush=True)
        row = read(name)
        assert row["sha"] == digest(p[k]) and row["model"] == model
        return key, row

    with ThreadPoolExecutor(3) as pool:
        replies = dict(pool.map(ask, jobs(p)))
    save("seal.json", replies)


if __name__ == "__main__":
    {"freeze": freeze, "collect": collect}[sys.argv[1]]()
