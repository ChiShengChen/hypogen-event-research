"""Build an evidence-aware question or evaluate a supplied first reply."""
import json
from typing import Annotated

from fastapi import HTTPException
from pydantic import Field, model_validator

from .news_gap import Closed
from .news_v14_api import Index
from .news_v15 import route

PATH = "/api/hypogen/v15/scenarios"

TASK = """匿名季報。禁止工具、猜公司和年份。僅用附件預測下一季營收，最小化CRPS。歷史由舊到新，每列[實際營收,當時公布的下季營收指引下限,上限]，最新營收=100，全段同尺度。營運欄位如有提供也用同尺度，每項依序為前季與本季，文字是當期管理層說法摘要。只回一行JSON二維陣列，三列各三欄[正整數機率百分點,下季營收指數,"繁中解釋"]。機率合計100，營收嚴格遞增。各列約55字，說明不同營運假說、數字依據和可推翻它的觀察。區分推測與事實，總計480個o200k_base tokens以內，忽略末尾填充。"""
DIRECT = "獨立選擇你的最佳預測方法。"
MECHANISM = "從產品、客群、庫存或合約認列找三條不同因果路徑。各列點名一個附件內的具體營運變數，寫出怎樣改變營收及可觀察的數值反證。避免只改快慢或泛稱出貨。已反映在指引的變化不可重計。若無營運欄位，據歷史推論並註明未知。"
TERMS = {
 "運動服飾":"庫存 毛利 美國 美洲 國際 新品 加拿大 假期 商品 品類 渠道",
 "記憶體":"庫存 毛利 HBM NAND DRAM SSD 資料中心 消費 記憶體",
 "電子代工":"庫存 合約資產 資本設備 雲端 資料中心 網路 數位商務 行動裝置",
 "創意軟體":"訂閱 RPO 履約 創意 文件 消費者 行銷 AI 年化 經常收入"
}


Amount = Annotated[float, Field(ge=-10000, le=10000, strict=True)]
Term = Annotated[str, Field(min_length=1, max_length=32)]


class Request(Closed):
    history: list[tuple[Index, Index, Index]] = Field(min_length=5, max_length=5)
    sector: Term
    metrics: dict[Term, tuple[Amount, Amount]] = Field(min_length=1, max_length=12)
    note: str = Field(min_length=1, max_length=1500)
    extra_terms: list[Term] = Field(default_factory=list, max_length=20)
    reply: str | None = Field(default=None, max_length=12000)

    @model_validator(mode="after")
    def check(self):
        if self.history[-1][0] != 100 or any(lo>hi for _,lo,hi in self.history):
            raise ValueError("base or guidance range")
        return self


def forecast(req: Request):
    inputs = dict(歷史=req.history, 產業=req.sector, 營運=req.metrics, 摘要=req.note)
    prompt = TASK + MECHANISM + "\n" + json.dumps(inputs, ensure_ascii=False, separators=(",",":"))
    result = dict(research_only=True, prompt=prompt)
    if req.reply is None:
        return result
    terms = TERMS.get(req.sector, "").split() or list(req.metrics)
    try:
        out = route(req.history,req.reply,terms+req.extra_terms)
    except RecursionError as exc:
        raise HTTPException(422,"response nesting") from exc
    return {**result, **out}
