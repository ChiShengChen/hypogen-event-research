"""Use the repository CLI backend with prompt/schema keyed replay and usage receipts."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from threading import Lock
from unittest.mock import patch
import argparse
import json
from random import Random

from research.economic_eval import codex
from research_app import token_efficiency as te
from research_app.research import build_report
from research_app.competing import STANCE_LABELS
from .records import exists, read
from .design import ARMS, MODEL, DIRECT, Direct, client, packet, random_select, events, digest, save, HERE

LOCKS = [Lock() for i in range(127)]


def call(schema, prompt, spec, live):
    key = digest([MODEL, prompt, spec])
    path = HERE / "calls" / (key + ".json")
    with LOCKS[int(key, 16) % len(LOCKS)]:
        if not exists(path):
            if not live:
                raise FileNotFoundError(key)
            result, receipt = codex(MODEL, prompt, spec, timeout=360)
            schema.model_validate(result)
            save(path, dict(model=MODEL, stage=schema.__name__, request=key,
                            answer=result, usage=receipt["usage"]))
        record = read(path)
    assert record["request"] == key and record["model"] == MODEL
    return schema.model_validate(record["answer"]), record


def one(case, event, arm, live):
    engine = client(arm)
    history = []

    def generate(schema, instruction, data):
        prompt = engine._prompt(instruction, data)
        spec = json.loads(te.serialize(schema.model_json_schema(), engine.identity, schema=True))
        answer, record = call(schema, prompt, spec, live)
        history.append(record)
        return answer

    engine._generate = generate
    if arm == "native":
        direct = generate(Direct, DIRECT, packet(event))
        cards = {s: getattr(direct, s).case for s in STANCE_LABELS}
        cards = {s: card.model_dump(mode="json") for s, card in cards.items() if card}
        audit = dict(errors=[], accepted=list(cards))
    else:
        # Random is run separately since the selector is patched within this process.
        scope = patch("research_app.stance_evidence.select", random_select(case, event)) if arm == "random" else nullcontext()
        with scope:
            report = build_report(event, engine)
        audit = report["competition"]
        if audit["errors"] or len(history) != audit["calls"] + 1:
            raise RuntimeError(f"incomplete calls {case} {arm} {audit['errors']}")
        cards = {g["stance"]: g["cases"][0] for g in report["stance_cases"] if g["cases"]}
    usage = {k: sum(r["usage"][k] for r in history) for k in ("input_tokens", "output_tokens","cached_input_tokens")}
    row = dict(case=case, arm=arm, input_hash=digest(packet(event)), trace=[r["request"] for r in history],
               usage=usage, cards=cards, audit=audit)
    save(HERE / "outputs" / f"{case}-{arm}.json", row)
    print(case, arm, len(cards), usage, flush=True)
    return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--arms", nargs="+", choices=ARMS, default=ARMS)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--shard", type=int, choices=(0, 1))
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    jobs = [(k, e, a) for k, e in events() for a in args.arms]
    Random(1215).shuffle(jobs)
    jobs = jobs[:args.limit]
    if args.shard is not None:
        jobs = jobs[args.shard::2]
    def execute(job):
        try:
            return one(*job, args.live)
        except Exception as exc:
            print("FAILED", job[0], job[2], type(exc).__name__, str(exc)[-400:], flush=True)
            return None
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        done = list(pool.map(execute, [j for j in jobs if j[2] != "random"]))
    for job in jobs:
        if job[2] == "random":
            done.append(execute(job))
    if None in done:
        raise SystemExit(1)
