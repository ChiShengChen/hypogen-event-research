"""Verify a private replay from receipts or compare directly to locally retained sources."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from research.hypogen2.analyst_v2 import panel
from research_app import analyst_core as core
from research_app import analyst_followup as flow
from research_app.analyst_evidence import Source, eligible

from .extract import derive, render
from .predict import freeze, save
from .score import score, summary


def verify_raw(index, folder, docs, calls):
    raw, errors = derive(index)
    if raw != docs or errors != json.loads((folder / "challenges.json").read_text()):
        raise ValueError("source extraction mismatch")
    host = panel.Panel()
    counts = Counter()
    archive = defaultdict(list)
    for m, r in zip(json.loads(index.read_text()), docs, strict=True):
        key = r["code"], r["target"]
        packet = host.packet(*key, 2)
        if not r["chars"]:
            counts["no_text"] += 1
            continue
        if r["chars"] > 60000:
            counts["large"] += 1
            continue
        doc = Source(
            source=r["source"],
            locator="Original document",
            published=r["published"],
            obtained=datetime.fromisoformat(r["retrieved"]).astimezone(flow.TZ).date(),
            sha256=r["text_hash"],
            text=render((index.parent / m["file"]).read_bytes()),
        )
        if eligible(doc, packet.as_of) != "outside_cutoff":
            raise ValueError("source not rejected by time check")
        counts["late"] += 1
        archive[key].append(doc)
    for r in calls["rows"]:
        key = r["code"], r["target"]
        request = core.AnalystRequest(packet=host.packet(*key, 2), budget=1)
        review = flow.Review(
            request=request,
            archive=archive[key],
            policy={"max_queries": 1, "max_documents": 1, "max_units": 2},
        )
        raw_result = flow.investigate(review)
        if (
            raw_result["result"] != core.analyze(request)
            or raw_result["usage"] != r["strict"]["usage"]
        ):
            raise ValueError("strict replay disagrees")
        counts["identical"] += 1
    save(
        folder / "raw_checks.json",
        {"sources_and_cases": dict(counts), "rejections": errors},
    )


def verify(folder, index=None):
    def load(name):
        return json.loads((folder / (name + ".json")).read_text())

    docs = load("receipts")
    calls = freeze(docs)
    if calls != load("calls"):
        raise ValueError("call mismatch")
    rows = score(calls, docs)
    if rows != load("scored") or summary(rows, docs, calls) != load("summary"):
        raise ValueError("score mismatch")
    if index:
        verify_raw(index, folder, docs, calls)
    print(f"Verified {len(rows)} paired company-quarters.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--index", type=Path)
    args = ap.parse_args()
    verify(args.folder, args.index)
