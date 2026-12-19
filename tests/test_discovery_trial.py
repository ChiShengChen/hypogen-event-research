"""Offline, model-free replay. Event-level comparisons and masked judge controls."""

from research.hypogen2.discovery import design, diagnosis, preflight, score
from research.hypogen2.discovery.design import ARMS, HERE, read
from research.hypogen2.receipts.score import METRICS


def test_packets_are_projected_and_blind():
    cases = read(HERE / "cases.json")
    records = design.build(cases)
    a = read(HERE / "answers.json")
    counts = read(HERE / "usage.json")
    assert design.seal(cases, records) == read(HERE / "lock.json")
    assert len(records) == 16
    for book in design.first(records).values():
        assert len(book["items"]) == 8
        assert all(
            set(x) == {"issuer", "event", "period"} for x in book["items"].values()
        )
    p = design.drafts(records, a["start"], counts["start"])
    assert all(p.values())
    books = design.second(records, p)
    for side in ("0", "1"):
        plain = books["plain" + side]["items"]
        guide = books["guide" + side]["items"]
        assert plain.keys() == guide.keys()
        for q, entry in plain.items():
            assert set(entry) == {
                "issuer",
                "period",
                "event",
                "target",
                "existing",
                "fields",
            }
            assert guide[q] == {**entry, "probes": guide[q]["probes"]}
    opts, errors = design.arms(records, p, books, a["extensions"], counts["extensions"])
    assert not errors
    reviews, keys, idx = design.masked(records, opts)
    assert keys["blind0"] != keys["blind1"]
    for role, b in reviews.items():
        for alias, card in b["items"].items():
            assert set(card) == {"event", "original", "fields", "target", "options"}
            q = keys[role][alias]
            assert idx[q]["control"] in card["options"].values()
            assert idx[q]["control"] in card["original"]
    assert all(
        len(r["archive"]) == len(r["sparse"]) == 6
        and all(len(rows) == 1 for rows in r["sparse"].values())
        for r in records.values()
    )


def test_all_worlds_are_retained_and_scores_reproduce():
    frozen = score.verify()
    for arm in ARMS:
        for store in score.ARCHIVES:
            total = frozen["summary"][arm][store]
            assert sum(total[k] for k in METRICS if k != "reads") == 64
            assert total["reads"] <= 128
            assert total["warn_correct"] <= total["correct"]
            assert total["warn_wrong"] <= total["wrong"]
            for event in frozen["events"].values():
                for state, ids, active, flags in event[arm]["traces"][store].values():
                    assert len(ids) == len(set(ids)) <= 2
                    if flags:
                        assert len(active) == 1 and state in ("correct", "wrong")
                        assert not set(ids).intersection(flags)
    assert frozen["review"]["false_novel"] == 0
    assert frozen["review"]["controls"] == 32
    assert frozen["summary"]["draft"]["archive"]["unavailable"] == 0
    assert frozen["guide_minus_plain"]["correct"]["net"] == -1


def test_post_hoc_pause_is_separate_from_the_frozen_result():
    extra = preflight.run()
    frozen = read(HERE / "results.json")["summary"]
    assert extra == read(HERE / "preflight.json")
    for arm in ARMS:
        for archive in score.ARCHIVES:
            replay = extra[arm][archive]
            if arm in ("plain", "guide"):
                assert set(replay["changed"]) == {"D14"}
                assert frozen[arm][archive]["unavailable"] == 4
                assert replay["scores"]["unavailable"] == 0
            else:
                assert (
                    not replay["changed"] and replay["scores"] == frozen[arm][archive]
                )


def test_full_reference_diagnostic_preserves_ties():
    data = diagnosis.run()
    assert data == read(HERE / "diagnosis.json")
    assert data["archive"]["reference"] == {"one": 50, "two": 54, "all": 54}
    for record in data.values():
        assert all(sum(x.values()) == 64 for x in record["arms"].values())
        assert record["events"]["D07"]["identifiable"] == []
        assert record["reference"]["two"] == record["reference"]["all"]
