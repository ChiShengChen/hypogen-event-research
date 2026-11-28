from base64 import b64encode
import json
from pathlib import Path

from fastapi.testclient import TestClient

from research_app.adapters import ScenarioCodex
from research_app.api import create_app
from research_app.hypothesis_questions import QuestionDraft
from research_app.hypothesis_tree import TreeDraft
from research_app.store import Store, encode


class BranchRecorder(ScenarioCodex):
    def __init__(self, report):
        super().__init__()
        self.report = report
        self.contexts = []

    def _generate(self, schema, instruction, context):
        assert schema is TreeDraft and "a premise to test" in instruction
        self.contexts.append(context)
        sample = self.report["stance_cases"][0]["cases"][0]
        candidate = sample | {"stance": "bull", "title": "訂單續航",
                              "mechanism": f"長期合約出貨機制 {len(self.contexts)}"}
        if context["mode"] == "fanout":
            return schema(hypotheses=[
                candidate,
                candidate | {"stance": "bear", "mechanism": "資本支出延後", "title": "空方機制"},
                candidate | {"stance": "wait", "mechanism": "缺來源", "evidence_ids": ["asml-q4:actual"]},
            ], gaps=[])
        return schema(hypotheses=[candidate], gaps=[])


def test_hypothesis_tree_preserves_custom_premise_across_deep_branches(tmp_path):
    report = json.loads(Path("docs/guidance-table/scenario-draft.json").read_text())
    store = Store(tmp_path / "hypotheses.sqlite")
    with store.connection() as db:
        db.execute("INSERT INTO runs VALUES ('test', 'run', 'key', '{}')")
        db.execute("INSERT INTO revisions VALUES ('test', 1, NULL, ?)", (encode(report),))
    store.save_child("test", 1, report)
    adapter = BranchRecorder(report)
    url = "/reports/test/revisions/1/hypothesis-tree"
    with TestClient(create_app(store, adapter)) as client:
        nodes = client.get(url).json()["nodes"]
        assert {node["id"] for node in nodes if node["parent_id"] == "root"} == {
            "stance:bull", "stance:base", "stance:bear", "stance:wait",
        }

        def extend(parent, mode, question, **extra):
            response = client.post(url, json={"parent_id": parent, "mode": mode, "question": question, **extra})
            assert response.status_code == 200, response.text
            return response.json()["nodes"]

        group, bull, bear = extend("root", "fanout", "客戶延後驗收可能帶來哪些結果？")
        assert [bull["stance"], bear["stance"]] == ["多方", "空方"]
        assert bull["parent_id"] == bear["parent_id"] == group["id"]
        assert group["gaps"] and "asml-q4:actual" not in {row["id"] for row in adapter.contexts[0]["evidence"]}
        custom, current = extend(bear["id"], "custom", "驗收延後但總需求持平", stance="驗收節奏")
        assert custom["parent_id"] == bear["id"] and current["stance"] == "驗收節奏"
        for turn in range(8):
            step, current = extend(current["id"], "followup", f"追問 {turn} 可驗證預測")
            assert current["parent_id"] == step["id"] and current["stance"] == "驗收節奏"
        final_context = adapter.contexts[-1]
        assert len(final_context["ancestor_context"]) == 6
        assert final_context["analyst_premise"] == "驗收延後但總需求持平"
        assert client.post(url, json={"parent_id": "missing", "mode": "followup", "question": "追問"}).status_code == 404
        assert client.post(url.replace("/1/", "/2/"), json={
            "parent_id": current["id"], "mode": "followup", "question": "追問",
        }).status_code == 404
        assert client.get("/reports/test/revisions/1").json()["stance_cases"] == report["stance_cases"]
    reloaded = Store(store.path).hypothesis_tree("test", 1)["nodes"]
    assert {node["id"] for node in reloaded} >= {custom["id"], current["id"], bear["id"]}


