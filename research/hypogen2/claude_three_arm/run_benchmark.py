"""Three-arm comparison with Claude models. One generation per arm and event, no rerolls.

The Claude CLI was not signed in inside the container, so model calls are made
by separate agents: each reads one prompt file and writes one response file.
This script prepares those files, replays the saved responses through each
arm's own source tree, and decodes the blind votes. Stages, in order:

  freeze       check the old tree, build packets and prompts, record hashes
  ingest       replay responses through old / new production code; write records
  budget       freeze the eligibility ledger before any judging
  judge        write the six blind judge prompts (three pairs, two orders)
  summarize    decode votes into summary.json
  crossreplay  replay each Hypogen arm's saved response through the other tree

Work files for agents live in HYP_BENCH_WORK (outside the repository) under
opaque names. ``ingest`` and ``summarize`` copy the responses back here.
"""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OLD = Path(os.environ.get("HYP_BENCH_OLD_ROOT", "/home/claude/hypogen-old")).resolve()
WORK = Path(os.environ.get("HYP_BENCH_WORK", "/home/claude/bench/run")).resolve()
EXPECTED_OLD = "99dc4c66c5"  # main after PR #237, prefix of the full commit id
EVENTS, WORKER = HERE / "events.json", HERE / "worker.py"
ARMS = ("old", "new", "native")
PAIRS = (("new", "old"), ("new", "native"), ("old", "native"))
SEED = 530445
CAP = 3200  # characters of raw response, enforced for every arm by validate.py
# Model identity and stated knowledge cutoff are what a probe agent on the same alias
# reported from its own system prompt before the run; the tool does not report them.
GENERATOR = ("agent tool alias 'sonnet', one fresh agent per call; "
             "self-reported model id claude-sonnet-5-6, stated knowledge cutoff October 2026")
JUDGE_MODEL = ("agent tool alias 'opus', one fresh agent per prompt; "
               "self-reported model id claude-opus-5-6, stated knowledge cutoff October 2026")
