"""Translate hypothesis cards into stance playbooks with one fixed model.

The decomposer only translates. It sees the card's seven fields, the event date, the issuer and the
issuer's reporting calendar as public at the cutoff. It does not see the arm or the backbone, and it
does not forecast: it states the direction the card claims, and the code turns that direction into
fixed zone probabilities. Bounds come from the card when the card gives a number, and from a default
band otherwise.

Three checks run in code, with no model involved:

- every signpost quotes the card verbatim (ignoring whitespace);
- the signpost fits the resolver's schema;
- at least one signpost is marked as carrying the card's core claim, otherwise the playbook is
  recorded with `core_covered: false`.

A card that fails the first two gets one more attempt with the errors listed. After that it is
recorded as `invalid`.

    python -m research.stance_decompose sample --n 20
    SEC_USER_AGENT="Name contact@example.com" python -m research.stance_decompose fetch --study holdout
    python -m research.stance_decompose run --cards sample.json --max-calls 40
    python -m research.stance_decompose playbooks --cards sample.json --out playbooks.json
    python -m research.stance_decompose spend
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationError, model_validator

from research import economic_eval as ev
from research import stance_playbook as sp
from research_app.schema import Nonempty, Schema

MODEL = "claude-sonnet-5-5"
OUTPUT = Path("output/stance-playbook/decompose")
ATTEMPTS = 2
# direction the card states -> (p_below, p_within, p_above). A rule, not a forecast.
DIRECTIONS = {"up": (.2, .3, .5), "down": (.5, .3, .2), "not_down": (.2, .4, .4), "not_up": (.4, .4, .2),
              "flat": (.25, .5, .25)}
FLOW_BAND, BALANCE_BAND = .05, .02      # default relative bands; share counts take the balance band
ABSTAIN = ("non_financial_event", "no_standard_concept", "company_defined_metric", "segment_only",
           "direction_unstated", "outside_horizon", "other")
# study -> folder -> arms. Later folders repeat earlier arms as copies, so each arm is read from one place.
STUDIES = {"dev72": {"dev72": ("N", "A1"), "dev72-synthesis": ("A1x",), "dev72-control": ("Nx",)},
           "holdout": {"holdout": ("N", "A1"), "holdout-confirm": ("A1x", "Nx")}}

INSTRUCTION = """你是財報查核翻譯員。下面有一張營運假說卡。你的工作是把卡片已經寫出的主張，翻譯成可以用發行人 SEC 財報（XBRL 合併報表科目）自動結算的路標。你只翻譯，不預測，也不補充卡片沒有寫的主張。

規則：
1. 每個路標對應卡片裡一句說到「某個財報數字在某一期會怎樣」的話。`source_text` 必須是卡片原文的連續片段，一字不改地複製，不能用刪節號拼接。
2. `metric` 只能用下方清單的名稱，或用 " + "、" - " 連接同單位的名稱（例如 "revenue - interest_expense"）。清單裡找不到對應科目就不要硬套。
3. `period_end` 是該期的結束日。請對照「發行人申報日曆」推出會計期間，發行人的會計年度不一定是曆年。期間必須在事件日之後才申報。`duration`：流量科目用 quarter、half、nine_months 或 year，餘額科目用 instant。
4. `baseline`：卡片說「比上一季」用 prior_period，「比去年同期」用 year_ago，卡片沒說比較對象時用 prior_period（half、nine_months 只能用 year_ago）。
5. `direction` 是卡片主張的方向：up、down、not_down（不會下降）、not_up（不會上升）、flat（持平）。寫卡片的主張，不是你的判斷。
6. `band` 與界線：
   - 卡片有寫幅度或門檻時才填 `lower`、`upper`，並把 `magnitude_from_card` 設為 true。relative 是相對基準的變動比例（0.1 代表 +10%），change 是變動金額（原始單位，美元或股數），level 是數值本身。
   - 卡片只有方向時，`band` 用 relative，`lower`、`upper` 填 null，`magnitude_from_card` 設為 false。
   - 優先用 relative 或 change。只有卡片給的是絕對門檻、而且沒有可比的基準時才用 level。
