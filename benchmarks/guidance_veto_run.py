"""Compare Harness modes on guidance-revision arithmetic.

`--phase replay` rescores archived replies with zero model calls. Each case keeps the grader its benchmark
sealed. The direct arm is the archived pure-Astra reply; the veto arm is that same reply after the
deterministic veto; the extract arm is the archived extraction reply through the newest table verifier.
Every replayed case was seen while the veto rules were written, so this is a development result only.

`--phase seal|run|report` sends the same sealed requests again for fresh model samples: each repeat calls the
extraction request and the direct request once per case. Veto rules and graders are hashed at seal time.
"""

import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import signal
from threading import Event
from time import monotonic

from benchmarks import guidance_arithmetic as b
from benchmarks import guidance_harness as harness
from benchmarks import guidance_table_run as table
from benchmarks import guidance_ytd_run as ytd

OUT = Path("docs/guidance-veto")
RERUN = Path("output/guidance-veto-rerun")
SOURCES = {"guidance-ytd": Path("docs/guidance-ytd"), "guidance-table": Path("docs/guidance-table")}
SEALED = {"guidance-ytd": Path("output/guidance-ytd"), "guidance-table": Path("output/guidance-table")}
ARMS = ("astra", "veto", "extract")
CALLS = ("extract", "astra")
REPEATS = 3
FROZEN = ("benchmarks/guidance_veto.py", "benchmarks/guidance_harness.py", "benchmarks/guidance_veto_run.py",
          "benchmarks/guidance_tables.py", "benchmarks/guidance_ytd.py", "benchmarks/guidance_arithmetic.py",
          "benchmarks/guidance_ytd_run.py", "benchmarks/guidance_table_run.py",
          "research_app/guidance_arithmetic.py", "research_app/financial_units.py")


def grade_direct(source, row, case, blocks, answers, figures, rationale, evidence_ids):
    if source == "guidance-ytd":
        cited = any(ref in blocks and ref.startswith(case.documents[0].id + ":") for ref in evidence_ids)
        return ytd.grade(row, case, blocks, answers, figures, {}, rationale, missing_source=not cited)
    missing = not set(row.get("gap_anchor", {}).get("blocks", [])).intersection(evidence_ids)
    return table.grade(row, case, blocks, answers, figures, rationale=rationale, evidence_ids=evidence_ids,
                       missing_source=missing)


def grade_extract(source, row, case, blocks, result):
    rationale = result["reason"] or ""
    categories = result["categories"].values()
    if source == "guidance-ytd":
        return ytd.grade(row, case, blocks, result["answers"], result["figures"], result["errors"], rationale,
                         categories=categories)
    return table.grade(row, case, blocks, result["answers"], result["figures"], errors=result["errors"],
                       categories=categories, rationale=rationale, proofs=result["proofs"])


def outcome(case, marks, answers):
    negative = bool(case.undetermined)
    said = [str(answers.get(item, "")).strip().casefold() for item in case.items]
    return {"exact": marks["exact"], "numeric_exact": marks["numeric_exact"],
            "false_adjustment": negative and any(value not in {"", "unknown"} for value in said),
            "false_abstention": not negative and any(value == "unknown" for value in said),
            "failures": marks.get("failure_dimensions", [])}


FAILED = {"exact": False, "numeric_exact": False, "false_adjustment": False, "false_abstention": False,
          "failures": ["call_failed"], "answers": {}}


