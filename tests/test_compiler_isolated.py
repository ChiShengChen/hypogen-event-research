"""Rebuild isolated packets, decisions and reference values offline, without model calls."""

from copy import deepcopy

import pytest

from research.hypogen2.compiler_blind.isolated import design, score
from research.hypogen2.compiler_blind.isolated.design import HERE, read


@pytest.fixture(scope="module")
def study():
    pairs = read(HERE / "cases.json")
    records = design.build(pairs)
    inputs = design.packets(records)
    raw = read(HERE / "responses.json")
    computed = read(HERE / "results.json")
    return pairs, records, inputs, raw, computed


def test_locked_inputs_and_same_candidates(study):
    pairs, records, books, raw, _ = study
    assert design.lock(pairs, books) == read(HERE / "lock.json")
    assert len(raw) == len(books) == 8
    for side in (0, 1):
        names = [role + str(side) for role in design.ROLES]
        packets = [books[n]["items"] for n in names]
        assert all(len(rows) == 10 for rows in packets)
        assert len({row["issuer"] for row in packets[0]}) == 10
        for proposal, plain, control, diagnostic in zip(*packets, strict=True):
            assert set(proposal) == {"id", "issuer", "period", "event"}
            assert {k: plain[k] for k in proposal} == proposal
            assert set(plain) == set(proposal) | {"fields", "unit", "options"}
            for equipped in (control, diagnostic):
                assert {k: v for k, v in equipped.items() if k != "example"} == plain
                assert set(equipped["example"]) == {"rows", "columns", "values"}
            assert len(control["example"]["rows"]) == len(diagnostic["example"]["rows"])
            assert len(set(control["example"]["values"].values())) <= len(
                set(diagnostic["example"]["values"].values())
            )
    proposals = design.answers(records, raw, "generate")
    sheets, mapping = design.reviews(records, proposals)
    assert design.lock_review(raw, sheets) == read(HERE / "review_lock.json")
    assert mapping["a"] != mapping["b"]
    for name, sheet in sheets.items():
        assert len(sheet["items"]) == 20
        for entry in sheet["items"]:
            assert set(entry) == {"id", "issuer", "event", "period", "answer"}
            q = mapping[name][entry["id"]]
            assert entry["answer"] == proposals[q]


def test_replay_formulas_votes_and_primary_outcomes(study):
    _, records, _, raw, result = study
    proposals = design.answers(records, raw, "generate")
    _, mapping = design.reviews(records, proposals)
    votes = read(HERE / "votes.json")
    unmasked = {j: score.decisions(v, mapping[j]) for j, v in votes.items()}
    ranks = {arm: design.answers(records, raw, arm) for arm in design.ARMS}
    joint = []
    for q, case in result["cases"].items():
        record = records[q]
        expected = score.truth(record)
        assert len(expected) == 500 and case["gold"] == record["correct"]
        assert case["rank"] == {arm: ranks[arm][q] for arm in design.ARMS}
        assert case["votes"] == {j: v[q] for j, v in unmasked.items()}
        # The full command also recomputes the token counts with o200k_base.
        replay = score.check(proposals[q], record, expected, case["tokens"] <= 1200)
        assert replay == case["generation"]
        double = all(v["fit"] and v["test"] for v in case["votes"].values())
        assert case["dual"] == double and case["joint"] == (double and replay["hit"])
        if case["joint"]:
            joint.append(case["pair"])
    assert len(joint) == result["summary"]["joint"]["cases"]
    assert (
        sum(joint.count(k) == 2 for k in set(joint))
        == result["summary"]["joint"]["pairs"]
    )
    for arm in design.ARMS:
        assert result["summary"]["rank"][arm]["cases"] == sum(
            pick == records[q]["correct"] for q, pick in ranks[arm].items()
        )
    for arm in ("plain", "control"):
        assert result["summary"]["changes"][arm] == score.compare(
            result["cases"].values(), arm, "diagnostic"
        )


def test_books_reject_partial_or_crossed_answer_files(study):
    _, records, _, raw, _ = study
    wrong = deepcopy(raw)
    wrong["plain0"] = wrong["plain1"]
    with pytest.raises(ValueError, match="answer"):
        design.answers(records, wrong, "plain")
    with pytest.raises(ValueError, match="incomplete"):
        score.decisions({}, {"T01": "Q01"})
    with pytest.raises(ValueError, match="schema"):
        score.decisions(
            {"T01": {"fit": True, "test": 1, "reason": "OK"}}, {"T01": "Q01"}
        )


def test_pair_level_statistics_keep_fixed_and_broken_cases_separate():
    cases = [
        {"pair": 1, "rank": {"a": "K1", "b": "K2"}, "gold": "K2"},
        {"pair": 1, "rank": {"a": "K2", "b": "K3"}, "gold": "K2"},
        {"pair": 2, "rank": {"a": "K1", "b": "K3"}, "gold": "K4"},
        {"pair": 2, "rank": {"a": "K4", "b": "K4"}, "gold": "K4"},
    ]
    assert score.compare(cases, "a", "b") == {
        "gains": 1,
        "losses": 1,
        "switched": 3,
        "effect_pp": 0.0,
        "descriptive_sign_flip": 1.0,
    }


def test_preserve_first_attempt_and_distinguish_the_hour_alias():
    from research.hypogen2.compiler_blind.isolated.audit import hours

    first = read(HERE / "first_results.json")["summary"]
    today = read(HERE / "results.json")["summary"]
    diagnostic = read(HERE / "audit.json")
    assert first["compiled"]["cases"] == first["joint"]["cases"] == 0
    assert today["compiled"]["cases"] == 20
    assert today["joint"] == {"cases": 12, "pairs": 6}
    assert first["rank"] == today["rank"]
    assert hours("元/時") == hours("元/小時") == "元/小時"
    assert hours("元/分鐘") == "元/分鐘" and hours("時點") == "時點"
    assert len(diagnostic["hours_only"]) == 8 and diagnostic["ledger_matches"] == 10000
    assert sum(diagnostic["invalid_variants_blocked"].values()) == 100


