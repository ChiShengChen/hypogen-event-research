"""Export detached, method-masked packets. No outcomes, receipts, arm names or judge scores."""
from pathlib import Path
from random import Random
import argparse
from .records import exists
from .design import HERE, ARMS, events, save, digest
from .judge import panel, RUBRIC, Ballot, load


def masked(case, event):
    data, mapping = panel(case, event, False)
    order = list(mapping)
    Random("independent-1/" + case).shuffle(order)
    answers = {chr(65+i): data["submissions"][k] for i, k in enumerate(order)}
    key = {chr(65+i): mapping[k] for i, k in enumerate(order)}
    # Mix original drafts with final cards for the additional diagnostic.
    # Identical cards appear once and receive one independent vote.
    drafts = {}
    for arm in ARMS:
        row = load(case, arm)
        cards = row["audit"].get("drafts", row["cards"])
        existing = next((k for k, v in answers.items() if digest(cards) == digest(v)), None)
        if not existing:
            existing = chr(65 + len(answers))
            answers[existing] = cards
        drafts[arm] = existing
    order = list(answers)
    Random("reblind/" + case).shuffle(order)
    rename = {old: chr(65 + i) for i, old in enumerate(order)}
    return (dict(event=data["event"], submissions={rename[k]: answers[k] for k in order}),
            {rename[k]: v for k, v in key.items()}, {a: rename[k] for a, k in drafts.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    out = parser.parse_args().folder
    save(out / "rubric.json", dict(instruction=RUBRIC, schema=Ballot.model_json_schema()))
    for case, event in events():
        if all(exists(HERE / "outputs" / f"{case}-{a}.json") for a in ARMS):
            save(out / (case + ".json"), masked(case, event)[0])
