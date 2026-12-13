"""Offline tests for the fresh-cohort confirmation of Nr4: no model calls, no network."""
import json

import pytest

from research import economic_eval as ev
from research import economic_eval_cohort as cohort
from research import economic_eval_fresh as fr

EVENTS = [{"id": f"FR{n:02}", "target": f"Issuer {n}", "date": "2026-12-08", "group": "financing",
           "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm",
           "evidence": "Item 2.03 Creation of a Direct Financial Obligation. The company issued a note of $65,000. " * 8}
          for n in range(1, 5)]
CARD = {field: f"{field} 原稿" for field in ev.FIELDS}


def _other(tag: str) -> dict:
    return CARD | {"condition": f"主要替代解釋是一般展期安排。{tag}"}


def _store(tmp_path, votes: dict, attempts: dict | None = None):
    """Four events with all four cards; `votes[event]` is the Nr4-vs-N outcome under both judges."""
    store, orders = ev.Store(tmp_path / "out"), fr.make_orders(EVENTS)
    for event in EVENTS:
        key = f"{event['id']}-Terra"
        store.write(f"cards/{key}-N.json", {"card": CARD})
        store.write(f"cards/{key}-Nr4.json", {"card": _other("Nr4"), "patched": True, "fallback": False,
                                             "attempts": (attempts or {}).get(event["id"], 1)})
        store.write(f"cards/{key}-Ng.json", {"card": _other("Ng")})
        store.write(f"cards/{key}-Nx.json", {"card": _other("Nx")})
        for name, pair in fr.PAIRS.items():
            winner = votes[event["id"]] if name == "Nr4vN" else None
            for judge in fr.JUDGES:
                for flip in (0, 1):
                    order = orders[f"{key}-{name}"][::-1 if flip else 1]
                    vote = "tie" if winner is None else "AB"[order.index(winner)]
                    store.write(f"calls/{ev.ballot_key(event['id'], 'Terra', pair, judge, flip)}.json",
                                {"model": ev.JUDGES[judge], "result": {"vote": vote, "reason": ""},
                                 "receipt": {"seconds": 1, "usage": {}, "cost_usd": .04}})
    return store, orders


def test_cohort_settings_apply_only_inside_the_context():
    before = {name: getattr(cohort, name) for name in fr.SETTINGS}
    with fr.fresh_cohort():
        assert cohort.SIZES == {"fresh": 48} and cohort.WINDOW[0] > before["WINDOW"][1]
        assert cohort.SALT != before["SALT"]
    assert {name: getattr(cohort, name) for name in fr.SETTINGS} == before


def test_the_cohort_needs_a_declared_contact(tmp_path):
    with pytest.raises(SystemExit, match="SEC_USER_AGENT"):
        fr.build_cohort(tmp_path, tmp_path / "cache", "  ")


def test_arm_names_and_orders():
    assert (fr.NATIVE, fr.ARM, fr.GENERIC, fr.LEAD) == ("N", "Nr4", "Ng", "Nx")
    orders = fr.make_orders(EVENTS)
    assert orders == fr.make_orders(EVENTS) and len(orders) == len(EVENTS) * len(fr.PAIRS)
    assert all(sorted(order) == sorted(fr.PAIRS[key.rsplit("-", 1)[1]]) for key, order in orders.items())


def test_seal_refuses_a_change_after_the_first_call(tmp_path, monkeypatch):
    root = tmp_path / "root"
    for path in fr.SEALED_CODE:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(path)
    fr.seal(root, tmp_path / "out", EVENTS, "cohort-hash")
    fr.seal(root, tmp_path / "out", EVENTS, "cohort-hash")
    (root / fr.PLAN).write_text("edited plan")
    with pytest.raises(ValueError, match="code"):
        fr.seal(root, tmp_path / "out", EVENTS, "cohort-hash")