def replay_case(source, row, astra, extraction, blocks=None):
    """Score one direct reply and one extraction reply; a missing reply scores its arms as failed calls."""
    case = b.Case.model_validate(row["case"])
    blocks = blocks or b.case_blocks(case)
    arms, vetoes, vetoed = {}, [], {}
    if astra is not None:
        direct = ytd.Direct.model_validate(astra).model_dump(mode="json")
        answers = {entry["item"]: entry["value"] for entry in direct["answers"]}
        rationale = direct["missing_reason"] or direct["reason"]
        arms["astra"] = (answers, grade_direct(source, row, case, blocks, answers, direct["figures_used"],
                                               rationale, direct["evidence_ids"]))
        veto = harness.answer("veto", case, blocks, direct)
        arms["veto"] = (veto["answers"], grade_direct(source, row, case, blocks, veto["answers"], veto["figures"],
                                                      veto["reason"] or rationale, veto["evidence_ids"]))
        vetoes, vetoed = veto["vetoes"], veto["vetoed_items"]
    if extraction is not None:
        extract = harness.answer("extract", case, blocks, extraction, row["vintages"])
        arms["extract"] = (extract["answers"], grade_extract(source, row, case, blocks, extract))
    scored = {arm: outcome(case, marks, said) | {"answers": said} for arm, (said, marks) in arms.items()}
    return {"source": source, "case": case.id, "ticker": case.ticker, "split": case.split,
            "negative": bool(case.undetermined), "gold": row["gold"],
            "arms": {arm: scored.get(arm, dict(FAILED)) for arm in ARMS},
            "vetoes": vetoes, "vetoed_items": vetoed}


def exact_sign_test(wins, losses):
    """Two-sided exact McNemar p-value from discordant counts."""
    n = wins + losses
    if n == 0:
        return 1.0
    from math import comb
    tail = sum(comb(n, k) for k in range(0, min(wins, losses) + 1)) / Decimal(2) ** n
    return float(min(Decimal(1), 2 * tail))


def tally(rows):
    metrics = {}
    for arm in ARMS:
        marks = [row["arms"][arm] for row in rows]
        metrics[arm] = {
            "cases": len(marks),
            "exact": sum(m["exact"] for m in marks),
            "numeric_exact": sum(m["numeric_exact"] for m in marks),
            "positive_exact": sum(m["exact"] for m, row in zip(marks, rows) if not row["negative"]),
            "negative_exact": sum(m["exact"] for m, row in zip(marks, rows) if row["negative"]),
            "false_adjustments": sum(m["false_adjustment"] for m in marks),
            "false_abstentions": sum(m["false_abstention"] for m in marks),
        }
    paired = {}
    for key in ("numeric_exact", "exact"):
        wins = sum(row["arms"]["veto"][key] and not row["arms"]["astra"][key] for row in rows)
        losses = sum(row["arms"]["astra"][key] and not row["arms"]["veto"][key] for row in rows)
        paired[key] = {"veto_only": wins, "astra_only": losses, "p_two_sided": exact_sign_test(wins, losses)}
    return {"metrics": metrics, "veto_vs_astra": paired,
            "vetoed_cases": [row["case"] for row in rows if row["vetoed_items"]],
            "false_vetoes": [row["case"] for row in rows if row["vetoed_items"] and not row["negative"]]}


def replay(out=OUT):
    rows = []
    for source, root in SOURCES.items():
        cases = json.loads((root / "cases.json").read_text())
        for key, row in cases.items():
            raw = root / "raw" / "formal"
            rows.append(replay_case(source, row, json.loads((raw / f"{key}-astra.json").read_text()),
                                    json.loads((raw / f"{key}-extract.json").read_text())))
    summary = {
        "note": "Development replay: every case was seen while the veto rules were written. Zero model calls.",
        "by_source": {source: {split: tally([row for row in rows if row["source"] == source and row["split"] == split])
                               for split in ("pilot", "holdout")} for source in SOURCES},
        "all": tally(rows), "cases": rows,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "dev-replay.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")
    return summary


def code_hashes():
    return {path: sha256(Path(path).read_bytes()).hexdigest() for path in FROZEN}


