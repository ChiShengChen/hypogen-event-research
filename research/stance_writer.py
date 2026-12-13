"""Write a stance playbook for one card with the issuer's filed numbers in view.

The fixed decomposer (research/stance_decompose.py) only translates. When a card's claim is not one of its 25
mapped concepts, it abstains. That keeps the comparison between generation arms fair, and it leaves most
cards without a playbook. This writer serves the dossier instead. It differs in two ways:

- it is shown which concepts the issuer has actually filed, with their latest values, from a wider list;
- when the card's claim is on something no concept measures, it may name the nearest filed concept as a
  proxy, and it must then say what else moves that number.

It still does not forecast. The direction is the card's, the probabilities follow the decomposer's fixed
rule, and bounds come from the card or from the default band. A record has the decomposer's shape, so the
resolver and the dossier read it unchanged.

The wider list exists only inside `vocabulary()`. Outside it the resolver and the decomposer see their own
25 concepts, so the decomposer's prompt stays what it was.

    python -m research.stance_dossier write --study dev72 --run dev72-revise-v4 --arm Nr4 --output DIR
"""
from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import date
from typing import Literal

from pydantic import Field, ValidationError, model_validator

from research import economic_eval as ev
from research import stance_decompose as sd
from research import stance_playbook as sp
from research_app.schema import Nonempty, Schema

MODEL = sd.MODEL
VERSION = "proxy-v1"
ATTEMPTS = 2
ABSTAIN = ("non_financial_event", "direction_unstated", "outside_horizon", "not_filed", "other")

