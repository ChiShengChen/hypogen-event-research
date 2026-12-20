"""Report abstentions, errors and independent mechanism checks separately."""

from collections import Counter

from research.hypogen2.reasoning_r2.score import effect, signs
from research.hypogen2.reasoning_r2.sources import digest, read
from research.hypogen2.reasoning_r3.score import holm
from research.hypogen2.reasoning_r3.sources import truth
from research.hypogen2.reasoning_r5.score import measure, paired, summarize

from . import blind
from .pipeline import M4, M5, check


def objective(answer, gold, accepted):
    if not answer:
        return [0] * 4
    v = int(answer[0] == gold[0])
    cited = int(v and answer[1] in accepted)
    cf = int(answer[2:4] == gold[2:4])
    return [v, cited, cf, cited * cf]


def totals(arrays):
    return [sum(col) for col in zip(*arrays, strict=True)]


def trial(root):
    budget = blind.reviews(root, True)
    answers, stats = blind.replies(root)
    votes, checks = blind.ballots(root)
    alternatives = read(root / "alternates.json")
    rows = []
    for k, d in blind.cases(root).items():
        gold = d["gold"]
        refs = alternatives.get(k, [gold[1]])
        if gold[1] not in refs or any(
            d["item"]["E"][i - 1][0] == "BLS" for i in refs if i
        ):
            raise ValueError("invalid reference")
        scored = {}
        for a in blind.ARMS:
            response = answers[a][k]
            points = objective(response, gold, refs)
            judge = [v[a] for v in votes[k]]
            scored[a] = {
                "answer": response,
                "objective": points,
                "ratings": judge,
                "marks": sum(map(sum, judge)),
            }
        rows.append(
            dict(id=k, cik=d["cik"], case=d["item"], refs=refs, gold=gold, **scored)
        )
    summary = {
        "n": len(rows),
        "labels": dict(Counter(r["gold"][0] for r in rows)),
        "budgets": stats,
        "judge_tokens": budget,
        "controls": checks,
    }
    for a in blind.ARMS:
        data = [r[a] for r in rows]
        summary[a] = {
            "objective": totals([r["objective"] for r in data]),
            "votes": totals([v for r in data for v in r["ratings"]]),
            "perfect_judgments": sum(sum(v) == 4 for r in data for v in r["ratings"]),
            "agreement": sum(
                x == y for r in data for x, y in zip(*r["ratings"], strict=True)
            ),
        }
    summary["primary"] = effect(
        [r["assisted"]["objective"][-1] - r["direct"]["objective"][-1] for r in rows]
    )
    summary["quality"] = effect(
        [r["assisted"]["marks"] - r["direct"]["marks"] for r in rows]
    )
    summary["raters"] = [
        signs(
            [
                sum(r["assisted"]["ratings"][j]) - sum(r["direct"]["ratings"][j])
                for r in rows
            ]
        )
        for j in (0, 1)
    ]
    return summary, rows


def panel(root, q):
    check(root, q)
    preds = read(root / f"q{q}.json")
    targets = read(root / f"targets{q}.json")
    names = {
        a["cik"]: a["ticker"]
        for a in read(root / "audit.json")
        if a["status"] == "eligible"
    }
    if not names or set(names) != set(preds) or set(preds) != set(targets):
        raise ValueError("inconsistent universe")
    rows = []
    for c, ticker in names.items():
        p, r = preds[c]["pred"], preds[c]["route"]
        y = truth({f"2026Q{q}": targets[c]}, 2026, q)
        choices = {
            "r4": p["menu"]["picks"]["error"] if p else None,
            "r5": p["selected"] if p else None,
            "shadow": r["shadow"],
            "accepted": r["pick"],
        }
        metrics = {n: measure(p, y, k) for n, k in choices.items()}
        rows.append({"cik": c, "ticker": ticker, "route": r, "metrics": metrics})

    def group(items):
        return {n: summarize([m[n] for m in items]) for n in ("r4", "r5", "shadow")}

    all_rows = [r["metrics"] for r in rows]
    kept = [m for m in all_rows if m["accepted"]["name"]]
    rejected = [m for m in all_rows if not m["accepted"]["name"]]
    effects = {n: paired(all_rows, "shadow", n) for n in ("r5", "r4")}
    if q == 2:
        effects["holm_p_r5_r4"] = holm(
            *[effects[k]["loss_reduction"]["p"] for k in ("r5", "r4")]
        )
    return {
        "routes": dict(Counter(r["route"]["action"] for r in rows)),
        "full": group(all_rows),
        "kept": group(kept),
        "rejected": group(rejected),
        "unconditional_hits": sum(m["accepted"]["hit"] for m in all_rows),
        "missing_inputs": sum(not p["pred"] for p in preds.values()),
        "missing_targets": sum(not t for t in targets.values()),
        "changed": sum(m["shadow"]["name"] != m["r5"]["name"] for m in all_rows),
        "paired": effects,
    }, rows


def seals(root):
    return {
        "r4": digest(M4.read_bytes()),
        "r5": digest(M5.read_bytes()),
        **{
            n: digest((root / n).read_bytes())
            for n in [
                "PROTOCOL.md",
                "seal2.sha256",
                "answers.sha256",
                "votes.sha256",
                "seal3.sha256",
                "targets3.json",
            ]
        },
    }


def mechanisms(root, q):
    from research_app.mechanism_brief import (
        brief,
        contextualize,
        expand_context,
        needs_context,
    )

    from .documents import archive, industry

    docs = read(root / f"docs{q}.json")
    preds = read(root / f"q{q}.json")
    events = industry(root, q)
    get = archive(root, q)
    rows = {}
    stats = Counter()
    for c, b in docs.items():
        z = contextualize(brief(b, preds[c]["pred"], q), events)
        expand_context(z, get)
        lead = b["sources"].get("report", {}).get("attribution", []) if b else []
        stats["leading_fragment"] += int(bool(lead) and needs_context(lead[0]["quote"]))
        stats["expanded_quotes"] += sum(
            "context" in row for row in z["quotes"].values()
        )
        rows[c] = z
        stats["panel"] += 1
        for t in ("report", "release"):
            stats[t] += int(bool(b and t in b["sources"]))
        stats["with_test"] += int(bool(z["tests"]))
        stats["signed"] = stats["signed"] + int(any(t["direction"] for t in z["tests"]))
        stats["needs_scope_check"] += int(any(t["scope_check"] for t in z["tests"]))
        stats["context"] += int(bool(z["events"]))
        stats["sector_context"] += int(any(e.get("topic") for e in z["events"]))
        stats["guidance_text"] += int(
            any(i["role"] == "guidance" for i in z["quotes"].values())
        )
        stats["range"] += int(bool(z["guidance"]))
        stats["outside"] += int(
            bool(
                z["guidance"]
                and z["route"]["shadow"] not in z["guidance"].get("inside", [])
            )
        )
    return dict(stats), rows


def results(root):
    from . import challenge

    summary, details = {}, {}
    for q in (2, 3):
        k = f"q{q}"
        summary[k], details[k] = panel(root, q)
        summary[k]["documents"], details["brief" + str(q)] = mechanisms(root, q)
    summary["blind"], details["blind"] = trial(root)
    summary["extra"], details["extra"] = challenge.score(root)
    summary["seals"] = seals(root)
    summary["seals"]["marks.sha256"] = digest((root / "marks.sha256").read_bytes())
    return summary, details
