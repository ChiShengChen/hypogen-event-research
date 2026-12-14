"""Separate hosted exploratory stress test, designed after simple packets."""

from tasks import *
from packets import HEAD

# External drafts and signed corrections. Both alternative signs are possible.
HARD = [
    ("x*y+2*y", "x*(y%3)", "X"),
    ("x*x-3*y", "-x*abs(y)", "X"),
    ("2*x*y-y*y", "(x%4)-(y%4)", "S"),
    ("abs(x-y)+x", "-(x*y*y)", "X"),
    ("x*x+y*y", "x*(y//2)", "X"),
    ("x*y-x", "abs(y+2*x)-abs(x+2*y)", "S"),
    ("3*y+x*x", "x*(y%2)", "X"),
    ("x-y*y", "-x*(abs(x)-1)", "X"),
    ("x*y+y", "x if y>0 else -x", "X"),
    ("x*x-y*y", "-x*max(0,y)", "X"),
    ("x*y+abs(x)", "x**3", "X"),
    ("2*x-y*y", "-(x-y)*(x^y)", "S"),
]


@lru_cache(1)
def hard():
    rng = np.random.default_rng(412180)
    out = []
    for i, (h, w, a) in enumerate(HARD):
        cycles = [(j, reflect(j, a)) for j in range(81) if j < reflect(j, a)]
        for _ in range(10000):
            tr = np.array(
                [cycles[j] for j in rng.choice(len(cycles), 6, replace=False)]
            ).ravel()
            r = values(w)[tr]
            x, y = np.array(INNER)[tr].T
            if min(len(set(x)), len(set(y))) < 4 or len(set(abs(r))) < 3:
                continue
            if (r == 0).sum() > 6 or np.max(abs(r)) > 99:
                continue
            if min(x) >= 0 or max(x) <= 0 or min(y) >= 0 or max(y) <= 0:
                continue
            if not (np.any((y < 0) & (y % 2 != 0)) and np.any(y > 1)):
                continue
            break
        else:
            raise RuntimeError(i)
        rng.shuffle(tr)
        out.append(
            dict(
                idx=i,
                pair=i,
                group="stress",
                expr=f"({h})+({w})",
                anchor=h,
                tr=tr.tolist(),
            )
        )
    return out


def challenges():
    rng = np.random.default_rng(412181)
    rows = []
    slots = list("FCGP" * 3)
    rng.shuffle(slots)
    order = rng.permutation(12).tolist()
    for j in range(4):
        lines = [HEAD]
        keys = []
        for pos, i in enumerate(order):
            t = hard()[i]
            s = "FCGP"[("FCGP".index(slots[pos]) + j) % 4]
            line = str(pos + 1) + ". " + shown(t).replace("\n", " ")
            if s != "F":
                name, loss, r = feedback(t, s, None)
                line += f" h={name} SSE={loss}"
                if r is not None:
                    line += " r=" + ",".join(map(str, r))
            lines.append(line)
            keys.append([i, s])
        rows.append(dict(n=13 + j, prompt="\n".join(lines), keys=keys))
    return rows


if __name__ == "__main__":
    for t in hard():
        r = feedback(t, "G", None)[-1]
        assert sorted(r) == sorted([-i for i in r])
    (OUT / "stress.json").write_text(
        json.dumps(dict(tasks=hard(), packets=challenges()), indent=1) + "\n"
    )
