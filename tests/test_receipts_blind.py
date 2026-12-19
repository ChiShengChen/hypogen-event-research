"""No model or tokenizer is needed for protocol checks and replay of frozen data."""

from collections import Counter

import pytest

from research.hypogen2.receipts import compare, design, score, supplement
from research.hypogen2.receipts.design import HERE, SLOTS, read, table


@pytest.fixture(scope="module")
def inputs():
    cases = read(HERE / "cases.json")
    records = design.build(cases)
    raw = read(HERE / "first.json")
    truth = read(HERE / "worlds.json")
    return cases, records, raw, truth


def test_issue_roles_and_locks(inputs):
    cases, records, _raw, truth = inputs
    books = design.packets(records)
    assert design.seal(cases, books, truth) == read(HERE / "lock.json")
    assert set(records) == set(truth)
    assert set(truth.values()) <= set(SLOTS)
    assert Counter(r["kind"] for r in records.values()) == {
        "random": 4,
        "capped": 4,
        "alias": 4,
    }
    for s in ("0", "1"):
        a, b = [books[k + s]["items"] for k in ("open", "choice")]
        assert len(a) == 6 and list(a) == list(b)
        for q in a:
            assert set(a[q]) == {"event", "issuer", "period"}
            assert set(b[q]) == set(a[q]) | {"fields", "rules", "batches"}
            assert b[q]["batches"] == records[q]["archive"]
            assert len(b[q]["batches"]) == 6 and set(b[q]["rules"]) == set(SLOTS)
    for r in records.values():
        y = table(r)
        if r["kind"] == "random":
            assert r["archive"] == r["raw"]
        elif r["kind"] == "capped":
            assert all(len(set(row.values())) < 4 for row in y.values())
        else:
            assert len({tuple(row[k] for row in y.values()) for k in SLOTS}) < 4


def test_only_paid_changes_and_reviews_omit_menu(inputs):
    _, records, raw, truth = inputs
    books, maps = design.second(records, raw, truth)
    assert read(HERE / "second_lock.json") == {
        "first": design.summary(raw),
        "books": design.summary(books),
    }
    for s in ("0", "1"):
        a, b = [books[k + s]["items"] for k in ("preview", "answer")]
        for q in a:
            assert a[q]["paid"] is None
            assert (b[q] | {"paid": None}) == a[q]
            assert b[q]["paid"] == b[q]["predictions"].get(truth[q])
    assert maps["judge0"] != maps["judge1"]
    for judge in design.JUDGES:
        assert len(books[judge]["items"]) == 16
        for item in books[judge]["items"].values():
            assert set(item) == {"issuer", "event", "period", "question", "source"}
    swapped = {q: SLOTS[(SLOTS.index(t) + 1) % 4] for q, t in truth.items()}
    other, _ = design.second(records, raw, swapped)
    for n in ("preview0", "preview1", "judge0", "judge1"):
        assert other[n] == books[n]


def test_all_paths_replayed():
    r, _ = score.run()
    assert r == read(HERE / "results.json")
    for case in r["cases"].values():
        for k in ("1", "2"):
            starts = {p[0] for p in case["paths"][k] if p}
            assert len(starts) <= 1
        for group in ["closed", "open", "unfiltered"]:
            for count in case[group].values():
                assert sum(
                    count[k] for k in score.METRICS if k != "reads"
                ) == pytest.approx(4)
        for paths in case["traces"].values():
            for truth, (status, queries, kept) in paths.items():
                if status == "wrong":
                    assert truth not in case["draft"]["mapping"].values()
                assert len(set(queries)) == len(queries) <= 2


def test_additional_passes_only_see_first_proposal(inputs):
    _, records, raw, _ = inputs
    books, maps = supplement.prepare(records, raw)
    assert supplement.seal(books) == read(HERE / "supplement_lock.json")
    for s in ("0", "1"):
        a, b = [books[k + s]["items"] for k in ("repeat", "challenge")]
        for q in a:
            assert set(a[q]) == {"event", "issuer", "period", "fields", "target"}
            assert b[q] == a[q] | {"existing": raw["open" + s][q]["proposal"]["rules"]}
    for j in supplement.RATERS:
        assert len(maps[j]) == 24
        for v in books[j]["items"].values():
            assert set(v) == {"issuer", "period", "event", "question", "source"}
    assert compare.run()[0] == read(HERE / "supplement_results.json")


def test_extra_checks_preserve_the_original_decisions():
    from research.hypogen2.receipts import audit

    data = audit.run()
    assert data == read(HERE / "audit.json")
    assert data["example"]["remaining"] == ["K3"]
    assert data["cases"]["E11"]["boundary"]["K2"][0]["synthetic"]["alternative"] == "0"
