from base64 import b64encode
import json
from pathlib import Path

from fastapi.testclient import TestClient

from research_app.adapters import AdapterError, ScenarioCodex
from research_app.api import create_app
from research_app.hypothesis_automation import AutomationRequest, execute_run, start_run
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


def test_automation_follows_each_scenario_and_keeps_waiting_branch_history(tmp_path):
    report = json.loads(Path("docs/guidance-table/scenario-draft.json").read_text())
    store = Store(tmp_path / "automation.sqlite")
    with store.connection() as db:
        db.execute("INSERT INTO runs VALUES ('test', 'run', 'key', '{}')")
        db.execute("INSERT INTO revisions VALUES ('test', 1, NULL, ?)", (encode(report),))

    class Automated(BranchRecorder):
        def __init__(self, report):
            super().__init__(report)
            self.suggestions = []

        def suggest_question(self, context):
            stance = context["selected_node"]["stance"]
            self.suggestions.append((stance, context))
            count = sum(label == stance for label, _ in self.suggestions)
            return QuestionDraft(
                action="wait" if (stance, count) == ("空方", 2) else "ask",
                question=f"{stance}第{count}輪：同批設備驗收是否遞延？",
                parent_question="營收差額來自何處？", rationale="區分驗收遞延與需求減弱。",
                evidence_ids=["asml-q3:guidance"],
                check={"source": "公司財報", "metric": "同批設備驗收", "period": "本季至下季"},
                expectations=[
                    {"explanation": "驗收遞延", "expected": "同批設備改至下季", "update": "收入移到下季"},
                    {"explanation": "需求下修", "expected": "訂單取消或縮量", "update": "下修全年營收"},
                ],
            )

    adapter = Automated(report)
    url = "/reports/test/revisions/1/hypothesis-tree"
    request = {"request_id": "automatic-run-one", "parent_id": "root", "rounds": 2, "question": "解釋收入差額"}
    with TestClient(create_app(store, adapter)) as client:
        assert client.get(url + "/automation").json() == {"automation": None, "search_domains": []}
        run = client.post(url + "/automation", json=request)
        assert run.status_code == 202, run.text
        saved = client.get(url + "/automation").json()["automation"]
        assert saved["status"] == "completed" and saved["settings"]["rounds"] == 2
        assert [context["mode"] for context in adapter.contexts] == ["fanout", "followup", "followup", "followup"]
        assert adapter.contexts[0]["question"] == "解釋收入差額"
        assert [stance for stance, _ in adapter.suggestions] == ["多方", "空方", "多方", "空方"]
        assert all(context["as_of"] == report["as_of"] for _, context in adapter.suggestions)
        bull, bear = saved["branches"]
        assert [step["status"] for step in bull["steps"]] == ["generated", "generated"]
        assert bull["status"] == "limit" and bear["status"] == "wait"
        assert [step["status"] for step in bear["steps"]] == ["generated", "wait"]
        assert bear["steps"][1]["suggestion"]["rationale"] and not bear["steps"][1].get("group_id")
        assert bull["steps"][1]["parent_id"] == bull["steps"][0]["continuation_id"]
        assert bear["steps"][1]["parent_id"] == bear["steps"][0]["continuation_id"]
        assert [item["id"] for item in bull["steps"][0]["citations"]] == ["asml-q3:guidance"]
        nodes = {node["id"]: node for node in client.get(url).json()["nodes"]}
        assert nodes[saved["fanout_id"]]["parent_id"] == "root"
        assert nodes[bull["steps"][0]["group_id"]]["parent_id"] == bull["seed_id"]
        assert nodes[bear["steps"][0]["group_id"]]["parent_id"] == bear["seed_id"]
        assert client.post(url + "/automation", json=request).json()["automation"] == saved
        assert len(adapter.suggestions) == 4
        assert client.post(url + "/automation", json=request | {"rounds": 1}).status_code == 409
        assert client.post(url + "/automation", json=request | {"rounds": -1}).status_code == 422
        assert client.post(url + "/automation", json=request | {"rounds": 4}).status_code == 422
        assert client.post(url + "/automation", json=request | {"parent_id": "unknown"}).status_code == 404
    with TestClient(create_app(Store(store.path), adapter)) as reloaded:
        assert reloaded.get(url + "/automation", params={"run_id": request["request_id"]}).json()["automation"] == saved