# Concepts beyond the decomposer's 25: (period kind, unit, us-gaap concepts in priority order). Chosen from
# what the decomposer could not place on the dev72 cards, and kept where at least a few of the 70 cached
# issuers file them. As in stance_playbook.METRICS, a period takes the first listed concept that reports it,
# so a metric with several concepts is that issuer's main line, not a sum of them.
EXTRA = {
    "stock_issuance_proceeds": ("duration", "USD", ("ProceedsFromIssuanceOfCommonStock", "ProceedsFromIssuanceOrSaleOfEquity",
                                                    "ProceedsFromIssuanceOfPrivatePlacement")),
    "debt_proceeds": ("duration", "USD", ("ProceedsFromIssuanceOfLongTermDebt", "ProceedsFromIssuanceOfDebt",
                                          "ProceedsFromIssuanceOfSeniorLongTermDebt", "ProceedsFromNotesPayable",
                                          "ProceedsFromLinesOfCredit")),
    "debt_repayments": ("duration", "USD", ("RepaymentsOfLongTermDebt", "RepaymentsOfDebt", "RepaymentsOfNotesPayable",
                                            "RepaymentsOfLinesOfCredit")),
    "financing_cash_flow": ("duration", "USD", ("NetCashProvidedByUsedInFinancingActivities",)),
    "investing_cash_flow": ("duration", "USD", ("NetCashProvidedByUsedInInvestingActivities",)),
    "acquisitions_paid": ("duration", "USD", ("PaymentsToAcquireBusinessesNetOfCashAcquired",)),
    "dividends_paid": ("duration", "USD", ("PaymentsOfDividends", "PaymentsOfDividendsCommonStock")),
    "cost_of_revenue": ("duration", "USD", ("CostOfRevenue", "CostOfGoodsAndServicesSold")),
    "operating_expenses": ("duration", "USD", ("OperatingExpenses", "CostsAndExpenses")),
    "restructuring_charges": ("duration", "USD", ("RestructuringCharges", "RestructuringCostsAndAssetImpairmentCharges")),
    "impairment_charges": ("duration", "USD", ("AssetImpairmentCharges", "ImpairmentOfLongLivedAssetsHeldForUse",
                                               "GoodwillImpairmentLoss", "GoodwillAndIntangibleAssetImpairment")),
    "stock_compensation": ("duration", "USD", ("ShareBasedCompensation",)),
    "depreciation": ("duration", "USD", ("DepreciationDepletionAndAmortization", "DepreciationAndAmortization")),
    "pretax_income": ("duration", "USD", (
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments")),
    "income_tax": ("duration", "USD", ("IncomeTaxExpenseBenefit",)),
    "stockholders_equity": ("instant", "USD", ("StockholdersEquity",)),
    "total_liabilities": ("instant", "USD", ("Liabilities",)),
    "inventory": ("instant", "USD", ("InventoryNet",)),
    "receivables": ("instant", "USD", ("AccountsReceivableNetCurrent",)),
    "deferred_revenue": ("instant", "USD", ("ContractWithCustomerLiabilityCurrent", "DeferredRevenueCurrent",
                                            "ContractWithCustomerLiability")),
    "trust_assets": ("instant", "USD", ("AssetsHeldInTrustNoncurrent", "AssetsHeldInTrust")),
    "fhlb_bonds": ("instant", "USD", ("FederalHomeLoanBankConsolidatedObligationsBonds",)),
    "fhlb_discount_notes": ("instant", "USD", ("FederalHomeLoanBankConsolidatedObligationsDiscountNotes",)),
}

INSTRUCTION = """你是財報研究員。下面有一張營運假說卡，以及發行人在截止日已經申報過的財報科目和最新數字。你的工作是替這張卡片寫「劇本」：接下來的財報裡，哪幾個數字能分辨這個假說成立與否。寫成最多三個路標，每個路標都要能用發行人 SEC 財報（XBRL 合併報表科目）自動結算。你只整理卡片的主張，不預測，也不補充卡片沒有的主張。

規則：
1. 先找卡片自己說到「某個財報數字在某一期會怎樣」的句子，而且這個數字在下方科目清單裡。這類路標的 `origin` 填 "card"，`confound` 填 null。
2. 卡片的主張若落在清單沒有的項目上（特定工具或附註的金額、公司自訂的營運指標、比率），改用清單中與它有直接會計關係的科目代替，`origin` 填 "proxy"。例如：某份 ATM 協議的售股所得 → stock_issuance_proceeds；某筆債券的還本 → debt_repayments；重組或減損費用 → restructuring_charges、impairment_charges；出租率或銷量 → revenue；費用率 → 分子與分母各一個路標。`confound` 用一句話寫出這個科目還會受哪些與假說無關的因素影響。找不到有直接會計關係的科目就不要硬套。
3. `source_text` 必須是卡片原文的連續片段，一字不改地複製，不能用刪節號拼接。它是這個路標所檢驗（或所代替）的那句主張。
4. `metric` 只能用下方清單的名稱，或用 " + "、" - " 連接同單位的名稱。清單只列出發行人截止日前實際申報過的科目，沒列出的不能用。
5. `period_end` 是該期的結束日。請對照「發行人申報日曆」推出會計期間，發行人的會計年度不一定是曆年。期間必須在事件日之後才申報。`duration`：流量科目用 quarter、half、nine_months 或 year，餘額科目用 instant。
6. `baseline`：卡片說「比上一季」用 prior_period，「比去年同期」用 year_ago，卡片沒說比較對象時用 prior_period（half、nine_months 只能用 year_ago）。
7. `direction` 是卡片主張的方向，或卡片的主張對代替科目所隱含的方向：up、down、not_down（不會下降）、not_up（不會上升）、flat（持平）。寫卡片的主張，不是你的判斷。
8. `band` 與界線：卡片有寫幅度或門檻時才填 `lower`、`upper`，並把 `magnitude_from_card` 設為 true。relative 是相對基準的變動比例（0.1 代表 +10%），change 是變動金額（原始單位），level 是數值本身。卡片只有方向時，`band` 用 relative，`lower`、`upper` 填 null，`magnitude_from_card` 設為 false。不要自己推算門檻。卡片的主張若是某件事「會不會發生」（有沒有出售股票、有沒有還款、有沒有認列費用），而不是金額比前期多或少：`band` 用 level，`lower`、`upper` 都填 0，`direction` 用 up（會發生）或 flat（不會發生），`magnitude_from_card` 設為 true，因為零這個門檻是卡片自己的。
9. `stance_below`、`stance_within`、`stance_above`：結果落在界線以下、之間、以上時，支持多方（bull）、中性（base）還是空方（bear）。依卡片自己的說法，站在持有該公司股票的人的角度。
10. `carries_core`：這個路標是否直接檢驗卡片的核心機制。代替科目只有在核心機制必然反映在它上面時才算。
11. 最多三個路標，挑最直接檢驗核心主張的。
12. 以下情況才棄權，`signposts` 留空，並填 `abstain_category` 與 `abstain_reason`：
    - non_financial_event：主張是治理、人事、訴訟或揭露文字，卡片也沒有指出它會落在哪個財報數字上；
    - direction_unstated：卡片沒有說任何數字會往哪個方向走；
    - outside_horizon：要檢驗的期間在事件日之前已經申報；
    - not_filed：與主張有直接會計關係的科目，發行人都沒有申報；
    - other。
    不棄權時這兩欄填 null。
13. `core_claim` 用一句話寫出卡片的核心主張。

發行人已申報的科目（名稱：類型、單位、最新數字與所屬期間）：
"""

_draft = sd.SCHEMA["properties"]["signposts"]["items"]["properties"]
SCHEMA = ev._object(
    core_claim={"type": "string"},
    abstain_category={"type": ["string", "null"], "enum": [*ABSTAIN, None]},
    abstain_reason={"type": ["string", "null"]},
    signposts={"type": "array", "maxItems": 3, "items": ev._object(
        **_draft, origin={"type": "string", "enum": ["card", "proxy"]}, confound={"type": ["string", "null"]})})


class Draft(sd.Draft):
    origin: Literal["card", "proxy"]
    confound: str | None = None

    @model_validator(mode="after")
    def check_proxy(self):
        if self.origin == "proxy" and not (self.confound or "").strip():
            raise ValueError("a proxy must say what else moves it")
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


@contextmanager
def vocabulary():
    """Make the wider list visible to the resolver for the length of the block.

    Enter it once around a batch, not once per worker: leaving the block removes the list for every thread.
    """
    added = {name: spec for name, spec in EXTRA.items() if name not in sp.METRICS}
    sp.METRICS.update(added)
    try:
        yield
    finally:
        for name in added:
            del sp.METRICS[name]


def check(raw: dict, card: dict, as_of: date, filed: dict) -> tuple[Answer | None, list[str]]:
    """The decomposer's checks, plus: every metric is one the issuer files, and a proxy states its confound."""
    try:
        answer = Answer.model_validate(raw)
    except ValidationError as exc:
        return None, [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()]
    text, errors = sd.squash("\n".join(card.values())), []
    for index, draft in enumerate(answer.signposts):
        try:
            sd.signpost(draft)
        except (ValidationError, ValueError) as exc:
            errors.append(f"signposts.{index}: {str(exc).splitlines()[-1].strip()}")
        else:
            missing = [name for _, name in sp.terms(draft.metric) if name not in filed]
            if missing:
                errors.append(f"signposts.{index}.metric：發行人沒有申報 {'、'.join(missing)}")
        if sd.squash(draft.source_text) not in text:
            errors.append(f"signposts.{index}.source_text 不是卡片原文的連續片段")
        if draft.period_end <= as_of:
            errors.append(f"signposts.{index}.period_end 不在事件日之後")
    return answer, errors


def prompt(card: dict, event: dict, reports: list[dict], filed: dict, errors: list[str] = ()) -> str:
    lines = [f"- {name}：{'餘額' if sp.METRICS[name][0] == 'instant' else '流量'}，{sp.METRICS[name][1]}，"
             f"{found['value']:,.10g}（{found['period_end']}，{found['duration']}）" for name, found in filed.items()]
    data = {"issuer": event["target"], "event_date": event["date"], "issuer_reporting_calendar": reports, "card": card}
    retry = ("\n\n上一次的輸出有以下問題，請修正後重新輸出完整結果：\n" + "\n".join(f"- {e}" for e in errors)) if errors else ""
    return INSTRUCTION + "\n".join(lines) + retry + ev.SUFFIX + json.dumps(data, ensure_ascii=False)


def write(store: ev.Store, ref: str, card: dict | None, event: dict, reports: list[dict], filed: dict,
          model: str = MODEL) -> dict:
    """One playbook record for one card, in the decomposer's shape. Call it inside `vocabulary()`."""
    record = {"card": ref, "event": event["id"], "cik": event["cik"], "as_of": event["date"], "writer": VERSION}
    if not card:
        return record | {"attempts": 0, "errors": [], "status": "no_card"}
    if not filed:   # nothing to anchor a signpost on, so no call is made
        return record | {"attempts": 0, "errors": [], "status": "abstained", "core_claim": card.get("mechanism") or "-",
                         "abstain_category": "not_filed", "abstain_reason": "截止日前沒有可用的 XBRL 財報科目"}
    as_of, answer, errors = date.fromisoformat(event["date"]), None, []
    for attempt in range(ATTEMPTS):
        raw = store.call(f"{ref.replace('/', '--')}-w{attempt}", model, prompt(card, event, reports, filed, errors),
                         SCHEMA)
        answer, errors = check(raw, card, as_of, filed)
        if not errors:
            break
    record |= {"attempts": attempt + 1, "errors": errors}
    if errors:
        return record | {"status": "invalid"}
    record |= {"core_claim": answer.core_claim}
    if answer.abstain_category:
        return record | {"status": "abstained", "abstain_category": answer.abstain_category,
                         "abstain_reason": answer.abstain_reason or answer.abstain_category}
    return record | {
        "status": "translated", "core_covered": any(d.carries_core for d in answer.signposts),
        "signposts": [json.loads(sd.signpost(d).model_dump_json()) for d in answer.signposts],
        "notes": [{"direction": d.direction, "magnitude_from_card": d.magnitude_from_card, "carries_core": d.carries_core,
                   "origin": d.origin, "confound": d.confound} for d in answer.signposts]}