def seal(root=RERUN):
    """Freeze the published cases and the exact requests they were first sent with."""
    if (root / "protocol.json").exists():
        raise ValueError(f"{root} is already sealed")
    cases, requests = {}, {}
    for source, sealed in SEALED.items():
        published = json.loads((SOURCES[source] / "protocol.json").read_text())
        frozen = json.loads((sealed / "cases.json").read_text())
        asked = json.loads((sealed / "requests.json").read_text())
        if b.equal.digest(frozen) != published["cases_sha256"] or b.equal.digest(asked) != published["requests_sha256"]:
            raise ValueError(f"{source}: local archive differs from its sealed protocol")
        for key, row in frozen.items():
            name = f"{source.removeprefix('guidance-')}-{key}"
            cases[name] = {"source": source, "row": row}
            requests[name] = {call: asked[key][call] for call in CALLS}
    protocol = {
        "sealed_at": b.equal.journal.now(), "model": b.equal.hypothesis.MODEL, "effort": b.equal.hypothesis.EFFORT,
        "timeout_seconds": b.TIMEOUT, "repeats": REPEATS, "search": False,
        "purpose": "Fresh model samples of the 24 sealed cumulative-period and cross-page cases, comparing the "
                   "direct answer, the veto mode on that same answer, and the original extract mode.",
        "calls": "Each repeat sends every case's sealed extraction request and sealed direct request once, one call "
                 "at a time, alternating which goes first. A rate-limit or capacity error waits for the announced "
                 "cooldown up to 900 seconds and retries once; a second one stops dispatch. Other failures score "
                 "the dependent arms wrong.",
        "arms": {"astra": "The direct reply as returned.",
                 "veto": "The same direct reply after benchmarks.guidance_veto.",
                 "extract": "The extraction reply through benchmarks.guidance_tables (the newest original verifier)."},
        "grading": "Each case keeps the grader its source benchmark sealed (guidance_ytd_run.grade or "
                   "guidance_table_run.grade). numeric_exact counts values and directions; exact adds that "
                   "source's citation rules.",
        "primary": "Case-level numeric_exact by majority of the three repeats; paired exact two-sided McNemar "
                   "on veto vs extract and veto vs astra. Call-level rates and false vetoes are reported alongside.",
        "limitation": "The veto rules were written after reading the archived replies of these 24 cases and the "
                      "extract verifier was developed on many of them. Fresh samples test stability, not "
                      "generalization to new issuers.",
        "code_sha256": code_hashes(), "cases_sha256": b.equal.digest(cases),
        "requests_sha256": b.equal.digest(requests),
    }
    root.mkdir(parents=True, exist_ok=True)
    for name, value in (("cases.json", cases), ("requests.json", requests), ("protocol.json", protocol)):
        b.equal.journal.atomic(root / name, value)
    return protocol


def validate(call, payload, response):
    schema = ytd.Direct if call == "astra" else b.Extraction
    return {"raw": schema.model_validate(response).model_dump(mode="json")}


def run(root, stop):
    cases = json.loads((root / "cases.json").read_text())
    requests = json.loads((root / "requests.json").read_text())
    for repeat in range(1, REPEATS + 1):
        for index, (key, entry) in enumerate(cases.items()):
            for call in (CALLS if (repeat + index) % 2 else CALLS[::-1]):
                name = f"{key}~r{repeat}"
                for attempt_key in (name, name + "~retry"):
                    if stop.is_set():
                        return
                    if attempt_key.endswith("~retry"):
                        previous = b.latest(root, name, call)
                        if not previous or previous.get("reason") not in b.equal.AVAILABILITY_ERRORS:
                            break
                        if not b.capacity_pause(root, b.equal.queue_job(root, name, call), previous, stop):
                            return
                    job = b.equal.queue_job(root, attempt_key, call)
                    deadline = monotonic() + b.equal.journal.budget(1, 1, b.TIMEOUT)
                    result = b.equal.attempt(root, job, entry, requests[key][call], stop, deadline, b.TIMEOUT,
                                             transform=validate, model=b.equal.hypothesis.MODEL)
                    print(attempt_key, call, result["status"], result.get("reason") or "", flush=True)
                    if result.get("reason") not in b.equal.AVAILABILITY_ERRORS:
                        break
                    if attempt_key.endswith("~retry"):
                        return


def compare(rows, left, right, key):
    wins = sum(row["arms"][left][key] and not row["arms"][right][key] for row in rows)
    losses = sum(row["arms"][right][key] and not row["arms"][left][key] for row in rows)
    return {f"{left}_only": wins, f"{right}_only": losses, "p_two_sided": exact_sign_test(wins, losses)}


