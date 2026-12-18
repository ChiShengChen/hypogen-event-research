"""Freeze model outputs, apply the production validator, then shuffle the review forms."""

from research_app import contrast
from research_app import mechanism_discovery as method

from .design import (
    ARMS,
    HERE,
    INPUT,
    JUDGES,
    OUTPUT,
    PROMPTS,
    RUBRIC,
    WRITERS,
    compact,
    digest,
    manifest,
    packets,
    read,
    references,
    require,
    shuffle,
    tokens,
    write,
)

REFERENCE = HERE / "key.json"


def verify_design(audit_tokens=False):
    aliases, batches = packets()
    lock = read(HERE / "design_lock.json")
    # Ordinary replay needs only the committed counts. Exact retokenization is opt-in.
    expected = {
        "events": digest(read(HERE / "events.json")),
        "reference": digest(references(REFERENCE)),
        "arms": WRITERS,
        "aliases": aliases,
        "input_limit": INPUT,
        "output_limit": OUTPUT,
        "rubric": digest(RUBRIC),
        "prompts": {k: digest(v) for k, v in PROMPTS.items()},
        "prompt_tokens": lock["prompt_tokens"],
        "input_tokens": lock["input_tokens"],
        "packets": {k: digest(v) for k, v in batches.items()},
    }
    require(digest(expected) == digest(lock), "original design changed")
    costs = lock["input_tokens"]
    require(
        len(set(lock["prompt_tokens"].values())) == 1
        and costs["w1"] == costs["w3"]
        and costs["w2"] == costs["w4"]
        and all(len(v) == 12 and max(v) <= INPUT for v in costs.values()),
        "input budgets",
    )
    if audit_tokens:
        require(digest(manifest(REFERENCE)) == digest(lock), "token accounting changed")
    return aliases, batches


def budgets(answers):
    count = tokens()
    return {
        k: [count(compact(answer)) for answer in batch] for k, batch in answers.items()
    }


def decisions(answers, sizes, *, audit_tokens=False):
    aliases, batches = verify_design(audit_tokens)
    require(set(answers) == set(sizes) == set(WRITERS), "missing analyst")
    if audit_tokens:
        require(budgets(answers) == sizes, "output accounting changed")
    responses = {}
    for writer, (arm, _) in WRITERS.items():
        rows = answers[writer]
        require(
            [x["id"] for x in rows] == [x["id"] for x in batches[writer]],
            "incomplete or reordered answers",
        )
        for case, reply, length in zip(
            batches[writer], rows, sizes[writer], strict=True
        ):
            require(type(length) is int and length > 0, "invalid token count")
            key = aliases[case["id"]]
            report = {
                "target": case["issuer"],
                "horizon": case["period"],
                "event_text": case["event"],
            }
            answer = {k: v for k, v in reply.items() if k != "id"}
            rejection = None
            visible = None
            if length > OUTPUT:
                rejection = "over_budget"
            else:
                try:
                    result = method.build(report, answer)
                except (TypeError, ValueError):
                    rejection = "invalid"
                else:
                    if result["method"] == "abstain":
                        rejection = "abstain"
                    else:
                        visible = {
                            "clue": result["trace"]["clue"],
                            **{
                                k: result["plan"][k] for k in contrast.Pair.model_fields
                            },
                        }
            responses[key, arm] = {
                "writer": writer,
                "length": length,
                "rejection": rejection,
                "visible": visible,
            }
    require(len(responses) == len(aliases) * len(ARMS) == 48, "case coverage")
    return responses


def forms(responses):
    index = {x["id"]: x for x in read(HERE / "events.json")}
    key = references(REFERENCE)
    mapping = {
        f"R{i:02}": list(k) for i, k in enumerate(shuffle(sorted(responses), "mask"), 1)
    }
    items = []
    for code, (sid, arm) in mapping.items():
        event = {k: v for k, v in index[sid].items() if k != "id"}
        criteria = {k: v for k, v in key[sid].items() if k != "id"}
        items.append(
            {
                "id": code,
                **event,
                **criteria,
                "proposal": responses[sid, arm]["visible"],
            }
        )
    return mapping, {j: shuffle(items, "read-" + j) for j in JUDGES}


def review_lock(answers, sizes, responses):
    mapping, sets = forms(responses)
    return {
        "design": digest(read(HERE / "design_lock.json")),
        "answers": digest(answers),
        "sizes": sizes,
        "mapping": mapping,
        "rubric": digest(RUBRIC),
        "batches": {j: digest(rows) for j, rows in sets.items()},
    }


def export(folder):
    answers = {w: read(folder / f"{w}.json") for w in WRITERS}
    sizes = budgets(answers)
    responses = decisions(answers, sizes, audit_tokens=True)
    write(HERE / "answers.json", answers)
    write(HERE / "review_lock.json", review_lock(answers, sizes, responses))
    for j, rows in forms(responses)[1].items():
        (folder / f"{j}.txt").write_text(
            RUBRIC + "\n" + "\n".join(map(compact, rows)) + "\n", encoding="utf8"
        )
    return responses