JUDGE = ("你是獨立盲評員，不猜系統身分。僅依提供的事件資料逐題評估 A、B 假說卡：證據是否確實、機制與競爭解釋是否區別、"
         "公開查核是否可行、問題能否改變營運判斷。不能用事後知識。兩者差不多或都差請 tie。只輸出 JSON 陣列，"
         '每列 {"id":"...","winner":"A"或"B"或"tie","reason":"具體一句話"}。\n')


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write(p, v):
    Path(p).write_text(json.dumps(v, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def tree(root):
    return {str(p.relative_to(root)): sha(p) for p in sorted((root / "research_app").rglob("*.py"))}


def snap():
    return {"events": sha(EVENTS), "protocol": sha(HERE / "PROTOCOL.md"), "worker": sha(WORKER),
            "runner": sha(Path(__file__)), "validate": sha(HERE / "validate.py"),
            "packets": sha(HERE / "frozen_packets.json"), "collection": sha(HERE / "collection.json"),
            "prompts": {p.name: sha(p) for p in sorted((HERE / "prompts").glob("*.txt"))},
            "old_source": tree(OLD), "new_source": tree(ROOT)}


def assert_freeze():
    if read(HERE / "freeze.json")["hashes"] != snap():
        raise RuntimeError("Frozen data or code changed; comparison invalid")


def call_worker(event, arm, mode, raw=None):
    event = {**event, "_bench_collected_at": read(HERE / "collection.json")["collected_at"]}
    root = OLD if arm == "old" else ROOT
    task = {"event": event, "arm": arm, "mode": mode, "raw": raw}
    p = subprocess.run([sys.executable, str(WORKER)], cwd="/tmp", input=json.dumps(task, ensure_ascii=False),
                       text=True, capture_output=True, env=dict(os.environ, PYTHONPATH=str(root)), timeout=300)
    try:
        r = json.loads(p.stdout)
    except json.JSONDecodeError:
        r = {"fatal": "worker did not return JSON", "stderr_tail": p.stderr[-700:]}
    if p.returncode or "fatal" in r:
        raise RuntimeError(r.get("fatal", "worker failed") + " " + r.get("stderr_tail", ""))
    return r


def freeze():
    if (HERE / "freeze.json").exists():
        raise RuntimeError("Refusing to replace freeze")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=OLD, text=True).strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--", "research_app"], cwd=OLD, text=True)
    if not head.startswith(EXPECTED_OLD) or dirty:
        raise RuntimeError("Old baseline is not the exact clean main after #237")
    cases = read(EVENTS)
    if len(cases) != 12 or len({e["id"] for e in cases}) != 12:
        raise ValueError("Expected 12 unique cases")
    for e in cases:
        if not all(e.get(k) for k in ("id", "target", "industry", "as_of", "source_title", "source_quote", "url")):
            raise ValueError("Missing source metadata")
        if e.get("source_access") != "opened" or not str(e.get("quote_kind", "")).startswith("verbatim_fragment"):
            raise ValueError("Source is not a checked direct quote")
    write(HERE / "collection.json", {"collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                     "publication_time_precision": "date only; conservative end of date in UTC"})
    packets, prompts = {}, {}
    (HERE / "prompts").mkdir(exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    for e in cases:
        old = call_worker(e, "old", "packet")["packet"]
        new = call_worker(e, "new", "packet")["packet"]
        if old != new:
            raise RuntimeError("STOP: old and new model-visible packets differ for " + e["id"])
        packets[e["id"]] = old
        for arm in ARMS:
            built = call_worker(e, arm, "prompt")
            if built["prompt"].rsplit("\n\n", 1)[1] != json.dumps(old, ensure_ascii=False, separators=(",", ":")):
                raise RuntimeError("STOP: prompt does not carry the frozen packet for " + e["id"])
            token = "g" + "".join(rng.choice("0123456789abcdef") for _ in range(10))
            schema = json.dumps(built["schema"], ensure_ascii=False, indent=1)
            text = (built["prompt"] + "\n\nResponse JSON schema (your answer must be one JSON object that validates "
                    "against it):\n" + schema + "\n")
            (HERE / "prompts" / f"{e['id']}_{arm}.txt").write_text(text, encoding="utf-8")
            prompts[f"{e['id']}_{arm}"] = token
    schemas = {arm: call_worker(cases[0], arm, "prompt")["schema"] for arm in ARMS}
    if schemas["old"] != schemas["new"]:
        raise RuntimeError("STOP: response schema differs between old and new")
    write(HERE / "frozen_packets.json", packets)
    write(HERE / "generation_map.json", prompts)
    write(HERE / "freeze.json", {"old_commit": head, "hashes": snap(), "n": len(cases), "seed": SEED,
                                 "generator": GENERATOR, "judge": JUDGE_MODEL,
                                 "cap_characters": CAP, "pairings": PAIRS,
                                 "sectors": sorted({e["industry"] for e in cases}),
                                 "python": sys.version})
    # Agent-visible copies carry opaque names so that a file name says nothing about the arm.
    for key, token in prompts.items():
        shutil.copyfile(HERE / "prompts" / f"{key}.txt", WORK / f"{token}.txt")
    (WORK / "schema.json").write_text(json.dumps(schemas["new"], ensure_ascii=False), encoding="utf-8")
    shutil.copyfile(HERE / "validate.py", WORK / "validate.py")
    print("frozen:", len(cases), "cases;", len(prompts), "prompts; old and new packets identical")


def ingest():
    assert_freeze()
    tokens = read(HERE / "generation_map.json")
    (HERE / "responses").mkdir(exist_ok=True)
    for e in read(EVENTS):
        for arm in ARMS:
            key = f"{e['id']}_{arm}"
            out = HERE / f"{key}.json"
            if out.exists():
                raise RuntimeError("Refusing overwrite " + str(out))
            source = WORK / f"{tokens[key]}.response.json"
            record = {"id": e["id"], "arm": arm, "prompt_sha256": sha(HERE / "prompts" / f"{key}.txt")}
            if not source.exists():
                record["error"] = "no response file"
            else:
                text = source.read_text(encoding="utf-8")
                shutil.copyfile(source, HERE / "responses" / f"{key}.json")
                record.update(response_sha256=sha(source), response_characters=len(text.strip()))
                try:
                    record.update(call_worker(e, arm, "replay", json.loads(text)))
                except Exception as exc:
                    record["error"] = "unusable response: " + str(exc)[:300]
                record["model_messages"] = [text]
            frozen = read(HERE / "frozen_packets.json")[e["id"]]
            if record.get("packet") is not None and record["packet"] != frozen:
                record["protocol_violation"] = "replayed packet differs from freeze"
            write(out, record)
            print(key, "usable" if "card" in record else "failure: " + record.get("error", ""), flush=True)
    assert_freeze()


def status(r):
    issues = []
    size = r.get("response_characters")
    if type(size) is not int:
        issues.append("missing_response")
    elif size > CAP:
        issues.append("output_over_cap")
    if "card" not in r:
        issues.append("no_usable_card")
    if r.get("protocol_violation"):
        issues.append("information_protocol_violation")
    return {"eligible": not issues, "issues": issues, "characters": size}


def budget():
    assert_freeze()
    out = HERE / "budget_ledger.json"
    if out.exists():
        raise RuntimeError("Refusing replace ledger")
    rows = []
    for e in read(EVENTS):
        d = {"id": e["id"], "arms": {}}
        for arm in ARMS:
            p = HERE / f"{e['id']}_{arm}.json"
            d["arms"][arm] = {"record_sha256": sha(p), **status(read(p))}
        rows.append(d)
    write(out, {"cap_characters": CAP, "kind": "hard cap checked by validate.py before the agent finished; "
                "re-checked here", "rows": rows})
    print("ledger frozen; no successful answer redrawn")


def judge():
    assert_freeze()
    ledger = read(HERE / "budget_ledger.json")
    for row in ledger["rows"]:
        for arm in ARMS:
            if sha(HERE / f"{row['id']}_{arm}.json") != row["arms"][arm]["record_sha256"]:
                raise RuntimeError("Generated output changed after ledger")
    cases, packets = read(EVENTS), read(HERE / "frozen_packets.json")
    rng, private, n = random.Random(SEED), {}, 0
    for left, right in PAIRS:
        key, data, missing = left + "_" + right, [], []
        for e in cases:
            a, b = read(HERE / f"{e['id']}_{left}.json"), read(HERE / f"{e['id']}_{right}.json")
            if "card" not in a or "card" not in b:
                missing.append({"id": e["id"], left: "card" in a, right: "card" in b})
                continue
            data.append({"id": e["id"], "packet": packets[e["id"]], "left": a["card"], "right": b["card"],
                         "left_first": rng.randrange(2)})
        private[key] = {"left": left, "right": right, "mapping_first": {x["id"]: x["left_first"] for x in data},
                        "missing": missing, "files": []}
        for rep in range(2):
            rows = []
            for x in data:
                a, b = (x["left"], x["right"]) if x["left_first"] ^ rep else (x["right"], x["left"])
                rows.append({"id": x["id"], "event_packet": x["packet"], "A": a, "B": b})
            if not rows:
                continue
            name = f"j{n}"
            n += 1
            prompt = JUDGE + json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
            (HERE / f"judge_prompt_{key}_{rep}.txt").write_text(prompt + "\n", encoding="utf-8")
            (WORK / f"{name}.txt").write_text(prompt + "\n", encoding="utf-8")
            (WORK / f"{name}.ids").write_text(",".join(r["id"] for r in rows), encoding="utf-8")
            private[key]["files"].append(name)
    write(HERE / "judge_freeze.json", {"pairs": private, "seed": SEED, "prompt_sha256": {
        p.name: sha(p) for p in sorted(HERE.glob("judge_prompt_*.txt"))}})
    print("judge prompts:", n)


def summarize():
    assert_freeze()
    private, summaries = read(HERE / "judge_freeze.json")["pairs"], {}
    for key, info in private.items():
        left, right, ids, votes = info["left"], info["right"], list(info["mapping_first"]), []
        if not ids:
            summaries[key] = {"paired": [], "missing": info["missing"]}
            continue
        for rep, name in enumerate(info["files"]):
            source = WORK / f"{name}.response.json"
            text = source.read_text(encoding="utf-8")
            (HERE / f"judge_{key}_{rep}.json").write_text(text, encoding="utf-8")
            data = json.loads(text)
            if len(data) != len(ids) or {x["id"] for x in data} != set(ids):
                raise ValueError("judge IDs mismatch")
            decoded = {}
            for x in data:
                side, first = x["winner"], bool(info["mapping_first"][x["id"]] ^ rep)
                if side not in ("A", "B", "tie"):
                    raise ValueError("judge vote invalid")
                winner = "tie" if side == "tie" else (left if ((side == "A") == first) else right)
                decoded[x["id"]] = {"winner": winner, "reason": x.get("reason", "")}
            votes.append(decoded)
        rows = []
        for i in ids:
            a, b = votes[0][i], votes[1][i]
            rows.append({"id": i, "vote0": a, "vote1": b,
                         "outcome": a["winner"] if a["winner"] == b["winner"] and a["winner"] != "tie" else "undecided"})
        summaries[key] = {"paired": rows, "missing": info["missing"]}
    write(HERE / "summary.json", summaries)
    for key, s in summaries.items():
        left, right = key.split("_")
        tally = {k: sum(r["outcome"] == k for r in s["paired"]) for k in (left, right, "undecided")}
        print(key, "pairs", len(s["paired"]), tally, "missing", len(s["missing"]))


def screening(record):
    compiled = record.get("compiled") or {}
    return {"card": "card" in record, "error": record.get("error"),
            "candidates": compiled.get("candidate_count"),
            "selected": [r["question"] for r in compiled.get("selected", [])],
            "rejected": compiled.get("rejected", []), "notices": compiled.get("gaps", [])}


def crossreplay():
    """Same saved response, the other tree's screening. No model call, nothing is judged."""
    assert_freeze()
    rows = []
    for e in read(EVENTS):
        for arm, other in (("old", "new"), ("new", "old")):
            row = {"id": e["id"], "response_from": arm, "own_tree": screening(read(HERE / f"{e['id']}_{arm}.json"))}
            source = HERE / "responses" / f"{e['id']}_{arm}.json"
            if source.exists():
                try:
                    row["other_tree"] = screening(call_worker(e, other, "replay", read(source)))
                except Exception as exc:
                    row["other_tree"] = {"card": False, "error": "unusable response: " + str(exc)[:300]}
            rows.append(row)
    write(HERE / "cross_replay.json", rows)
    for arm, other in (("old", "new"), ("new", "old")):
        mine = [r for r in rows if r["response_from"] == arm]
        print(f"responses from {arm}: card under own tree {sum(r['own_tree']['card'] for r in mine)}/{len(mine)},",
              f"under {other} tree {sum(r.get('other_tree', {}).get('card', False) for r in mine)}/{len(mine)}")


if __name__ == "__main__":
    {"freeze": freeze, "ingest": ingest, "budget": budget, "judge": judge, "summarize": summarize,
     "crossreplay": crossreplay}[sys.argv[1]]()
