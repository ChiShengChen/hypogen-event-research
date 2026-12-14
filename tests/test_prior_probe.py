from copy import deepcopy
from collections import Counter
import pytest
from research.prior_probe import (
    CUES,
    ARMS,
    ROOT,
    KEYS,
    QUESTIONS,
    bit,
    build,
    make_plan,
)
from research.prior_score import (
    evaluate,
    verify,
    read,
    partition,
    policies,
    observe,
    intervals,
)
from research.revenue_panel import panel
from research.revenue_identification import leaders, solve

CASES = {c["id"]: c for c in panel()}
PLAN = make_plan(CASES)


def test_p_m_invisible_before_reveal():
    copy = deepcopy(CASES)
    for c in copy.values():
        c["y"]["P"] = 777
        c["y"]["M"] = -777
    assert make_plan(copy) == PLAN
    assert len(PLAN["tasks"]) == 56
    for task in PLAN["tasks"].values():
        assert set(task["bridge"]) == set(KEYS) | {"sum"}
        assert set(task["menu"].values()) == set(QUESTIONS)
        assert set("PM") <= set(solve(task["bridge"]))
    with pytest.raises(ValueError):
        build(PLAN, "question", {}, CASES)


def test_paired_tasks():
    initial, _ = build(PLAN, "initial", {})
    prev = {
        name: {t: dict(top="V", Confidence=55, feasible="1111") for t in data}
        for name, (_, data) in initial.items()
    }
    jobs, _ = build(PLAN, "question", prev)
    for b in range(8):
        for c in CUES:
            u = jobs[f"ordinary-{c}-{b}"][1]
            v = jobs[f"challenge-{c}-{b}"][1]
            assert u == v
            for k, row in u.items():
                assert row.get("analyst_tip", "none") == c
                assert {a: z for a, z in row.items() if a != "analyst_tip"} == jobs[
                    f"ordinary-none-{b}"
                ][1][k]
    for name, (_, data) in jobs.items():
        prev[name] = {t: "A" for t in data}
    update, mapping = build(PLAN, "update", prev, CASES)
    assert len(update) == 24 and len(set(mapping.values())) == 168
    prev["ordinary-P-0"]["T1"] = "B"
    update, mapping = build(PLAN, "update", prev, CASES)
    assert len(update) == 25 and len(set(mapping.values())) == 169
    for _, d in update.values():
        for row in d.values():
            assert not {"menu", "arm", "method", "actual"} & set(row)


def test_question_boundaries():
    assert [bit(q, -2, 2, 2) for q in QUESTIONS] == [
        False,
        False,
        True,
        True,
        False,
        True,
    ]
    assert [bit(q, 0, 0, 0) for q in QUESTIONS] == [False, False, True] * 2


def test_partitions_independent():
    for i, task in PLAN["tasks"].items():
        x = task["bridge"]
        v, f = x["V"][0], x["F"][0]
        b = max(abs(v), abs(f))
        gold, choices = partition(task, "P")
        assert set(gold) == set(solve(x))
        answers = {q: {flag: set() for flag in (True, False)} for q in QUESTIONS}
        size = 0
        for p in range(x["P"][0], x["P"][1] + 1):
            for m in range(x["M"][0], x["M"][1] + 1):
                if not x["sum"][0] <= p + m + v + f <= x["sum"][1]:
                    continue
                size += 1
                for k, z in [("M", m), ("P", p)]:
                    labels = leaders(dict(P=p, V=v, M=m, F=f))
                    answers[k + " > 0"][z > 0].update(labels)
                    answers["abs(" + k + ") > B"][abs(z) > b].update(labels)
                    answers["abs(" + k + ") >= B"][abs(z) >= b].update(labels)
        for opt in choices.values():
            assert opt["n_yes"] + opt["n_no"] == size
            assert set(opt["yes"]) == answers[opt["question"]][True]
            assert set(opt["no"]) == answers[opt["question"]][False]
            assert set(opt["yes"] + opt["no"]) == set(gold)
            assert set(leaders(CASES[i]["y"])) <= set(observe(CASES[i], opt)[1])
        p = policies(choices)
        assert choices[p["info"]]["remain"] == min(
            o["remain"] for o in choices.values()
        )
        assert choices[p["falsify"]]["kill"] == max(o["kill"] for o in choices.values())


def test_replay():
    prior, actions, opts = evaluate()
    assert len(prior) == 168 and len(actions) == 672 and len(opts) == 1008
    assert Counter(r["id"] for r in prior) == {i: 3 for i in CASES}
    seen = {}
    for r in actions:
        assert r["initial_hit"] + r["refuted"] <= 1
        if r["method"] not in ARMS:
            continue
        key = r["id"], r["cue"]
        if key in seen:
            a = seen[key]
            assert r["initial"] == a["initial"]
            assert (a["letter"] == r["letter"]) == (
                (r["receipt"], r["item"]) == (a["receipt"], a["item"])
            )
            if r["same"]:
                assert a["top"] == r["top"]
        seen[key] = r
        assert r["hit"] == r["initial_hit"] + r["rescued"] - r["harmed"]
    ci = intervals(prior, actions)
    assert all(r["valid"] <= 10000 for r in ci)


def test_sealed_inputs():
    assert PLAN == read("plan.json")
    verify(CASES, "initial")


def test_supplement_is_paired():
    from research.prior_rule_update import follow, prepare
    from research.prior_transitions import transitions

    assert prepare() == read("rule_plan.json")
    jobs, mapped, _ = follow()
    assert sum(len(batch) for batch in jobs.values()) == 55
    assert len(mapped) == 168
    prior, actions, _ = evaluate()
    responses = {
        (r["id"], r["cue"], r["letter"]): (r["receipt"], r["item"])
        for r in actions
        if r["method"] in ARMS
    }
    for r in actions:
        if r["method"] != "falsify":
            continue
        index = r["id"], r["cue"]
        base = responses.get((*index, r["letter"]))
        name, key = mapped[index]
        if base is None:
            assert jobs[name][key]["disclosure"] == r["question"]
            assert int(jobs[name][key]["answer"]) == r["answer"]
        else:
            assert base == (name, key)
    tr = list(transitions(prior, actions))
    assert len(tr) == 112
    assert sum(t["changed_set"] for t in tr) == 0


def test_decision_counterexample():
    from research.prior_utility import analysis

    rows = [r for r in analysis("S08", PLAN["tasks"]["S08"]) if r["initial"] == "F"]
    assert len(rows) == 6
    assert all(r["strict_gap"] == 1 and r["n"] == 16 for r in rows)
    assert max(r["expected_hits_numerator"] for r in rows) == 12
    assert max(r["expected_hits_numerator"] for r in rows if r["refute"] == 9) == 11


def test_rule_receipts():
    from research.prior_rule_update import follow
    from research.prior_probe import digest, MODEL, PROMPTS, ev
    from hashlib import sha256
    import json

    jobs, _, _ = follow()
    results = {}
    for name, d in jobs.items():
        r = read("calls/" + name + ".json")
        assert r["model"] == MODEL
        assert (
            r["prompt_sha256"]
            == sha256(
                (
                    PROMPTS["update"] + ev.SUFFIX + json.dumps(d, ensure_ascii=False)
                ).encode()
            ).hexdigest()
        )
        results[name] = r["result"]
    assert read("rule_update_seal.json") == dict(
        plan=digest(read("rule_plan.json")),
        requests=digest(jobs),
        answers=digest(results),
        batches=len(jobs),
    )