7. `stance_below`、`stance_within`、`stance_above`：結果落在界線以下、之間、以上時，支持多方（bull）、中性（base）還是空方（bear）。依卡片自己的說法，站在持有該公司股票的人的角度。
8. `carries_core`：這個路標是否直接檢驗卡片的核心機制，而不是旁枝的數字。
9. 最多三個路標，挑最直接檢驗核心主張的。
10. 以下情況請棄權，`signposts` 留空，並填 `abstain_category` 與 `abstain_reason`：
    - non_financial_event：主張是治理、人事、揭露文字等，不會落在財報數字上；
    - no_standard_concept：主張的數字是特定工具或附註項目，清單裡沒有對應科目；
    - company_defined_metric：主張的是公司自訂指標（非 GAAP、營運指標）；
    - segment_only：主張只落在某個部門或產品線，合併數字無法分辨；
    - direction_unstated：卡片沒有說數字會往哪個方向走；
    - outside_horizon：要檢驗的期間在事件日之前已經申報；
    - other。
    不棄權時這兩欄填 null。
11. `core_claim` 用一句話寫出卡片的核心主張。

可用科目（名稱：類型、單位）：
"""

_number = {"type": ["number", "null"]}
_stance = {"type": "string", "enum": ["bull", "base", "bear"]}
SCHEMA = ev._object(
    core_claim={"type": "string"},
    abstain_category={"type": ["string", "null"], "enum": [*ABSTAIN, None]},
    abstain_reason={"type": ["string", "null"]},
    signposts={"type": "array", "maxItems": 3, "items": ev._object(
        metric={"type": "string"}, period_end={"type": "string"},
        duration={"type": "string", "enum": ["quarter", "half", "nine_months", "year", "instant"]},
        baseline={"type": "string", "enum": ["prior_period", "year_ago", "latest_known"]},
        band={"type": "string", "enum": ["relative", "change", "level"]},
        direction={"type": "string", "enum": list(DIRECTIONS)},
        lower=_number, upper=_number, magnitude_from_card={"type": "boolean"},
        stance_below=_stance, stance_within=_stance, stance_above=_stance,
        carries_core={"type": "boolean"}, source_text={"type": "string"})})


class Draft(Schema):
    """One signpost as the decomposer writes it: a direction and optional bounds, no probabilities."""
    metric: Nonempty
    period_end: date
    duration: Literal["quarter", "half", "nine_months", "year", "instant"]
    baseline: Literal["prior_period", "year_ago", "latest_known"]
    band: Literal["relative", "change", "level"]
    direction: Literal["up", "down", "not_down", "not_up", "flat"]
    lower: float | None = None
    upper: float | None = None
    magnitude_from_card: bool
    stance_below: sp.Stance
    stance_within: sp.Stance
    stance_above: sp.Stance
    carries_core: bool
    source_text: Nonempty

    @model_validator(mode="after")
    def check(self):
        if (self.lower is None) != (self.upper is None):
            raise ValueError("give both bounds or neither")
        if self.lower is None and (self.band != "relative" or self.magnitude_from_card):
            raise ValueError("a signpost without bounds must use a relative band and magnitude_from_card false")
        return self


class Answer(Schema):
    core_claim: Nonempty
    abstain_category: Literal[ABSTAIN] | None = None
    abstain_reason: str | None = None
    signposts: list[Draft] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def check(self):
        if bool(self.signposts) == bool(self.abstain_category):
            raise ValueError("give signposts or an abstain category, not both or neither")
        return self


def squash(text: str) -> str:
    return re.sub(r"\s+", "", text)


def signpost(draft: Draft) -> sp.Signpost:
    """Fixed probabilities from the stated direction; default bounds when the card gives no magnitude."""
    lower, upper = draft.lower, draft.upper
    if lower is None:
        kind, unit, _ = sp.METRICS[sp.terms(draft.metric)[0][1]]
        upper = BALANCE_BAND if kind == "instant" or unit == "shares" else FLOW_BAND
        lower = -upper
    below, within, above = DIRECTIONS[draft.direction]
    return sp.Signpost(metric=draft.metric, period_end=draft.period_end, duration=draft.duration,
                       baseline=draft.baseline, band=draft.band, lower=lower, upper=upper,
                       p_below=below, p_within=within, p_above=above, stance_below=draft.stance_below,
                       stance_within=draft.stance_within, stance_above=draft.stance_above,
                       source_text=draft.source_text)


def check(raw: dict, card: dict, as_of: date) -> tuple[Answer | None, list[str]]:
    """The schema, the resolver's own validation, verbatim quotes and a period after the cutoff."""
    try:
        answer = Answer.model_validate(raw)
    except ValidationError as exc:
        return None, [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()]
    text, errors = squash("\n".join(card.values())), []
    for index, draft in enumerate(answer.signposts):
        try:
            signpost(draft)
        except (ValidationError, ValueError) as exc:
            errors.append(f"signposts.{index}: {str(exc).splitlines()[-1].strip()}")
        if squash(draft.source_text) not in text:
            errors.append(f"signposts.{index}.source_text 不是卡片原文的連續片段")
        if draft.period_end <= as_of:
            errors.append(f"signposts.{index}.period_end 不在事件日之後")
    return answer, errors


