"""A second, falsifiable interpretation for a verified three-row tie.

Protect the original question, reply, winner and budget. Never submit a new
question. Only show a rival with an explicit witness on other admissible rows.
"""

from . import receipt_discrimination as active
from . import receipt_induction as induction
from . import receipt_inquiry as live
from . import receipt_probe as probe
from . import receipt_rebuild as repair
from . import receipt_stress as stress
from . import receipt_synthesis as gen
from .earnings import EarningsError


def witness(game, used, winner, other):
    # The grid is ordered by row count, then total and lexicographic order.
    trees = {"original": winner, "other": other}
    for b in active.probes(game.p, trees, game.cfg.max_rows):
        if b.rows in used:
            continue
        card = active.describe(
            game.p, active.Choice(b, 0, 0, 0, 0, ()), (0, 1), tuple(trees)
        )
        return {k: card[k] for k in ("rows", "predictions", "question")}
    return None


def select(game, known, used, pick, candidates):
    """Keep at most one distinct, executable explanation for the same total."""
    cols = gen.columns(game.p.fields)
    labels = {f.symbol: f.label for f in game.p.fields}
    winner = game.trees[pick]
    for item in candidates:
        t = gen.m.parse(item["formula"], cols)
        if t in game.trees.values() or t.unit != gen.MONEY:
            continue
        if any(gen.m.evaluate(t, rows) != v for rows, v in known):
            continue
        example = witness(game, used, winner, t)
        if not example:
            continue
        return {
            "formula": t.render(),
            "explanation": induction.wording(t, labels),
            "sources": item["sources"],
            "example": example,
        }
    return None


def propose(report, game, known, used, pick):
    _, local = repair.propose(report, game, known)
    result = gen.search(
        game.p.fields, known, references=list(game.trees.values()), incumbents=local
    )
    # A single route can produce many coincidental fits. Require two routes
    # in the same finite behavior group, then retain the existing pool order.
    candidates = (x for x in result.pool if len(x["sources"]) >= 2)
    return select(game, known, used, pick, candidates)


def inspect(report, body, *, expand=False):
    game = probe.Planner(report, body)
    state = stress._replay(report, body, game)
    if not game.detail or state["status"] != "singleton" or not state["trace"]:
        raise EarningsError("請先用三列題取得精確回覆，且清單內僅剩一個相符算法。")
    known, used = repair._historical(report, body, game)
    pick = state["active"][0]
    if expand:
        rival = propose(report, game, known, used, pick)
    else:
        listed = (
            {"formula": x["formula"], "sources": ["existing"]}
            for x in game.matches(known).values()
        )
        rival = select(game, known, used, pick, listed)
    return {
        "pick": pick,
        "formula": game.trees[pick].render(),
        "observed": [live.exact(v) for _, v in known],
        "rival": rival,
        "notice": "對照明細只供試算，沒有取得新回覆或扣點。兩種解讀仍須核對合約原文。"
        if rival
        else "有限搜尋未找到可區分的同額試案，仍須核對合約原文。",
        **{k: state[k] for k in ("spent", "remaining", "attempts_left")},
    }
