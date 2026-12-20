"""Anonymous matched-budget packets. No outcome input."""

from collections import Counter
from random import Random

from research.hypogen2.reasoning_r2.blind import sentinel, valid
from research.hypogen2.reasoning_r2.packets import LETTERS, compact, count
from research.hypogen2.reasoning_r2.sources import digest, encode, put, read
from research.hypogen2.reasoning_r3.sources import calendar

ARMS = ("direct", "assisted")
BATCHES = (("assisted", 0), ("direct", 1), ("direct", 0), ("assisted", 1))
PROMPT = """For each anonymous case choose ONE forecast A-F for the upcoming Q2 minimizing |revenue error| + |operating profit error|. Each row is quarterly R revenue, C cost of sales, E other net operating burden, O operating profit=R-C-E in USD millions. H shows Q1 Q2 Q3 two years ago, then Q1 Q2 Q3 last year, then Q1 this year. Signal, if present, describes the change in the indicated balance divided by sales, Q1 vs last Q1, high above +0.05, low below -0.05, flat otherwise. Each candidate has a final nine-digit code. All zeros means no advice. Otherwise read three groups of 3 digits as estimated chance of winning per thousand, risk per thousand of a loss above 20 percent of prior Q2 sales (average absolute error of R and O), then 001 if preferred for small average error else 000. Estimates may be wrong. Independently use the numbers to select an answer. Do not cite codes, advice, outside facts or inferred issuer names. Provide a numerical rationale and a measurable numerical falsifier distinguishing a named rival candidate. Traditional Chinese, at most 26 characters per text field. Return one JSON array of [id,letter,rationale,falsifier] arrays, exactly one per firm in order. At most 96 o200k_base tokens per compact row including id, no other prose."""
JUDGE = """Evaluate two anonymous submissions per case. No outside information or outcome. H rows in USD millions are Q1 Q2 Q3 two years ago, same last year and Q1 this year. Each row is revenue R, cost of sales C, net operating burden E and operating profit O=R-C-E. A-F forecast next Q2. Signal is change in indicated balance/sales Q1 vs last Q1 with high above +0.05, low below -0.05. Each submission is [letter,rationale,falsifier]. Award 0 or 1 independently for each criterion in order: grounded numerical explanation linking history to the choice, measurable numerical falsifier that distinguishes a credible competing candidate in the correct direction, consistency with supplied figures and internal arithmetic allowing rounding. No reward for verbosity or stylistic preference. Invalid or missing answers get all zeros. Output a single JSON object keyed by each case id with value [[three bits for first],[three bits for second]], using integer bits, no prose."""


def receipt(root, names):
    return {n: digest((root / n).read_bytes()) for n in names}


def cases(root):
    audit = read(root / "audit.json")
    predictions = read(root / "q2.json")
    inputs = read(root / "inputs.json")
    chosen = [r["cik"] for r in audit if r["status"] == "eligible"][:34]
    if len(set(chosen)) != 34:
        raise ValueError("need 32 cases plus two controls")
    result = {}
    for i, c in enumerate(chosen):
        pred = predictions[c]
        order = sorted(pred["menu"]["candidates"])
        Random(52171 + i).shuffle(order)
        signal = pred["evidence"]
        result[f"F{i + 1:02}"] = {
            "cik": c,
            "pred": pred,
            "key": dict(zip(LETTERS, order, strict=True)),
            "H": [compact(inputs[c][k]["level"]) for k in calendar(2026, 2)],
            "signal": None if not signal else [signal["field"], signal["state"]],
        }
    return result


def stimulus(name, entry, arm=None):
    p = entry["pred"]
    cards = p["menu"]["candidates"]
    rows = {}
    for letter, n in entry["key"].items():
        row = compact(cards[n]["forecast"])
        if arm is not None:
            e = p["decision"]["scores"][n]
            code = f"{min(999, round(e['win'] * 1000)):03}{min(999, round(e['tail'] * 1000)):03}{int(n == p['selected']):03}"
            row.append(code if arm == "assisted" else "000000000")
        rows[letter] = row
    return {"id": name, "H": entry["H"], "choices": rows, "signal": entry["signal"]}


