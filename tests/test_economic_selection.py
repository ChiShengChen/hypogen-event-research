"""V20 should only route screened, non-decisive leads to spare slots."""

from itertools import permutations
import json

from fastapi.testclient import TestClient
import pytest

from research.adaptive_generation.v20.cases import HERE, payload, request
from research_app import auto_questions, economic_selection as es, supply_research
from research_app.adapters import ScenarioCodex, with_generation
from research_app.api import create_app
from research_app.auto_intake import to_event
from research_app.research import build_report
from research_app.store import Store


def draft(case="flow"):
    return json.loads((HERE / "raw" / f"{case}.json").read_bytes())


def path(**kwargs):
    return dict(draft()["paths"][2], status_label="輸入與傳導均待核") | kwargs


def pick(paths, limit=2, **opts):
    options = dict(selected=[], pending=[], paths=paths, limit=limit, data={"evidence": []}, rejected=[])
    return es.allocate(**(options | opts))


class Offline(ScenarioCodex):
    def __init__(self, case):
        self.case = case
        self.identity = {"mode": "codex", "prompt_version": 12, "model": "offline"}
        self.calls = []

    def _generate(self, schema, instruction, data):
        self.calls.append(data)
        assert schema is supply_research.SupplyBatch and instruction == supply_research.PROMPT
        return schema.model_validate(draft(self.case))

    def search(self, *args):
        raise AssertionError("Unexpected retrieval")


def test_sparse_transfer_beats_generic_check_even_past_supply_cutoff():
    batch = supply_research.SupplyBatch.model_validate(draft())
    batch.candidates = []
    batch.paths[0].question = "查一下狀況？"
    batch.paths[0].mechanism = "較慢"
    batch.paths[0].check = "近況"
    batch.paths[0].flip = "較快"
    batch.paths.pop(1)
    data = request("flow")["data"]
    report = {}
    paths = supply_research.attach(report, data, batch, 1)
    assert len(paths) == 2 and report["supply_research"]["paths"] == paths[:1]
    auto = auto_questions.compile_batch(batch, data, 1, screened_paths=paths)
    assert not auto["selected"] and auto["action"] == "stop"
    (p,) = auto["pending"]
    assert p["path"]["kind"] == "transfer" and p["priority"]["features"]["雙邊核對"] == 2
    assert not {"audit", "expected", "update", "alternative_update"} & p["lead"].keys()
    assert "損益選題" in "\n".join(auto_questions.lines(auto))


def test_bad_path_cannot_gain_a_research_slot():
    data = request("flow")["data"]
    for bad in (
        dict(actor="未出現的名字"),
        dict(signal="捏造停工事件"),
        dict(evidence_ids=["no"]),
        dict(mechanism="利潤增加 90 億元"),
        dict(check="收下 999 件"),
    ):
        batch = supply_research.SupplyBatch.model_validate(draft())
        batch.paths = [batch.paths[-1].model_copy(update=bad)]
        assert not supply_research.attach({}, data, batch, 2)
    assert not pick([path()], data={"evidence": [{"id": "visible"}]})[0]
    assert not pick([path()], rejected=[dict(question=path()["question"])])[0]


def test_disjoint_checks_ties_and_permutation_invariance():
    a = path(question="原單與第二來源的轉單量？")
    b = path(question="新單與原單的轉單量？", check=a["check"] + " 請核對", mechanism="若原單減少則收入減少")
    c = path(
        kind="inventory",
        question="同一產品的庫存足夠嗎？",
        check="公司季報的同料號庫存",
        mechanism="若存貨足夠，當期營收損失較小",
    )
    for rows in permutations([a, b, c]):
        picked, info = pick(list(rows))
        assert {x["priority"]["lever"] for x in picked} == {"訂單歸屬", "庫存緩衝"}
        assert info["tied_sets"] == 2 and info["value"] == 20
        assert [p["question"] for p in picked] == [p["question"] for p in pick([a, b, c])[0]]
    assert len(pick([a, b | dict(check=a["check"])])[0]) == 1
    assert not pick([path(question="如何？", mechanism="慢", check="問問", flip="快")])[0]


@pytest.mark.parametrize("case", ["flow", "switch", "roku", "toyota"])
def test_no_change_to_selected_checks_search_or_projection(case):
    provider = Offline(case)
    engine = with_generation(provider, "v20")
    event = to_event(payload(case))
    assert "economic_selection" not in event.model_dump(mode="json")
    baseline = build_report(event, engine)
    enabled = build_report(event.model_copy(update={"economic_selection": True}), engine)
    a, b = baseline["auto_questions"], enabled["auto_questions"]
    assert "selection" not in a and b["selected"] == a["selected"] and a["action"] == b["action"]
    assert enabled["supply_research"] == baseline["supply_research"]
    assert enabled["perspective_questions"] == baseline["perspective_questions"]
    assert len(b["selected"]) + sum("lead" in p for p in b["pending"]) <= 2
    assert provider.calls == [request(case)["data"]] * 2
    if case == "toyota":
        assert b["selection"]["slots"] == 0 and not any("lead" in p for p in b["pending"])


def test_events_auto_cache_and_profile_isolation(tmp_path):
    model = Offline("flow")
    db = Store(tmp_path / "s.db")
    plain = payload("flow").model_dump(mode="json")
    enabled = dict(plain, economic_selection=True)
    with TestClient(create_app(db, model)) as client:

        def submit(body, version="v20", route="auto"):
            return client.post(f"/events{('/'+route) if route else ''}?generation={version}", json=body)

        event = to_event(payload("flow")).model_dump(mode="json") | {"economic_selection": True}
        assert submit(enabled, "v19").status_code == 422
        assert submit(event, "v18", "").status_code == 422
        assert submit(dict(enabled, economic_selection="false")).status_code == 422
        assert not model.calls
        key = submit(enabled).json()["report_id"]
        assert submit(plain).json()["report_id"] != key
        assert submit(enabled).json()["report_id"] == submit(event, "v20", "").json()["report_id"] == key
        assert len(model.calls) == 2
        r = db.revision(key, 1)
        assert "選題依據" in r["markdown"] and r["auto_questions"]["selection"]["shown"] == 2


def test_named_transition_not_displaced_by_inventory_confounder():
    q = path(
        question="若採購量改配給備援廠，是否及時到貨？", check="核對原廠取消量、第二來源到貨公告及庫存。"
    )
    (selected,) = pick([q])[0]
    assert selected["priority"]["lever"] == "訂單歸屬"
    assert es._lever({"question": "調整月費後能否抵銷成本？", "metric": "實收月費"}) == "實收價格"
    assert es._lever({"question": "復工了嗎？", "source": "公司公告"}, "transfer") == "其他"


def test_source_mandatory_and_no_hidden_weight_for_suggested_text():
    generic = path(question="能否核實？", check="待查", mechanism="假設", flip="未知")
    assert es._profile(es.path_lead(generic))["base"] == 0
    x = path(question="原單改配第二來源？")
    repeat = x | {"question": x["question"] * 20}
    assert es._profile(es.path_lead(x)) == es._profile(es.path_lead(repeat))
