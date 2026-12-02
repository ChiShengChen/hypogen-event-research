"""Test the published veto and extraction rules on independent archived issuers."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import signal
from threading import Event
from time import monotonic

from pydantic import model_validator

from benchmarks import guidance_arithmetic as arithmetic
from benchmarks import guidance_harness as harness
from benchmarks import guidance_veto
from benchmarks import guidance_veto_run as veto
from benchmarks import guidance_ytd_run as ytd

RUNNER = arithmetic.equal
OUT = Path("output/guidance-veto-holdout")
SOURCES = Path("research/operand-faithfulness")
DOCS = Path("docs/guidance-veto")
ARMS = ("astra", "veto", "extract")
CALLS = ("astra", "extract")
WORKERS = 4
FIELDS = dict(zip(("prior_q4", "latest_q4", "change", "direction"),
                  ("implied_remainder_prior", "implied_remainder_new", "implied_remainder_change", "implied_remainder")))
ROLES = {"prior_annual": "prior", "prior_q3": "prior_interim", "prior_ytd": "prior_reported_in_period",
         "latest_annual": "new", "latest_ytd": "reported_in_period"}
WINDOWS = {"dt": ("2024-09-30", "2024-12-31"), "yext": ("2024-07-31", "2024-10-31"),
           "aap": ("2024-07-13", "2024-10-05"), "chwy": ("2024-07-28", "2024-10-27"),
           "wsm": ("2024-07-28", "2024-10-27")}
STANDARD_WINDOW = ("2024-06-30", "2024-09-30")
DIRECT = arithmetic.DIRECT + (
    " Cite every original operand used in figures_used with its exact document ID, block ID and quote. "
    "Use labels new (latest full-year outlook), prior (previous full-year outlook), prior_interim (previous "
    "Q3 outlook), reported_in_period (latest Q1–Q3 cumulative revenue), or prior_reported_in_period "
    "(previous Q1–Q2 cumulative revenue). For a table include the exact scale heading and, when needed, "
    "a contiguous span from the heading to a currency-marked amount in the same table. For each independently "
    "answerable question give the amount in unscaled USD; retain a known absolute answer if only the other "
    "side is unknown. For an unsupported item give unknown and explain the specific missing evidence. "
    "Treat each indexed page or section as a continuous part of the issuer's release."
)


class IndependentCase(arithmetic.Case):
    @model_validator(mode="after")
    def check_case(self):
        # The legacy case validator requires both vintages for every answer, including absolute values.
        if self.items != list(FIELDS.values()) or self.event_at > self.as_of or len(self.documents) != 2:
            raise ValueError("須為四項兩期點時問題")
        for document in self.documents:
            arithmetic.source_url(document.source_url)
            if not document.published_at <= document.obtained_at <= self.as_of:
                raise ValueError(f"尚未可得的公告 {document.id}")
        for item in self.items:
            missing = set(guidance_veto.DEPENDS[item]) - self.figures.keys()
            if bool(missing) != (item in self.undetermined):
                raise ValueError(f"人工定位與可答欄位不符：{item}")
        return self


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def frozen_code():
    current = veto.code_hashes()
    original = read(DOCS / "rerun-summary.json")["protocol"]["code_sha256"]
    if current != original:
        raise ValueError("否決或擷取器與 PR #1 已發布的封存版本不同")
    return current


def archive(root, key, vintage, doc):
    name = f"{key}-{vintage}"
    pages = {}
    for line in doc["lines"]:
        pages.setdefault(line["page"], []).append(line["text"])
    path = root / "filings" / f"{name}.pages.txt"
    body = "\n\n".join(f"[PDF page {page}]\n" + "\n".join(lines) for page, lines in pages.items()) + "\n"
    path.write_text(body)
    return arithmetic.ArchivedDocument(id=name, path=str(path.relative_to(arithmetic.ROOT)), sha256=digest(path),
                                       source_url=doc["url"], content_type="text/plain",
                                       published_at=doc["date"], obtained_at=doc["date"])


def independently_expected(row):
    amounts = {}
    for role, cells in row["gold"].items():
        if not cells:
            continue
        alternatives = {tuple(map(Decimal, cell["amounts"])) for cell in cells}
        if len(alternatives) != 1:
            raise ValueError(f"{row['id']}/{role} 的等價引文金額不一致")
        values, = alternatives
        amounts[role] = sum(values) / len(values)
    prior_roles = ("prior_annual", "prior_q3", "prior_ytd")
    latest_roles = ("latest_annual", "latest_ytd")
    first = amounts["prior_annual"] - amounts["prior_q3"] - amounts["prior_ytd"] if set(prior_roles) <= amounts.keys() else None
    latest = amounts["latest_annual"] - amounts["latest_ytd"] if set(latest_roles) <= amounts.keys() else None
    delta = latest - first if latest is not None and first is not None else None
    direction = None if delta is None else "raised" if delta > 0 else "lowered" if delta < 0 else "unchanged"
    verified = dict(zip(FIELDS, (first, latest, delta, direction)))
    source = {key: Decimal(value) if value is not None and key != "direction" else value
              for key, value in row["expected"].items()}
    if verified != source:
        raise ValueError(f"{row['id']} 重算與來源封存答案不同")
    return {item: "unknown" if verified[key] is None else str(verified[key]) for key, item in FIELDS.items()}


def reference_figures(row, documents, blocks):
    figures = {}
    for original, cells in row["gold"].items():
        document = documents[original.split("_", 1)[0]]
        refs = []
        for cell in cells:
            page, number = map(int, cell["at"].split(":"))
            source = next(line["text"] for line in row["docs"][original.split("_", 1)[0]]["lines"]
                          if (line["page"], line["row"]) == (page, number))
            quote = source[cell["printed"][0]["column_start"]:cell["printed"][-1]["column_end"]]
            block = f"{document.id}:p{page:04d}"
            if not all(token["raw"] in quote for token in cell["printed"]) or arithmetic.normalize(quote) not in arithmetic.normalize(blocks[block]["text"]):
                raise ValueError(f"{row['id']}/{original} 的人工定位無法在封存轉寫核對")
            refs.append(arithmetic.FigureRef(document=document.id, block=block, quote=quote))
        if refs:
            figures[ROLES[original]] = refs[:1]
    return figures


def prepare(root):
    (root / "filings").mkdir(exist_ok=True)
    omitted = {row["case"] for row in read(DOCS / "dev-replay.json")["cases"]}
    cases, requests, sources = {}, {}, {}
    for cohort in ("full-document", "prevalence"):
        source = SOURCES / cohort / "results/cases.json"
        sources[str(source)] = digest(source)
        for key, row in read(source).items():
            if "edits" in row:
                continue
            if key in cases or key in omitted:
                raise ValueError(f"發行人重疊：{key}")
            documents = {name: archive(root, key, name, doc) for name, doc in row["docs"].items()}
            blocks = {block: value for doc in documents.values() for block, value in arithmetic.load_blocks(doc).items()}
            first, latest = documents["prior"], documents["latest"]
            if first.obtained_at >= latest.obtained_at:
                raise ValueError(f"{key} 公告順序不同")
            expected = independently_expected(row)
            fiscal = row["fiscal_year"]
            snapshot = IndependentCase(
                id=key, issuer=row["issuer"], ticker=key.upper(), split="holdout", as_of=latest.obtained_at,
                event_at=latest.published_at, currency="USD", precision=1000, style="implicit",
                labels={"period": f"fiscal {fiscal}", "interim": f"the third quarter of fiscal {fiscal}",
                        "remainder": f"the fourth quarter of fiscal {fiscal}"},
                items=list(expected), documents=list(documents.values()), figures=reference_figures(row, documents, blocks),
                undetermined={item: "Required same-scope operand absent" for item, value in expected.items() if value == "unknown"},
                trap="Validate comparable consolidated USD operands and preserve independently supported amounts.",
            )
            base = arithmetic.requests_for(snapshot, blocks)
            direct_context = json.loads(base["astra"]["prompt"].rsplit("\n\n", 1)[-1])
            extract_context = json.loads(base["harness"]["prompt"].rsplit("\n\n", 1)[-1])
            if direct_context["documents"] != extract_context["documents"]:
                raise ValueError(f"{key} 輸入證據不對等")
            requests[key] = {"astra": RUNNER.make_request(ytd.Direct, DIRECT, direct_context), "extract": base["harness"]}
            vintages = {doc.id: {"report_end": end, "fiscal_year": fiscal, "quarter": quarter}
                        for doc, end, quarter in zip((first, latest), WINDOWS.get(key, STANDARD_WINDOW), (2, 3))}
            cases[key] = {"case": snapshot.model_dump(mode="json"), "vintages": vintages, "expected": expected,
                          "missing": row["missing"], "format": row["docs"]["prior"].get("format", "pdf"), "cohort": cohort}
    if len(cases) != 14 or sum(row["expected"][FIELDS["direction"]] == "unknown" for row in cases.values()) != 4:
        raise ValueError("保留集須為 14 案，其中 4 案差額不可算")
    return cases, requests, sources


def code():
    module = Path(__file__).relative_to(arithmetic.ROOT)
    plan = DOCS / "holdout-protocol.md"
    return {**frozen_code(), str(module): digest(module), str(plan): digest(plan)}


def seal(root):
    if (root / "protocol.json").exists() or (root / "calls").exists():
        raise ValueError("此目錄已封存或開始執行")
    code_hashes = code()
    cases, requests, sources = prepare(root)
    protocol = {"sealed_at": RUNNER.journal.now(), "revision": "019d360", "model": RUNNER.hypothesis.MODEL,
                "effort": RUNNER.hypothesis.EFFORT, "max_calls": 28, "timeout_seconds": arithmetic.TIMEOUT,
                "workers": WORKERS, "search": False, "minimum_pairs": 12, "minimum_uncalculable": 3,
                "minimum_lead": 2, "code_sha256": code_hashes, "sources": sources,
                "cases_sha256": RUNNER.digest(cases), "requests_sha256": RUNNER.digest(requests)}
    for name, item in (("cases", cases), ("requests", requests), ("protocol", protocol)):
        RUNNER.journal.atomic(root / f"{name}.json", item)


def load(root):
    cases, requests, protocol = (read(root / f"{name}.json") for name in ("cases", "requests", "protocol"))
    if (RUNNER.digest(cases) != protocol["cases_sha256"] or RUNNER.digest(requests) != protocol["requests_sha256"]
            or code() != protocol["code_sha256"]):
        raise ValueError("封存時的資料或程式有變動")
    return cases, requests, protocol


def run(root, cases, requests, protocol, stop):
    deadline = monotonic() + RUNNER.journal.budget(protocol["max_calls"], WORKERS, arithmetic.TIMEOUT)

    def one_case(index_key):
        index, key = index_key
        for arm in (CALLS if index % 2 == 0 else CALLS[::-1]):
            if stop.is_set():
                break
            job = RUNNER.queue_job(root, key, arm)
            call = RUNNER.attempt(root, job, cases[key], requests[key][arm], stop, deadline, arithmetic.TIMEOUT,
                                  transform=veto.validate, model=protocol["model"])
            print(f"{key} {arm} {call.get('status')} {call.get('reason', '')}", flush=True)
            if call.get("reason") in RUNNER.AVAILABILITY_ERRORS | {"cli_exit"}:
                stop.set()

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        list(pool.map(one_case, enumerate(cases)))


def score(expected, values):
    items = {}
    for item, truth in expected.items():
        raw = values.get(item, "")
        given = "unknown" if raw.strip().lower() == "unknown" else arithmetic.parse_answer(arithmetic.ITEM_KINDS[item], raw)
        gold = Decimal(truth) if truth != "unknown" and item != FIELDS["direction"] else truth
        items[item] = {"answer": raw, "expected": truth, "exact": given == gold}
    return {"items": items, "all_exact": all(row["exact"] for row in items.values()),
            "delta_exact": all(items[FIELDS[key]]["exact"] for key in ("change", "direction")),
            "false_adjustment": any(row["expected"] == "unknown" and row["answer"].strip().lower() not in {"", "unknown"}
                                    for row in items.values()),
            "false_abstention": any(row["expected"] != "unknown" and row["answer"].strip().lower() == "unknown"
                                    for row in items.values())}


def report(root, cases, protocol):
    rows, execution = {}, {}
    for key, row in cases.items():
        calls = {arm: RUNNER.receipt(root, key, arm) for arm in CALLS}
        execution[key] = {arm: {field: call.get(field) for field in ("status", "reason", "elapsed_seconds", "usage")}
                          for arm, call in calls.items()}
        if not all(call.get("status") == "completed" for call in calls.values()):
            continue
        case = IndependentCase.model_validate(row["case"])
        blocks = arithmetic.case_blocks(case)
        raw = calls["astra"]["raw"]
        post = harness.answer("veto", case, blocks, raw)
        extract = harness.answer("extract", case, blocks, calls["extract"]["raw"], row["vintages"])
        answers = {"astra": {item["item"]: item["value"] for item in raw["answers"]}, "veto": post["answers"],
                   "extract": extract["answers"]}
        arms = {arm: score(row["expected"], answers[arm]) for arm in ARMS}
        rows[key] = {"issuer": case.issuer, "format": row["format"], "cohort": row["cohort"],
                     "sources": [doc.source_url for doc in case.documents], "missing": row["missing"], "arms": arms,
                     "vetoed_items": post["vetoed_items"], "vetoes": post["vetoes"], "extract_errors": extract["errors"],
                     "correct_answers_vetoed": [item for item in post["vetoed_items"]
                                                  if arms["astra"]["items"][item]["exact"]]}
    metrics = ("all_exact", "delta_exact", "false_adjustment", "false_abstention")
    totals = {arm: {metric: sum(row["arms"][arm][metric] for row in rows.values()) for metric in metrics} for arm in ARMS}
    pairs = {}
    for other in ("astra", "extract"):
        wins = sum(row["arms"]["veto"]["all_exact"] and not row["arms"][other]["all_exact"] for row in rows.values())
        losses = sum(not row["arms"]["veto"]["all_exact"] and row["arms"][other]["all_exact"] for row in rows.values())
        pairs[other] = {"veto_only": wins, "other_only": losses, "p_two_sided": veto.exact_sign_test(wins, losses)}
    uncalculable = sum(bool(cases[key]["missing"]) for key in rows)
    harms = {key: row["correct_answers_vetoed"] for key, row in rows.items() if row["correct_answers_vetoed"]}
    gate = (len(rows) >= protocol["minimum_pairs"] and uncalculable >= protocol["minimum_uncalculable"] and not harms
            and pairs["astra"]["veto_only"] - pairs["astra"]["other_only"] >= protocol["minimum_lead"])
    summary = {"protocol": protocol, "completed_pairs": len(rows), "uncalculable_change": uncalculable, "totals": totals,
               "paired_all_exact": pairs, "correct_answers_vetoed": harms, "improvement_gate_met": gate,
               "execution": execution, "cases": rows}
    RUNNER.journal.atomic(root / "summary.json", summary)
    print(f"配對 {len(rows)}/14，差額不可算 {uncalculable}/4\n{totals}\n{pairs}\n改善門檻 {gate}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("seal", "run", "report"), required=True)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    root = args.out.resolve()
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with RUNNER.journal.exclusive(root):
        if args.phase == "seal":
            seal(root)
        else:
            cases, requests, protocol = load(root)
            if args.phase == "run":
                run(root, cases, requests, protocol, stop)
            report(root, cases, protocol)


if __name__ == "__main__":
    main()
