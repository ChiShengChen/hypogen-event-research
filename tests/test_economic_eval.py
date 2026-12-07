"""Offline tests for the A0-A3 cohort and harness: no network, no model calls."""
import json
import subprocess
import zipfile
from collections import Counter

import pytest

from research import economic_eval as ev
from research import economic_eval_cohort as cohort
from research_app.adapters import Fixture
from research_app.scenario_research import ScenarioHypotheses

WORDS = " ".join(f"word{i}" for i in range(400))


def submission(*sections, filename="d123d8k.htm"):
    body = "".join(f"<p>{section}</p>\n" for section in sections)
    return (f"<SEC-DOCUMENT>\n<DOCUMENT>\n<TYPE>8-K\n<FILENAME>{filename}\n<TEXT>\n<html><body>{body}"
            "<p>SIGNATURES</p><p>Pursuant to the requirements</p></body></html>\n</TEXT>\n</DOCUMENT>\n").encode()


def test_excerpt_takes_first_substantive_mapped_item():
    document = submission("Item 2.02 Results of Operations. " + WORDS,
                          "Item 5.02 Departure of Directors. Too short.",
                          "Item 1.01 Entry into a Material Definitive Agreement. On October 3, 2026 &amp; " + WORDS,
                          "Item 9.01 Financial Statements and Exhibits.")
    found = cohort.excerpt(document)
    assert (found["group"], found["item"], found["filename"]) == ("agreements", "1.01", "d123d8k.htm")
    assert found["evidence"].startswith("Item 1.01 Entry into a Material Definitive Agreement. On October 3, 2026 & ")
    assert len(found["evidence"]) <= cohort.MAX_EXCERPT and not found["evidence"].endswith(" ")
    assert cohort.excerpt(submission("Item 8.01 Other Events. Short.")) is None
    assert cohort.excerpt(b"<DOCUMENT><TEXT>Item 1.01 x</TEXT></DOCUMENT>") is None


def test_screen_excludes_prior_issuers_and_non_operating_filers():
    exclusions = {"cik_set": {"123456"}, "names": ["ACME CORP"]}
    row = lambda cik, name: [cik, name, "8-K", "2026-10-15", f"edgar/data/{cik}/0000000000-26-000001.txt"]
    assert cohort.screen(row("0000123456", "NEW NAME INC"), exclusions) == "excluded_cik"
    assert cohort.screen(row("9", "ACME CORP /DE/"), exclusions) == "excluded_name"
    for name in ("FORD CREDIT AUTO LEASE TRUST 2026-A", "VERIZON MASTER TRUST", "GROWTH FUND LP", "XYZ RECEIVABLES LLC"):
        assert cohort.screen(row("9", name), exclusions) == "non_operating", name
    assert cohort.screen(row("9", "EASTGROUP PROPERTIES REALTY TRUST INC"), exclusions) is None


def test_selection_is_deterministic_capped_and_issuer_disjoint():
    groups = sorted(set(cohort.GROUPS.values()))
    rows = [[str(1000 + i % 150), f"ISSUER {i % 150}", "8-K", "2026-11-02", f"edgar/data/x/{i:010}-26-{i:06}.txt"]
            for i in range(400)]

    def probe(row):
        number = int(row[4][-10:-4])
        if number % 7 == 0:
            return "no_eligible_item", None, None
        return "eligible", {"group": groups[number % len(groups)], "item": "1.01", "filename": "a.htm",
                            "evidence": "text"}, "sha"

    chosen, log, total = cohort.select(rows, probe, workers=2)
    again, _, _ = cohort.select(rows, probe, workers=3)
    assert chosen == again and total == 400
    assert {split: len(events) for split, events in chosen.items()} == cohort.SIZES
    for split, events in chosen.items():
        assert max(Counter(e["group"] for e in events).values()) <= cohort.CAPS[split]
    ciks = [e["cik"] for events in chosen.values() for e in events]
    assert len(ciks) == len(set(ciks))
    assert [e["id"] for e in chosen["dev"]][:2] == ["DEV01", "DEV02"] and chosen["holdout"][0]["id"] == "HO01"
    assert {"repeat_issuer", "no_eligible_item"} <= {row["outcome"] for row in log}


