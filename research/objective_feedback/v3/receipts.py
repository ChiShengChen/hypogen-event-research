"""Replay the complete call inventory and reconstruct the prompts byte-for-byte."""

import json, zipfile
from pathlib import Path
from decode_text import unpack
from tasks import OUT, LOGS, MODELS, INP, GEN, SLOTS, cases, seed, prompt

ARCHIVE = OUT / "responses.zip"


def raw():
    if ARCHIVE.exists():
        with zipfile.ZipFile(ARCHIVE) as z:
            for key in z.namelist():
                yield from json.loads(z.read(key))
    else:
        for p in sorted(LOGS.glob("*.json")):
            yield from json.loads(p.read_text())


def replay(full=True):
    assert json.loads((OUT / "tasks.json").read_text()) == cases()
    rows = list(raw())
    data = {(r["model"], r["task"], r["slot"]): r for r in rows}
    assert len(rows) == len(data)
    if full:
        assert len(data) == len(MODELS) * len(cases()) * len(SLOTS)
    unique = {}
    for (k, i, s), r in data.items():
        assert k in MODELS and s in SLOTS and 0 <= i < len(cases())
        assert r["seed"] == seed(k, i, s)
        assert len(r["input"]) == INP and len(r["output"]) == len(r["pieces"]) == GEN
        assert 0 <= r["pad"] <= INP
        d = data[k, i, "D"]["answer"]
        a, b = prompt(cases()[i], s, d)
        assert a == r["left"] and b == r["right"]
        assert all(r[field] == v for field, v in unpack(r).items())
        group = "D" if s[0] in "DF" else s[0]
        assert unique.setdefault((k, i, group), r["input"]) == r["input"]
    return data


def archive():
    data = replay()
    with zipfile.ZipFile(ARCHIVE, "x") as z:
        for p in sorted(LOGS.glob("*.json")):
            z.writestr(
                zipfile.ZipInfo(p.name),
                p.read_bytes(),
                compress_type=zipfile.ZIP_DEFLATED,
            )
    assert data == replay()


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["--archive"]:
        archive()
    print(len(replay()), "model outputs reconstructed")