def test_expired_automation_cannot_append_nodes_and_zero_rounds_only_fans_out(tmp_path):
    report = json.loads(Path("docs/guidance-table/scenario-draft.json").read_text())
    store = Store(tmp_path / "automation-expired.sqlite")
    with store.connection() as db:
        db.execute("INSERT INTO runs VALUES ('test', 'run', 'key', '{}')")
        db.execute("INSERT INTO revisions VALUES ('test', 1, NULL, ?)", (encode(report),))

    class NoFollowup(BranchRecorder):
        def suggest_question(self, context):
            raise AssertionError("Zero rounds should not invoke the suggestion model")

    adapter = NoFollowup(report)
    first, created = start_run(store, "test", 1, AutomationRequest(
        request_id="expired-automation", parent_id="root", rounds=0,
    ), adapter)
    assert created and first["status"] == "running"
    url = "/reports/test/revisions/1/hypothesis-tree/automation"
    with TestClient(create_app(store, adapter)) as client:
        payload = {"request_id": "fanout-only-run", "parent_id": "root", "rounds": 0}
        assert client.post(url, json=payload).status_code == 409
        with store.connection() as db:
            db.execute("UPDATE hypothesis_automation_runs SET lease_until = 0")
        assert client.get(url).json()["automation"]["status"] == "interrupted"
        execute_run(store, adapter, "test", 1, first["run_id"])
        assert adapter.contexts == []
        assert client.post(url, json=payload).status_code == 202
        result = client.get(url).json()["automation"]
        assert result["status"] == "completed"
        assert [context["mode"] for context in adapter.contexts] == ["fanout"]
        assert len(result["branches"]) == 2
        assert all(branch["status"] == "limit" and not branch["steps"] for branch in result["branches"])


class Searcher(BranchRecorder):
    """Asks every round; ``pages`` holds one search result per call."""

    def __init__(self, report, pages):
        super().__init__(report)
        self.pages, self.searches = list(pages), []

    def _generate(self, schema, instruction, context):
        draft = super()._generate(schema, instruction, context)
        found = [row["id"] for row in context["evidence"] if row["id"].startswith("input:")]
        if found:
            draft.hypotheses[0].evidence_ids = found[:1]
        return draft

    def suggest_question(self, context):
        return QuestionDraft(
            action="ask", question=f"第 {len(self.searches)} 次查什麼？", parent_question="營收差額來自何處？",
            rationale="區分驗收遞延與需求減弱。", evidence_ids=["asml-q3:guidance"],
            check={"source": "公司財報", "metric": "同批設備驗收", "period": "2024 年第三季"},
            expectations=[{"explanation": "遞延", "expected": "改至下季", "update": "收入移後"},
                          {"explanation": "下修", "expected": "訂單取消", "update": "下修營收"}])

    def search(self, schema, instruction, data):
        self.searches.append(data)
        sources = self.pages.pop(0)
        if isinstance(sources, Exception):
            raise sources
        trace = [{"results": [{"url": url} for url, _, _ in sources if "unseen" not in url]}]
        return schema(sources=[{"url": url, "published_on": day, "summary": text} for url, day, text in sources],
                      gaps=["公司未揭露逐台驗收時間。"]), trace


def searching_run(tmp_path, pages, rounds=1, **settings):
    report = json.loads(Path("docs/guidance-table/scenario-draft.json").read_text())
    store = Store(tmp_path / "search.sqlite")
    with store.connection() as db:
        db.execute("INSERT INTO runs VALUES ('test', 'run', 'key', ?)", (json.dumps({"search_domains": ["asml.com"]}),))
        db.execute("INSERT INTO revisions VALUES ('test', 1, NULL, ?)", (encode(report),))
    adapter = Searcher(report, pages)
    url = "/reports/test/revisions/1/hypothesis-tree"
    with TestClient(create_app(store, adapter)) as client:
        started = client.post(url + "/automation", json={
            "request_id": "searching-run", "parent_id": "root", "rounds": rounds, **settings})
        body = client.get(url + "/automation").json()
        assert body["search_domains"] == ["asml.com"]
        return report, adapter, started, body["automation"], client.get(url).json()["nodes"]


