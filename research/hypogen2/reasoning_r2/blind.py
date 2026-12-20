"""Separate response validation, blinded review and receipt checking."""

from collections import Counter
from pathlib import Path
from random import Random

from .packets import ARMS, ASSIGNMENTS, LETTERS, count, make, materials, stimulus
from .sources import digest, encode, put, read


def check_lock(root):
    paths = [
        "audit.json",
        "inputs.json",
        "predictions.json",
        *[f"task{i}.txt" for i in range(4)],
    ]
    expected = {k: digest((root / k).read_bytes()) for k in paths}
    expected["protocol"] = digest(Path(__file__).with_name("PROTOCOL.md").read_bytes())
    if expected != read(root / "pre.json"):
        raise ValueError("pre-outcome seal mismatch")
    frozen = make(read(root / "audit.json"), read(root / "inputs.json"))
    if frozen != read(root / "predictions.json"):
        raise ValueError("ranker no longer reproduces decisions")
    if any(
        packet.encode() != (root / f"task{i}.txt").read_bytes()
        for i, packet in enumerate(materials(frozen))
    ):
        raise ValueError("writer material changed")
    return frozen


def valid(row):
    return (
        isinstance(row, list)
        and len(row) == 4
        and row[1] in tuple(LETTERS)
        and all(isinstance(v, str) and v.strip() and len(v) <= 26 for v in row[2:])
        and count(encode(row).decode()) <= 96
    )


def writers(root):
    replies = {arm: {} for arm in ARMS}
    stats = {arm: Counter() for arm in ARMS}
    for i, (arm, batch) in enumerate(ASSIGNMENTS):
        source = (root / f"task{i}.txt").read_text()
        raw = read(root / f"write{i}.json")
        stats[arm]["input"] += count(source)
        stats[arm]["compact_output"] += count(encode(raw).decode())
        for j in range(16):
            key = f"F{batch * 16 + j + 1:02d}"
            rows = [x for x in raw if isinstance(x, list) and x and x[0] == key]
            item = rows[0] if len(rows) == 1 and valid(rows[0]) else None
            replies[arm][key] = item[1:] if item else None
            stats[arm]["valid"] += int(item is not None)
    return replies, stats


def sentinel(row):
    choices = row["choices"]
    low = min(choices, key=lambda l: choices[l][0])
    high = max(choices, key=lambda l: choices[l][0])
    a, b = choices[low][0], choices[high][0]
    if a >= b:
        raise ValueError("indistinguishable control")
    # Both claims refer to the supplied candidates. Only the direction changes.
    test = f"若營收低於{(a + b) / 2:.2f}，則較近{low}"
    return {
        "consistent": [high, f"預期營收較強，{high}的營收高於{low}", test],
        "contradictory": [high, f"預期營收較強，{high}的營收低於{low}", test],
    }


def reviews(predictions, replies, judge):
    rng = Random(9920 + judge)
    cases = list(predictions)[:36]
    if len(cases) != 36:
        raise ValueError("four independent review controls required")
    rng.shuffle(cases)
    packets = {}
    mapping = {}
    for i, k in enumerate(cases):
        entry = f"J{i + 1:02d}"
        data = stimulus(entry, predictions[k])
        pair = (
            {arm: replies[arm][k] for arm in ARMS}
            if k in replies[ARMS[0]]
            else sentinel(data)
        )
        keys = list(pair)
        rng.shuffle(keys)
        order = dict(zip("XY", keys))
        mapping[entry] = {"case": k, "arms": order}
        data["answers"] = {l: pair[a] for l, a in order.items()}
        packets[entry] = data
    return packets, mapping


def mask(root):
    frozen = check_lock(root)
    replies, stats = writers(root)
    for i in (0, 1):
        packet, key = reviews(frozen, replies, i)
        put(root / f"review{i}.json", packet)
        put(root / f"key{i}.json", key)
    paths = [
        "pre.json",
        *[f"write{i}.json" for i in range(4)],
        *[f"review{i}.json" for i in range(2)],
    ]
    put(
        root / "response_lock.json", {f: digest((root / f).read_bytes()) for f in paths}
    )
    return stats


def collect(root, freeze=False):
    frozen = check_lock(root)
    replies, stats = writers(root)
    seals = read(root / "response_lock.json")
    needed = [
        "pre.json",
        *[f"write{i}.json" for i in range(4)],
        *[f"review{i}.json" for i in range(2)],
    ]
    if seals != {f: digest((root / f).read_bytes()) for f in needed}:
        raise ValueError("response seal mismatch")
    marks = []
    controls = []
    for i in (0, 1):
        packet, key = reviews(frozen, replies, i)
        if (
            read(root / f"key{i}.json") != key
            or read(root / f"review{i}.json") != packet
        ):
            raise ValueError("review mismatch")
        ballot = read(root / f"vote{i}.json")
        if set(ballot) != set(key):
            raise ValueError("incomplete votes")
        mark = {}
        controls.append(Counter())
        for j, record in key.items():
            k = record["case"]
            if set(ballot[j]) != {"X", "Y"}:
                raise ValueError("missing option")
            for letter, arm in record["arms"].items():
                bits = ballot[j][letter]
                if (
                    not isinstance(bits, list)
                    or len(bits) != 3
                    or not all(type(b) is int and b in (0, 1) for b in bits)
                ):
                    raise ValueError("invalid review axis")
                if arm in ARMS:
                    if replies[arm][k] is None and any(bits):
                        raise ValueError("points for unavailable response")
                    mark.setdefault(k, {})[arm] = bits
                elif arm == "contradictory":
                    controls[-1]["detected"] += int(bits[2] == 0)
                else:
                    controls[-1]["accepted_consistent"] += bits[2]
        marks.append(mark)
    hashes = {
        p: digest((root / p).read_bytes())
        for p in ("response_lock.json", "vote0.json", "vote1.json")
    }
    if freeze:
        put(root / "ballot_lock.json", hashes)
    if hashes != read(root / "ballot_lock.json"):
        raise ValueError("ballot seal mismatch")
    return frozen, replies, stats, marks, controls