def report(root=RERUN):
    protocol = json.loads((root / "protocol.json").read_text())
    cases = json.loads((root / "cases.json").read_text())
    calls, majority, failed = [], [], []
    for key, entry in cases.items():
        row = entry["row"]
        case = b.Case.model_validate(row["case"])
        blocks = b.case_blocks(case)
        samples = []
        for repeat in range(1, REPEATS + 1):
            replies = {}
            for call in CALLS:
                record = b.latest(root, f"{key}~r{repeat}", call) or {"status": "not_started"}
                if record.get("status") == "completed":
                    replies[call] = record["raw"]
                else:
                    failed.append({"case": key, "repeat": repeat, "call": call, "status": record.get("status"),
                                   "reason": record.get("reason")})
            scored = replay_case(entry["source"], row, replies.get("astra"), replies.get("extract"), blocks)
            samples.append(scored | {"repeat": repeat, "key": key})
        calls.extend(samples)
        voted = {arm: {field: sum(sample["arms"][arm][field] for sample in samples) * 2 > REPEATS
                       for field in ("exact", "numeric_exact", "false_adjustment", "false_abstention")}
                 for arm in ARMS}
        majority.append({field: samples[0][field] for field in ("source", "case", "ticker", "split", "negative")} |
                        {"key": key, "arms": voted,
                         "veto_repeats": sum(bool(sample["vetoed_items"]) for sample in samples),
                         "per_repeat": {arm: [sample["arms"][arm]["numeric_exact"] for sample in samples]
                                        for arm in ARMS}})

    def totals(rows):
        return {arm: {field: sum(row["arms"][arm][field] for row in rows)
                      for field in ("exact", "numeric_exact", "false_adjustment", "false_abstention")}
                | {"n": len(rows)} for arm in ARMS}

    pairs = (("veto", "extract"), ("veto", "astra"), ("extract", "astra"))
    summary = {
        "protocol_sealed_at": protocol["sealed_at"],
        "changed_since_seal": [path for path, digest in code_hashes().items()
                               if protocol["code_sha256"].get(path) != digest],
        "failed_calls": failed,
        "calls": totals(calls),
        "cases_majority": totals(majority),
        "paired_majority": {f"{left}_vs_{right}": {key: compare(majority, left, right, key)
                                                   for key in ("numeric_exact", "exact")}
                            for left, right in pairs},
        "paired_calls": {f"{left}_vs_{right}": compare(calls, left, right, "numeric_exact") for left, right in pairs},
        "false_vetoes": [{"case": row["key"], "repeat": row["repeat"], "items": row["vetoed_items"]}
                         for row in calls if row["vetoed_items"] and not row["negative"]],
        "by_source": {source: totals([row for row in majority if row["source"] == source]) for source in SOURCES},
        "cases": majority,
        "samples": [{key: row[key] for key in ("key", "repeat", "vetoed_items", "vetoes")} |
                    {"arms": {arm: {field: row["arms"][arm][field] for field in
                                    ("numeric_exact", "exact", "false_adjustment", "false_abstention", "answers")}
                              for arm in ARMS}} for row in calls],
    }
    b.equal.journal.atomic(root / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("replay", "seal", "run", "report"), required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.phase == "replay":
        summary = replay(args.out or OUT)
        for source, splits in summary["by_source"].items():
            for split, result in splits.items():
                print(source, split, {arm: (m["exact"], m["numeric_exact"], m["false_adjustments"],
                                            m["false_abstentions"]) for arm, m in result["metrics"].items()})
        print("all", json.dumps({key: summary["all"][key] for key in ("veto_vs_astra", "vetoed_cases",
                                                                       "false_vetoes")}))
        return
    root = args.out or RERUN
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with b.equal.journal.exclusive(root):
        if args.phase == "seal":
            print(seal(root)["sealed_at"], flush=True)
        elif args.phase == "run":
            run(root, stop)
        else:
            summary = report(root)
            print(json.dumps({key: summary[key] for key in ("changed_since_seal", "calls", "cases_majority",
                                                             "paired_majority", "false_vetoes")}, indent=1))


if __name__ == "__main__":
    main()