def test_followup_search_feeds_only_eligible_sources_to_the_branch(tmp_path):
    good = ("https://www.asml.com/news/a", "2024-10-10", "第三季有兩台設備驗收改至第四季。")
    report, adapter, started, run, nodes = searching_run(tmp_path, [
        [good, ("https://www.asml.com/news/late", "2024-10-16", "截止後的消息"),
         ("https://www.asml.com/unseen", "2024-10-01", "工具沒有回傳的網址"),
         ("https://example.com/x", "2024-10-01", "不在指定網域")],
        [("https://www.asml.com/news/late", "2025-01-29", "事後結果")],
        [good],
    ], rounds=2, public_domains=["ASML.com"])
    assert started.status_code == 202
    assert run["settings"]["public_domains"] == ["asml.com"]
    bull, bear = run["branches"]
    assert [step["status"] for step in bull["steps"]] == ["generated", "no_source"]
    found = bull["steps"][0]["search"]
    assert [item["url"] for item in found["sources"]] == [good[0]]
    assert found["after_cutoff"] == 1 and found["unverified_url"] == 2
    assert found["cited_ids"] == found["source_ids"]
    # The found text reaches the model as evidence and stays on the tree for later rounds.
    drafted = adapter.contexts[1]["evidence"]
    assert [row["quote"] for row in drafted if row["id"] in found["source_ids"]] == [good[2]]
    group = next(node for node in nodes if node["id"] == bull["steps"][0]["group_id"])
    assert group["inputs"][0]["kind"] == "search" and group["inputs"][0]["available_on"] == "2024-10-10"
    # The second round finds only what the branch already has, so it stops and names the missing item.
    assert bull["status"] == "no_source" and bull["steps"][1]["search"]["repeated"] == 1
    assert "同批設備驗收" in bull["steps"][1]["gaps"][0] and "公司未揭露逐台驗收時間。" in bull["steps"][1]["gaps"]
    # Hindsight never reaches a branch, and an empty search generates nothing.
    assert bear["status"] == "no_source" and "晚於報告截止時間" in bear["steps"][0]["gaps"][1]
    assert not bear["steps"][0].get("group_id")
    assert [context["mode"] for context in adapter.contexts] == ["fanout", "followup"]
    assert len(adapter.searches) == 3 and run["status"] == "completed"
    assert all(data["as_of"] == report["as_of"] for data in adapter.searches)
    assert adapter.searches[0]["unanswered_gaps"] == ["公司財報 · 2024 年第三季 · 同批設備驗收"]


def test_followup_search_rereads_a_cited_filing_and_isolates_failures(tmp_path):
    report = json.loads(Path("docs/guidance-table/scenario-draft.json").read_text())
    filing = report["evidence"][0]["source"]
    _, _, _, run, nodes = searching_run(tmp_path, [
        [(filing, "2024-10-15", "同一份公告另列已驗收與未驗收設備。")], AdapterError("Codex CLI 請求逾時"),
    ], public_domains=["sec.gov"])
    bull, bear = run["branches"]
    assert bull["steps"][0]["status"] == "generated"
    group = next(node for node in nodes if node["id"] == bull["steps"][0]["group_id"])
    assert "補充已引用過的同一份來源" in group["inputs"][0]["note"]
    assert bear["status"] == "error" and bear["steps"][0]["error"] == "Codex CLI 請求逾時"
    assert run["status"] == "partial"


def test_followup_search_is_off_without_domains_and_needs_a_search_engine(tmp_path):
    _, adapter, _, run, _ = searching_run(tmp_path, [])
    assert adapter.searches == [] and "public_domains" not in run["settings"]
    assert all(step["status"] == "generated" and "search" not in step
               for branch in run["branches"] for step in branch["steps"])
    adapter.search = None
    store = Store(tmp_path / "search.sqlite")
    url = "/reports/test/revisions/1/hypothesis-tree/automation"
    payload = {"request_id": "another-search", "parent_id": "root", "public_domains": ["asml.com"]}
    with TestClient(create_app(store, adapter)) as client:
        refused = client.post(url, json=payload)
        assert refused.status_code >= 400 and "Codex CLI" in refused.text
        assert client.post(url, json=payload | {"public_domains": ["https://asml.com/x"]}).status_code == 422
