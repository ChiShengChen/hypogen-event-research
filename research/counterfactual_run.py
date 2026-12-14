"""Counterfactual research CLI. 'plan' never opens the evidence directory."""
from __future__ import annotations

import argparse
import json
import re
from datetime import timedelta
from pathlib import Path

from pydantic import AwareDatetime, model_validator

from research import counterfactual as cf
from research import economic_eval as ev
from research import economic_eval_cohort as cohort
from research import economic_eval_revise_v3 as nr3
from research import economic_eval_revise_v4 as nr4
from research_app.research import build_context
from research_app.schema import Document, Event, Nonempty, Schema


class Submission(Schema):
    id: cf.Key
    source: Nonempty
    published_at: AwareDatetime
    obtained_at: AwareDatetime

    @model_validator(mode="after")
    def check_dates(self):
        if self.published_at > self.obtained_at:
            raise ValueError("obtained before publication")
        return self


def unpack(data: bytes, meta: Submission, event: Event) -> list[Document]:
    """Separate offline input path. Preserve the primary filing and textual exhibits in full."""
    if meta.obtained_at > event.as_of:
        return []
    docs = []
    for i, part in enumerate(re.findall(rb"<DOCUMENT>(.*?)</DOCUMENT>", data, re.S | re.I)):
        tag = re.search(rb"<TYPE>\s*([^\s<]+)", part, re.I)
        name = re.search(rb"<FILENAME>\s*([^\s<]+)", part, re.I)
        body = re.search(rb"<TEXT>(.*?)</TEXT>", part, re.S | re.I)
        if not (tag and name and body):
            continue
        form, filename = tag[1].decode("ascii", "replace").upper(), name[1].decode("ascii", "replace")
        if not (form in {"8-K", "8-K/A", "6-K", "6-K/A"} or form.startswith("EX-")):
            continue
        if not filename.lower().endswith((".htm", ".html", ".txt")):
            continue
        text = cohort.text_of(body[1])
        if text:
            docs.append(Document(id=f"{meta.id}-{i}", source=f"{meta.source}#{filename}",
                                 published_at=meta.published_at, obtained_at=meta.obtained_at,
                                 kind="disclosure", paragraphs={"1": text}))
    if not docs:
        raise ValueError("no supported text in SEC submission")
    return docs


def write_once(path: Path, data: dict):
    if path.exists():
        if json.loads(path.read_text()) != data:
            raise ValueError(f"{path} differs from current inputs; choose a new run folder")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")


def prepare(case: cf.Case, out: Path) -> dict:
    sealed = cf.plan(case)
    write_once(out / "case.json", case.model_dump(mode="json"))
    write_once(out / "plan.json", sealed)
    return sealed


def settle(out: Path, evidence: Path) -> dict:
    case = cf.Case.model_validate_json((out / "case.json").read_text())
    sealed = json.loads((out / "plan.json").read_text())
    if sealed != cf.plan(case):
        raise ValueError("plan mismatch")
    key = sealed["selected"]
    reading = None
    if key:
        path = evidence / f"{key}.json"
        if path.is_file():
            reading = cf.Reading.model_validate_json(path.read_text())
    result = cf.update(case, sealed, reading)
    record = {"result": result, "card": cf.card(case, sealed, result),
              "reading": reading.model_dump(mode="json") if result["reference"] else None}
    write_once(out / "resolution.json", record)
    return record


# An optional paid arm uses the same Store, two isolated calls and the Nr4 review checks.
# The fixed draft and finance trace remain available even when the second call is rejected.
STR = {"type": "string"}
DRAFT_SCHEMA = ev._object(**{k: STR for k in ev.FIELDS}, rival=STR, distinguishing_observation=STR,
                          known_fact_ids={"type": "array", "items": STR})
PROPOSE = (
    "你是事件研究員。寫一項原文尚未解答的假說，用繁體中文。固定公司、期間、幣別、增量目標與比較基準。"
    "把已披露事實或預估放入 baseline，別將其當作發現。給一個有實際營運環節的機制，一個同樣合理的 rival，"
    "以及兩者會得到不同結果的 distinguishing_observation。使用指定的查核問題，先說什麼結果會改判。"
    "不得把情境假設當事實。known_fact_ids 只填用到的原文段落 id。"
    "若事件或資料不足，明說缺項，不能捏造付款、訂單或使用額度。"
)
REVIEW = (
    "\n補充規則：保留研究目標與基準。依查得的原文檢驗機制和 rival，"
    "若沒有直接數值，保留未決原因。不可因一般代理量上升就斷言因果。"
    "財務試算由程式另列，定稿只用原始披露的數字。"
)

