"""Run the restored benchmark on fixed, previously evaluated full announcements."""

import argparse
from decimal import Decimal
from pathlib import Path
import re
import signal
import subprocess
import sys
from threading import Event
from time import monotonic

import replay

HERE = replay.HERE
OUT = HERE / "results" / "bridge"
EVIDENCE = HERE.parent / "prevalence" / "results" / "cases.json"
ROLES = {"prior_annual": "prior", "prior_q3": "prior_interim", "prior_ytd": replay.YTD[0],
         "latest_annual": "new", "latest_ytd": replay.YTD[1]}
ITEMS = dict(zip(replay.MONEY_ITEMS + ("implied_remainder",), ("prior_q4", "latest_q4", "change", "direction")))
TIMEOUT = 150
MODEL = "gpt-6.2-astra"


def page_text(doc):
    pages = {}
    for record in doc["lines"]:
        pages.setdefault(record["page"], []).append(record["text"])
    return "\n\n".join(f"[Source page {page}]\n" + "\n".join(lines) for page, lines in pages.items()) + "\n"


def make_draft(bench, case):
    documents, blocks = [], {}
    for side, doc in case["docs"].items():
        identifier = f"{case['id']}-{side}"
        file = bench.ROOT / "output" / "bridge-source-text" / f"{identifier}.txt"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(page_text(doc), encoding="utf-8")
        source = bench.ArchivedDocument(id=identifier, source_url=doc["url"], sha256=replay.digest(file),
                                        path=str(file.relative_to(bench.ROOT)), content_type="text/plain",
                                        published_at=doc["date"], obtained_at=doc["date"])
        documents.append(source)
        blocks |= bench.load_blocks(source)
    return documents, blocks


def block_at(identifier, page, blocks):
    prefix = f"[source page {page}] "
    return next(key for key, block in blocks.items()
                if key.startswith(identifier + ":") and block["text"].casefold().startswith(prefix))


def quote_range(proof):
    text = proof["row"]
    first, last = proof["printed"][0], proof["printed"][-1]
    start = first["column_start"]
    before = re.search(r"\$\s*$", text[:start])
    end = last["column_end"]
    after = re.match(r"\s*(?:thousand|million|billion|[KMB]\b)", text[end:], re.I)
    return text[before.start() if before else start: end + (after.end() if after else 0)].strip()


def reference(bench, blocks, case_key, proof):
    from research_app.financial_units import declaration_factors

    identifier = f"{case_key}-{proof['vintage']}"
    block = block_at(identifier, int(proof["at"].split(":")[0]), blocks)
    quote = bench.normalize(quote_range(proof))
    expected = tuple(Decimal(proof["amounts"][i]) for i in (0, -1))
    fields = {"document": identifier, "block": block, "quote": quote}
    options = [fields, fields | {"tabular": True}]
    for anchor in proof["evidence_anchors"]:
        text = bench.normalize(anchor["text"])
        if not declaration_factors(text):
            continue
        unit_block = block_at(identifier, anchor["page"], blocks)
        page = bench.normalize(blocks[unit_block]["text"])
        tail = page[page.index(text):]
        if "$" in tail:
            options.append(fields | {"tabular": True, "unit_block": unit_block, "unit_quote": tail[:tail.index("$") + 1]})
        if declaration := re.search(r"\bin (?:thousands|millions|billions)\b", text):
            options.append(fields | {"tabular": True, "unit_block": unit_block, "unit_quote": declaration[0]})
        options.append(fields | {"tabular": True, "unit_block": unit_block, "unit_quote": text})
    for fields in options:
        ref = bench.FigureRef.model_validate(fields)
        try:
            read = bench.read_figure(ref, blocks)
        except ValueError:
            continue
        if read == expected:
            return ref
    return None


def verified_reference(bench, blocks, case_key, role, proofs):
    for proof in proofs:
        if ref := reference(bench, blocks, case_key, proof):
            return [ref]
    raise ValueError(f"No faithful legacy quotation: {case_key}/{role}")


def lock_hashes():
    files = [HERE / name for name in ("replay.py", "bridge.py", "bridge-protocol.md")]
    files.append(replay.HISTORICAL / "replay.patch")
    return {file.name: replay.digest(file) for file in files}