def test_harvest_reads_text_and_archived_exclusion_lists(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "notes.md").write_text("see https://www.sec.gov/Archives/edgar/data/0000123456/000/x.htm")
    with zipfile.ZipFile(tmp_path / "audit.zip", "w") as archive:
        archive.writestr("inputs/exclusions.json", json.dumps({"names": ["Acme Corp"], "ciks": ["0777"]}))
        archive.writestr("inputs/old/exclusions.json", json.dumps(["888", "999"]))
        archive.writestr("records/a.json", json.dumps({"cik": "0000555"}))
    (tmp_path / "cohort").mkdir()
    (tmp_path / "cohort" / "dev.json").write_text('{"cik": "111"}')
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    found = cohort.harvest(tmp_path, tmp_path / "cohort")
    assert found["ciks"] == ["555", "777", "888", "999", "123456"]
    assert found["names"] == ["ACME CORP"]


def write_cohort(root, events):
    folder = root / cohort.OUT
    folder.mkdir(parents=True)
    for split in cohort.SIZES:
        (folder / f"{split}.json").write_text(json.dumps([e for e in events if e["split"] == split]))
    (folder / "exclusions.json").write_text(json.dumps({"ciks": ["1"], "names": []}))
    (folder / "cohort-log.csv").write_text("rank\n")
    files = {name: cohort.sha256((folder / name).read_bytes()) for name in cohort.SEALED_FILES}
    (folder / "seal.json").write_text(json.dumps({"files": files}))
    return folder


def test_verify_refuses_changed_or_overlapping_cohorts(tmp_path):
    events = [{"id": f"E{i}", "cik": str(100 + i), "split": "dev" if i < 12 else "holdout"} for i in range(60)]
    folder = write_cohort(tmp_path, events)
    assert cohort.verify(tmp_path)["files"]
    assert len(cohort.load(tmp_path, "holdout")) == 48
    (folder / "holdout.json").write_text("[]")
    with pytest.raises(ValueError, match="changed"):
        cohort.verify(tmp_path)


ROW = {"id": "DEV01", "target": "Acme Corp", "date": "2026-10-15", "group": "agreements",
       "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm",
       "evidence": "Item 1.01 Entry into a Material Definitive Agreement. Acme signed a supply agreement. " * 8}
USAGE = {"input_tokens": 1000, "cached_input_tokens": 400, "output_tokens": 100}


class Transport:
    """Fake codex: a valid production draft for Hypogen arms, a card for native, fixed ballots."""

    def __init__(self, fail=()):
        self.prompts, self.fail = [], list(fail)

    def __call__(self, model, prompt, schema):
        self.prompts.append((model, prompt))
        if self.fail:
            raise self.fail.pop(0)
        if "hypotheses" in schema["properties"]:
            data = json.loads(prompt.rsplit("\n\n", 1)[1])
            draft = Fixture().hypotheses(data).model_dump()
            result = ScenarioHypotheses(**draft, business_linkages=[], business_linkage_gap="待查連動業務。",
                                        stance_cases=[]).model_dump(mode="json")
        elif "vote" in schema["properties"]:
            result = {"vote": "A", "reason": "r"}
        else:
            result = {field: f"{field} text" for field in ev.FIELDS}
        return result, {"seconds": 0.5, "usage": USAGE}


def all_orders(events):
    return {f"{e['id']}-{b}-{x}v{y}": [x, y] for e in events for b in ev.MODELS for x, y in ev.COMPARISONS}


