"""Generate coded packets, freeze answers and score private ballots."""

import argparse
import json
from hashlib import sha256
from math import comb
from pathlib import Path
from random import Random
from statistics import mean
from tempfile import TemporaryDirectory

from research_app.reasoning_lab import check, reason

ARCHIVE = Path(__file__).resolve().parents[3] / "docs/experiments/cross-sector"
ARMS = ("direct", "assisted", "archive")
LETTERS = "ABC"


def read(path):
    return json.loads(path.read_text())


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inputs(folder):
    folder.mkdir(exist_ok=True, parents=True)
    p = read(ARCHIVE / "q2/plan.json")
    ids = list(p["cases"])
    Random(7109).shuffle(ids)
    mapping = {f"S{i:02}": c for i, c in enumerate(ids, 1)}
    save(folder / "map.json", mapping)
    for j in (0, 1):
        batch = {k: p["cases"][mapping[k]] for k in list(mapping)[8 * j : 8 * j + 8]}
        save(folder / f"d{j}.json", batch)
        for x in batch.values():
            r = reason(x)
            x["hypotheses"] = {i: r[i] for i in ("forecast", "counterexample", "next")}
        save(folder / f"h{j}.json", batch)


def valid(row, limit=True):
    try:
        check(row)
        return set(row) == {"R", "C", "E", "O", "mechanism", "falsifier"} and all(
            isinstance(row[k], str)
            and row[k].strip()
            and (not limit or len(row[k]) <= 65)
            for k in ("mechanism", "falsifier")
        )
    except (ValueError, TypeError, KeyError):
        return False


def answers(folder):
    ids = read(folder / "map.json")
    archive = read(ARCHIVE / "q2/answers.json")
    result = {k: {"archive": archive[f"Astra-{c}-direct"]} for k, c in ids.items()}
    for i in range(4):
        batch = read(folder / f"d{i % 2}.json")
        rows = read(folder / f"out{i + 1}.json")
        for k in batch:
            result[k][ARMS[i // 2]] = rows.get(k)
    return result


def mask(folder):
    raw = answers(folder)
    cases = {k: v for i in (0, 1) for k, v in read(folder / f"d{i}.json").items()}
    frozen = {
        f.name: digest(f)
        for f in sorted(folder.glob("*.json"))
        if f.stem.startswith(("map", "out", "d", "h"))
    }
    frozen["archive"] = digest(ARCHIVE / "q2/answers.json")
    save(folder / "frozen.json", frozen)
    for i in (1, 2):
        rng = Random(18731 + i)
        keys = list(cases)
        rng.shuffle(keys)
        packet = {}
        key = {}
        for k in keys:
            order = list(ARMS)
            rng.shuffle(order)
            key[k] = dict(zip(LETTERS, order))
            rows = {}
            for letter, a in key[k].items():
                row = raw[k][a]
                rows[letter] = (
                    {f: row[f] for f in ("R", "C", "E", "O", "mechanism", "falsifier")}
                    if valid(row, a != "archive")
                    else None
                )
            packet[k] = {"case": cases[k], "answers": rows}
        save(folder / f"review{i}.json", packet)
        save(folder / f"key{i}.json", key)


def comparison(diff):
    wins = sum(x > 0 for x in diff)
    losses = sum(x < 0 for x in diff)
    n = wins + losses
    p = 2 * sum(comb(n, i) for i in range(min(wins, losses) + 1)) / (2**n)
    return {
        "wins": wins,
        "ties": len(diff) - n,
        "losses": losses,
        "p_two_sided": min(1.0, p),
    }


def score(folder):
    import tiktoken

    enc = tiktoken.get_encoding("o200k_base")
    raw = answers(folder)
    # Regenerate mappings and both blinded orders from scratch. Never read paths
    # provided by a serialized manifest or trust a modified key file.
    with TemporaryDirectory() as tmp:
        reference = Path(tmp)
        inputs(reference)
        for i in range(1, 5):
            name = f"out{i}.json"
            (reference / name).write_bytes((folder / name).read_bytes())
        mask(reference)
        for expected in reference.glob("*.json"):
            if digest(expected) != digest(folder / expected.name):
                raise ValueError("writer packet, key or review changed")
    votes = []
    for i in (1, 2):
        key = read(folder / f"key{i}.json")
        ballot = read(folder / f"votes{i}.json")
        if set(ballot) != set(raw):
            raise ValueError("incomplete ballot")
        v = {}
        for k in raw:
            if set(ballot[k]) != set(LETTERS):
                raise ValueError("incomplete options")
            v[k] = {}
            for l, a in key[k].items():
                bits = ballot[k][l]
                if (
                    not isinstance(bits, list)
                    or len(bits) != 3
                    or any(type(b) != int or b not in (0, 1) for b in bits)
                ):
                    raise ValueError("invalid ballot")
                if not valid(raw[k][a], a != "archive") and any(bits):
                    raise ValueError("missing item scored")
                v[k][a] = bits
        votes.append(v)
    result = {}
    for a in ARMS:
        totals = [sum(sum(v[k][a]) for v in votes) for k in raw]
        result[a] = {
            "valid": sum(valid(row[a], a != "archive") for row in raw.values()),
            "mean_of_3": mean(totals) / 2,
            "axis_passes_of_32": [
                sum(v[k][a][j] for v in votes for k in raw) for j in range(3)
            ],
            "mean_compact_tokens": mean(
                len(
                    enc.encode(
                        json.dumps(row[a], ensure_ascii=False, separators=(",", ":"))
                    )
                )
                for row in raw.values()
            ),
        }
    result["writer_packet_tokens"] = {
        arm: sum(
            len(enc.encode((folder / f"{code}{i}.json").read_text())) for i in (0, 1)
        )
        for arm, code in (("direct", "d"), ("assisted", "h"))
    }
    result["bit_disagreements_of_144"] = sum(
        x != y
        for k in raw
        for a in ARMS
        for x, y in zip(votes[0][k][a], votes[1][k][a])
    )
    for b in ("direct", "archive"):
        delta = [[sum(v[k]["assisted"]) - sum(v[k][b]) for k in raw] for v in votes]
        result["assisted_vs_" + b] = dict(
            **comparison([x + y for x, y in zip(*delta)]),
            judges=[comparison(d) for d in delta],
            opposite=sum(x * y < 0 for x, y in zip(*delta)),
        )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["inputs", "mask", "score"])
    p.add_argument("folder", type=Path)
    args = p.parse_args()
    if args.step == "score":
        print(json.dumps(score(args.folder), indent=2))
    else:
        {"inputs": inputs, "mask": mask}[args.step](args.folder)
