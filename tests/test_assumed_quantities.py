"""An assumption is not a disclosed observation, and cannot launder one."""

from research_app.auto_questions import rejection


def _data():
    return {"evidence": [], "event_text": "公司宣布現金收購。", "finance": {"calculations": []}}


def test_zero_is_allowed_only_for_explicit_no_transaction_increment():
    row = {"evidence_ids": [], "baseline": "若無交易，ABM不認列標的服務利潤；交易增量稅前利潤為0美元。"}
    assert rejection(row, _data()) is None
    assert rejection({**row, "question": "公司目前營收為0美元嗎？"}, _data())
    assert rejection({**row, "baseline": "公司實際營收為0美元。"}, _data())
    assert rejection({**row, "baseline": "若無交易，公司實際營收為0美元。"}, _data())
    assert rejection({**row, "baseline": "交易增量稅前利潤為0美元。"}, _data())


def test_conditional_sensitivity_step_does_not_authorize_observed_values():
    row = {"evidence_ids": [], "profit_flip": "若新增借款 D 美元存續 t 年，年利率每升1個百分點，利潤約減少 0.01×D×t 美元。"}
    assert rejection(row, _data()) is None
    assert rejection({**row, "question": "實際利率提高1個百分點嗎？"}, _data())
    assert rejection({**row, "profit_flip": "利率實際增加1個百分點。"}, _data())
    assert rejection({**row, "profit_flip": "若利率每升1個百分點，實際營收增加1個百分點。"}, _data())
    assert rejection({**row, "profit_flip": "若利率每升1個百分點，實際營收增加100美元。"}, _data())
