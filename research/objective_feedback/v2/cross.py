"""Exploratory crossover of initial drafts only. Default replay is offline."""

import json, sys, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from trial import OUT, api, prompt, SCHEMA, MODELS, KEYS, cases, records, replay, decode
from metrics import save


def schedule():
    rng = np.random.default_rng(26121571)
    a, b = [rng.choice(np.arange(i, 12, 2), 4, replace=False).tolist() for i in (0, 1)]
    return [p for pair in zip(a, b) for p in pair]


ARCHIVE = OUT / "cross.zip"


def run():
    if ARCHIVE.exists() or len(records()) + len(schedule()) > api.CAP:
        raise RuntimeError("Crossover already logged or budget exhausted.")
    replay()

    def ask(p):
        return api.request(
            "cross%02d" % p, MODELS[1 - p % 2], "low", prompt(p, "D"), schema=SCHEMA
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(ask, schedule()))
    for r in responses:
        assert set(r) <= set(
            "model effort prompt schema utc cli status tool_events answer usage elapsed".split()
        )
        assert all(isinstance(v, (float, int)) for v in r.get("usage", {}).values())
        assert r.get("tool_events", 0) == 0
    with zipfile.ZipFile(ARCHIVE, "x") as z:
        for p, r in zip(schedule(), responses):
            z.writestr(
                zipfile.ZipInfo(f"cross{p:02}.json"),
                json.dumps(r, separators=(",", ":")) + "\n",
                compress_type=zipfile.ZIP_DEFLATED,
            )


def score():
    base = replay()
    rows = []
    with zipfile.ZipFile(ARCHIVE) as z:
        assert len(records()) + len(z.namelist()) == 80
        for p in schedule():
            ref = base[p]["D"]
            new = json.loads(z.read(f"cross{p:02}.json"))
            assert ref["prompt"] == new["prompt"] and ref["schema"] == new["schema"]
            assert new["model"] == MODELS[1 - p % 2] and new["effort"] == "low"
            assert new.get("tool_events", 0) == 0
            for r in (ref, new):
                row = dict(
                    packet=p,
                    model=r["model"],
                    round="original" if r is ref else "cross",
                    status=r["status"],
                    correct="",
                    linear="",
                    product="",
                    input_tokens="",
                    cached="",
                    output_tokens="",
                    seconds=r["elapsed"],
                )
                if r["status"] == "ok":
                    hits = dict(linear=0, product=0)
                    for k, (kind, _, _, _, h) in zip(KEYS, cases()[p]):
                        a = r["answer"][k]
                        assert set(a) == set("abc") and all(
                            v in api.CODES for v in a.values()
                        )
                        hits[kind] += int(np.array_equal(decode(a), h))
                    u = r["usage"]
                    row.update(
                        **hits,
                        correct=sum(hits.values()),
                        input_tokens=u["input_tokens"],
                        cached=u.get("cached_input_tokens", 0),
                        output_tokens=u["output_tokens"],
                    )
                rows.append(row)
    save("cross", rows)
    print(
        "Crossed calls:",
        len(rows) // 2,
        "failures:",
        sum(r["status"] != "ok" for r in rows),
    )


if __name__ == "__main__":
    if sys.argv[1:] == ["--live"]:
        run()
    score()
