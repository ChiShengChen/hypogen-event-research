"""Balanced, isolated upper-capability pilot. No weight or token assumptions."""

import json
import numpy as np
from tasks import cases, feedback, shown, OUT

HEAD = "Independent equation task. No tools or files. Infer each unrelated simple function from rows x,y:value. Optional notes h, SSE and r denote a draft, sum of squared errors and target minus draft in row order. Fit the rows exactly. Return 12 numbered lines, one Python expression in x,y each. No commentary."


def build():
    rng = np.random.default_rng(412153)
    blocks = [[], [], []]
    for k in range(18):
        b = int(rng.integers(2))
        blocks[k % 3].append(2 * k + b)
        blocks[(k + 1) % 3].append(2 * k + 1 - b)
    packs = []
    for items in blocks:
        rng.shuffle(items)
        slots = list("FCGP" * 3)
        rng.shuffle(slots)
        for rep in range(4):
            lines = [HEAD]
            keys = []
            for j, i in enumerate(items):
                t = cases()[i]
                slot = "FCGP"[("FCGP".index(slots[j]) + rep) % 4]
                line = str(j + 1) + ". " + shown(t).replace("\n", " ")
                if slot != "F":
                    x, score, v = feedback(t, slot, None)
                    line += f" h={x} SSE={score}"
                    if v is not None:
                        line += " r=" + ",".join(map(str, v))
                lines.append(line)
                keys.append([i, slot])
            packs.append(dict(n=len(packs) + 1, prompt="\n".join(lines), keys=keys))
    return packs


if __name__ == "__main__":
    (OUT / "packets.json").write_text(json.dumps(build(), indent=1) + "\n")
