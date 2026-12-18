"""One model response, two validation policies. No reference data is passed here."""

from research.hypogen2.p4.design import require
from research_app import adaptive_selection as direct
from research_app import (
    contrast,
    economic_quarters,
    unified_pool,
)
from research_app import economic_focus as focus

from .design import FIRST, PROMPTS


def project(pool):
    if not pool["ready"]:
        return None
    require(
        len(pool["candidates"]) == 1 and pool["suggestion"]["id"] == "C1",
        "ambiguous proposal",
    )
    plan = pool["candidates"][0]["plan"]
    return {
        "clue": plan["discovery"]["clue"],
        **{k: plan[k] for k in contrast.Pair.model_fields},
    }


def report(event):
    return {
        "target": event["issuer"],
        "horizon": event["period"],
        "event_text": event["event"],
    }


class Recorded:
    def __init__(self, event, answers):
        self.event = event
        self.answers = answers
        self.seen = []

    def _generate(self, schema, prompt, data):
        arm = "focus" if schema is focus.Answer else "direct"
        self.seen.append((arm, prompt, data))
        return schema.model_validate(self.answers[arm])

    def verify(self, arms):
        require(
            self.seen == [(a, PROMPTS[a], self.event) for a in arms],
            "unexpected generation input",
        )


def run(event, arm, answer):
    require(arm in (FIRST, *PROMPTS), "unknown method")
    route = "direct" if arm == FIRST else arm
    data = report(event)
    model = Recorded(event, {route: answer})
    if route == "focus":
        pool = focus.generate(data, model, focus.Generate())
        edits = pool["focus"]["edits"]
    else:
        pool = direct.generate(data, model, direct.Generate(max_calls=1))
        audits = pool["adaptive"]["audits"]
        edits = audits[0]["edits"] if audits else []
    model.verify([route])
    attempt = pool["attempts"][0]
    view = project(pool)
    initial = attempt["status"]
    require((initial == "accepted") == bool(view) and pool["calls"] == 1, "status")
    if initial == "invalid" and route == "direct":
        prepared, normal = direct._prepare(data, answer)
        if prepared and prepared["proposal"]:
            fields, changes = economic_quarters.rewrite(event, prepared["proposal"])
            if changes:
                cards, _ = unified_pool.collect(
                    data, [("direct", {**prepared, "proposal": fields})]
                )
                if cards:
                    edits = normal + changes
                    view = project(
                        {"ready": True, "candidates": cards, "suggestion": {"id": "C1"}}
                    )
    return {
        "initial": initial,
        "status": "accepted" if view else initial,
        "edits": edits,
        "failure": attempt["reason"] if initial != "accepted" else None,
        "view": view,
    }


def production(event, answers, rows):
    """Require exact agreement with the existing direct-first product, even on abstention."""
    model = Recorded(event, {"direct": answers[FIRST], "focus": answers.get("focus")})
    pool = focus.generate(report(event), model, focus.Generate(direct_first=True))
    retry = rows[FIRST]["initial"] == "invalid"
    model.verify(["direct", "focus"] if retry else ["direct"])
    expected = rows["focus"]["view"] if retry else rows[FIRST]["view"]
    require(
        pool["calls"] == 1 + int(retry) and project(pool) == expected, "product drift"
    )
