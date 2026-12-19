"""Replay recorded drafts. Decisions see only issuer, period, event and the next permitted answer."""

import argparse
import json
import re
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from research.hypogen2.adaptive import design as adaptive
from research.hypogen2.focus import design as focus
from research.hypogen2.focus.quarters import routes
from research.hypogen2.p4.design import digest, read, require
from research_app import (
    contrast,
    economic_focus,
    mechanism_discovery,
    quantity_proofs,
    unified_pool,
)
from research_app.enrichment import archived_literal_counts

HERE = Path(__file__).resolve().parent
RETRY_SHA = "997487d0bdd862e27c754f32fda0af6d4e0efd14"
RETRY_DATA = "30f51ced9581295633f5bcbd2f299bce61c4a6035e392357b1333e42c77604c9"


def old_direct():
    index, sheets = adaptive.packets()
    results = read(adaptive.HERE / "results.json")["cases"]
    for name, events in sheets.items():
        for item, raw in zip(events, read(adaptive.HERE / f"{name}.json"), strict=True):
            alias = raw.pop("id")
            require(item.pop("id") == alias, "adaptive packet")
            k = index[alias]
            reference = results[k]
            yield (
                k,
                item,
                {"direct": raw},
                {"direct": sum(reference["tokens"][:2])},
                {
                    "valid": reference["methods"]["normalized"] is not None,
                    "hit": reference["pass"]["normalized"],
                },
            )


def old_focus():
    events, drafts = routes()
    results = read(focus.HERE / "results.json")["cases"]
    expected = read(focus.HERE / "exploratory.json")["routes"]
    for k, event in events.items():
        answers = {arm: drafts[k, arm] for arm in ("direct", "focus")}
        costs = {arm: r["input"] + r["output"] for arm, r in results[k].items()}
        yield k, event, answers, costs, expected[k]


def matched(directory):
    # Read archived JSON only, never import or execute code from the external branch.
    files = ["events.json", "cases.jsonl", "diagnostic.json"] + [
        f"{letter}{i}.json"
        for letter, count in (("w", 6), ("f", 3))
        for i in range(1, count + 1)
    ]
    check = sha256()
    for name in sorted(files):
        check.update(name.encode() + b"\x00" + (directory / name).read_bytes())
    require(check.hexdigest() == RETRY_DATA, f"require retry files at {RETRY_SHA}")
    events = {r.pop("id"): r for r in read(directory / "events.json")}
    sheets = {
        Path(name).stem: {r.pop("id"): r for r in read(directory / name)}
        for name in files[3:]
    }
    for line in (directory / "cases.jsonl").read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        k = row["id"]
        answers, costs = {}, {}
        for route, key in (("direct", "first"), ("focus", "focus")):
            if key in row["drafts"]:
                r = row["drafts"][key]
                answers[route] = sheets[r["sheet"]][r["alias"]]
                costs[route] = r["input"] + r["output"]
        ref = row["outcomes"]["deployed"]
        yield (
            k,
            events[k],
            answers,
            costs,
            {**ref, "valid": ref["selected"] is not None},
        )


def generate(event, answers, verify, retry):
    seen = []

    class Recorded:
        def _generate(self, schema, prompt, packet):
            arm = "direct" if schema is mechanism_discovery.Answer else "focus"
            require(
                prompt == focus.PROMPTS[arm] and packet == event,
                "unexpected model input",
            )
            seen.append(arm)
            return schema.model_validate(answers[arm])

    report = {
        "target": event["issuer"],
        "horizon": event["period"],
        "event_text": event["event"],
    }
    pool = economic_focus.generate(
        report,
        Recorded(),
        economic_focus.Generate(
            direct_first=True, verify_quantities=verify, retry_invalid=retry
        ),
    )
    resubmit = retry and pool["attempts"][0]["status"] == "invalid"
    require(seen == (["direct", "focus"] if resubmit else ["direct"]), "wrong route")
    require(
        len(seen) == pool["calls"] and len(pool["candidates"]) == int(pool["ready"]),
        "counts",
    )
    return pool


def altered(text):
    """Change the last place of one operand and retain its original sign/scale."""

    def increment(m):
        x = Decimal(m[0].replace(",", ""))
        return format(
            x + Decimal(1).scaleb(x.as_tuple().exponent), ",f" if "," in m[0] else "f"
        )

    return re.sub(r"[0-9][0-9,]*(?:\.[0-9]+)?", increment, text, count=1)


