"""Seal V27.6 historical predictions from Q1 and earlier, with no access to Q2 results."""

import argparse
from hashlib import sha256

from research_app.economic_inputs import PeerPool

from ..lock import active, checked, digest, old, previous
from ..updates.experiment import forecast
from .prepare import CUTOFF, HERE, INPUTS, SCREEN, SLATE, N, persist

LOCK = HERE / "locked.json"


def pool():
    return PeerPool(
        industry="unassigned",
        peers=[
            dict(
                industry=old.GROUPS[ticker],
                snapshot=raw | {"quarters": [q for q in raw["quarters"] if q["filed"] < "2026-01-01"]},
            )
            for ticker, raw in old.PRIOR.items()
        ],
    )


def load_inputs():
    slate = old.read(SLATE)
    screened = old.read(SCREEN)["cases"]
    names = slate["cases"]
    if len(names) != 480 or list(screened) != list(names)[: len(screened)]:
        raise ValueError("Changed screening order")
    excluded = set(slate["excluded_ciks"]) | {r["cik"] for r in checked(old.read(previous.LOCK)).values()}
    selected = {}
    for cik, row in screened.items():
        ticker = row["ticker"]
        if names[cik] != ticker or cik in excluded or ticker in old.GROUPS or ticker == "ASML":
            raise ValueError("Issuer overlap or mismatch")
        if row["status"] == "selected":
            if ticker in selected:
                raise ValueError("Duplicate issuer")
            selected[ticker] = cik
    if len(selected) > N or (
        len(screened) != len(names)
        and (len(selected) != N or list(screened)[-1] != list(selected.values())[-1])
    ):
        raise ValueError("Early stop or extra selections")
    data = {}
    for path in sorted(INPUTS.glob("*.json")):
        rows = old.read(path)["cases"]
        if rows.keys() & data.keys():
            raise ValueError("Duplicate input")
        data.update(rows)
    if list(data) != list(selected):
        raise ValueError("Incomplete or reordered cohort")
    for ticker, raw in data.items():
        if raw["cik"] != selected[ticker] or raw["issuer"] != ticker:
            raise ValueError("Wrong company")
        q1 = raw["quarters"][-1]
        if q1["filed"] > CUTOFF or q1["fp"] != "Q1" or not "2026-03-15" <= q1["end"] <= "2026-04-15":
            raise ValueError("Wrong event")
        if any(q["filed"] > q1["filed"] or q["end"] > q1["end"] for q in raw["quarters"]):
            raise ValueError("Future data")
    return data


def build():
    peers = pool()
    cases = {}
    for ticker, raw in load_inputs().items():
        req = active.Request(strategy="v27", snapshot=raw, pool=peers)
        cutoff = req.snapshot.quarters[-1].published
        cases[ticker] = forecast(req, cutoff)
        if len(cases) % 10 == 0:
            print("Sealed", len(cases), flush=True)
    return {
        "protocol": sha256((HERE / "PLAN.md").read_bytes()).hexdigest(),
        "screen": digest(old.read(SCREEN)),
        "slate": digest(old.read(SLATE)),
        "peers": digest(peers.model_dump(mode="json")),
        "fingerprint": digest(cases),
        "cases": cases,
    }


def verify():
    stored = old.read(LOCK)
    checked(stored)
    if build() != stored:
        raise ValueError("Changed predictions or provenance")
    return stored


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seal", "verify"])
    args = parser.parse_args()
    if args.action == "seal":
        result = build()
        persist(LOCK, result)
    else:
        result = verify()
    print(len(result["cases"]), result["fingerprint"])
