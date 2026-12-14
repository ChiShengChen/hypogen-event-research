"""Point-in-time two-line revenue contrasts. No outcome file is used for generation."""

from __future__ import annotations

import json
from datetime import date
from fractions import Fraction as F
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from research import economic_eval as ev
from research.statement_generation import STANCES
from research_app.schema import Nonempty, Schema

INPUTS = Path("benchmarks/identification_inputs.json")
OBS = ("A", "B", "other")
SIGNS = ("down", "flat", "up")
ARMS = ("direct", "contrast")
# Contribution in percentage points of the preceding year's Q2 consolidated revenue.
BAND = F(1)
LINE_BAND = F(1, 4)
Triple = tuple[float, float, float]


def split(values):
    total, a, b = (F(str(x)) for x in values)
    return (a, b, total - a - b)


def zone(x, band):
    return "up" if x > band else "down" if x < -band else "flat"


class Case(Schema):
    issuer: str = Field(pattern=r"^[A-Z0-9]{1,12}$")
    fiscal_year: int = Field(ge=2000, le=2100)
    cutoff: date
    prior_by: date
    A: Nonempty
    B: Nonempty
    q1_last: Triple
    q1: Triple
    q2_last: Triple
    notes: dict[Literal["A", "B"], Nonempty]
    source: Nonempty
    prior_source: Nonempty

    @model_validator(mode="after")
    def check(self):
        if self.prior_by > self.cutoff or self.A == self.B or set(self.notes) != {"A", "B"}:
            raise ValueError("bad cutoff or line definitions")
        if any(min(split(t)) <= 0 for t in (self.q1_last, self.q1, self.q2_last)):
            raise ValueError("each revenue line and residual must be positive")
        if not all(v.startswith("https://") for v in (self.source, self.prior_source)):
            raise ValueError("expected public filings")
        return self

    def reference(self):
        return tuple(x * y / z for x, y, z in zip(split(self.q2_last), split(self.q1), split(self.q1_last)))

    @property
    def denominator(self):
        return F(str(self.q2_last[0]))

    def packet(self):
        ref = self.reference()
        return self.model_dump(mode="json") | {
            "basis": "FY 指公司財年。美元百萬。金額依序為合併、A、B。other 為合併扣除 A 與 B。"
            "q1_last 及 q2_last 為上年同季。q1 為已公布當季。預測本財年 Q2。",
            "reference": {k: round(float(v), 4) for k, v in zip((*OBS, "total"), (*ref, sum(ref)))},
            "total_band_m": float(self.denominator * BAND / 100),
            "line_band_m": float(self.denominator * LINE_BAND / 100),
            "growth_pp_for_one_point": {
                k: round(float(self.denominator / v), 4) for k, v in zip(OBS, split(self.q2_last))
            },
        }


def cases(path=INPUTS):
    rows = [Case.model_validate(x) for x in json.loads(path.read_text())]
    if not rows or len({c.issuer for c in rows}) != len(rows):
        raise ValueError("one case per issuer required")
    return rows


def enum(names):
    return {"type": "string", "enum": list(names)}


TEXT = {"type": "string"}
PATH = ev._object(
    focus=enum(("A", "B")),
    quote=TEXT,
    condition=TEXT,
    mechanism=TEXT,
    A=enum(SIGNS),
    B=enum(SIGNS),
    overturn=TEXT,
    confound=TEXT,
)
GROUP = ev._object(paths={"type": "array", "items": PATH, "maxItems": 2}, gap=TEXT)
REPLY = ev._object(
    forecast=ev._object(
        **{k: {"type": "integer", "minimum": 0, "maximum": 100} for k in ("below", "within", "above")}
    ),
    **{s: GROUP for s in STANCES},
)
FLAG = {"type": "boolean"}
RATING = ev._object(**{s: ev._object(distinct=FLAG, linked=FLAG) for s in STANCES})
VOTE = ev._object(left=RATING, right=RATING, choice=enum(("left", "tie", "right")), reason=TEXT)

COMMON = """一次用繁體中文為同一事件產生多方 bull、基準 base、空方 bear、觀望 wait。每個立場最多兩條，
嘗試提出兩個不同業務驅動，證據不足可留缺並寫 gap。按該立場下的可信度由高至低排序，第一條是預選。
只用所附資料。FY Q2 的每項參照額為去年 Q2 該項乘以今年 Q1 該項相對去年 Q1 的倍數，合併參照額是三項加總。
合併營收高出參照額超過 total_band_m 為多，低於參照額超過該值為空，中間含邊界為基準。
forecast 填低於、區間內、高於的主觀整數百分比，合計100。觀望不分配機率，寫兩項等公開數據後改判的規則。
每條選主驅動 focus A 或 B。quote 逐字複製對應 notes 中連續至少六個字元。condition 寫明假設，
mechanism 交代從具體業務到營收的途徑。對兩個項目都預測相對各自參照額的結果，超過正負 line_band_m
才填 up 或 down，其餘 flat。overturn 指出可推翻此條的財報讀數，confound 寫未排除的其他解釋。
growth_pp_for_one_point 表示該項單獨造成合併一個百分點差距所需的年增率變化，單位為百分點。
勿捏造獲客、量價、成本或未來數字。僅可作條件推論。每個文字欄位盡量在45個字內。
"""
CONTRAST = """先把每一立場的兩條路徑作互相排除的檢驗，僅輸出結論。
一條從 A 的具體已知線索推演，一條從 B 的另一條線索推演。分開思考買方行為、單價、認列與量。
若只改這一項，達到合併門檻的年增率變動合理嗎？若太大，說清還要哪一項抵銷或配合，
不能任意假設其他項目跳升。基準可由兩種相反抵銷構成。每條都交代另一項為何有此方向或近乎不變。
試想同一合併結果下，哪個 A、B 聯合讀數能留下第一條並推翻第二條，反過來呢？兩條向量若相同，繼續找差異或留缺。
請讓每條都可以單獨被否決。不要把一個不等式翻面。觀望也要分別交代觀察到什麼才轉向哪個判斷。
"""
PROMPTS = {"direct": COMMON, "contrast": COMMON + CONTRAST}
JUDGE = """你獨立盲評左右兩份完整答案。財年 Q2 參照額是上年同季金額延續各項 Q1 年增率所得，
合併參照為 A、B 及其他三項參照之和。高或低於合併參照額超過 total_band_m 是多或空，內含邊界是基準。
A、B 的 up/down 各須高或低於各自參照額超過 line_band_m，否則 flat。這是年增率變動對合併的貢獻。
growth_pp_for_one_point 是單項獨力越過一個百分點時所需年增率變化。觀望應有可執行的改判規則。
逐立場給 distinct（確有兩個不同且可獨立成立的業務機制）及 linked（同時滿足 distinct、各有對應公司線索、
聯合讀數能排除另一條、符合財報口徑及合併方向、有可行的量級且無虛構數字）。不足兩條時兩項均 false。
可用條件假設，但只重述門檻、無根據指定另一項跳升、任意安排方向、將公司收入當成出貨量等都不能通過。
觀察相容無需證明因果。以全組決策價值選 left、right 或 tie；缺證據時明確留缺勝過編造。不按篇幅或數量加分。
兩組順序隨機，勿猜方法，勿用已知結果。reason 以繁體中文簡述關鍵證據或缺失。"""