def challenge(event, card):
    """Test value changes through P4. Test source removal without the independent clue guard."""
    plan = card["plan"]
    fields = {k: plan[k] for k in contrast.Pair.model_fields} | plan["discovery"]
    report = {
        "target": event["issuer"],
        "horizon": event["period"],
        "event_text": event["event"],
    }
    quantity_fields = {
        k: fields[k] for k in ("metric", "baseline", "alternative_metric", "unit")
    }

    def proof(body):
        return quantity_proofs.prove(
            {"event": body, "scope": event["issuer"], "period": event["period"]},
            quantity_fields,
        )

    log = card["quantity_evidence"]
    require(proof(event["event"]) == log, "proof replay")
    counts = Counter()
    for row in log:
        source = event["event"]
        a, b = row["source_start"], row["source_end"]
        require(source[a:b] == row["source"], "source offsets")
        counts["anchor_removed"] += 1
        counts["still_proved"] += proof(source[:a] + "〔缺〕" + source[b:]) is not None
        field = row["field"]
        text = fields[field]
        i, j = row["start"], row["end"]
        other = altered(row["term"])
        require(text[i:j] == row["term"] and other != row["term"], "term offsets")
        changed = fields | {field: text[:i] + other + text[j:]}
        cards, _ = unified_pool.collect(
            report,
            [(card["route"], {"proposal": changed, "gap": ""})],
            verify_quantities=True,
        )
        counts["operand_changed"] += 1
        counts["still_accepted"] += bool(cards)
    return counts


@archived_literal_counts()
def evaluate(records, n, retry, diagnostic=None):
    rows, totals, trials = {}, {k: Counter() for k in ("before", "after")}, Counter()
    changed, kept, replaced = {}, [], []
    for k, event, answers, cost, reference in sorted(records):
        require(k not in rows, "duplicate event")
        before, after = (
            generate(event, answers, enabled, retry) for enabled in (False, True)
        )
        require(before["ready"] == reference["valid"], "baseline validity drift")
        if retry:
            require(
                before["calls"]
                == (
                    len(reference["calls"])
                    if isinstance(reference["calls"], list)
                    else reference["calls"]
                ),
                "baseline route drift",
            )
        row = {}
        for label, pool in (("before", before), ("after", after)):
            calls = [r["route"] for r in pool["attempts"]]
            visible = sum(cost[r] for r in calls)
            if label == "before" and retry:
                require(
                    visible == reference["input"] + reference["output"],
                    "token accounting",
                )
            row[label] = (calls[-1] if pool["ready"] else None, visible)
            totals[label].update(
                calls=len(calls),
                retries=len(calls) - 1,
                visible_tokens=visible,
                first_valid=int(row[label][0] == "direct"),
                valid=int(pool["ready"]),
            )
        if row["before"][0] == "direct":
            require(
                before["candidates"] == after["candidates"] and after["calls"] == 1,
                "changed valid direct",
            )
        require(not before["ready"] or after["ready"], "lost proposal")
        if before["candidates"] != after["candidates"]:
            (card,) = after["candidates"]
            trials.update(challenge(event, card))
            if before["ready"]:
                replaced.append(k)
            changed[k] = {
                "before": row["before"][0],
                "after": row["after"][0],
                "previous_hit": reference["hit"],
                "tokens_saved": row["before"][1] - row["after"][1],
                "metric": card["plan"]["metric"],
                "proof": card["quantity_evidence"],
            }
        elif reference["hit"]:
            kept.append(k)
        rows[k] = row
    require(len(rows) == n, "case count")
    result = {
        **totals,
        "cases": n,
        "decision_digest": digest(rows),
        "unchanged_hits": len(kept),
        "displaced_fallbacks": replaced,
        "displaced_hits": [k for k, r in changed.items() if r["previous_hit"]],
        "controls": trials,
        "changes": changed,
    }
    if diagnostic is not None:
        # Read the separate post-rejection votes only after all decisions are final.
        votes = read(diagnostic)["votes"]
        labels = {}
        for k, r in changed.items():
            if r["after"] == "direct":
                pair = votes[k]
                require(set(pair) == {"x", "y"}, "two diagnostic ballots")
                labels[k] = all(
                    v["support"] != "unclear" and v["fit"] and v["test"]
                    for v in pair.values()
                )
        result["rejected_draft_review"] = labels
    return result


def run(retry_dir):
    yield "adaptive", evaluate(old_direct(), 100, False)
    yield "focus", evaluate(old_focus(), 100, True)
    if retry_dir:
        yield (
            "retry",
            evaluate(matched(retry_dir), 120, True, retry_dir / "diagnostic.json"),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--retry-dir", type=Path, help=f"directory of retry JSON at {RETRY_SHA}"
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="replace the local snapshots instead of checking them",
    )
    args = parser.parse_args()
    for name, data in run(args.retry_dir):
        path = HERE / f"{name}.json"
        if args.write:
            path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
            )
        else:
            require(data == read(path), f"{name} replay drift")
        print(name, {k: v for k, v in data.items() if k != "changes"})
