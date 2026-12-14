"""Post hoc. Replay every pair of revisions using no new model calls or transformations."""

from itertools import combinations
import csv
from score import save, OUT
from language import ARMS_LM


def main():
    by_task = {}
    with (OUT / "language_rows.csv").open() as f:
        for row in csv.DictReader(f):
            by_task.setdefault((row["packet"], row["task"]), {})[row["method"]] = row
    assert len(by_task) == 48
    table = []
    for a, b in combinations(ARMS_LM, 2):
        hist = [0] * 4
        chosen = ties = disagree = 0
        for task in by_task.values():
            init, A, B = (task[k] for k in ("initial", a, b))
            key = lambda r: int(r["rss"]) if int(r["valid"]) else float("inf")
            idx = 2 * int(A["hit"]) + int(B["hit"])
            hist[idx] += 1
            best = min([init, A, B], key=key)
            winset = [h for h in (init, A, B) if key(h) == key(best)]
            ties += int(len(set(h["proposal"] for h in winset)) > 1)
            disagree += int(len(set(h["hit"] for h in winset)) > 1)
            chosen += int(best["hit"])
        table.append(
            dict(
                a=a,
                b=b,
                both=hist[3],
                only_a=hist[2],
                only_b=hist[1],
                neither=hist[0],
                selected=chosen,
                different_rules_tied=ties,
                tie_changes_exact=disagree,
            )
        )
    save("paired_replay", table)


if __name__ == "__main__":
    main()
