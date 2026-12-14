"""Post hoc diagnostic. Replace one AST operator with no changes to its arguments."""

import ast
from functools import lru_cache
import numpy as np
from tasks import MODELS, RULES, cases, values
from score import save, mean_rows
from receipts import replay

BINARY = [
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
    ast.BitAnd,
    ast.BitOr,
    ast.BitXor,
    "min",
    "max",
]
UNARY = [ast.UAdd, ast.USub, "abs"]


def changes(n):
    if isinstance(n, ast.BinOp):
        args = [n.left, n.right]
    elif isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.UAdd, ast.USub)):
        args = [n.operand]
    elif (
        isinstance(n, ast.Call)
        and isinstance(n.func, ast.Name)
        and (
            (n.func.id in ("min", "max", "pow") and len(n.args) == 2)
            or (n.func.id == "abs" and len(n.args) == 1)
        )
    ):
        args = n.args
    else:
        return
    for op in BINARY if len(args) == 2 else UNARY:
        if isinstance(op, str):
            yield ast.Call(func=ast.Name(id=op, ctx=ast.Load()), args=args, keywords=[])
        elif len(args) == 2:
            yield ast.BinOp(left=args[0], op=op(), right=args[1])
        else:
            yield ast.UnaryOp(op=op(), operand=args[0])


def edits(expr):
    root = ast.parse(expr, mode="eval")

    def visit(node):
        yield from changes(node)
        for key, val in ast.iter_fields(node):
            if isinstance(val, list):
                for j, child in enumerate(val):
                    for new in visit(child):
                        val[j] = new
                        yield node
                        val[j] = child
            elif isinstance(val, ast.AST):
                for new in visit(val):
                    setattr(node, key, new)
                    yield node
                    setattr(node, key, val)

    normalized = ast.unparse(root)
    items = {normalized: expr}
    for edited in visit(root):
        e = ast.unparse(edited)
        items.setdefault(e, e)
    return list(items.values())


def neighborhood(draft, task):
    return edits(draft) if np.isfinite(values(draft)[task["tr"]]).all() else []


def choose(exprs, t):
    if not exprs:
        return dict(n=0, exact=0, oracle=0, fit=0, point=0.0, winner="")
    tr = t["tr"]
    mat = np.stack([values(e) for e in exprs])
    y = values(t["expr"])
    loss = ((mat[:, tr] - y[tr]) ** 2).sum(1)
    loss[~np.isfinite(loss)] = np.inf
    ok = (np.abs(mat - y) <= 1e-9) & np.isfinite(loss)[:, None]
    q = np.ones(mat.shape[1], bool)
    q[tr] = False
    k = loss.argmin()
    return dict(
        n=len(exprs),
        exact=int(ok[k, q].all()),
        oracle=int(ok[:, q].all(1).any()),
        fit=int(ok[k, tr].all()),
        point=ok[k, q].mean(),
        winner=exprs[k] if np.isfinite(loss[k]) else "",
    )


def run():
    data = replay()
    results = []
    for m in MODELS:
        for panel in (0, 1):
            ts = [t for t in cases() if t["panel"] == panel]
            drafts = [data[m, t["idx"], "D"]["answer"] for t in ts]
            pools = [neighborhood(e, t) for e, t in zip(drafts, ts)]
            for t in ts:
                j = t["rule"]
                own = choose(pools[j], t)
                shuffled = [choose(es, t) for es in pools]
                fixed = choose(edits("x+y"), t)
                results.append(
                    dict(
                        model=m,
                        task=t["idx"],
                        rule=j,
                        panel=panel,
                        draft=drafts[j],
                        target=t["expr"],
                        **own,
                        shuffled_n=np.mean([r["n"] for r in shuffled]),
                        shuffled=np.mean([r["exact"] for r in shuffled]),
                        shuffled_oracle=np.mean([r["oracle"] for r in shuffled]),
                        fixed_n=fixed["n"],
                        fixed=fixed["exact"]
                    )
                )
    save("repairs", results)
    keys = [
        "n",
        "exact",
        "oracle",
        "fit",
        "point",
        "shuffled_n",
        "shuffled",
        "shuffled_oracle",
        "fixed_n",
        "fixed",
    ]
    summary = []
    for m in ["pooled", *MODELS]:
        a = mean_rows(
            [{k: r[k] for k in keys} for r in results if m in ("pooled", r["model"])]
        )
        assert np.isclose(a["n"], a["shuffled_n"])
        summary.append(dict(model=m, **a))
    save("repair_summary", summary)


if __name__ == "__main__":
    run()