def test_report_scores_pairs_and_decides(tmp_path):
    store, orders = _store(tmp_path, {"FR01": "Nr4", "FR02": "Nr4", "FR03": "Nr4", "FR04": "Nr4"},
                           attempts={"FR04": 2})
    summary = fr.report(store, EVENTS, orders)
    primary = next(c for c in summary["comparisons"] if c["comparison"] == "Nr4vN" and c["judge"] == "sol")
    assert (primary["win"], primary["tie"], primary["loss"], primary["score"]) == (4, 0, 0, 1.0)
    assert primary["verdict"] == "above" and primary["single_attempt"]["decided"] == 3
    assert summary["decision"]["primary"]["outcome"] == "confirmed"
    assert summary["decision"]["defect_list"]["outcome"] == "no_detectable_difference"
    assert summary["nr4_cards"] == {"delivered": 4, "patched": 4, "fallback": 0, "retried": 1}
    assert json.loads((store.root / "report" / "decision.json").read_text()) == summary["decision"]


def test_missing_ballots_stay_pending_and_mark_the_comparison_incomplete(tmp_path):
    store, orders = _store(tmp_path, {event["id"]: "Nr4" for event in EVENTS})
    (store.root / f"calls/{ev.ballot_key('FR01', 'Terra', fr.PAIRS['Nr4vN'], 'opus', 0)}.json").unlink()
    _, summary = fr.compare(store, EVENTS, orders, "Nr4vN", "opus")
    assert (summary["pending"], summary["decided"], summary["incomplete"]) == (1, 3, True)


@pytest.mark.parametrize("sol, opus, degraded, outcome", [
    ("above", "above", False, "confirmed"), ("above", "above", True, "confirmed_less_faithful"),
    ("above", "inconclusive", False, "supported_by_one_judge"), ("above", "below", False, "judges_disagree"),
    ("inconclusive", "inconclusive", False, "not_confirmed"), ("below", "inconclusive", False, "nr4_loses")])
def test_decision_rules(sol, opus, degraded, outcome):
    cell = lambda verdict: {"verdict": verdict, "incomplete": False}
    results = {name: {"sol": cell("inconclusive"), "opus": cell("inconclusive")} for name in fr.PAIRS}
    results["Nr4vN"] = {"sol": cell(sol), "opus": cell(opus)}
    results["Nr4vNx"] = {"sol": cell("below"), "opus": cell("below")}
    decision = fr.decide(results, {"degraded": degraded})
    assert decision["primary"]["outcome"] == outcome
    assert decision["research_lead"]["outcome"] == "nr4_behind"


def test_guard_stops_a_step_that_would_pass_the_budget(tmp_path):
    store = ev.Store(tmp_path / "out")
    store.write("calls/a.json", {"model": ev.JUDGES["opus"], "result": {}, "receipt": {"cost_usd": fr.BUDGET_USD - 1}})
    fr.guard(store.root, .5)
    with pytest.raises(SystemExit, match="budget"):
        fr.guard(store.root, 1.5)


def test_plan_prices_every_step_in_order(tmp_path):
    steps = fr.plan(tmp_path, 48)["steps"]
    assert [step["step"] for step in steps] == ["generate: N, Nr4, Ng, Nx"] + [
        f"{name}: {judge}" for name in fr.PAIRS for judge in fr.JUDGES]
    assert steps[-1]["cumulative"] == pytest.approx(sum(step["usd"] for step in steps), abs=.05)


