"""Exploratory paired selector audit. Fixed proposal pools, no model calls."""

from collections import Counter
from analysis import RESULTS, baselines, savecsv, pct
from design import ARMS, bank, predict, effect, errors, witnesses, prompt
from runner import replay
import json


def exact_loss(t, h):
    # Only the public formula and the 11 by 11 distribution are inputs.
    return sum(
        abs(sum(effect(t, x, y) <= 0 for y in range(11)) - (h[1] if x < h[0] else h[2]))
        for x in range(11)
    )


def audit(model, ref):
    ans, _ = replay(model)
    out = []
    budgets = Counter()
    for b, packet in enumerate(bank()):
        for a in ARMS:
            for k, row in packet.items():
                drafts = [ans[b, a, r][k] for r in range(3)]
                v = [errors(row, h) for h in drafts]
                u = [exact_loss(row["task"], h) for h in drafts]
                i = min(range(3), key=v.__getitem__)
                j = min(range(3), key=u.__getitem__)
                # The hidden split is used only after each policy has committed.
                t = [errors(row, h, "T") for h in drafts]
                floor = ref[b, k, "median"]
                assert u == [s + q for s, q in zip(v, t)]
                assert min(u) >= floor["S"] + floor["T"]
                out.append(
                    dict(
                        packet=b,
                        key=k,
                        arm=a,
                        S_pick=i + 1,
                        full_pick=j + 1,
                        S_selected_T=t[i],
                        full_selected_T=t[j],
                        full_first=u[0],
                        full_at_S=u[i],
                        full_best=u[j],
                        full_floor=floor["S"] + floor["T"],
                        same_rule=int(drafts[i] == drafts[j]),
                        distinct=len(set(drafts)),
                    )
                )
                if a not in ("A6", "R"):
                    continue
                seen = set(row["S"][:3])
                for r in [1, 2]:
                    text = prompt(
                        b, a, r, packet, ans[b, a, r - 1], ans[b, "A6", r - 1]
                    )
                    payload = json.loads(text.splitlines()[-1])[k]
                    examples = payload["extra_sample_effects"]
                    assert len(examples) == len(witnesses(row, ans[b, "A6", r - 1][k]))
                    for x, y, val in examples:
                        assert (x, y) in row["S"] and val == effect(row["task"], x, y)
                        budgets[a + "_total"] += 1
                        budgets[a + "_new"] += int((x, y) not in seen)
                        budgets[a + "_violations"] += int(
                            predict(drafts[r - 1], x, y) != (val > 0)
                        )
                        seen.add((x, y))
    assert budgets["A6_total"] == budgets["A6_violations"] == budgets["R_total"]
    summary = []
    for a in ARMS:
        rows = [x for x in out if x["arm"] == a]
        summary.append(
            dict(
                arm=a,
                first=pct(rows, "full_first", 121),
                visible=pct(rows, "full_at_S", 121),
                analytic=pct(rows, "full_best", 121),
                floor=pct(rows, "full_floor", 121),
                S_pick_T=pct(rows, "S_selected_T"),
                analytic_pick_T=pct(rows, "full_selected_T"),
                distinct=sum(x["distinct"] for x in rows),
                different=sum(1 - x["same_rule"] for x in rows),
            )
        )
    folder = RESULTS / model
    savecsv(folder / "selector.csv", summary)
    savecsv(folder / "selector_tasks.csv", out)
    (folder / "witnesses.json").write_text(
        json.dumps(dict(budgets), indent=2, sort_keys=True) + "\n"
    )
    print(model, dict(budgets))


if __name__ == "__main__":
    import sys

    refs = baselines()
    for model in sys.argv[1:]:
        audit(model, refs)
