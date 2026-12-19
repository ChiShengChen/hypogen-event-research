"""Check archived scores from individual traces and replay representative cases."""

import json
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path

import pytest

from research.hypogen2.stress import diagnose, replay
from research_app import receipt_stress as stress


def test_planner_protocol_and_archive_versions():
    for k, h in replay.read(replay.HERE / "results.json")["digests"].items():
        file = {
            "policy": Path(stress.__file__),
            "protocol": replay.HERE / "PROTOCOL.md",
        }.get(k, replay.HERE.parent / k / "cases.json")
        assert sha256(file.read_bytes()).hexdigest() == h


@pytest.mark.parametrize("batch", replay.BATCHES)
def test_trace_and_control_counts(batch):
    traces = replay.read(replay.HERE / "traces.json")[batch]
    data = replay.read(replay.HERE / "results.json")[batch]
    rows = [r for event in traces.values() for r in event["cases"].values()]
    assert len(rows) == 4 * len(replay.inputs(batch))
    group = data["absent"]
    for label, arm in {
        "before": "original",
        "legacy": "legacy",
        "swap": "swap",
        "after": "both",
    }.items():
        counts = Counter(r[label] for r in rows)
        assert all(counts[k] == group[arm][k] for k in replay.OUTCOMES)
    assert group["both"]["rows"] == sum(len(q) for r in rows for q, _ in r["path"])
    assert group["both"]["questions"] == sum(len(r["path"]) for r in rows)
    assert all(
        sum(len(q) for q, _ in r["path"]) <= 3 and len(r["path"]) <= 2 for r in rows
    )
    checks = [r["matched"] for r in rows if r["matched"]]
    assert group["matched"]["opportunities"] == len(checks)
    assert group["matched"]["uniform_rejections"] == round(
        float(sum(Fraction(*v) for v in checks)), 6
    )
    for group in ("full", "retained"):
        assert data[group]["original"] == data[group]["swap"]
        assert data[group]["original"]["correct"] == data[group]["both"]["correct"]
        assert not data[group]["both"]["wrong"]
    q, c = replay.inputs(batch)[0]
    name, issuer, groups, records = replay.evaluate((q, c))
    assert json.loads(json.dumps(records)) == traces[q]["cases"]
    assert name == q and issuer == traces[q]["issuer"]
    assert len(groups["retained"]) == 12


def test_replay_counts_and_simple_control_do_not_pool_development_cases():
    data = replay.read(replay.HERE / "results.json")
    for condition in replay.CONDITIONS:
        for arm in replay.ARMS:
            record = data["other_52"][condition][arm]
            for metric, value in record.items():
                assert value == sum(
                    data[d][condition][arm][metric] for d in replay.BATCHES[1:]
                )
    assert data["discrimination"]["absent"]["legacy"]["wrong"] == 36
    assert data["discrimination"]["absent"]["original"]["wrong"] == 49
    assert data["other_52"]["absent"]["both"]["wrong"] == 62
    for b, control in replay.read(replay.HERE / "diagnosis.json").items():
        assert (
            control["diversity_only"]["first"] == data[b]["absent"]["variety"]["wrong"]
        )
        assert (
            sum(v for k, v in control["ceiling"].items() if k.startswith("wrong_"))
            == data[b]["absent"]["both"]["wrong"]
        )


def test_cloud_example_exposes_an_omission_without_an_extra_question():
    q, c = replay.inputs("discrimination")[7]
    assert q == "Q08"
    t = replay.design.Trial(c, q)
    p = t.p.model_dump()
    p["rules"].pop(2)
    report = {"event_text": c["event"]}
    s = replay.old.Request(context=p)
    x = replay.old.inspect(report, s)["next"]
    y = stress.inspect(report, s)["next"]
    assert x["cost"] == y["cost"] == 1 and x["net_bits"] == y["net_bits"]
    assert x["predictions"] == {"K1": "1", "K2": "2", "K3": "1"}
    assert y["predictions"] == {"K1": "13", "K2": "3", "K3": "13"}
    s.replies.append(replay.live.Reading(key=y["key"], amount="19", source="模擬金額"))
    r = stress.inspect(report, s)
    assert r["status"] == "conflict" and not r["active"] and r["spent"] == 1


def test_oracle_against_all_affordable_pairs():
    cases = [
        (cost, frozenset(i for i in range(3) if mask & (1 << i)))
        for mask in range(8)
        for cost in (1, 2)
    ]
    for seq in product(cases, repeat=3):
        feasible = [
            k
            for k in (1, 2)
            for plan in combinations(seq, k)
            if sum(n for n, _ in plan) <= 3
            and not frozenset.intersection(*(s for _, s in plan))
        ]
        assert diagnose.min_questions(seq) == min(feasible, default=None)