def calendar(companyfacts: dict | None, as_of: date, count: int = 5) -> list[dict]:
    """The issuer's last periodic reports public at the cutoff: form, fiscal label, period end, filing date."""
    filings = {}
    for concept in (companyfacts or {}).get("facts", {}).get("us-gaap", {}).values():
        for rows in concept.get("units", {}).values():
            for row in rows:
                if row.get("form") in ("10-Q", "10-K") and row.get("filed", "9") <= as_of.isoformat():
                    seen = filings.setdefault(row["accn"], {"form": row["form"], "filed": row["filed"],
                                                            "fiscal": f"FY{row.get('fy')} {row.get('fp')}",
                                                            "period_end": row["end"]})
                    seen["period_end"] = max(seen["period_end"], row["end"])
    return sorted(filings.values(), key=lambda f: f["filed"])[-count:]


def prompt(card: dict, event: dict, reports: list[dict], errors: list[str] = ()) -> str:
    metrics = "\n".join(f"- {name}：{'餘額' if kind == 'instant' else '流量'}，{unit}"
                        for name, (kind, unit, _) in sp.METRICS.items())
    data = {"issuer": event["target"], "event_date": event["date"], "issuer_reporting_calendar": reports,
            "card": card}
    retry = ("\n\n上一次的輸出有以下問題，請修正後重新輸出完整結果：\n" + "\n".join(f"- {e}" for e in errors)) if errors else ""
    return INSTRUCTION + metrics + retry + ev.SUFFIX + json.dumps(data, ensure_ascii=False)


def card_path(root: Path, ref: str) -> Path:
    folder, name = ref.split("/")
    return root / ev.OUTPUT / folder / "cards" / f"{name}.json"


def key(ref: str, attempt: int) -> str:
    return f"{ref.replace('/', '--')}-{attempt}"


def decompose(store: ev.Store, root: Path, ref: str, event: dict, cache: Path, model: str = MODEL) -> dict:
    """One playbook record for one card; attempts already on disk are reused, not repeated."""
    card = json.loads(card_path(root, ref).read_text())["card"]
    as_of = date.fromisoformat(event["date"])
    if not card:        # the generator produced nothing for this cell
        return {"card": ref, "event": event["id"], "cik": event["cik"], "as_of": event["date"],
                "attempts": 0, "errors": [], "status": "no_card"}
    facts = sp.cache_path(cache, event["cik"])
    reports = calendar(json.loads(facts.read_text()) if facts.exists() else None, as_of)
    answer, errors = None, []
    for attempt in range(ATTEMPTS):
        raw = store.call(key(ref, attempt), model, prompt(card, event, reports, errors), SCHEMA)
        answer, errors = check(raw, card, as_of)
        if not errors:
            break
    record = {"card": ref, "event": event["id"], "cik": event["cik"], "as_of": event["date"],
              "attempts": attempt + 1, "errors": errors}
    if errors:
        return record | {"status": "invalid"}
    record |= {"core_claim": answer.core_claim}
    if answer.abstain_category:
        return record | {"status": "abstained", "abstain_category": answer.abstain_category,
                         "abstain_reason": answer.abstain_reason or answer.abstain_category}
    return record | {"status": "translated", "core_covered": any(d.carries_core for d in answer.signposts),
                     "signposts": [json.loads(signpost(d).model_dump_json()) for d in answer.signposts],
                     "notes": [{"direction": d.direction, "magnitude_from_card": d.magnitude_from_card,
                                "carries_core": d.carries_core} for d in answer.signposts]}


def playbook(record: dict) -> dict | None:
    """The resolver's input; invalid records have none."""
    base = {k: record[k] for k in ("card", "event", "cik", "as_of")}
    if record["status"] == "translated":
        return base | {"core_claim": record["core_claim"], "signposts": record["signposts"]}
    if record["status"] == "abstained":
        return base | {"core_claim": record["core_claim"],
                       "abstain_reason": f"{record['abstain_category']}: {record['abstain_reason']}"}
    return None


