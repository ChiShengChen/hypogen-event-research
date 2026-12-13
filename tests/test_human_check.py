"""Offline tests for the blind human check: no model calls."""
import json

import pytest

from research import economic_eval as ev
from research import economic_eval_fresh as fr
from research import human_check as hc

GROUPS = ["agreements"] * 12 + ["leadership"] * 12 + ["other disclosures"] * 12 + ["financing"] * 10 + ["transactions"] * 2
EVENTS = [{"id": f"FR{n:02}", "target": f"Issuer {n}", "date": "2026-12-08", "group": group,
           "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm", "evidence": f"Item 2.03. Note {n}. </script> " * 20}
          for n, group in enumerate(GROUPS, 1)]


def _setup(tmp_path, monkeypatch):
    root, output = tmp_path / "root", tmp_path / "output"
    (root / "research").mkdir(parents=True)
    (root / "research" / "human_check.py").write_text("# stand-in\n")
    store, orders = ev.Store(output / "fresh-nr4"), fr.make_orders(EVENTS)
    (store.root / fr.SEAL).write_text("{}")
    (store.root / "orders.json").write_text(json.dumps(orders))
    for event in EVENTS:
        key = f"{event['id']}-Terra"
        store.write(f"cards/{key}-N.json", {"card": {f: f"{f} 原生 {event['id']}" for f in ev.FIELDS} | {"baseline": ""}})
        store.write(f"cards/{key}-Nr4.json", {"card": {f: f"{f} 修補 {event['id']}" for f in ev.FIELDS}, "attempts": 1})
        for judge in fr.JUDGES:
            for flip in (0, 1):
                order = orders[f"{key}-Nr4vN"][::-1 if flip else 1]
                store.write(f"calls/{ev.ballot_key(event['id'], 'Terra', fr.PAIRS['Nr4vN'], judge, flip)}.json",
                            {"model": ev.JUDGES[judge], "receipt": {"cost_usd": .01},
                             "result": {"vote": "AB"[order.index("Nr4")], "reason": ""}})
    monkeypatch.setattr(fr, "load_events", lambda _root: (EVENTS, "cohort-hash"))
    return root, output


def test_sample_is_half_of_each_group_and_sides_are_balanced():
    sample = hc.draw(EVENTS)
    assert sample == hc.draw(EVENTS) and len(sample) == 24 == len({event["id"] for event in sample})
    counts = {group: sum(event["group"] == group for event in sample) for group in set(GROUPS)}
    assert counts == {"agreements": 6, "leadership": 6, "other disclosures": 6, "financing": 5, "transactions": 1}
    key = hc.assign(sample)
    assert sum(entry["A"] == "Nr4" for entry in key.values()) == 12 and list(key) == [f"P{n:02}" for n in range(1, 25)]


def test_the_page_names_no_arm_and_the_key_stays_outside_the_repository(tmp_path, monkeypatch):
    root, output = _setup(tmp_path, monkeypatch)
    seal = hc.build(root, output)
    html = (root / hc.DOCS / "review.html").read_text()
    embedded = json.loads(html.split('id="data">')[1].split("</script>")[0])
    assert len(embedded["pairs"]) == 24 and "Nr4" not in html and "原生" in html and "修補" in html
    assert all("baseline" not in pair[side] or pair[side]["baseline"] for pair in embedded["pairs"] for side in "AB")
    assert not (root / hc.DOCS / "key.json").exists()
    key = (output / "fresh-nr4" / "human-check" / "key.json").read_text()
    assert seal["key_sha256"] == hc.cohort.sha256(key.encode()) and seal["page_sha256"] == hc.cohort.sha256(html.encode())
    with pytest.raises(FileExistsError):
        hc.build(root, output)


def test_scoring_maps_sides_back_to_arms_and_compares_with_the_judges(tmp_path, monkeypatch):
    root, output = _setup(tmp_path, monkeypatch)
    seal = hc.build(root, output)
    key = json.loads((output / "fresh-nr4" / "human-check" / "key.json").read_text())
    answers = {"sample": seal["sample_sha256"], "answers": [
        {"pair": pair, "choice": "A" if entry["A"] == "Nr4" else "B", "note": "", "seconds": 60} for pair, entry in key.items()]}
    answers["answers"][0]["choice"] = "tie"
    answers["answers"][1]["choice"] = "A" if key["P02"]["A"] == "N" else "B"
    summary = hc.score(root, output, answers)["summary"]
    assert (summary["win"], summary["tie"], summary["loss"]) == (22, 1, 1) and summary["outcome"] == "supports"
    assert summary["agreement"]["sol"] == {"same": 22, "of": 24} and summary["median_seconds"] == 60
    answers["answers"][5]["choice"] = None
    assert hc.score(root, output, answers)["summary"]["outcome"] == "incomplete"


def test_scoring_refuses_a_changed_key_or_another_sample(tmp_path, monkeypatch):
    root, output = _setup(tmp_path, monkeypatch)
    seal = hc.build(root, output)
    with pytest.raises(ValueError, match="different sample"):
        hc.score(root, output, {"sample": "x", "answers": []})
    (output / "fresh-nr4" / "human-check" / "key.json").write_text("{}")
    with pytest.raises(ValueError, match="key differs"):
        hc.score(root, output, {"sample": seal["sample_sha256"], "answers": []})