def test_cohort_step_draws_seals_and_redacts_with_a_fake_edgar(tmp_path, monkeypatch):
    """The whole cohort step against a fake EDGAR: window, exclusions, redaction, then loading."""
    import subprocess

    root = tmp_path / "repo"
    (root / "docs").mkdir(parents=True)
    # An earlier cohort's issuer, committed, must be excluded.
    (root / "docs" / "earlier.json").write_text(json.dumps([{"cik": "0000000101", "url": "edgar/data/101/a.htm"}]))
    for name in ("economic_eval_cohort.py", "economic_generation.py"):  # the builder seals their hashes
        (root / "research").mkdir(exist_ok=True)
        (root / "research" / name).write_text("# stand-in\n")
    for command in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.com",
                                                   "commit", "-qm", "seed"]):
        subprocess.run(["git", *command], cwd=root, check=True)
    body = "Item 2.03 Creation of a Direct Financial Obligation. " + "The company issued senior notes. " * 30
    filings = {f"edgar/data/{cik}/0000000000-26-{cik:06}.txt": day
               for cik, day in ((101, "2026-12-08"), (102, "2026-12-08"), (103, "2026-12-09"), (104, "2026-12-10"),
                                (105, "2026-12-04"), (106, "2026-12-12"))}
    index = "\n".join(f"{name.split('/')[2]}|ISSUER {name.split('/')[2]} INC|8-K|{day}|{name}"
                      for name, day in filings.items())

    class FakeSec:
        def __init__(self, user_agent):
            assert "@" in user_agent

        def get(self, url, document_only=False):
            if url.endswith("master.idx"):
                return index.encode()
            return f"<DOCUMENT><FILENAME>a.htm\n<TEXT>{body}</TEXT></DOCUMENT>".encode()

    monkeypatch.setattr(cohort, "Sec", FakeSec)
    monkeypatch.setitem(fr.SETTINGS, "SIZES", {"fresh": 3})
    agent = "Research contact@example.com"
    seal = fr.build_cohort(root, tmp_path / "cache", agent, workers=1)
    assert seal["window"] == ["2026-12-05", "2026-12-11"] and seal["rules"]["sizes"] == {"fresh": 3}
    assert agent not in (root / fr.COHORT_OUT / "seal.json").read_text()
    assert seal["user_agent"]["sha256"] == cohort.sha256(agent.encode())
    events, source = fr.load_events(root)
    # 101 is excluded, 105 and 106 fall outside the window: the three left are the cohort.
    assert sorted(event["cik"] for event in events) == ["102", "103", "104"]
    assert all(event["id"].startswith("FR") and event["split"] == "fresh" for event in events)
    assert source == cohort.sha256((root / fr.COHORT_OUT / "seal.json").read_bytes())
    assert cohort.SIZES != {"fresh": 3}  # the sealed builder's own settings are back
    with pytest.raises(FileExistsError):
        fr.build_cohort(root, tmp_path / "cache", agent, workers=1)


def test_the_whole_run_offline_with_a_fake_model(tmp_path):
    """Generate, judge and report through the real arm modules, with a transport that answers by schema."""
    from research import economic_eval_revise as rv

    def transport(model, prompt, schema):
        fields = schema["properties"]
        if "vote" in fields:
            answer = {"vote": "A", "reason": "較能區分替代解釋"}
        else:
            tag = "審稿後" if "issues" in fields else "二稿" if '"draft"' in prompt else "初稿"
            answer = {field: f"{field}：{tag}的內容" for field in ev.FIELDS}
            if "issues" in fields:
                answer["issues"] = [{"code": "no_rival", "note": "沒有替代解釋"}]
        return answer, {"seconds": .1, "usage": {}, "cost_usd": .01}

    store, orders = ev.Store(tmp_path / "out", transport=transport), fr.make_orders(EVENTS)
    assert fr.generate(store, EVENTS, 2) == {"N": 4, "Nr4": 4, "Ng": 4, "Nx": 4}
    for name, pair in fr.PAIRS.items():
        for judge in fr.JUDGES:
            ballots = rv.ballot_jobs(store, EVENTS, fr.BACKBONES, pair, judge, orders)
            assert len(ballots) == 8
            ev.dispatch(store, ev.judge_one, ballots, 2, f"test-{name}-{judge}")
    summary = fr.report(store, EVENTS, orders)
    assert all(c["pending"] == 0 and c["decided"] == 4 and not c["incomplete"] for c in summary["comparisons"])
    # A always wins the first ballot and loses the swapped one, so every pair is a tie.
    assert all(c["tie"] == 4 for c in summary["comparisons"])
    assert summary["decision"]["primary"]["outcome"] == "not_confirmed"
    assert summary["nr4_cards"]["delivered"] == 4 and summary["numbers"]["cards"]["Nr4"] == 4
    assert summary["spent_usd"] == pytest.approx(.01 * (4 * 4 + 6 * 8), abs=.02)
    assert rv.ballot_jobs(store, EVENTS, fr.BACKBONES, fr.PAIRS["Nr4vN"], "sol", orders) == []
