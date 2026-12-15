"""Reconstruct four no-search packets, including two production case summaries."""

import json
from pathlib import Path
import sys

from research.adaptive_generation.v19.design import sample
from research_app.auto_intake import AutoInput, to_event
from research_app.research import build_context
from research_app.supply_research import SupplyBatch, PROMPT, packet

HERE = Path(__file__).resolve().parent
CASES = {
    "flow": "虛構案例。星澄科技供應澄河車業車用控制器，測試工站維修造成交期延長。本月訂單需求 120 件，組裝產能 100 件，測試產能 80 件。澄河車業表示可先動用安全庫存，另有備援廠但尚未完成認證。",
    "switch": "虛構案例。雲藍商店正在評估以手機掃碼方案替代北岸設備的自助結帳機。試點只覆蓋小額交易，原有終端維護合約仍有效。新方案按交易收費，舊設備按台銷售。",
    "roku": sample("D05").text,
    "toyota": sample("D07").text,
}


def payload(case):
    original = {"roku": "D05", "toyota": "D07"}
    if case in original:
        return sample(original[case])
    return AutoInput(text=CASES[case], as_of="2026-12-01T00:00:00Z", max_questions=2)


def request(case):
    return dict(
        instruction=PROMPT,
        data=packet(build_context(to_event(payload(case))), 2),
        response_schema=SupplyBatch.model_json_schema(),
    )


if __name__ == "__main__":
    for case in CASES:
        (Path(sys.argv[1]) / f"{case}.json").write_text(
            json.dumps(request(case), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
