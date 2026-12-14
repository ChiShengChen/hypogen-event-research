"""Generate or replay isolated paired LM trials. Default is offline."""

import sys, json, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from interface import NAMES, RECORDS, request, SCHEMA, OPTIONS, HERE

FEATURES = "ABCDEFGHIJKL"
ARMS_LM = ["self", "score", "gradient", "permuted", "static"]
PREFIX = """Infer four unrelated hidden equations p,q,r,s. Each y is exactly three DISTINCT signed variables from ABCDEFGHIJKL added together, plus independent noise (-1,0,1 with probabilities .125,.75,.125). Each coefficient is +1 or -1. Each row shows twelve signs for A..L (+ is 1, - is -1), a space, then y. Propose one equation per task to recover its hidden rule. Prefer a low residual sum of squares RSS=sum((y-Xh)^2) on the shown observations. Return three signed letters in increasing letter order per task, e.g. +A,-C,+F. Never reuse a letter within an equation. No tools. Output only the requested object."""
ORDER = np.random.default_rng(71352)
SCHEDULE = [list(ORDER.permutation(ARMS_LM)) for _ in range(12)]


def cases():
    rng = np.random.default_rng(71351)
    out = []
    for packet in range(12):
        tasks = []
        for i in range(4):
            h = np.zeros(12, int)
            h[rng.choice(12, 3, replace=False)] = rng.choice([-1, 1], 3)
            X = rng.choice([-1, 1], (12, 12))
            y = X @ h + rng.choice([-1, 0, 1], 12, p=[0.125, 0.75, 0.125])
            tasks.append((X, y, h))
        out.append(tasks)
    return out


def decode(obj):
    h = np.zeros(12, int)
    for key in "abc":
        s, j = obj[key]
        h[FEATURES.index(j)] = 1 if s == "+" else -1
    return h if np.count_nonzero(h) == 3 else None


def prompt(packet, arm, first=None):
    parts = [PREFIX]
    if arm != "initial":
        parts.append(
            "Recheck each draft, correct it if helpful, and return your best equation. All vectors, if supplied, are in A..L order."
        )
    for j, (name, (X, y, _)) in enumerate(zip(NAMES, cases()[packet])):
        parts.append(name)
        parts.extend(
            "".join("+" if t > 0 else "-" for t in row) + " " + str(v)
            for row, v in zip(X, y)
        )
        if first is None:
            continue
        ans = first[name]
        h = decode(ans)
        if h is None:
            raise ValueError("invalid first proposal")
        r = y - X @ h
        parts.append("draft " + ",".join(ans[t] for t in "abc"))
        if arm != "self":
            parts.append("RSS=" + str(r @ r))
        if arm in ["gradient", "permuted", "static"]:
            vec = X.T @ r
            if arm == "permuted":
                vec = np.random.default_rng(81300 + 4 * packet + j).permutation(vec)
            if arm == "static":
                vec = X.T @ y
            label = "X^T y" if arm == "static" else "X^T(y-X draft)"
            parts.append(label + " = " + str(vec.tolist()))
    return "\n".join(parts)


def receipt(tag):
    path = RECORDS / (tag + ".json")
    if path.exists():
        return json.loads(path.read_text())
    with zipfile.ZipFile(HERE / "results" / "receipts.zip") as z:
        return json.loads(z.read(tag + ".json"))


def call(packet, arm, first=None, live=False):
    tag = f"p{packet:02}-{arm}"
    question = prompt(packet, arm, first)
    if live:
        r = request(tag, *OPTIONS[0], question)
    else:
        r = receipt(tag)
        assert r["model"] == OPTIONS[0][0] and r["effort"] == OPTIONS[0][1]
        assert r["schema"] == SCHEMA and r["prompt"] == question
    if r["status"] != "ok" or r.get("tool_events") != 0:
        raise RuntimeError(tag + ": " + r["status"])
    return r


def trial(packet):
    first = call(packet, "initial", live=True)["answer"]
    assert all(decode(first[t]) is not None for t in NAMES)
    for arm in SCHEDULE[packet]:
        call(packet, arm, first, True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--live"]:
        check = request(
            "diagnostic-3",
            *OPTIONS[0],
            "No tools. Format check. For p, q, r and s each return a=+A b=-B c=+C.",
        )
        if check["status"] != "ok":
            raise RuntimeError("Setup failed. No scored calls dispatched.")
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(trial, range(12)))
    else:
        for p in range(12):
            initial = call(p, "initial")["answer"]
            for arm in SCHEDULE[p]:
                call(p, arm, initial)
        print("Verified 72 calls against regenerated prompts.")
