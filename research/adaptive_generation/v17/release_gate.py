"""Score human-reviewed fresh events only. Zero inference, no synthetic replacements."""
import argparse
from collections import Counter
import json
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, Field, StrictBool, model_validator

from research_app.schema import Nonempty, Schema


class Result(Schema):
    event_id: Nonempty
    family: Literal["earnings", "policy", "supply", "technology", "transaction", "breaking"]
    cutoff: AwareDatetime
    source_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    unseen: StrictBool
    sufficient: StrictBool
    delivered: StrictBool
    stances: int = Field(ge=0, le=4, strict=True)
    cards: int = Field(ge=0, le=4, strict=True)
    distinct: int = Field(ge=0, le=4, strict=True)
    checkable: int = Field(ge=0, le=4, strict=True)
    unsupported_material_numbers: int = Field(ge=0, strict=True)
    abstained: StrictBool
    matching_budget: StrictBool
    judge_id: Nonempty
    blinded_first: Literal["A", "B", "tie"]
    blinded_swapped: Literal["A", "B", "tie"]
    v17_first: Literal["A", "B"]

    @model_validator(mode="after")
    def consistent(self):
        if self.stances != self.cards or max(self.distinct, self.checkable) > self.cards:
            raise ValueError("V17 allows at most one retained card per stance")
        if not self.delivered and (self.cards or self.abstained):
            raise ValueError("A failed request cannot claim delivery or a correct abstention")
        if not self.unseen or not self.matching_budget:
            raise ValueError("Development and unmatched runs must be scored separately")
        return self

    def preference(self):
        if not self.delivered:
            return 0
        swapped = {"A": "B", "B": "A", "tie": "tie"}[self.blinded_swapped]
        if swapped != self.blinded_first or swapped == "tie":
            return 0.5
        return int(self.blinded_first == self.v17_first)


def score(rows):
    if len({r.event_id for r in rows}) != len(rows) or len({r.source_sha256 for r in rows}) != len(rows):
        raise ValueError("Each event and sealed evidence packet must appear only once")
    n = len(rows)
    full = [r for r in rows if r.sufficient]
    thin = [r for r in rows if not r.sufficient]
    cards = sum(r.cards for r in rows)
    families = Counter(r.family for r in rows)
    checks = {
        "delivery": (sum(r.delivered for r in rows), n, .98),
        "four_stances": (sum(r.stances == 4 for r in full), len(full), .90),
        "distinct": (sum(r.distinct for r in rows), cards, .80),
        "checkable": (sum(r.checkable for r in rows), cards, .90),
        "preference": (sum(r.preference() for r in rows), n, .65),
        "correct_abstention": (sum(r.abstained for r in thin), len(thin), .90),
    }
    summary = {key: dict(earned=a, denominator=b, goal=t, passed=bool(b and a / b >= t))
               for key, (a, b, t) in checks.items()}
    errors = sum(r.unsupported_material_numbers for r in rows)
    return dict(events=n, by_family=families, checks=summary, unsupported_material_numbers=errors,
                passed=n >= 100 and len(families) == 6 and errors == 0 and all(c["passed"] for c in summary.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, nargs="?", help="Unblinded single-event rows in JSON Lines")
    args = parser.parse_args()
    if args.file:
        rows = [Result.model_validate_json(line) for line in args.file.read_text().splitlines() if line.strip()]
        print(json.dumps(score(rows), indent=2))
    else:
        print(json.dumps(Result.model_json_schema(), indent=2))
