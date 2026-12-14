"""Run with python -m research.joint_sets.demo. The server uses an isolated temporary DB."""

from pathlib import Path
import json
from tempfile import TemporaryDirectory

from research_app.api import create_app
from research_app.adapters import Fixture
from research_app.store import Store, encode
from research_app.joint import Instrument, Influence, Plan, Optimizer, Observation
from research_app.joint_session import candidates, session_view, Start

HERE = Path(__file__).resolve().parent
DEMO_ID = "a5910000000000000000000000000001"


def example():
    report = json.loads(
        (HERE.parents[1] / "docs/guidance-table/scenario-draft.json").read_text()
    )
    pool, _ = candidates(report, [])
    assert [x["title"] for x in pool[3:]] == [
        "EUV 採購跨季回補",
        "既有指引已涵蓋擴產遞延",
        "設備收入跨年",
        "確認第三季接單低點是否延續",
    ]
    ids = [x["id"] for x in pool]
    plan = Plan(
        instruments=[
            Instrument(
                id=i, prior={4: 0.2, 6: 0.8}.get(n, 0.5), cost=0.04 if n == 7 else 0.06
            )
            for n, i in enumerate(ids, 1)
        ],
        edges=[
            Influence(parent=ids[6], child=ids[3], odds_ratio=16),
            Influence(parent=ids[6], child=ids[5], odds_ratio=0.0625),
        ],
        budget=0.10,
        depth=2,
    )
    return report, pool, plan


def run_demo(path):
    report, _, plan = example()
    store = Store(path)
    with store.connection() as db:
        event = (HERE.parents[1] / "research_app/examples/asml-q3.json").read_text()
        db.execute("INSERT INTO runs VALUES (?,'demo','demo',?)", (DEMO_ID, event))
        db.execute(
            "INSERT INTO revisions VALUES (?,1,NULL,?)", (DEMO_ID, encode(report))
        )
    initial = session_view(store, DEMO_ID, 1)
    session_view(store, DEMO_ID, 1, Start(token=initial["token"], plan=plan))
    return create_app(store, Fixture())


def replay():
    _, pool, plan = example()
    engine = Optimizer(plan, pool)
    names = {c["id"]: "H" + str(i) for i, c in enumerate(pool, 1)}

    def step(history):
        state = engine.state(history)
        item = dict(
            posterior={names[k]: round(v, 7) for k, v in state["posterior"].items()},
            selected=[names[k] for k in state["stop"]["selected_ids"]],
            spent=round(state["spent"], 6),
            decision=state["reason"],
            stop_value=round(state["stop"]["utility"], 7),
            net=round(state["value"] - state["stop"]["utility"], 7),
        )
        if state["next_id"]:
            q = state["next_id"]
            item["ask"] = names[q]
            item["outcomes"] = {
                result: step(
                    [
                        *history,
                        Observation(
                            id=q,
                            outcome=result,
                            source="demo-" + names[q],
                            note="Hypothetical, no realized financial results",
                        ),
                    ]
                )
                for result in ("support", "contradict", "unknown")
            }
        return item

    output = dict(
        assumptions_only=True,
        plan=plan.model_dump(),
        mapping={
            names[c["id"]]: dict(
                id=c["id"], title=c["title"], prediction=c["prediction"]
            )
            for c in pool
        },
        initial=step([]),
    )
    (HERE / "asml.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    )
    return output


if __name__ == "__main__":
    import uvicorn

    with TemporaryDirectory() as d:
        app = run_demo(Path(d) / "sandbox.sqlite")
        print(f"http://127.0.0.1:8031/?report={DEMO_ID}&view=joint", flush=True)
        uvicorn.run(app, host="127.0.0.1", port=8031)
