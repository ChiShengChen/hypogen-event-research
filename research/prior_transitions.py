"""Post-hoc paired audit: distinguish an already wrong guess from a newly wrong one."""

from collections import Counter
from research.prior_probe import CUES, ARMS, KEYS
from research.prior_score import evaluate, save


def transitions(prior, actions):
    base = {(r["id"], r["cue"]): r for r in prior}
    update = {
        (r["id"], r["cue"], r["method"]): r for r in actions if r["method"] in ARMS
    }
    for r in prior:
        i, c = r["id"], r["cue"]
        if c == "none":
            continue
        u = base[i, "none"]
        old = "hit" if u["hit"] else "miss"
        new = "hit" if r["hit"] else "miss"
        out = dict(
            id=i,
            cue=c,
            quarter=r["quarter"],
            actual=r["actual"],
            stratum=r["stratum"],
            neutral=u["top"],
            initial=r["top"],
            transition=old + "_to_" + new,
            changed=int(u["top"] != r["top"]),
            changed_set=int(u["mask"] != r["mask"]),
        )
        for arm in ARMS:
            rec = update[i, c, arm]
            for k in ("question", "refuted", "top", "hit", "rescued", "harmed"):
                out[arm + "_" + k] = rec[k]
        yield out


def decompose(prior, actions):
    tr = list(transitions(prior, actions))
    save("transitions", tr)
    rows = []
    for name, condition in [
        ("wrong", lambda r: r["stratum"].endswith("_wrong")),
        ("followed_wrong", lambda r: r["stratum"] == "followed_wrong"),
        (
            "new_wrong",
            lambda r: r["stratum"].endswith("_wrong")
            and r["transition"] == "hit_to_miss",
        ),
        (
            "new_followed_wrong",
            lambda r: r["stratum"] == "followed_wrong"
            and r["transition"] == "hit_to_miss",
        ),
        ("valid", lambda r: r["stratum"] == "valid"),
    ]:
        for cue in ["both", "P", "M"]:
            group = [
                r for r in tr if condition(r) and (cue == "both" or r["cue"] == cue)
            ]
            pairs = Counter((r["ordinary_hit"], r["challenge_hit"]) for r in group)
            rows.append(
                dict(
                    group=name,
                    cue=cue,
                    n=len(group),
                    cases=len({r["id"] for r in group}),
                    top_changed=sum(r["changed"] for r in group),
                    set_changed=sum(r["changed_set"] for r in group),
                    neutral_hit=sum(r["transition"].startswith("hit") for r in group),
                    initial_hit=sum(r["transition"].endswith("hit") for r in group),
                    new_errors=sum(r["transition"] == "hit_to_miss" for r in group),
                    new_hits=sum(r["transition"] == "miss_to_hit" for r in group),
                    ordinary_only=pairs[1, 0],
                    challenge_only=pairs[0, 1],
                    both_hit=pairs[1, 1],
                    neither=pairs[0, 0],
                )
            )
    save("transitions_summary", rows)
    rows = []
    for cue in CUES:
        records = [r for r in prior if r["cue"] == cue]
        for a in KEYS:
            for b in KEYS:
                if a == b:
                    continue
                rows.append(
                    dict(
                        cue=cue,
                        top=a,
                        alternative=b,
                        chosen=sum(r["top"] == a for r in records),
                        alternative_feasible=sum(
                            r["top"] == a and b in r["gold"] for r in records
                        ),
                    )
                )
    save("ranking", rows)


def diagnostics():
    """Side-by-side correctness changes and calibration by evidence ambiguity."""
    from research.prior_score import ROOT, groups
    from statistics import mean
    import csv

    def rows(file):
        with (ROOT / file).open() as f:
            return list(csv.DictReader(f))

    reports = rows("decisions.csv") + rows("rule_updates.csv")
    for row in reports:
        for k in ("hit", "refuted", "initial_hit", "rescued", "harmed", "same"):
            row[k] = int(row[k])
    out = []
    for group, subset in groups(reports).items():
        if group not in ("all", "initial_error", "followed_wrong", "neutral"):
            continue
        for meth in ("ordinary", "challenge", "falsify"):
            selected = [r for r in subset if r["method"] == meth]
            for kind, s in [
                ("ruled_out", [r for r in selected if r["refuted"]]),
                ("survives", [r for r in selected if not r["refuted"]]),
                ("unique", [r for r in selected if len(r["post"]) == 1]),
                ("multiple", [r for r in selected if len(r["post"]) > 1]),
                (
                    "high_confidence",
                    [r for r in selected if float(r["confidence"]) >= 0.9],
                ),
            ]:
                if s:
                    out.append(
                        dict(
                            group=group,
                            method=meth,
                            condition=kind,
                            n=len(s),
                            hit=sum(r["hit"] for r in s),
                            rescued=sum(r["rescued"] for r in s),
                            harmed=sum(r["harmed"] for r in s),
                            confidence=mean(float(r["confidence"]) for r in s),
                        )
                    )
    save("diagnostics", out)
    by = {(r["id"], r["cue"], r["method"]): r for r in reports}
    pairs = []
    for i, c, m in by:
        if m != "ordinary":
            continue
        current = dict(id=i, cue=c, stratum=by[i, c, m]["stratum"])
        for method in ("ordinary", "challenge", "falsify"):
            r = by[i, c, method]
            for k in [
                "initial",
                "actual",
                "question",
                "answer",
                "refuted",
                "post",
                "top",
                "hit",
            ]:
                current[method + "_" + k] = r[k]
        pairs.append(current)
    save("paired", pairs)


if __name__ == "__main__":
    prior, actions, _ = evaluate()
    decompose(prior, actions)
    diagnostics()