def tasks(entries):
    packets = []
    for arm, b in BATCHES:
        rows = [
            stimulus(k, d, arm) for k, d in list(entries.items())[16 * b : 16 * (b + 1)]
        ]
        packets.append(
            PROMPT + "\n" + "\n".join(encode(r).decode() for r in rows) + "\n"
        )
    for a, b in ((0, 2), (1, 3)):
        if count(packets[a]) != count(packets[b]) or list(
            map(count, packets[a].splitlines(True))
        ) != list(map(count, packets[b].splitlines(True))):
            raise ValueError("unbalanced case tokens")
    return packets


def write_tasks(root, verify=False):
    packets = tasks(cases(root))
    for i, t in enumerate(packets):
        f = root / f"task{i}.txt"
        if verify:
            if f.read_bytes() != t.encode():
                raise ValueError("changed question")
        else:
            with f.open("xb") as out:
                out.write(t.encode())
    return [count(p) for p in packets]


def replies(root):
    entries = cases(root)
    stats = {n: Counter() for n in ARMS}
    answers = {n: {} for n in ARMS}
    for i, (arm, b) in enumerate(BATCHES):
        raw = read(root / f"write{i}.json")
        stats[arm]["input"] += count((root / f"task{i}.txt").read_text())
        stats[arm]["output"] += count(encode(raw).decode())
        for k in list(entries)[b * 16 : (b + 1) * 16]:
            rows = (
                [r for r in raw if isinstance(r, list) and r and r[0] == k]
                if isinstance(raw, list)
                else []
            )
            reply = rows[0][1:] if len(rows) == 1 and valid(rows[0]) else None
            answers[arm][k] = reply
            stats[arm]["valid"] += int(reply is not None)
    return answers, stats


def material(entries, answers, j):
    ids = list(entries)
    order = [0, 1] * 16
    Random(520127).shuffle(order)
    order.extend([0, 1])
    sides = dict(zip(ids, order, strict=True))
    Random(8701 + j).shuffle(ids)
    items = {}
    key = {}
    for i, k in enumerate(ids):
        label = f"J{i + 1:02}"
        item = stimulus(label, entries[k])
        control = k not in answers["direct"]
        pair = sentinel(item) if control else {arm: answers[arm][k] for arm in ARMS}
        names = list(pair)
        if sides[k] != j:
            names.reverse()
        item["submissions"] = [pair[n] for n in names]
        items[label] = item
        key[label] = {"id": k, "order": names, "control": control}
    return JUDGE + "\n" + "\n".join(
        encode(item).decode() for item in items.values()
    ) + "\n", key


def reviews(root, verify=False):
    write_tasks(root, True)
    answers, stats = replies(root)
    entries = cases(root)
    for j in (0, 1):
        prompt, _ = material(entries, answers, j)
        path = root / f"review{j}.txt"
        if verify:
            if path.read_text() != prompt:
                raise ValueError("changed review")
        else:
            with path.open("xb") as f:
                f.write(prompt.encode())
    files = (
        ["q2_lock.json"]
        + [f"write{i}.json" for i in range(4)]
        + [f"review{i}.txt" for i in range(2)]
    )
    seal(root, "responses.json", files, verify)
    return stats


def seal(root, name, files, verify):
    expected = receipt(root, files)
    if verify:
        if read(root / name) != expected:
            raise ValueError("receipt mismatch")
    else:
        put(root / name, expected)


def ballots(root, verify=False):
    reviews(root, True)
    entries = cases(root)
    replies_by_arm, _ = replies(root)
    votes = {}
    checks = []
    for j in (0, 1):
        _, key = material(entries, replies_by_arm, j)
        ballot = read(root / f"vote{j}.json")
        if set(ballot) != set(key):
            raise ValueError("wrong ballot keys")
        correct = 0
        for label, meta in key.items():
            values = ballot[label]
            if (
                not isinstance(values, list)
                or len(values) != 2
                or not all(
                    isinstance(v, list)
                    and len(v) == 3
                    and all(type(bit) is int and bit in (0, 1) for bit in v)
                    for v in values
                )
            ):
                raise ValueError("invalid binary marks")
            result = dict(zip(meta["order"], values, strict=True))
            if meta["control"]:
                correct += int(sum(result["consistent"]) > sum(result["contradictory"]))
                continue
            issuer = meta["id"]
            for a in ARMS:
                if not replies_by_arm[a][issuer]:
                    result[a] = [0, 0, 0]
            votes.setdefault(issuer, []).append(result)
        checks.append(correct)
    seal(root, "ballots.json", ["responses.json", "vote0.json", "vote1.json"], verify)
    return votes, checks
