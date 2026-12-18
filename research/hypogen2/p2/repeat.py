"""Exploratory repeat after the first analysis. No pooling, new threshold or preference vote."""

from pathlib import Path

from .blind import outputs, require, tokens, write
from .design import ARMS, HERE, WRITERS, h, ordering, packets, read, render
from .score import credit, matched, outcomes, public_cases


def reshuffle():
    """Retain all 78 visible inputs, rotating batches and shuffling event order."""
    batches = packets()
    return {
        w: ordering(batches[WRITERS[i - 1]], "repeat-" + w)
        for i, w in enumerate(WRITERS)
    }


def export(folder):
    prompts = read(HERE / "prompts.json")
    folder = Path(folder)
    folder.mkdir(exist_ok=True)
    for w, batch in reshuffle().items():
        (folder / f"{w}.txt").write_text(
            prompts["common"] + "\n" + prompts["write"] + "\n" + render(batch),
            encoding="utf8",
        )


def original_order(batches, answers):
    aligned = {}
    for i, w in enumerate(WRITERS):
        source = WRITERS[i - 1]
        by_id = {r["id"]: r for r in answers[w]}
        aligned[source] = [by_id[r["id"]] for r in batches[source]]
    return aligned


def record(folder):
    batches = reshuffle()
    answers = {w: read(Path(folder) / f"{w}.json") for w in WRITERS}
    for w, rows in answers.items():
        require(
            [r["id"] for r in rows] == [r["id"] for r in batches[w]], "trial mismatch"
        )
    original = packets()
    outputs(original, original_order(original, answers))
    write(
        HERE / "repeat.json",
        {
            "first_result": h(read(HERE / "results.json")),
            "answers": answers,
            "visible_tokens": tokens(batches, answers),
        },
    )


def repeat(*, audit_tokens=False):
    original = read(HERE / "results.json")
    archive = read(HERE / "repeat.json")
    require(h(original) == archive["first_result"], "primary trial changed")
    answers = archive["answers"]
    for w, rows in reshuffle().items():
        require(
            [r["id"] for r in answers[w]] == [r["id"] for r in rows],
            "repeat order changed",
        )
    if audit_tokens:
        require(
            tokens(reshuffle(), answers) == archive["visible_tokens"],
            "repeat tokens changed",
        )
    batches = packets()
    second = outputs(batches, original_order(batches, answers))
    truth = outcomes(public_cases())
    panels = {}
    for family in ("S", "A"):
        cases = [r for r in original["cases"] if r["id"].startswith(family)]
        ids = [r["id"] for r in cases]
        first = {r["id"]: r["actions"] for r in cases}
        picks = {k: {a: second[k][a]["pick"] for a in ARMS} for k in ids}
        hits = {
            k: {a: credit(picks[k][a], *truth[k])["hit"] for a in ARMS} for k in ids
        }
        panels[family] = {
            "n": len(ids),
            "counts": {a: sum(hits[k][a] for k in ids) for a in ARMS},
            "changed_with_same_input": {
                a: [k for k in ids if first[k][a]["pick"] != picks[k][a]] for a in ARMS
            },
            "full_vs_links": matched([hits[k]["full"] - hits[k]["links"] for k in ids]),
            "different_picks": [
                k for k in ids if picks[k]["full"] != picks[k]["links"]
            ],
            "pick": picks,
            "hit": hits,
        }
    return panels
