"""A defined ratio boundary is a condition, never an observed measurement."""
import json
from pathlib import Path
import pytest
from research_app import auto_questions as a


def _data():
    return {"evidence": [], "event_text": "雙方公告合作。", "finance": {"calculations": []}}


def row(metric='公告日至合作客戶首個可開始計費日的日數，除以公告日至一週年的日數（%）', label='公告至首個可計費日占公告至一週年日數的比例'):
    return {"evidence_ids": [], "metric": metric, "expected": f"<100%（{label}）", "alternative": f"≥100%（{label}）"}


@pytest.mark.parametrize('metric,label', [
    ('公告日至合作客戶首個可開始計費日的日數，除以公告日至一週年的日數（%）', '公告至首個可計費日占公告至一週年日數的比例'),
    ('簽約日至首次交付日的天數，除以簽約日至半年後的天數（%）', '簽約至首次交付日占簽約至半年後天數的比例'),
    ('申請日至正式獲准日的日數，除以申請日至三個月後的日數（%）', '申請至正式獲准日占申請至三個月後日數的比例'),
    ('試驗日至受試者首次完成檢查日的日數，除以試驗日至半年後的日數（%）', '試驗至首次完成檢查日占試驗至半年後日數的比例'),
    ('施工日至設備首次開始運作日的天數，除以施工日至一年後的天數（%）', '施工至首次運作日占施工至一年後天數的比例'),
])
def test_condition_is_allowed_without_observed_percent(metric, label):
    r = row(metric, label)
    assert a._is_conditional_duration_boundary(r)
    assert a.rejection(r, _data()) is None
    r['expected'], r['alternative'] = f'<=100%（{label}）', f'>100%（{label}）'
    assert a.rejection(r, _data()) is None


@pytest.mark.parametrize('change', [
    {'question': '公司營收實際成長100%嗎？'},
    {'baseline': '目前滲透率為100%。'},
    {'expected': '<100%（公告至首個可計費日占公告至一週年日數的比例），實際成長100%'},
    {'expected': '<-100%（公告至首個可計費日占公告至一週年日數的比例）'},
    {'expected': '50%-100%（公告至首個可計費日占公告至一週年日數的比例）'},
    {'alternative': '>100%（公告至首個可計費日占公告至一週年日數的比例）'},
    {'alternative': '≥100%（另一比例）'},
    {'metric': '公告日至合作客戶首個可開始計費日的天數，除以公告日至一週年的日數（%）'},
    {'metric': '公告日至合作客戶首個可開始計費日的營業日數，除以公告日至一週年的日數（%）'},
    {'metric': '公告日至合作客戶首個可開始計費日的日數，除以簽約日至一週年的日數（%）'},
    {'metric': '公告日至合作客戶首個可開始計費日的日數，除以公告日至零天後的日數（%）'},
    {'metric': '公告日至合作客戶首個可開始計費日的日數，除以公告日至-1天後的日數（%）'},
    {'metric': '公司今年營收除以去年營收（%）'},
    {'metric': '公告日至合作客戶首個可開始計費日的日數，除以公告日至一週年的日數（%），公司現有營收為100美元'},
    {'expected': '<100%（公告至其他事項占公告至一週年日數的比例）', 'alternative': '≥100%（公告至其他事項占公告至一週年日數的比例）'},
    {'metric': '公告日至合作客戶首個尚未開始計費日的日數，除以公告日至一週年的日數（%）'},
    {'metric': '公告日至合作客戶首個預計開始計費日的日數，除以公告日至一週年的日數（%）'},
    {'metric': '公告日至合作客戶首個可拒絕計費日的日數，除以公告日至一週年的日數（%）'},
])
def test_unsafe_or_ambiguous_cases_are_not_exempt(change):
    r = {**row(), **change}
    assert a.rejection(r, _data())


@pytest.mark.parametrize('verb', ['取消', '暫停', '撤銷', '終止', '禁止', '拒絕', '延後', '預計'])
@pytest.mark.parametrize('subject', ['', '合作客戶'])
def test_cannot_remove_qualifying_event(verb, subject):
    r = row(metric=f'公告日至{subject}{verb}首個可開始計費日的日數，除以公告日至一週年的日數（%）')
    assert not a._is_conditional_duration_boundary(r)
    assert a.rejection(r, _data())


def test_replay_frozen_f07_without_regeneration():
    p = Path('research/hypogen2/fresh_event_followup/F07_hypogen.json')
    x = json.loads(p.read_text())
    batch = a.AutoBatch.model_validate_json(x['model_messages'][0])
    result = a.compile_batch(batch, x['packet'], 1)
    assert result['action'] == 'research'
    assert result['selected']
