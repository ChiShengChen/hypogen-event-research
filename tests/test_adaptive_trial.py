"""Offline invariants, including scores not requiring a tokenizer or an external API."""

from collections import Counter

from research.hypogen2.adaptive import ablation, design, regression, score
from research.hypogen2.p4.design import digest, read

HERE = design.HERE


def test_topic_and_mask_locks():
    manifest = read(HERE / "design_lock.json")
    aliases, sheets = design.packets()
    assert len(aliases) == 100
    assert digest(sheets) == manifest["sheets"]
    assert digest(design.RUBRIC) == manifest["rubric"]
    assert digest(design.DIRECT) == manifest["direct"]
    assert digest(read(HERE / "key.json")) == manifest["reference"]
    assert digest((HERE / "PROTOCOL.md").read_text()) == manifest["protocol"]
    for name, rows in sheets.items():
        assert len({aliases[r["id"]][:2] for r in rows}) == len(rows)
        assert all(set(r) == {"issuer", "period", "event", "id"} for r in rows)
        assert [r["id"] for r in rows] == [
            r["id"] for r in read(HERE / (name + ".json"))
        ]


def test_recovery_only_is_a_valid_ablation_of_the_same_trials():
    result = read(HERE / "results.json")
    assert ablation.diagnose(result) == read(HERE / "ablation.json")
    assert regression.audit() == read(regression.ARCHIVE)
    assert len(result["cases"]) == 100
    assert result["summary"]["calls"] == 100 + sum(
        row["tokens"][2] > 0 for row in result["cases"].values()
    )
    assert (
        Counter(row["action"] for row in result["cases"].values())
        == result["summary"]["actions"]
    )


def test_only_both_votes_on_both_dimensions_count():
    r = read(HERE / "results.json")
    ballots = {p: {} for p in ["u", "v"]}
    for p, records in ballots.items():
        for n in range(1, 4):
            for vote in read(HERE / f"{p}{n}.json"):
                records.setdefault(vote["id"], []).append(vote)
    for row in r["cases"].values():
        good = set()
        for arm, pair in row["votes"].items():
            assert set(pair) == set(ballots)
            for panel, v in pair.items():
                ballots[panel][v["id"]].remove(v)
            if all(v["fit"] == 1 and v["test"] == 1 for v in pair.values()):
                good.add(arm)
        assert row["pass"]["covered"] == bool(good.intersection(row["kept"]))
        for arm, which in row["methods"].items():
            assert row["pass"][arm] == (which in good)
    assert not any(v for panel in ballots.values() for v in panel.values())
    for method in ("direct", "normalized", "adaptive", "covered"):
        hits = [k for k, v in r["cases"].items() if v["pass"][method]]
        assert r["summary"][method] == {
            "hits": len(hits),
            "pairs": sum(k.endswith("a") and k[:2] + "b" in hits for k in hits),
        }
    assert score.compare(r["cases"], "direct") == r["summary"]["vs_direct"]


def test_pair_sign_flip_aggregates_within_company():
    assert score.sign_flip([0] * 50) == 1
    assert score.sign_flip([2, 2]) == 0.5
    assert score.sign_flip([1, 1, 1, 1, -1] + [0] * 45) == 0.375
    assert score.sign_flip([-2, 2, 0]) == 1