DISCOVERY = (
    "從截至當時可見的文件選出最值得研究的經濟問題。用繁體中文。"
    "先找文件已明說的事實，列出所用段落 reference 及逐字引文 quote。"
    "針對公告尚未回答的問題，選一個適合的公式、同期間的基準與兩個競爭解釋。"
    "問題應提出會翻轉結論的單一變數，以及什麼文件能查核該變數。不得捏造門檻或交易。"
    "若三種公式都不適用、缺少具體事件或無法確認口徑，選 abstain 並交代缺口。"
    "quantity_unit 是數量單位，借款用 principal。currency 為三碼大寫幣別代碼。"
)
DISCOVERY_SCHEMA = ev._object(
    kind={"type": "string", "enum": [*cf.VARIABLES, "abstain"]},
    evidence={"type": "array", "items": ev._object(reference=STR, quote=STR)},
    period=STR, baseline=STR, currency=STR, quantity_unit=STR, driver=STR,
    mechanism=STR, rival=STR, public_check=STR, gap=STR,
)


def discover(event: Event, out: Path, backbone: str, store: ev.Store) -> dict:
    """Generate a symbolic case from available documents. No guessed prices, priors or search costs."""
    documents = [d for d in event.documents if cf.visible(event, d) and d.kind == "disclosure"]
    if not documents or not event.research_target:
        record = {"status": "abstain", "gap": "缺少可見的公告或發行人"}
        write_once(out / "discovery.json", record)
        return record
    # Do not carry forward unfiltered case fields or future versions into the research packet.
    snapshot = Event(event_text=event.event_text, as_of=event.as_of, research_target=event.research_target,
                     research_horizon=event.research_horizon, documents=documents)
    passages = {p["id"]: p["quote"] for p in build_context(snapshot)["evidence"]}
    data = {"question": snapshot.event_text, "issuer": snapshot.research_target,
            "as_of": snapshot.as_of.isoformat(), "horizon": snapshot.research_horizon, "documents": passages,
            "formulae": {k: {"target": v[0], "formula": v[3], "drivers": cf.VARIABLES[k]}
                         for k, v in cf.MECHANISMS.items()}}
    prompt = DISCOVERY + ev.SUFFIX + json.dumps(data, ensure_ascii=False)
    model = ev.MODELS[backbone]
    key = cf.digest({"model": model, "prompt": prompt, "schema": DISCOVERY_SCHEMA})
    proposal = store.call(key, model, prompt, DISCOVERY_SCHEMA)
    kind = proposal["kind"]
    for item in proposal["evidence"]:
        if not item["quote"].strip() or item["quote"] not in passages.get(item["reference"], ""):
            raise ValueError("unverified source quote")
    record = {"proposal": proposal, "model": model, "call": key, "requires_human_review": True}
    if kind == "abstain":
        if not proposal["gap"].strip():
            raise ValueError("abstention needs a reason")
        record["status"] = "abstain"
    else:
        if not proposal["evidence"] or proposal["driver"] not in cf.VARIABLES[kind]:
            raise ValueError("missing evidence or incorrect driver")
        if any(not proposal[k].strip() for k in ("mechanism", "rival", "public_check")) or (
                proposal["mechanism"].strip() == proposal["rival"].strip()):
            raise ValueError("two distinct mechanisms and a public check required")
        case = cf.Case(id=key[:16], event=snapshot, kind=kind, period=proposal["period"],
                       baseline=proposal["baseline"], currency=proposal["currency"],
                       quantity_unit=proposal["quantity_unit"], inputs={}, queries=[], budget=0,
                       synthetic=any(d.synthetic for d in documents))
        record["status"] = "symbolic"
        record["plan"] = prepare(case, out)
    write_once(out / "discovery.json", record)
    return record


