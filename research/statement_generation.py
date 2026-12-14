"""Generate a complete financial scenario set in one model call. No outcome inputs."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import Field, model_validator

from research import economic_eval as ev
from research_app.schema import Nonempty, Schema
from research_app.scenario_research import STANCE_LABELS

STANCES = tuple(STANCE_LABELS)
DRIVERS = ("volume", "price", "mix", "recognition", "capacity", "unit_cost",
           "expenses", "channel_inventory", "fx", "financing", "tax", "other")
AXES = ("gross_margin", "operating_income", "eps")


class Source(Schema):
    source: Nonempty
    available: date
    text: Nonempty


class Snapshot(Schema):
    """Single issuer, one cutoff. Only point-in-time material may cross the generation boundary."""
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]+$")
    issuer: Nonempty
    cutoff: date
    target: Nonempty
    deadline: date
    low_m: Decimal = Field(gt=0)
    high_m: Decimal = Field(gt=0)
    margin_reference: Decimal | None = Field(default=None, ge=0, le=1)
    evidence: dict[Nonempty, Source] = Field(min_length=1)

    @model_validator(mode="after")
    def check_snapshot(self):
        if self.deadline <= self.cutoff or self.low_m >= self.high_m:
            raise ValueError("bad reference or deadline")
        if any(x.available > self.cutoff for x in self.evidence.values()):
            raise ValueError("evidence after cutoff")
        return self

    def axes(self):
        out = {"operating_income": "單季營業利益 > 0 美元", "eps": "單季稀釋 EPS > 0 美元"}
        if self.margin_reference is not None:
            out["gross_margin"] = f"單季毛利 / 營收 > {self.margin_reference * 100}%"
        return out

    def packet(self):
        return {"issuer": self.issuer, "cutoff": self.cutoff.isoformat(), "deadline": self.deadline.isoformat(),
                "target": self.target, "basis": "US GAAP 合併、單季，營收單位為百萬美元",
                "revenue_reference_m": [str(self.low_m), str(self.high_m)], "tests": self.axes(),
                "evidence": {k: v.model_dump(mode="json") for k, v in self.evidence.items()}}


class Pathway(Schema):
    driver: Nonempty
    condition: Nonempty
    mechanism: Nonempty
    citation: Nonempty
    quote: Nonempty
    p_high: int = Field(ge=0, le=100, strict=True)
    confound: Nonempty
    follow_up: Nonempty


class Branch(Schema):
    axis: Literal["gross_margin", "operating_income", "eps"]
    paths: list[Pathway] = Field(max_length=2)
    gap: str


class Forecast(Schema):
    below: int = Field(ge=0, le=100, strict=True)
    within: int = Field(ge=0, le=100, strict=True)
    above: int = Field(ge=0, le=100, strict=True)

    @model_validator(mode="after")
    def normalized(self):
        if self.below + self.within + self.above != 100:
            raise ValueError("revenue probabilities must sum to 100")
        return self


def response_schema(snapshot: Snapshot):
    string = {"type": "string"}
    percent = {"type": "integer", "minimum": 0, "maximum": 100}
    pathway = ev._object(driver={"type": "string", "enum": list(DRIVERS)}, condition=string,
                         mechanism=string, citation=string, quote=string, p_high=percent,
                         confound=string, follow_up=string)
    branch = ev._object(axis={"type": "string", "enum": list(snapshot.axes())},
                        paths={"type": "array", "items": pathway, "maxItems": 2}, gap=string)
    return ev._object(forecast=ev._object(below=percent, within=percent, above=percent),
                      **{s: branch for s in STANCES})


COMMON = """根據同一份截點摘要，一次用繁體中文寫多方 bull、基準 base、空方 bear、觀望 wait。
研究目標是同一財年的第四季單季合併結果。給的是第三季公司指引，只當固定比較尺，絕非第四季指引或第三季實績。
forecast 為第四季營收低於、落在（含端點）、高於該區間的三個主觀整數百分比，合計100。
bull 高於、base 區間內、bear 低於。wait 代表等公開資料再判斷，不是第四個營收結果，不分配機率。
每個立場嘗試提出兩條不同驅動的條件式假說。缺依據時少寫並在 gap 指明缺口，不以改寫填數量。
同立場共選一個 tests 財報檢驗 axis。每條填 p_high，即該機制成立時此嚴格大於檢驗成立的主觀百分比。
條件 condition、事件到財報的機制 mechanism、混淆因素 confound、後續公開查證方式 follow_up，各用一句、每欄盡量在45個中文字內。
citation 填一個 evidence 鍵、quote 逐字複製其 text 中連續至少六個字元。未披露的假設必須用條件句。
觀望要寫尚缺哪一項公開揭露，如何改判。缺資料不能算假說被推翻。只用給定摘要，不要檢索或使用印象中的實績。
"""
GROUND = """先選能讓兩個機制給出不同預測的財報科目，再寫每個劇本。
同立場內固定營收結果，從產品量價、組合、成本或費用等不同傳導途徑推導。優先找同一檢驗下預測相反的兩個機制。
逐條問：什麼已知事實限制這條推論？若營收相同，為何利潤或毛利率能分辨它們？
若不能支持相反方向，誠實保留缺口或相同方向，不得為湊對照硬改機率。
高低情境互換、同一需求故事改名、無關的損益項目都不能當獨立機制。
優先用證據直接相關的量，指出合併數據無法排除的替代解釋，指定要查的附註和改判條件。
"""
PROMPTS = {"direct": COMMON, "grounded": COMMON + GROUND}
JUDGE = """獨立盲評同事件兩套完整劇本，以四立場整體可用性投 A、B 或 tie。不是挑最漂亮的單一假說。
每邊每立場另評 distinct（兩條確實有不同驅動或可單獨成立的條件）、linked（同時滿足 distinct，且兩條皆有事件依據、所選指標能實質區分，沒有用假數字、任意改變支出、改名或反寫強湊）。
不足兩條時兩者皆為 false。缺資料時誠實留缺比虛構兩條好。觀望要提供可執行的查核和改判條件。
請檢查整套金額口徑、比較基準、可否證性及混淆因素。p_high 是條件機率，方向不同本身不足以證明有區別。
不要因篇幅、數量、位置或語氣給分。只用給定資料，勿查後來實績，勿猜方法。reason 用繁體中文簡述最重要依據。
"""
_JUDGMENT = ev._object(distinct={"type": "boolean"}, linked={"type": "boolean"})
_SIDE = ev._object(**{s: _JUDGMENT for s in STANCES})
VOTE = ev._object(A=_SIDE, B=_SIDE, vote={"type": "string", "enum": ["A", "B", "tie"]},
                  reason={"type": "string"})