def all_cards(root: Path, study: str) -> list[str]:
    refs = []
    for folder, arms in STUDIES[study].items():
        for path in sorted((root / ev.OUTPUT / folder / "cards").glob("*.json")):
            if path.stem.rsplit("-", 1)[1] in arms:
                refs.append(f"{folder}/{path.stem}")
    return refs


def sample(root: Path, study: str, count: int, seed: str, anchor: str = "Opus-A1x", anchors: int = 8) -> list[str]:
    """A seeded draw: some cards from the hand-translated pilot arm, the rest across arms and backbones."""
    refs = all_cards(root, study)
    rng = random.Random(seed)
    pilot = [r for r in refs if r.endswith(anchor)]
    first = rng.sample(pilot, min(anchors, len(pilot)))
    rest = [r for r in refs if not r.endswith(anchor)]
    return sorted(first + rng.sample(rest, count - len(first)))


def spend(out: Path) -> dict:
    costs = [ev.usd(c["receipt"], c["model"]) for c in
             (json.loads(p.read_text()) for p in sorted((out / "calls").glob("*.json")))]
    cards = len({p.stem.rsplit("-", 1)[0] for p in (out / "calls").glob("*.json")})
    return {"calls": len(costs), "cards": cards, "usd": round(sum(costs), 4),
            "usd_per_card": round(sum(costs) / cards, 4) if cards else None}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("sample", "fetch", "run", "playbooks", "spend"))
    parser.add_argument("--study", default="dev72", choices=tuple(STUDIES))
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--events-root", type=Path, help="where the study's events are sealed; default --root")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--cache", type=Path, default=sp.CACHE)
    parser.add_argument("--cards", type=Path, help="a JSON list of card references; default is every card")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--n", type=int, default=20)
    parser.add_argument("--seed", default="stance-decompose-v1")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    out = args.output / args.study
    if args.command == "sample":
        print(json.dumps(sample(args.root, args.study, args.n, args.seed), indent=1))
        return
    if args.command == "spend":
        print(json.dumps(spend(out), indent=1))
        return
    refs = json.loads(args.cards.read_text()) if args.cards else all_cards(args.root, args.study)
    events = {e["id"]: e for e in ev.load_events(args.events_root or args.root, args.study)[0]}
    if args.command == "fetch":     # every issuer, so the decomposer sees each reporting calendar
        books = [sp.Playbook(card="-", event=e["id"], cik=e["cik"], as_of=e["date"], core_claim="-",
                             signposts=[sp.Signpost(metric="cash", period_end=e["date"], duration="instant",
                                                    baseline="prior_period", band="relative", lower=0, upper=0,
                                                    p_below=0, p_within=1, p_above=0, stance_below="base",
                                                    stance_within="base", stance_above="base", source_text="-")])
                 for e in events.values()]
        print(json.dumps({"fetched": sp.fetch(books, args.cache, os.environ.get("SEC_USER_AGENT", ""))}))
        return
    store = ev.Store(out, transport=ev.route, max_calls=args.max_calls)
    (out / "playbooks").mkdir(exist_ok=True)

    def one(_, ref: str) -> None:
        event = events[ref.split("/")[1].split("-")[0]]
        try:
            store.write(f"playbooks/{ref.replace('/', '--')}.json",
                        decompose(store, args.root, ref, event, args.cache, args.model))
        except Exception:
            pass  # logged in the ledger; a later run retries it

    if args.command == "run":
        seed = hashlib.sha256(args.seed.encode()).hexdigest()
        ev.dispatch(store, one, [(ref,) for ref in refs], args.workers, seed)
        print(json.dumps(spend(out), indent=1))
    records = [r for r in (store.read(f"playbooks/{ref.replace('/', '--')}.json") for ref in refs) if r]
    counts = {s: sum(r["status"] == s for r in records) for s in ("translated", "abstained", "invalid", "no_card")}
    print(json.dumps({"cards": len(refs), "done": len(records), **counts}, indent=1))
    if args.command == "playbooks":
        books = [b for b in map(playbook, records) if b]
        [sp.Playbook.model_validate(b) for b in books]
        args.out.write_text(json.dumps({"description": f"Decomposed by {args.model}; probabilities follow the "
                                        "fixed direction rule in research/stance_decompose.py.",
                                        "playbooks": books}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
