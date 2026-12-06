import pytest
from pydantic import ValidationError

from research_app.adapters import AdapterError, Fixture, ModelAdapter
from research_app.hypothesis_questions import PerspectiveBatch, validate_perspectives
from research_app.schema import Event
from research_app.store import Store


def group(i):
    return dict(stance=f"立場{i}", premise=f"前提{i}", question=f"主問{i}？", counter_question=f"反問{i}？",
                check=dict(source="季報", metric="庫存", period="下一季"),
                expectations=[dict(explanation="提前備貨", expected="庫存回落", update="下修持續性"),
                              dict(explanation="需求持續", expected="庫存持平", update="上修持續性")],
                evidence_ids=[])


class Recorder(Fixture):
    perspective_questions = ModelAdapter.perspective_questions

    def __init__(self):
        self.calls = []

    def _generate(self, schema, instruction, context):
        self.calls.append(context)
        return schema(groups=[group(i) for i in range(context["perspective_count"])])


def event(**kwargs):
    return Event(event_text="某廠宣布擴產", as_of="2026-12-06T00:00:00Z", **kwargs)


def test_proactive_batch_create_render_and_reuse(tmp_path):
    store, adapter = Store(tmp_path / "events.sqlite"), Recorder()
    baseline = store.create(event(), adapter)
    assert store.create(event(perspective_count=0), adapter) == baseline
    assert not adapter.calls
    for count in [1, 3, 12]:
        payload = event(perspective_count=count)
        result = store.create(payload, adapter)
        assert store.create(payload, adapter) == result
        report = store.revision(result["report_id"], 1)
        assert len(report["perspective_questions"]) == count
        assert f"反問{count - 1}？" in report["markdown"]
    assert [c["perspective_count"] for c in adapter.calls] == [1, 3, 12]


@pytest.mark.parametrize("value", [-1, 13, 2.5, True, "3"])
def test_count_bounds(value):
    with pytest.raises(ValidationError):
        event(perspective_count=value)


@pytest.mark.parametrize("change", [dict(stance="立場０"), dict(counter_question="主問０"),
                                    dict(evidence_ids=["unknown"]), dict(premise="！")])
def test_bad_groups(change):
    batch = PerspectiveBatch(groups=[group(0), group(1) | change])
    with pytest.raises(ValueError):
        validate_perspectives(batch, dict(evidence=[], perspective_count=2))


def test_retry_does_not_publish_partial_batch(tmp_path):
    store = Store(tmp_path / "events.sqlite")
    adapter = Recorder()
    calls = []

    def incomplete(schema, instruction, context):
        calls.append(context)
        return schema(groups=[group(0)])

    adapter._generate = incomplete
    with pytest.raises(AdapterError):
        store.create(event(perspective_count=2), adapter)
    assert len(calls) == 2 and "validation_feedback" in calls[1]
    with store.connection() as db:
        assert db.execute("SELECT count(*) FROM runs").fetchone()[0] == 0
