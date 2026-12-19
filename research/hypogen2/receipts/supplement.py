"""Lock post-hoc additions and blinded question rewrites separately from the main trial."""

from hashlib import sha256
from pathlib import Path

from research.hypogen2.compiler.replay import report
from research.hypogen2.p4.design import read, write
from research_app import receipt_alternatives as extra

from .design import HERE, REVIEW, build, live, part, permute, retrieve, summary

EXTRA = ["repeat0", "repeat1", "challenge0", "challenge1"]
RATERS = ["check0", "check1"]


def prepare(records, first):
    drafts = retrieve(records, first, "open")
    books, mapping = {}, {}
    for s in (0, 1):
        for mode in ("repeat", "challenge"):
            with_draft = mode == "challenge"
            books[mode + str(s)] = {
                "instruction": extra.CHALLENGE if with_draft else extra.INSTRUCTION,
                "items": {
                    q: extra.packet(
                        report(records[q]["view"]),
                        live.Proposal(**drafts[q]["proposal"]),
                        challenge=with_draft,
                    )
                    for q in part(records, s)
                },
            }
    cards = {}
    for q, r in records.items():
        p = live.Proposal(**drafts[q]["proposal"])
        for label, text in (
            ("original", p.question),
            ("explicit", extra.specific_question(p)),
        ):
            cards[label + q] = {**r["view"], "question": text, "source": p.source}
    for j in RATERS:
        mapping[j] = {f"A{i:02}": q for i, q in enumerate(permute(cards, j), 1)}
        books[j] = {
            "instruction": REVIEW,
            "items": {i: cards[q] for i, q in mapping[j].items()},
        }
    return books, mapping


def seal(books):
    files = [Path(extra.__file__), Path(__file__), HERE / "SUPPLEMENT.md"]
    return {
        "sources": {p.name: sha256(p.read_bytes()).hexdigest() for p in files},
        "books": summary(books),
    }


if __name__ == "__main__":
    import sys

    books, _ = prepare(build(read(HERE / "cases.json")), read(HERE / "first.json"))
    write(HERE / "supplement_lock.json", seal(books))
    for name, b in books.items():
        write(Path(sys.argv[1]) / (name + ".json"), b)
