"""Isolated calls and deterministic prompt reconstruction. Default mode is offline."""

from pathlib import Path
import sys, json, itertools, zipfile
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import interface as api

api.RECORDS = HERE / "records"
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
MODELS = ["gpt-6.1-terra", "gpt-6.2-sol"]
KEYS = list("pqrstuvw")
LETTERS = "ABCDEFGHIJKL"
SLOTS = ["C", "G1", "G2", "T1", "T2"]
SCHEMA = api.obj({name: api.obj({k: api.TERM for k in "abc"}) for name in KEYS})
rng = np.random.default_rng(26121502)
ORDER = [rng.permutation(SLOTS).tolist() for _ in range(12)]
DESC = """Solve eight unrelated problems p through w. Each hidden equation y is the sum of three DISTINCT signed terms plus independent noise (-1,0,+1 with probabilities .125,.75,.125). The 12 raw input signs in each row give X_A through X_L, + means 1 and - means -1. A space then an integer gives y.
For a LINEAR problem, term Z_A is X_A, and likewise for every letter. For a PRODUCT problem, Z_A is X_A times X_B, Z_B is X_B times X_C, through Z_K = X_K times X_L and Z_L = X_L times X_A. The signs shown are always raw X. Return the labels of the Z terms, not the raw factors.
Infer one equation h per problem. Prefer low RSS = sum((y - Zh)^2). For each problem return three signed letters in alphabetical order, e.g. +A,-C,+F. Never repeat a letter within one answer. Use no tools. Answer only with the requested object."""
REV = """Recheck the given draft h for each problem and return your best equation. Correct it if helpful. Any vector supplied is in A through L order for that problem's Z terms."""


@lru_cache(None)
def cases():
    rng = np.random.default_rng(26121501)
    rows = []
    for p in range(12):
        tasks = []
        for kind in rng.permutation(["linear"] * 4 + ["product"] * 4).tolist():
            X = rng.choice([-1, 1], (12, 12))
            Z = X if kind == "linear" else X * np.roll(X, -1, axis=1)
            truth = np.zeros(12, dtype=int)
            truth[rng.choice(12, 3, replace=False)] = rng.choice([-1, 1], 3)
            y = Z @ truth + rng.choice([-1, 0, 1], 12, p=[0.125, 0.75, 0.125])
            tasks.append((kind, X, Z, y, truth))
        rows.append(tasks)
    return rows


def decode(obj):
    h = np.zeros(12, dtype=int)
    for key in "abc":
        sign, letter = obj[key]
        h[LETTERS.index(letter)] = 1 if sign == "+" else -1
    if np.count_nonzero(h) != 3:
        h[:] = 0
    return h


def format_task(key, kind, X, Z, y, draft, channel):
    parts = [key + " " + kind.upper()]
    parts.extend(
        "".join("+" if a == 1 else "-" for a in row) + " " + str(v)
        for row, v in zip(X, y)
    )
    if channel != "D":
        h = decode(draft)
        residual = y - Z @ h
        text = (
            ",".join(draft[k] for k in "abc")
            if h.any()
            else "empty, all coefficients zero"
        )
        parts.append("draft " + text + " RSS=" + str(residual @ residual))
        if channel == "G":
            parts.append("Z^T(y-Zh) = " + str((Z.T @ residual).tolist()))
        elif channel == "T":
            parts.append("Z^T y = " + str((Z.T @ y).tolist()))
    return parts


def prompt(p, slot, draft=None):
    assert slot in ["D"] + SLOTS and (slot == "D") == (draft is None)
    parts = [DESC] + ([REV] if draft is not None else [])
    for key, (kind, X, Z, y, _) in zip(KEYS, cases()[p]):
        parts += format_task(
            key, kind, X, Z, y, None if draft is None else draft[key], slot[0]
        )
    return "\n".join(parts)


def path_tag(p, slot, k):
    return f"p{p:02}-{slot}-{k}"


def validate(record, p, slot, first):
    assert record["model"] == MODELS[p % 2] and record["effort"] == "low"
    assert record["schema"] == SCHEMA and record["prompt"] == prompt(p, slot, first)
    if record["status"] != "ok":
        return False
    assert record.get("tool_events") == 0
    assert set(record["answer"]) == set(KEYS)
    assert all(
        set(r) == set("abc") and all(v in api.CODES for v in r.values())
        for r in record["answer"].values()
    )
    return True


def launch(p, slot, first=None, k=0):
    tag = path_tag(p, slot, k)
    rec = api.request(tag, MODELS[p % 2], "low", prompt(p, slot, first), schema=SCHEMA)
    return rec if validate(rec, p, slot, first) else None


def packet(p):
    draft = launch(p, "D")
    if draft:
        for s in ORDER[p]:
            launch(p, s, draft["answer"])


def live():
    # Unique primary slots total 72. Retry serially only once all primaries finish.
    if (OUT / "receipts.zip").exists():
        raise RuntimeError("Use a fresh output directory.")
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(packet, range(12)))

    def count():
        return len(list(api.RECORDS.glob("*.json")))

    for p in range(12):
        d = launch(p, "D")
        if not d and count() + 6 <= api.CAP:
            d = launch(p, "D", k=1)
        if not d:
            continue
        for s in ORDER[p]:
            if count() >= api.CAP:
                break
            rec = launch(p, s, d["answer"])
            if not rec and count() < api.CAP:
                launch(p, s, d["answer"], 1)
    print("TOTAL", count())


def records():
    if (OUT / "receipts.zip").exists():
        with zipfile.ZipFile(OUT / "receipts.zip") as z:
            return {Path(n).stem: json.loads(z.read(n)) for n in z.namelist()}
    return {p.stem: json.loads(p.read_text()) for p in api.RECORDS.glob("*.json")}


def replay(require_complete=True):
    book = records()
    assert len(book) <= api.CAP
    packets = {}
    seen = set()
    for p in range(12):
        answers = {}
        for slot in ["D"] + ORDER[p]:
            if slot != "D" and "D" not in answers:
                break
            first = None if slot == "D" else answers["D"]["answer"]
            for k in [0, 1]:
                tag = path_tag(p, slot, k)
                if tag not in book:
                    break
                seen.add(tag)
                rec = book[tag]
                if validate(rec, p, slot, first):
                    answers[slot] = rec
                    break
        if len(answers) == 6:
            packets[p] = answers
    assert set(book) == seen
    if require_complete:
        assert len(packets) == 12, sorted(packets)
    return packets


def archive():
    entries = records()
    fields = {
        "model",
        "effort",
        "prompt",
        "schema",
        "utc",
        "cli",
        "status",
        "tool_events",
        "answer",
        "usage",
        "elapsed",
    }
    for rec in entries.values():
        assert (
            set(rec) <= fields
            and rec.get("tool_events", 0) == 0
            and rec["status"] != "started"
        )
        assert all(isinstance(n, (float, int)) for n in rec.get("usage", {}).values())
    replay(False)
    with zipfile.ZipFile(OUT / "receipts.zip", "x") as z:
        for tag, rec in sorted(entries.items()):
            z.writestr(
                zipfile.ZipInfo(tag + ".json"),
                json.dumps(rec, separators=(",", ":")) + "\n",
                compress_type=zipfile.ZIP_DEFLATED,
            )


if __name__ == "__main__":
    if sys.argv[1:] == ["--live"]:
        live()
    if sys.argv[1:] == ["--archive"]:
        archive()
    packs = replay()
    print(len(packs), "complete packets", len(records()), "model receipts")