def generate(case: cf.Case, out: Path, evidence: Path, backbone: str, store: ev.Store) -> dict:
    """Open only the selected answer, after the first model call. Never replace the numerical record."""
    sealed = prepare(case, out)
    model = ev.MODELS[backbone]
    ctx = build_context(case.event)
    passages = ctx["evidence"]
    first = {"event": case.event.event_text, "issuer": case.event.research_target,
             "as_of": ctx["as_of"], "period": case.period, "baseline": case.baseline, "currency": case.currency,
             "evidence": passages, "drivers": cf.VARIABLES[case.kind], "plan": sealed,
             "assumptions": sealed["before"]["assumed"], "synthetic": case.synthetic}
    prompt = PROPOSE + ev.SUFFIX + json.dumps(first, ensure_ascii=False)
    token = cf.digest({"model": model, "prompt": prompt, "schema": DRAFT_SCHEMA})
    initial = store.call(f"{token}-draft", model, prompt, DRAFT_SCHEMA)
    cited = set(initial["known_fact_ids"])
    if not cited <= {item["id"] for item in passages} or (passages and not cited):
        raise ValueError("draft must cite visible paragraphs")
    if not all(initial[key].strip() for key in ("mechanism", "rival", "distinguishing_observation")):
        raise ValueError("missing contrast or observation")
    draft = {field: initial[field] for field in ev.FIELDS}
    trace = settle(out, evidence)
    reading = trace["reading"]
    if reading:
        doc = reading["document"]
        # Deliberately pass only the cited paragraph, with its measured quality.
        passages = passages + [{"id": trace["result"]["reference"], "source": doc["source"],
                                "quote": doc["paragraphs"][reading["paragraph"]], "quality": reading["quality"]}]
    audit_text = "\n".join(p["quote"] for p in passages)
    row = {"target": case.event.research_target}
    seen = (audit_text, case.event.as_of.date(), case.event.as_of.date() + timedelta(days=ev.HORIZON_DAYS))
    flagged = nr3.untraceable(draft, row, seen)
    second = first | {"evidence": passages, "draft": draft, "rival": initial["rival"],
                      "distinguishing_observation": initial["distinguishing_observation"],
                      "flagged_numbers": flagged, "calculation": trace["result"]}
    prompt = nr4.PROMPT + REVIEW + ev.SUFFIX + json.dumps(second, ensure_ascii=False)
    key = cf.digest({"model": model, "prompt": prompt, "schema": nr4.SCHEMA})
    answer = store.call(f"{key}-review", model, prompt, nr4.SCHEMA)
    final, issues, left = nr4.check(answer, draft, row, seen)
    if left:
        raise ValueError(f"untraceable numbers remain: {left}")
    record = {"card": final, "draft": initial, "issues": issues, "model": model, "plan_sha256": cf.digest(sealed),
              "calculation": trace["result"], "requires_human_review": True}
    write_once(out / "model-card.json", record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "resolve", "generate", "unpack", "discover"):
        p = sub.add_parser(name)
        p.add_argument("--out", required=True, type=Path)
        if name in {"plan", "generate"}:
            p.add_argument("--case", required=True, type=Path)
        if name in {"resolve", "generate"}:
            p.add_argument("--evidence", required=True, type=Path)
        if name in {"generate", "discover"}:
            p.add_argument("--backbone", required=True, choices=ev.MODELS)
        if name in {"unpack", "discover"}:
            p.add_argument("--event", required=True, type=Path)
        if name == "unpack":
            p.add_argument("--meta", required=True, type=Path)
            p.add_argument("--submission", required=True, type=Path)
    args = parser.parse_args()
    if args.cmd == "resolve":
        record = settle(args.out, args.evidence)
    elif args.cmd == "discover":
        event = Event.model_validate_json(args.event.read_text())
        record = discover(event, args.out, args.backbone, ev.Store(args.out, max_calls=1))
    elif args.cmd == "unpack":
        event = Event.model_validate_json(args.event.read_text())
        meta = Submission.model_validate_json(args.meta.read_text())
        docs = unpack(args.submission.read_bytes(), meta, event)
        record = Event.model_validate(event.model_dump() | {"documents": event.documents + docs}).model_dump(mode="json")
        write_once(args.out, record)
    else:
        case = cf.Case.model_validate_json(args.case.read_text())
        if args.cmd == "plan":
            record = prepare(case, args.out)
        else:
            record = generate(case, args.out, args.evidence, args.backbone, ev.Store(args.out, max_calls=2))
    print(json.dumps(record, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
