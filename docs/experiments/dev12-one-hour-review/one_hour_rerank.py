"""Offline development experiment for the Chinese corporate-event ballot.

Only the four fields displayed to the judge enter the scoring function.
Scores are text proxies. In particular a document mention does not establish
that a specific document or measurement was available at the event date.
"""
import argparse
import json
import re
from pathlib import Path

FIELDS = ("mechanism", "condition", "prediction", "invalidation")
PUBLIC_RECORD = re.compile(
    r"公告|財報|季報|年報|財務報表|法說|簡報|附註|申報|監管文件|法院文件|裁定書|"
    r"許可證|環評|招標|決標|登記|官方網站|官網|價目表|產品頁|新聞稿|逐字稿|"
    r"10-[QK]|8-K|earnings release|annual report|filing|price list", re.I
)
HISTORICAL = re.compile(
    r"上一季|前一季|上季|去年|上年|同期|歷年|歷史|既有|過往|當期|截至|已披露|已揭露|"
    r"prior quarter|year ago|historical|already disclosed", re.I
)
COMPARISON = re.compile(
    r"相較|相比|比較|高於|低於|超過|不及|持平|同口徑|可比|同比|年增|年減|季增|季減|"
    r"同期|對照|基準|差距|差額|占比|佔比|分拆前|拆分前|"
    r"[0-9]+(?:\.[0-9]+)?\s*[%％]|versus|year.over.year|relative to|benchmark", re.I
)
# Each group identifies one observable, allowing equivalent labels across fields.
METRICS = tuple(re.compile(pattern, re.I) for pattern in (
    r"營收|營業收入|銷售額|銷售收入|revenue|net sales",
    r"毛利率|毛利|gross margin|gross profit",
    r"營業利益|營業利潤|營益率|營業利益率|operating (?:profit|income|margin)",
    r"費用|成本|expense|cost",
    r"現金流|現金支出|cash flow",
    r"資本支出|資本開支|capex|capital expenditure",
    r"售價|價格|單價|定價|price",
    r"銷量|銷售量|出貨量|交付量|units sold|shipments",
    r"庫存|存貨|inventor(?:y|ies)",
    r"訂單|積壓訂單|backlog|orders",
    r"產能|產量|稼動率|利用率|capacity|utilization",
    r"用戶數|訂戶|訂閱人數|付費人數|subscriber",
    r"市占|市佔|市場份額|market share",
    r"門市數|店數|據點數|store count",
    r"核准|獲准|獲批|許可證|禁制令|裁定|permit|injunction|regulatory approval",
    r"啟用|投產|投運|投料|動工|開工|量產|commissioning|production start",
))


def features(card):
    mechanism, condition, prediction, invalidation = (card[k] for k in FIELDS)
    text = " ".join((mechanism, condition, prediction, invalidation))
    source = bool(PUBLIC_RECORD.search(text))
    predicted = [metric for metric in METRICS if metric.search(prediction)]
    return {
        "record_and_observable": source and bool(predicted),
        "record_and_historical_reference": source and bool(HISTORICAL.search(text)),
        "explicit_comparison": bool(COMPARISON.search(prediction + " " + invalidation)),
        "observable_in_both_outcomes": any(metric.search(invalidation) for metric in predicted),
    }


def rank(cards):
    if not 1 <= len(cards) <= 3:
        raise ValueError("Expected one to three originally selected candidates")
    checks = [features(card) for card in cards]
    scores = [sum(flags.values()) for flags in checks]
    # max returns the first original index in a tie.
    return {"first_index": max(range(len(cards)), key=scores.__getitem__),
            "scores": scores, "features": checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates", type=Path, help="Sealed case-to-shortlist JSON")
    args = parser.parse_args()
    candidates = json.loads(args.candidates.read_text(encoding="utf-8"))
    print(json.dumps({case: rank(cards) for case, cards in candidates.items()},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