def seal(bench):
    if (OUT / "protocol.json").exists():
        raise ValueError("Bridge already sealed")
    sealed = {}
    for key, source in replay.read(EVIDENCE).items():
        documents, blocks = make_draft(bench, source)
        figures = {ROLES[role]: verified_reference(bench, blocks, key, role, proofs)
                   for role, proofs in source["gold"].items()}
        timestamp = source["docs"]["latest"]["date"]
        fy = source["fiscal_year"]
        case = bench.Case(id=key, issuer=source["issuer"], ticker=key.upper(), split="pilot", event_at=timestamp,
                          as_of=timestamp, documents=documents, figures=figures, precision=1000, items=list(ITEMS),
                          labels={"period": f"fiscal year {fy}", "interim": f"fiscal Q3 {fy}", "remainder": f"fiscal Q4 {fy}"},
                          style="implicit", trap="Archived Q2/Q3 announcements with reported-period operands")
        expected = bench.gold(case, blocks)
        for item, source_name in ITEMS.items():
            wanted = source["expected"][source_name]
            if expected[item] != (Decimal(wanted) if item in replay.MONEY_ITEMS else wanted):
                raise ValueError(f"Legacy bridge gold differs: {key}/{item}")
        sealed[key] = {"case": case.model_dump(mode="json"), "blocks": blocks,
                       "expected": {item: str(value) for item, value in expected.items()},
                       "requests": bench.requests_for(case, blocks)}
    replay.dump(OUT / "sealed.json", sealed)
    replay.dump(OUT / "protocol.json", {"sealed_at": bench.equal.journal.now(), "base_commit": replay.BASE,
                                        "input_sha256": replay.digest(EVIDENCE), "code_sha256": lock_hashes(),
                                        "case_and_request_sha256": replay.digest(OUT / "sealed.json"),
                                        "model": MODEL, "max_calls": 2 * len(sealed), "time_limit_seconds": TIMEOUT,
                                        "cohort": "previously scored public documents; matched comparison, not a new holdout"})
    print("Sealed comparable legacy inputs for", len(sealed), "issuers", flush=True)


def frozen():
    protocol = replay.read(OUT / "protocol.json")
    if (protocol["code_sha256"], protocol["case_and_request_sha256"], protocol["input_sha256"]) != (
        lock_hashes(), replay.digest(OUT / "sealed.json"), replay.digest(EVIDENCE)
    ):
        raise ValueError("Bridge inputs changed")
    return replay.read(OUT / "sealed.json")


def run(bench, sealed, stop):
    blocked = set(bench.equal.AVAILABILITY_ERRORS) | {"auth"}
    for index, (key, data) in enumerate(sealed.items()):
        case = bench.Case.model_validate(data["case"])
        arms = bench.ARMS if index % 2 == 0 else tuple(reversed(bench.ARMS))
        for arm in arms:
            called = OUT / "calls" / f"{key}-{arm}.json"
            if stop.is_set():
                return
            if called.exists():
                if replay.read(called).get("reason") in blocked:
                    return
                continue
            job = bench.equal.queue_job(OUT / "jobs", key, arm)
            request = data["requests"][arm]
            state = {"case": key, "arm": arm, "status": "started", "started_at": bench.equal.journal.now(),
                     "request_sha256": bench.equal.digest(request)}
            bench.equal.journal.atomic(called, state)
            result = bench.equal.attempt(OUT / "jobs", job, (case, data["blocks"]), request, stop,
                                         monotonic() + TIMEOUT + 20, TIMEOUT, transform=bench.transform, model=MODEL)
            bench.equal.journal.atomic(called, state | result)
            print(key, arm, result["status"], result.get("reason") or "", flush=True)
            if result.get("reason") in blocked:
                return


def summarize(bench, sealed):
    ledger, rows = [], []
    for key, data in sealed.items():
        case = bench.Case.model_validate(data["case"])
        gold = {item: Decimal(value) if item in replay.MONEY_ITEMS else value for item, value in data["expected"].items()}
        row = {"case": key, "issuer": case.issuer, "gold": data["expected"]}
        for arm in bench.ARMS:
            stored = OUT / "calls" / f"{key}-{arm}.json"
            receipt = replay.read(stored) if stored.exists() else {"status": "unstarted"}
            ledger.append({"case": key, "arm": arm} | {k: v for k, v in receipt.items() if k not in ("output", "answers")})
            if receipt["status"] != "completed":
                continue
            answers = receipt["answers"]
            parsed = {item: bench.parse_answer("amount", answers.get(item, "")) for item in replay.MONEY_ITEMS}
            signed = {item: str(amount - gold[item]) if amount is not None else None for item, amount in parsed.items()}
            row[arm] = {"answers": answers, "scores": bench.grade(case, gold, answers), "signed_errors_usd": signed}
            if arm == "harness":
                variants = replay.evaluate(bench, case, data["blocks"], receipt["output"], case.model_dump()["figures"], gold)
                if variants["original"]["answers"] != answers:
                    raise ValueError(f"Replayed bridge original differs: {key}")
                row["replay"] = variants
        rows.append(row)
    for name, data in (("execution", ledger), ("scores", rows)):
        replay.dump(OUT / f"{name}.json", data)
    print("Matched", sum("astra" in r and "harness" in r for r in rows), "/", len(rows), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("seal", "run", "report"))
    parser.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.inside:
        with replay.restored() as (checkout, _, _checks):
            subprocess.run([sys.executable, str(HERE / "bridge.py"), args.phase, "--inside"], cwd=checkout, check=True)
        return
    sys.path.insert(0, str(Path.cwd()))
    from benchmarks import guidance_arithmetic as bench

    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with bench.equal.journal.exclusive(OUT):
        if args.phase == "seal":
            seal(bench)
        else:
            sealed = frozen()
            if args.phase == "run":
                (OUT / "calls").mkdir(exist_ok=True)
                run(bench, sealed, stop)
            summarize(bench, sealed)


if __name__ == "__main__":
    main()