def test_arms_run_through_production_validation_and_are_recorded_once(tmp_path):
    transport = Transport()
    store = ev.Store(tmp_path, transport=transport)
    for arm in ("A0", "A1", "N"):
        ev.generate_one(store, ROW, "Luna", arm)
    cards = {arm: store.read(f"cards/DEV01-Luna-{arm}.json") for arm in ("A0", "A1", "N")}
    assert all(set(c["card"]) == set(ev.FIELDS) and c["errors"] == [] for c in cards.values())
    assert cards["A0"]["selection"] and cards["A1"]["candidates"]["shortlist"] >= 1
    raw = store.read("calls/DEV01-Luna-A1-0.json")["result"]
    assert cards["A1"]["candidates"]["generated_hypotheses"] == len(raw["hypotheses"]) > 0
    assert {model for model, _ in transport.prompts} == {"gpt-6-luna"}
    assert "ECONOMIC BRIDGE EXPERIMENT A1" in transport.prompts[1][1]
    assert "ECONOMIC BRIDGE" not in transport.prompts[0][1]
    for arm in ("A0", "A1", "N"):
        ev.generate_one(store, ROW, "Luna", arm)
    assert len(transport.prompts) == 3

    orders = all_orders([ROW])
    for flip in (0, 1):
        ev.judge_one(store, ROW, "Luna", ("A1", "A0"), "sol", flip, orders)
    assert store.read("calls/DEV01-Luna-A1vA0-sol-vote1.json")["model"] == "gpt-5.6-sol"
    summary = ev.report(store, [ROW], orders)
    rows = {(r["backbone"], r["comparison"]): r for r in summary["comparisons"]}
    # Both ballots say "A"; the second saw the order reversed, so the arms disagree: a tie.
    assert (rows["Luna", "A1 vs A0"]["tie"], rows["Luna", "A1 vs A0"]["pending"]) == (1, 0)
    assert rows["Luna", "A1 vs N"]["pending"] == 1 and rows["Astra", "A1 vs A0"]["pending"] == 1
    luna = {r["arm"]: r for r in summary["resources"] if r["backbone"] == "Luna"}
    assert luna["A1"]["calls_with_usage"] == 1 and luna["A1"]["usd"] == pytest.approx((600 * .1 + 400 * .01 + 100 * .5) / 1e6)
    assert summary["judges"]["sol"]["ballots"] == 2
    cross = {(r["backbone"], r["comparison"]): r for r in ev.report(store, [ROW], orders, "cross")["comparisons"]}
    assert cross["Luna", "A1 vs A0"]["judge"] == "opus" and cross["Luna", "A1 vs A0"]["pending"] == 1
    assert cross["Haiku", "A1 vs A0"]["judge"] == "sol"


def test_failed_attempt_is_retried_and_counted(tmp_path):
    store = ev.Store(tmp_path, transport=Transport(fail=[RuntimeError("bad output")]))
    ev.generate_one(store, ROW, "Sol", "N")
    card = store.read("cards/DEV01-Sol-N.json")
    assert card["card"] and card["attempts"] == 2 and card["errors"] == ["RuntimeError: bad output"]


def test_capacity_error_stops_dispatch_without_finishing_the_job(tmp_path):
    store = ev.Store(tmp_path, transport=Transport(fail=[ev.Unavailable("rate_limit: 429")]))
    ev.generate_one(store, ROW, "Sol", "A2")
    assert store.stop.is_set() and store.read("cards/DEV01-Sol-A2.json") is None
    assert "rate_limit" in (tmp_path / "ledger.jsonl").read_text()


def test_call_budget_stops_dispatch(tmp_path):
    store = ev.Store(tmp_path, transport=Transport(), max_calls=1)
    ev.generate_one(store, ROW, "Terra", "N")
    ev.generate_one(store, ROW, "Terra", "A0")
    assert store.read("cards/DEV01-Terra-N.json")["card"]
    assert store.read("cards/DEV01-Terra-A0.json") is None and store.stop.is_set()


def test_outcome_rules():
    pair, order = ("A1", "A0"), ["A1", "A0"]
    both = {"A1": {"m": 1}, "A0": {"m": 1}}
    assert ev.outcome(both, ["A", "B"], order, pair) == "A1"
    assert ev.outcome(both, ["B", "A"], order, pair) == "A0"
    assert ev.outcome(both, ["A", "A"], order, pair) == "tie"
    assert ev.outcome(both, ["tie", "B"], order, pair) == "tie"
    assert ev.outcome(both, ["A", None], order, pair) is None
    assert ev.outcome({"A1": None, "A0": {"m": 1}}, [None, None], order, pair) == "A0"
    assert ev.outcome({"A1": None, "A0": None}, [None, None], order, pair) == "tie"


def test_statistics():
    assert ev.sign_test(8, 1) == pytest.approx(0.0390625)
    assert ev.sign_test(0, 0) == 1.0 and ev.sign_test(3, 3) == 1.0
    assert ev.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    low, high = ev.bootstrap([1, 0.5, 0, 1, 1, 0.5], "seed", draws=2000)
    assert (low, high) == ev.bootstrap([1, 0.5, 0, 1, 1, 0.5], "seed", draws=2000)
    assert 0 <= low <= 4 / 6 <= high <= 1


