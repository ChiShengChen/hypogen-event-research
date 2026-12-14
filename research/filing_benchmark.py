"""Experimental inputs and opt-in offline model calls for the filing pilot."""

from pathlib import Path
import argparse
import csv
import hashlib
import json
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

ROOT = Path("docs/experiments/llm-driver-audit")
SRC = Path("benchmarks/corteva_segment_qa.csv")
KEYS = "PVFM"
SEED = 20261219
MODEL = "gpt-6.2-astra"
YEARS = range(2020, 2026)
CORE = ("read", "infer")
REPS = ("same1", "same2", "same3", "changed")


def dump(z):
    return json.dumps(z, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(z):
    return hashlib.sha256(dump(z).encode()).hexdigest()


def frozen(p, content):
    if p.exists():
        if p.read_text() != content:
            raise ValueError(f"file changed {p}")
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("x") as f:
        f.write(content)


def sources():
    with SRC.open() as f:
        data = list(csv.DictReader(f))
    assert len(data) == len({v["id"] for v in data}) == 48
    for z in data:
        for k in ["year", "change_m", "total", *KEYS]:
            z[k] = int(z[k])
        assert sum(z[k] for k in KEYS) == z["total"]
    return data


def design():
    rng = random.Random(SEED)
    raw = sources()
    out = {}
    for year in YEARS:
        data = [r for r in raw if r["year"] == year]
        assert len(data) == 8
        rng.shuffle(data)
        out[str(year)] = [
            dict(key=f"Q{i+1}", id=z["id"], visible=KEYS[i % 4])
            for i, z in enumerate(data)
        ]
    return out


def true_bits(row, visible):
    return "".join(
        str(int(abs(row[k]) > abs(row[visible]))) for k in KEYS if k != visible
    )


def obj(**props):
    return {
        "type": "object",
        "properties": props,
        "required": list(props),
        "additionalProperties": False,
    }


def bits(n):
    return {"type": "string", "enum": [format(x, f"0{n}b") for x in range(2**n)]}


def fmt(n):
    return "—" if not n else f"({-n})" if n < 0 else str(n)


def intervals(b, flags):
    return [
        [[-100, -b - 1], [b + 1, 100]] if bit == "1" else [[-b, b]] for bit in flags
    ]


def task(group, year, changed):
    src = sources()
    records = {z["id"]: z for z in src}
    trial = design()[str(year)]
    base = (
        "Closed numerical benchmark. No tools, browsing or external knowledge. "
        "Answer the eight independent rows. P=price and product mix, V=volume, "
        "F=currency, M=portfolio and other. Contributions are signed integer percentage points. "
    )
    if group == "read":
        columns = (
            "segment | region | sales delta USD million | sales delta % | P | V | F | M"
        )
        table = [columns] + [
            " | ".join(
                [z["segment"], z["region"]]
                + [fmt(z[k]) for k in ["change_m", "total", *KEYS]]
            )
            for z in src
            if z["year"] == year
        ]
        base += "Parentheses denote negative values. An em dash is zero. Ignore both sales delta columns. "
        if changed:
            rule = "Extract the four signed contribution entries P,V,F,M for each requested row as integers. Do not rank."
            out = obj(**{k: {"type": "integer"} for k in KEYS})
        else:
            rule = (
                "Return exactly three bits per request, in the order of the query's compare field. "
                "A bit is 1 iff the ABSOLUTE contribution of the named component is STRICTLY GREATER "
                "than the absolute contribution of the reference. Ties are 0. Return a three-character string."
            )
            out = bits(3)
        items = {}
        for z in trial:
            v = records[z["id"]]
            row = dict(segment=v["segment"], region=v["region"])
            if not changed:
                row.update(
                    reference=z["visible"], compare=KEYS.replace(z["visible"], "")
                )
            items[z["key"]] = row
        prompt = base + rule + "\n" + "\n".join(table) + "\nRequests:\n" + dump(items)
    elif group == "infer":
        rule = (
            "Each hidden contribution is an integer from -100 to 100 inclusive. "
            "The total of all FOUR signed contributions must fall in the given inclusive total interval. "
            "For each hidden factor, greater=1 means its absolute value strictly exceeds the visible magnitude, and 0 means it does not. "
            "Report possible: a four-bit string in PVFM order. A 1 means that factor can have the greatest ABSOLUTE contribution, including ties, "
            "in at least one allocation consistent with all conditions. Different factors may use different allocations. "
            "Also report top, your single best prediction of the actual largest absolute contribution. Any tied leader counts. "
        )
        if changed:
            rule += (
                "Check feasibility separately for each candidate under the total, its rivals and all bounds. "
                "Do not require a unique winner. Intervals listed for each hidden factor are a union of inclusive signed ranges, equivalent to greater."
            )
        out = obj(possible=bits(4), top={"type": "string", "enum": list(KEYS)})
        items = {}
        for z in trial:
            v = records[z["id"]]
            k = z["visible"]
            flags = true_bits(v, k)
            hidden = KEYS.replace(k, "")
            row = dict(
                visible={k: v[k]},
                total=[v["total"] - 1, v["total"] + 1],
                greater=dict(zip(hidden, map(int, flags))),
            )
            if changed:
                row.update(intervals=dict(zip(hidden, intervals(abs(v[k]), flags))))
            items[z["key"]] = row
        prompt = base + rule + "\n" + dump(items)
    else:
        raise ValueError(group)
    return {"prompt": prompt, "schema": obj(**{t["key"]: out for t in trial})}


def packets():
    return {
        f"{g}-{yr}-{kind}": task(g, yr, kind == "changed")
        for g in CORE
        for yr in YEARS
        for kind in ("same", "changed")
    }


def inputs():
    p = packets()
    frozen(ROOT / "inputs.json", dump(p) + "\n")
    frozen(ROOT / "design.json", dump(design()) + "\n")
    frozen(
        ROOT / "seal.json",
        dump(
            {
                "model": MODEL,
                "inputs": digest(p),
                "design": digest(design()),
                "data": hashlib.sha256(SRC.read_bytes()).hexdigest(),
            }
        )
        + "\n",
    )
    return p


def run(cache, workers, pack, groups=CORE):
    from research.economic_eval import codex

    cache.mkdir(parents=True, exist_ok=True)

    def one(k):
        key, rep = k.rsplit("-", 1)
        req = pack[key + "-" + ("same" if rep.startswith("same") else rep)]
        file = cache / (k + ".json")
        if not file.exists():
            at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            ans, receipt = codex(MODEL, req["prompt"], req["schema"], timeout=240)
            frozen(
                file,
                dump(
                    {
                        "key": k,
                        "at": at,
                        "model": MODEL,
                        "packet": digest(req),
                        "result": ans,
                        "receipt": receipt,
                    }
                )
                + "\n",
            )
        v = json.loads(file.read_text())
        if v["key"] != k or v["model"] != MODEL or v["packet"] != digest(req):
            raise ValueError(k)
        return v

    keys = [f"{g}-{y}-{rep}" for g in groups for y in YEARS for rep in REPS]
    random.Random(SEED).shuffle(keys)
    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(one, k): k for k in keys}
        for job in as_completed(futures):
            try:
                results.append(job.result())
                print(f"{len(results)}/{len(keys)} {futures[job]}", flush=True)
            except Exception as exc:
                print(
                    "failed",
                    futures[job],
                    type(exc).__name__,
                    str(exc)[-260:],
                    flush=True,
                )
    if len(results) != len(keys):
        raise RuntimeError("incomplete calls")
    return "".join(dump(z) + "\n" for z in sorted(results, key=lambda z: z["key"]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--live-cache",
        type=Path,
        help="Opt into new model inference using an isolated response cache",
    )
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args()
    req = inputs()
    if args.live_cache:
        frozen(ROOT / "responses.jsonl", run(args.live_cache, args.workers, req))