def test_branch_inputs_keep_dated_evidence_and_opinions_separate(tmp_path):
    report = json.loads(Path("docs/guidance-table/scenario-draft.json").read_text())
    store = Store(tmp_path / "inputs.sqlite")
    with store.connection() as db:
        db.execute("INSERT INTO runs VALUES ('test', 'run', 'key', '{}')")
        db.execute("INSERT INTO revisions VALUES ('test', 1, NULL, ?)", (encode(report),))

    listed = "https://example.com/news"
    later = "https://example.com/later"
    unverified = "https://example.com/unverified"

    class WithInputs(BranchRecorder):
        def search(self, schema, instruction, context):
            assert context["urls"] == [listed, later, unverified]
            return schema(sources=[
                {"url": listed, "title": "原新聞", "published_on": "2024-10-14", "summary": "可核對的摘要"},
                {"url": later, "title": "後來的消息", "published_on": "2024-11-01", "summary": "截點後內文"},
                {"url": unverified, "title": "未觀察", "published_on": "2024-10-14", "summary": "無工具回傳"},
            ]), [{"results": [{"url": listed}, {"url": later}]}]

        def _generate(self, schema, instruction, context):
            draft = super()._generate(schema, instruction, context)
            candidate = draft.hypotheses[0]
            uploads = [row["id"] for row in context["evidence"] if row["kind"] == "file"]
            if not uploads:
                return draft
            return schema(hypotheses=[
                candidate.model_copy(update={"evidence_ids": uploads}),
                candidate.model_copy(update={"mechanism": "引用條件推演", "evidence_ids": [
                    row["id"] for row in context["conditional_inputs"] if row["kind"] == "opinion"]}),
            ], gaps=[])

    upload = b64encode("amount,year\n40,2024".encode()).decode()
    adapter = WithInputs(report)
    url = "/reports/test/revisions/1/hypothesis-tree"
    with TestClient(create_app(store, adapter)) as client:
        response = client.post(url, json={"parent_id": "scenario:bull:0", "mode": "followup", "inputs": [
            *({"kind": "news", "url": value} for value in (listed, later, unverified)),
            {"kind": "file", "filename": "figure.csv", "data": upload, "available_on": "2024-10-13"},
            {"kind": "file", "filename": "notes.csv", "data": upload},
            {"kind": "opinion", "text": "延後交付並非取消"},
        ]})
        assert response.status_code == 200, response.text
        group, child = response.json()["nodes"]
        assert [item["status"] for item in group["inputs"]] == [
            "usable", "excluded", "excluded", "usable", "context", "context",
        ]
        assert upload not in response.text and "截點後內文" not in response.text
        assert child["case"]["evidence_ids"] == [group["inputs"][3]["id"]]
        assert adapter.contexts[-1]["selected_hypothesis"] == report["stance_cases"][0]["cases"][0]
        assert [row["kind"] for row in adapter.contexts[-1]["conditional_inputs"]] == ["file", "opinion"]
        assert client.post(url, json={"parent_id": child["id"], "mode": "followup", "question": "再查一步"}).status_code == 200
        assert any(row["id"] == group["inputs"][3]["id"] for row in adapter.contexts[-1]["evidence"])
        assert client.post(url, json={"parent_id": "scenario:bear:0", "mode": "followup", "question": "旁支"}).status_code == 200
        assert not any(row["id"] == group["inputs"][3]["id"] for row in adapter.contexts[-1]["evidence"])
    saved = Store(store.path).hypothesis_tree("test", 1)["nodes"]
    assert next(node for node in saved if node["id"] == group["id"])["inputs"] == group["inputs"]


def test_next_question_reads_selected_branch_without_saving_or_using_other_inputs(tmp_path):
    report = json.loads(Path("docs/guidance-table/scenario-draft.json").read_text())
    store = Store(tmp_path / "suggest.sqlite")
    with store.connection() as db:
        db.execute("INSERT INTO runs VALUES ('test', 'run', 'key', '{}')")
        db.execute("INSERT INTO revisions VALUES ('test', 1, NULL, ?)", (encode(report),))

    class WithSuggestion(BranchRecorder):
        proposed = "同批設備驗收是否轉至下季？"
        reference = "asml-q3:guidance"

        def suggest_question(self, context):
            self.suggestion_context = context
            return QuestionDraft(action="ask", question=self.proposed, parent_question="訂單是否持續？",
                                 rationale="區分驗收時點與需求改變。", evidence_ids=[self.reference],
                                 check={"source": "公司財報", "metric": "同批設備驗收", "period": "本季至下季"},
                                 expectations=[
                                     {"explanation": "驗收遞延", "expected": "同批設備改至下季", "update": "收入移到下季"},
                                     {"explanation": "需求下修", "expected": "訂單取消或縮量", "update": "下修全年營收"},
                                 ])

    adapter = WithSuggestion(report)
    url = "/reports/test/revisions/1/hypothesis-tree"
    parent = "scenario:bull:0"
    with TestClient(create_app(store, adapter)) as client:
        other = client.post(url, json={"parent_id": "root", "mode": "custom", "stance": "旁支",
                                       "question": "旁支假設", "inputs": [{"kind": "opinion", "text": "旁支資料"}]})
        assert other.status_code == 200
        existing = client.get(url).json()["nodes"]
        response = client.post(url + "/suggestion", json={"parent_id": parent})
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["suggestion"]["action"] == "ask"
        assert [row["id"] for row in result["citations"]] == [adapter.reference]
        context = adapter.suggestion_context
        assert context["selected_hypothesis"] == report["stance_cases"][0]["cases"][0]
        assert context["related_hypotheses"] and context["conditional_inputs"] == []
        assert other.json()["nodes"][1]["case"] not in context["related_hypotheses"]
        assert client.get(url).json()["nodes"] == existing

        branch = client.post(url, json={"parent_id": parent, "mode": "followup", "question": adapter.proposed})
        assert branch.status_code == 200
        adapter.proposed = "同批設備驗收是否轉至下季?"
        repeat = client.post(url + "/suggestion", json={"parent_id": parent}).json()
        assert repeat["suggestion"]["action"] == "stop" and repeat["suggestion"]["question"] is None
        adapter.reference = "asml-q4:actual"
        ungrounded = client.post(url + "/suggestion", json={"parent_id": parent}).json()
        assert ungrounded["suggestion"]["action"] == "stop" and ungrounded["citations"] == []
        assert client.post(url + "/suggestion", json={"parent_id": "missing"}).status_code == 404
