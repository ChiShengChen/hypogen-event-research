"""Offline paired product checks. These examples do not estimate forecasting skill."""

import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from research.industry.forecast.v25 import study
from research_app import causal_graph, causal_model, causal_session, hypothesis_route
from research_app.adapters import Fixture
from research_app.schema import Event
from research_app.store import Store

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE.parents[1] / "research_app/examples"
GPU = "假設 GPU 供應商"
LATER = "2025-12-30T00:00:00Z"


def disclosure(
    supplier, customer, product, *, at="2025-03-10T10:00:00Z", document="source"
):
    """Invented one-paragraph disclosure in a disposable database, never a market observation."""
    quote = f"{supplier}向{customer}供應{product}。"
    return Event(
        event_text=quote,
        research_target=customer,
        as_of=at,
        documents=[
            {
                "id": document,
                "kind": "disclosure",
                "published_at": at,
                "obtained_at": at,
                "source": "https://example.org/disclosure",
                "paragraphs": {"supply": quote},
            }
        ],
        supply_edges=[
            {
                "supplier": supplier,
                "customer": customer,
                "product": product,
                "evidence_id": f"{document}:supply",
            }
        ],
    )


def follow(issuer, *, date=LATER, mode="replay", text=None):
    return Event(
        event_text=text or f"{issuer} 新一季展望，哪些說法需要獨立查核？",
        research_target=issuer,
        as_of=date,
        world_memory=mode,
        search_mode="off",
    )


def publish(db, event, engine=None, **options):
    rid = db.create(event, engine or Fixture(), **options)["report_id"]
    return db.revision(rid, 1)


def pair(db, event):
    control = publish(db, event.model_copy(update={"world_memory": "off"}))
    current = publish(db, event)
    original = control["forecast_translation"]["cards"]
    cards = current["forecast_translation"]["cards"]
    extra = cards[len(original) :]
    assert (
        original == cards[: len(original)]
        and control["evidence"] == current["evidence"]
    )
    assert all(c["origin"] == "memory" and not c["evidence_ids"] for c in extra)
    memory = current["world_memory"]
    assert len(extra) == len(memory["leads"])
    assert all(
        hypothesis_route.draft(current, c["id"], 1)["action"] == "ask" for c in extra
    )
    return {
        "issuer": event.research_target,
        "mode": event.world_memory,
        "original": len(original),
        "direct_links": len(memory["links"]),
        "lessons": [r["status"] for r in memory["lessons"]],
        "additional": [
            {
                "kind": q.get("route", q["kind"]),
                "question": q["question"],
                "citations": list(
                    dict.fromkeys(
                        q.get("source_evidence_ids", [])
                        + q.get("via_reference", {}).get("evidence_ids", [])
                    )
                ),
            }
            for q in memory["leads"]
        ],
    }


class GPUFixture(Fixture):
    """Register the original V25 GPU question in the offline product's bear scenario."""

    def hypotheses(self, context):
        result = super().hypotheses(context)
        bear = next(h for h in result.hypotheses if h.stance == "bear")
        bear.prediction = study.GPU["question"]
        bear.mechanism = study.GPU["mechanism"]
        return result


def register_gpu(db, *, target=GPU):
    report = publish(
        db,
        Event(
            event_text="自研 ASIC 與 GPU 淨價",
            research_target=target,
            as_of="2024-09-30T12:00:00Z",
            research_horizon=study.GPU["period"],
        ),
        GPUFixture(),
    )
    draft = next(
        c for c in causal_graph.drafts(report) if c["question"] == study.GPU["question"]
    )
    plan = study.gpu().model_copy(
        update={k: draft[k] for k in ("card_id", "original_sha256")}
    )
    rid = report["report_id"]
    key = causal_session.register(db, rid, 1, plan)["id"]
    return rid, plan, key


def gpu_steps(db, *, support=False):
    rid, plan, key = register_gpu(db)
    actual = causal_model.Actual(
        key=plan.baseline.key,
        eps="0.92",
        source="模擬",
        quote="模擬 EPS 0.92",
        **study.SIM,
    )
    causal_session.update(
        db, rid, 1, key, causal_session.Update(version=0, actual=actual)
    )
    before = datetime.now(UTC)
    checks = (
        [("fit", 90), ("cost", 9), ("migration", 14), ("net", 1050), ("price", 6)]
        if support
        else [("migration", 2)]
    )
    for version, (node, value) in enumerate(checks, 1):
        causal_session.update(
            db,
            rid,
            1,
            key,
            causal_session.Update(
                version=version, finding=study.observation(plan, node, value)
            ),
        )
    # Rebuild the earlier view *after* later observations were appended.
    return [pair(db, follow(GPU, date=t)) for t in (before, datetime.now(UTC))]


def run():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        db = Store(folder / "archive.db")
        for name in ("nvidia-h20", "asml-q3", "intel-high-na"):
            publish(
                db,
                Event.model_validate_json(
                    (EXAMPLES / f"{name}.json").read_text(encoding="utf8")
                ),
            )
        archive = [
            pair(db, follow(name))
            for name in ("NVIDIA", "ASML", "Intel", "NVIDIA Holdings")
        ]
        checks = [
            pair(db, follow("NVIDIA", mode="local")),
            pair(db, follow("NVIDIA", date="2025-04-10T00:00:00Z")),
        ]
        chain = Store(folder / "chain.db")
        publish(chain, disclosure("星河材料", "北辰光學", "光學玻璃", document="glass"))
        publish(chain, disclosure("北辰光學", "辰星設備", "鏡片", document="lens"))
        result = pair(chain, follow("辰星設備"))
        return {
            "scope": "離線開發檢查。同一題的關閉與開啟結果比較，原卡與當期證據不變，新增卡均可選取下一項查證。未評估準確率。",
            "archived_summaries": archive,
            "time_controls": checks,
            "fictional_chain": result,
            "simulated_eps_hit_then_refuted": gpu_steps(Store(folder / "refuted.db")),
            "simulated_eps_hit_then_supported": gpu_steps(
                Store(folder / "supported.db"), support=True
            ),
        }


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