@pytest.mark.parametrize(
    ("q", "period", "window", "baseline"),
    [
        ("一", "2024Q1", "2024年1月1日至3月31日", "2023年1月1日至3月31日"),
        ("二", "2021Q2", "2021年4月1日至6月30日", "2020年4月1日至6月30日"),
        ("三", "2029Q3", "2029年7月1日至9月30日", "2028年7月1日至9月30日"),
        ("四", "2027Q4", "2027年10月1日至12月31日", "2026年10月1日至12月31日"),
    ],
)
def test_equivalence_covers_other_years_and_quarters(q, period, window, baseline):
    from research_app.compiler_periods import normalize

    context = {
        "period": period,
        "event": period[:4] + "年第" + q + "季與去年同期相比。",
    }
    assert normalize(context, window, baseline)[:2] == ("本季", "去年同季")
    shared = period[:4] + "年及" + baseline[:4] + "年各" + window[5:]
    assert normalize(context, shared, baseline)[:2] == ("本季及去年同季", "去年同季")


def test_prior_quarter_across_year_and_explicit_evidence():
    from research_app.compiler_periods import normalize

    ctx = {"period": "2027Q1", "event": "出貨比較二〇二七年第一季與上季。"}
    result = normalize(
        ctx, "2027年1月1日至3月31日及2026年10月1日至12月31日", "以2026年第四季為基準"
    )
    assert result[:2] == ("本季及上季", "以上季為基準")
    assert len(result[2]) == 2 and all(x["quote"] in ctx["event"] for x in result[2])


@pytest.mark.parametrize(
    "text",
    [
        "比較2026年第三季與去年同期",
        "比較2027年第一季與上季",
        "比較2026年第二季與去年同期",
        "比較二〇二六年第三季與去年同期，但以財年結算",
        "假設二〇二六年第三季與第二季相比",
        "不比較二〇二六年第三季與第二季",
        "編號2026Q3與第二季",
        "預估二〇二六年第三季與第二季",
        "二〇二六年第三季與第二季與去年同期",
        "比較2026Q3與第二季。比較2026Q3與第二季",
        "財季2026Q3與第二季",
        "二〇二六年第三季與第四季",
    ],
)
def test_unverified_calendar_does_not_recover(text):
    from research_app.compiler_periods import normalize
    from research_app.earnings import EarningsError

    win = "2026年7月1日至9月30日"
    base = "2026年4月1日至6月30日"
    try:
        result = normalize({"period": "2026Q3", "event": text}, win, base)
    except EarningsError:
        return
    assert result == (win, base, [])


@pytest.mark.parametrize(
    "replacement",
    [
        "2026年7月2日至9月30日",
        "2026年7月1日至9月29日",
        "2026年7月1日至9月31日",
        "2026年7月1日至9月30日元",
        "編號2026年7月1日至9月30日",
        "2026年7月1日至9月30日另付30元",
        "2026年7月1日至9月30日延長30日",
        "2026年7月1日至9月30日及4月1日至7月1日",
    ],
)
def test_bad_calendar_never_enters_receipt(study, replacement):
    _, records, _, raw, _ = study
    r = records["Q06"]
    answer = deepcopy(design.answers(records, raw, "generate")["Q06"])
    answer["proposal"]["window"] = replacement
    assert not score.submit(r["view"], answer)["ready"]


def test_versioned_calendar_and_tampering(study):
    from research.hypogen2.compiler.replay import report
    from research_app import mechanism_compiler as mc
    from research_app.earnings import EarningsError

    _, records, _, raw, _ = study
    r = records["Q06"]
    answer = design.answers(records, raw, "generate")["Q06"]
    pool = score.submit(r["view"], answer)
    spec = pool["compiler"]
    assert spec["version"] == 3 and spec["program"] == answer["proposal"]
    assert len(spec["period_evidence"]) == 2
    assert "上季" in pool["candidates"][0]["plan"]["baseline"]
    assert mc.verify(report(r["view"]), pool)
    spec["period_evidence"][0]["quote"] = "上季"
    with pytest.raises(EarningsError):
        mc.verify(report(r["view"]), pool)


def test_registration_uses_same_verified_calendar(study, tmp_path):
    from fastapi.testclient import TestClient
    from test_unified import configuration, post

    from research_app.adapters import Fixture
    from research_app.api import create_app
    from research_app.schema import Event
    from research_app.store import Store

    _, records, _, raw, _ = study
    r = records["Q09"]["view"]
    db = Store(tmp_path / "db")
    rid = db.create(
        Event(
            event_text=r["event"],
            research_target=r["issuer"],
            research_horizon=r["period"],
            as_of="2026-06-01T00:00:00Z",
        ),
        Fixture(),
    )["report_id"]
    path = f"/reports/{rid}/revisions/1/forecast-translation/unified"
    proposal = design.answers(records, raw, "generate")["Q09"]["proposal"]
    with TestClient(create_app(db, Fixture())) as api:
        pool = post(api, path + "/compiler/manual", proposal)
        cfg = configuration(pool)
        cfg.update(
            scope=r["issuer"],
            period=r["period"],
            period_end="2026-09-30",
            deadline="2026-11-20T00:00:00Z",
            settings=cfg["settings"][:1],
            size=1,
        )
        assert post(api, path + "/preview", cfg)["state"]["next_id"] == "C1"
        assert post(api, path + "/start", cfg)["key"]