def test_run_seal_refuses_changed_code(tmp_path, monkeypatch):
    events = [{"id": f"E{i}", "cik": str(100 + i), "split": "dev" if i < 12 else "holdout"} for i in range(60)]
    write_cohort(tmp_path, events)
    (tmp_path / "code.py").write_text("x = 1\n")
    monkeypatch.setattr(ev, "SEALED_CODE", ("code.py",))
    out = tmp_path / "run"
    orders = ev.seal_run(tmp_path, out, "dev", events[:12], "source")
    assert orders == ev.seal_run(tmp_path, out, "dev", events[:12], "source")
    assert set(orders["E0-Astra-A1vA0"]) == {"A1", "A0"}
    (tmp_path / "code.py").write_text("x = 2\n")
    with pytest.raises(ValueError, match="code"):
        ev.seal_run(tmp_path, out, "dev", events[:12], "source")


def test_plan_counts_jobs_and_ballots():
    events = [{"id": f"E{i}"} for i in range(12)]
    planned = ev.plan(events, list(ev.MODELS), list(ev.ARMS) + [ev.NATIVE])
    assert planned["generation_jobs"] == 12 * 7 * 5 and planned["ballots"] == {"sol": 2 * 12 * 7 * 7}
    assert planned["jobs_without_a_price_estimate"] == 12 * 3 * 5
    native_only = ev.plan(events, ["Luna"], ["A1", "N"], ev.parse_comparisons("A1vN"), ("sol", "opus"))
    assert native_only["ballots"] == {"sol": 24, "opus": 24}


class Completed:
    def __init__(self, stdout, returncode=0, stderr=""):
        self.stdout, self.returncode, self.stderr = stdout, returncode, stderr


def test_claude_transport_reads_structured_output_and_cost(monkeypatch):
    seen = {}

    def run(command, **options):
        seen["command"], seen["input"] = command, options["input"]
        return Completed(json.dumps({"is_error": False, "structured_output": {"vote": "tie", "reason": "r"},
                                     "total_cost_usd": 0.0123, "modelUsage": {"m": {}},
                                     "usage": {"input_tokens": 5, "cache_read_input_tokens": 100,
                                               "cache_creation_input_tokens": 900, "output_tokens": 40}}))

    monkeypatch.setattr(ev.subprocess, "run", run)
    result, receipt = ev.route("claude-sonnet-5-5", "prompt", ev.VOTE_SCHEMA)
    assert result == {"vote": "tie", "reason": "r"} and seen["input"] == "prompt"
    command = seen["command"]
    assert command[command.index("--model") + 1] == "claude-sonnet-5-5"
    assert command[command.index("--tools") + 1] == "" and "--no-session-persistence" in command
    assert receipt["usage"] == {"input_tokens": 1005, "cached_input_tokens": 100,
                                "cache_write_input_tokens": 900, "output_tokens": 40}
    assert ev.usd(receipt, "claude-sonnet-5-5") == 0.0123


@pytest.mark.parametrize("message, kind", [
    ("API Error: 400 Claude Code 2.1.278 does not support this model", ev.Unavailable),
    ("Not logged in. Please run /login", ev.Unavailable),
    ("API Error: 429 Too Many Requests", ev.Unavailable),
    ("Expected JSON but the model wrote prose", RuntimeError),
])
def test_setup_and_capacity_errors_stop_dispatch(monkeypatch, message, kind):
    monkeypatch.setattr(ev.subprocess, "run", lambda command, **options: Completed(
        json.dumps({"is_error": True, "result": message}), returncode=1))
    with pytest.raises(kind) as raised:
        ev.route("claude-haiku-5-5", "p", ev.VOTE_SCHEMA)
    assert (raised.type is ev.Unavailable) == (kind is ev.Unavailable)


def test_dev72_uses_the_sealed_72_events():
    from pathlib import Path
    events, source = ev.load_events(Path.cwd(), "dev72")
    assert len(events) == 24 and events[0]["id"] == "N01" and {e["split"] for e in events} == {"dev72"}
    assert source == "ee2067780e38365a2761ade506c1e32fd8205f77c7c7a7d63c3f6bb15cfb95fc"
